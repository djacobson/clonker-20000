"""One separately authorized Den gate per invocation. No LG messages."""

import asyncio
import logging
import socket
import ssl
import sys
import time

from .den_tls import ANCHOR, LABEL, confirm, context, inspect_peer, owners
from .qualify_lg import budget, open_ws, owned, profile, record

PROMPTS = {
    "A": (("DEN-C6H", 30), ("NATIVE-TLS", 30), ("START", 15)),
    "B": (
        ("DEN-C6H", 30),
        ("A-PASSED-REVIEWED", 30),
        ("WSS-ONLY", 30),
        ("START", 15),
    ),
}


def policy(anchor):
    ctx = context(anchor, True)
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.hostname_checks_common_name = True
    return ctx


def counts(snapshot):
    descriptors, sockets, tasks = snapshot
    return [descriptors, len(sockets), len(tasks)]


async def qualify(gate, endpoint, anchor, deadline):
    if gate not in PROMPTS or endpoint.scheme != "wss":
        raise PermissionError
    ctx = policy(anchor)
    baseline = owners()
    record("baseline", counts=counts(baseline))
    start = time.monotonic()
    limit = min(start + 8, deadline)
    try:
        async with budget(limit):
            if gate == "A":
                opening = asyncio.open_connection(
                    endpoint.host, endpoint.port, family=socket.AF_INET,
                    ssl=ctx, server_hostname=LABEL,
                )
            else:
                opening = open_ws(endpoint, ctx, server_hostname=LABEL)
            async with owned(opening, gate) as channel:
                elapsed = time.monotonic() - start
                transport = channel.transport
                tls = transport.get_extra_info("ssl_object")
                if (
                    tls.context is not ctx
                    or tls.server_hostname != LABEL
                    or not ctx.check_hostname
                    or ctx.verify_mode != ssl.CERT_REQUIRED
                    or transport.get_extra_info("peername") != (endpoint.host, endpoint.port)
                ):
                    raise PermissionError
                record("verified", gate=gate, code=0, open_s=elapsed)
                if gate == "A":
                    inspect_peer(tls, None)
                elif channel.response.status_code != 101:
                    raise PermissionError
                else:
                    record("upgrade", status=101)
            if gate == "B":
                record("closed", code=channel.close_code)
                if channel.close_code != 1000:
                    raise ConnectionError
        if time.monotonic() >= limit:
            raise TimeoutError
    finally:
        await asyncio.sleep(0.020)
        after = owners()
        record("drain", counts=counts(after), restored=after == baseline)
        if after != baseline:
            raise RuntimeError("resources")
    if time.monotonic() >= deadline:
        raise TimeoutError


def main():
    try:
        _, gate = sys.argv
        prompts = PROMPTS[gate]
        endpoint = profile("den")
        deadline = confirm(sys.stdin.fileno(), prompts)
        asyncio.run(qualify(gate, endpoint, ANCHOR, deadline))
        record("complete", gate=gate)
    except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001 - redact at boundary
        record("stopped", error=type(exc).__name__, code=getattr(exc, "verify_code", None))
        return 1


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    sys.exit(main())
