"""Separately authorized existing-key discovery or quiet dual connection."""

import asyncio
import logging
from pathlib import Path
import re
import ssl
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
    authority = re.split(r"[/#?]", rest, maxsplit=1)[0]
    target = rest[len(authority):]
    address, colon, digits = authority.partition(":")
    port = "invalid"
    if separator and address and not colon and re.fullmatch(r"[0-9.]+", address):
        port = "omitted"
    elif separator and re.fullmatch(r"[1-9][0-9]{0,4}", digits) and int(digits) <= 65535:
        port = int(digits)
    scheme = scheme if separator and scheme in ("ws", "wss") else "invalid"
    host_match = bool(separator and address == host)
    path_ok = lg._valid_target(target)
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


def verified(channel):
    tls = channel._ws.transport.get_extra_info("ssl_object")
    context = tls.context
    policy = lg._trust()
    return (tls.server_hostname == lg.HOSTNAME and context.check_hostname
            and context.verify_mode == ssl.CERT_REQUIRED
            and context.verify_flags == policy.verify_flags
            and context.hostname_checks_common_name == policy.hostname_checks_common_name
            and context.get_ca_certs(True) == policy.get_ca_certs(True)
            and bool(tls.getpeercert()))


async def connect(owner):
    clock = asyncio.get_running_loop().time
    baseline = owners()
    start = clock()
    deadline = start + 15
    try:
        async with owner.session(deadline) as session:
            registered = clock()
            parent = session._channel
            scheme = "wss" if session.secure else "ws"
            request = session._request
            discovered = None

            # Time the single correlated reply inside production prepare.
            async def timed(*args, **kwargs):
                nonlocal discovered
                body = await request(*args, **kwargs)
                discovered = clock()
                record("endpoint", **metadata(body.get("socketPath"), session.host, scheme),
                       expected_port=lg._POINTER_PORTS[scheme],
                       registration_ms=round((registered-start)*1000, 2),
                       discovery_ms=round((discovered-registered)*1000, 2))
                return body

            session._request = timed
            try:
                await session.prepare(min(deadline, registered + 5))
            finally:
                del session._request
            ready = clock()
            child = session.pointer
            if child is None:
                raise ConnectionError

            def sample(phase):
                same = (session.owner is owner and session.active
                        and owner.generation == session.generation is not None
                        and session.pointer is child and not session.maintenance.done())
                both = parent.is_open and child.is_open and parent is not child
                record(phase, same_generation=same, both_open=both)
                if not same or not both:
                    raise ConnectionError

            sample("ready")
            parent_tls = verified(parent) if session.secure else None
            child_tls = verified(child) if session.secure else None
            record("connection", child_ms=round((ready-discovered)*1000, 2),
                   parent_tls=parent_tls, child_tls=child_tls)
            if session.secure and not (parent_tls and child_tls):
                raise ConnectionError
            quiet = clock()
            async with asyncio.timeout_at(deadline):
                await asyncio.sleep(1)
            sample("retained")
            record("quiet", duration_ms=round((clock()-quiet)*1000, 2))
            await session._stop_child()
            first = (child.cleanup is Cleanup.RETIRED and child.closed_normally
                     and parent.is_open and owner.cleanup["parent"] is Cleanup.PENDING)
            record("child_first", confirmed=first)
            if not first:
                raise ConnectionError
        if (not parent.closed_normally or owner.generation is not None or owner.unresolved
                or owner.cleanup != dict(parent=Cleanup.RETIRED, pointer=Cleanup.RETIRED)
                or owners() != baseline):
            raise RuntimeError
    finally:
        record("retirement", child=owner.cleanup.get("pointer", Cleanup.PENDING).value,
               parent=owner.cleanup.get("parent", Cleanup.PENDING).value,
               restored=owners() == baseline, elapsed_ms=round((clock()-start)*1000, 2))


def main():
    try:
        if sys.argv[1] == "--connect":
            _, _, target = sys.argv
            path = Path.home() / "clonker-20000/lgqual/private/060/config.json"
            gate, run = "CONNECT", connect
        else:
            _, target, path = sys.argv
            gate, run = "DISCOVER", discover
        device = select_device(Path(path), profile(target))
        lg._key(device.client_key)
        confirm(sys.stdin.fileno(), ((TARGETS[target][0], 30), (gate, 30), ("START", 15)))
        asyncio.run(run(lg.Adapter(device)))
    except Failure as exc:
        record("stopped", stage=exc.stage, kind=exc.kind)
        return 1
    except (Exception, KeyboardInterrupt) as exc:
        record("stopped", kind=type(exc).__name__)
        return 1


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    sys.exit(main())
