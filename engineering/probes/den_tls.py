"""One Den TLS-only sequence. No application writes or trust persistence."""

import asyncio
import os
import select
import socket
import ssl
import sys
import termios
import time
from pathlib import Path

from cryptography import x509

from .qualify_lg import budget, profile, record

LABEL = "LGE TV SSG"
ANCHOR = Path(__file__).with_name("lg_ssg.pem")
PROMPTS = (("DEN-C6H", 30), ("TLS-ONLY", 30), ("START", 15))


def confirm(fd, prompts=PROMPTS):
    if not os.isatty(fd):
        raise PermissionError
    for token, seconds in prompts:
        termios.tcflush(fd, termios.TCIFLUSH)
        end = time.monotonic() + seconds
        print(f"Enter {token} within {seconds}s", flush=True)
        if not select.select([fd], [], [], seconds)[0]:
            raise TimeoutError
        if os.read(fd, 64) != token.encode() + b"\n" or time.monotonic() >= end:
            raise PermissionError
    return time.monotonic() + 35


def context(anchor, check):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cafile=str(anchor))
    ctx.verify_flags |= ssl.VERIFY_X509_STRICT | ssl.VERIFY_X509_PARTIAL_CHAIN
    ctx.check_hostname = check
    return ctx


def owners():
    directory = Path("/proc/self/fd")
    sockets = {os.readlink(p) for p in directory.iterdir() if p.is_socket()}
    return len(os.listdir(directory)), sockets, asyncio.all_tasks()


async def close(writer):
    try:
        writer.close()
        async with asyncio.timeout(0.650):
            await asyncio.shield(writer.wait_closed())
    except BaseException:
        writer.transport.abort()
        async with asyncio.timeout(0.250):
            await writer.wait_closed()
        record("abort")
        raise


def inspect_peer(tls, previous):
    chain = tls.get_unverified_chain()
    leaf = x509.load_der_x509_certificate(chain[0])
    names = leaf.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)
    matches = [name.value for name in names] == [LABEL]
    try:
        san = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    except x509.ExtensionNotFound:
        san = None
    record(
        "presentation",
        cn_equal=matches,
        san_types=None if san is None else sorted({type(x).__name__ for x in san}),
        start=leaf.not_valid_before_utc.isoformat(),
        end=leaf.not_valid_after_utc.isoformat(),
        version=tls.version(),
        cipher=tls.cipher()[0],
        leaf_equal=None if previous is None else chain[0] == previous[0],
        chain_equal=None if previous is None else chain == previous,
    )
    if not matches or san is not None or (previous is not None and previous != chain):
        raise PermissionError
    return chain


async def sequence(endpoint, anchor, deadline):
    previous = None
    baseline = owners()
    for mode, name in (("ip", endpoint.host), ("omit", ""), ("label", LABEL)):
        if owners() != baseline:
            raise RuntimeError("pre-open resources")
        started = time.monotonic()
        writer = None
        try:
            async with budget(min(deadline, started + 8)):
                try:
                    _, writer = await asyncio.open_connection(
                        endpoint.host,
                        endpoint.port,
                        family=socket.AF_INET,
                        ssl=context(anchor, mode == "ip"),
                        server_hostname=name,
                    )
                except ssl.SSLCertVerificationError as exc:
                    record("verify", mode=mode, code=exc.verify_code)
                    if mode != "ip" or exc.verify_code != 64:
                        raise
                else:
                    record("verify", mode=mode, code=0)
                    previous = inspect_peer(
                        writer.get_extra_info("ssl_object"), previous
                    )
                    if mode == "ip":
                        raise PermissionError
        finally:
            elapsed = time.monotonic() - started
            try:
                if writer is not None:
                    await close(writer)
            finally:
                await asyncio.sleep(0.020)
                after = owners()
                record(
                    "drain",
                    mode=mode,
                    handshake_s=elapsed,
                    before=[baseline[0], len(baseline[1]), len(baseline[2])],
                    after=[after[0], len(after[1]), len(after[2])],
                    restored=after == baseline,
                )
                if after != baseline:
                    raise RuntimeError("resources")
        if elapsed >= 8 or time.monotonic() >= deadline:
            raise TimeoutError


def main():
    try:
        if len(sys.argv) != 1 or not hasattr(ssl.SSLObject, "get_unverified_chain"):
            raise ValueError
        endpoint = profile("den")
        deadline = confirm(sys.stdin.fileno())
        asyncio.run(sequence(endpoint, ANCHOR, deadline))
        record("complete")
    except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001 - redact at CLI boundary
        record(
            "stopped", error=type(exc).__name__, code=getattr(exc, "verify_code", None)
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
