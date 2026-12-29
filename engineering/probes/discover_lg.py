"""Separately authorized existing-key discovery only. Never dial the result."""

import asyncio
from ipaddress import IPv4Address
import logging
from pathlib import Path
import re
import sys

from clonker.devices import lg_webos as lg
from clonker.net.websocket import Cleanup, Failure
from .den_tls import confirm, owners
from .qualify_lg import TARGETS, profile, record
from .register_lg import select_device


def metadata(value, host):
    # No authority or target text escapes this boundary.
    match = isinstance(value, str) and re.fullmatch(
        r"(wss?)://([0-9.]+):([1-9][0-9]{0,4})/[^\s#]*", value)
    if not match or int(match[3]) > 65535:
        raise ValueError
    return dict(scheme=match[1], host_match=str(IPv4Address(match[2])) == host,
                port=int(match[3]))


async def discover(owner):
    clock = asyncio.get_running_loop().time
    start = clock()
    baseline = owners()
    try:
        async with owner.session(start + 15) as session:
            request = clock()
            body = await session._request(lg._POINTER, request + 5, drain=True)
            result = metadata(body.get("socketPath"), session.host)
            elapsed = clock() - request
        if (owner.cleanup.get("parent") is not Cleanup.RETIRED
                or not session._channel.closed_normally or owners() != baseline):
            raise RuntimeError
        record("success", **result, discovery_ms=round(elapsed*1000, 2))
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
