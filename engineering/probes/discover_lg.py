"""Separately authorized existing-key discovery only. Never dial the result."""

import asyncio
import logging
from pathlib import Path
import re
import sys

from clonker.devices import lg_webos as lg
from clonker.net.websocket import Cleanup, Failure
from .den_tls import confirm, owners
from .qualify_lg import TARGETS, profile, record
from .register_lg import select_device


def metadata(value, host, expected):
    # Evidence only. Mirror _pointer_uri syntax without returning a dial target.
    value = value if isinstance(value, str) else ""
    scheme, separator, rest = value.partition("://")
    authority = re.split(r"[/#?]", rest, 1)[0]
    target = rest[len(authority):]
    address, colon, digits = authority.partition(":")
    port = "invalid"
    if separator and address and not colon and re.fullmatch(r"[0-9.]+", address):
        port = "omitted"
    elif separator and re.fullmatch(r"[1-9][0-9]{0,4}", digits) and int(digits) <= 65535:
        port = int(digits)
    scheme = scheme if separator and scheme in ("ws", "wss") else "invalid"
    host_match = bool(separator and address == host)
    path_ok = bool(target.startswith("/") and target.partition("?")[1:] != ("?", "")
                   and re.fullmatch(r"[a-zA-Z0-9._~!$&'()*+,;=:@%/?-]+", target)
                   and not re.search(r"%(?![0-9a-fA-F]{2})", target))
    return dict(expected_scheme=expected, scheme=scheme, host_match=host_match,
                port=port, path_ok=path_ok, query_present="?" in value.split("#", 1)[0],
                policy_except_allowlist=(scheme == expected and host_match
                                         and isinstance(port, int) and path_ok))


async def discover(owner):
    clock = asyncio.get_running_loop().time
    baseline = owners()
    start = clock()
    try:
        async with owner.session(start + 15) as session:
            request = clock()
            body = await session._request(lg._POINTER, request + 5, drain=True)
            elapsed = clock() - request
            result = metadata(body.get("socketPath"), session.host,
                              "wss" if session.secure else "ws")
            del body
            record("endpoint", **result, registration_ms=round((request-start)*1000, 2),
                   discovery_ms=round(elapsed*1000, 2))
            if not result["policy_except_allowlist"]:
                raise ValueError
        if (owner.cleanup.get("parent") is not Cleanup.RETIRED
                or not session._channel.closed_normally or owners() != baseline):
            raise RuntimeError
    finally:
        record("retirement", cleanup=owner.cleanup.get("parent", Cleanup.PENDING).value,
               restored=owners() == baseline, elapsed_ms=round((clock()-start)*1000, 2))


def main():
    try:
        _, target, path = sys.argv
        device = select_device(Path(path), profile(target))
        lg._key(device.client_key)
        confirm(sys.stdin.fileno(), ((TARGETS[target][0], 30), ("DISCOVER", 30), ("START", 15)))
        asyncio.run(discover(lg.Adapter(device)))
    except Failure as exc:
        record("stopped", stage=exc.stage, kind=exc.kind)
        return 1
    except (Exception, KeyboardInterrupt) as exc:
        record("stopped", kind=type(exc).__name__)
        return 1


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    sys.exit(main())
