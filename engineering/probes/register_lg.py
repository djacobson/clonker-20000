"""One owner-confirmed registration gate. Never pair, save or issue commands."""

import asyncio
import logging
import os
from pathlib import Path
import sys

from clonker import config_json, device_config
from clonker.devices.lg_webos import Adapter, destination
from clonker.net.websocket import Failure
from .den_native import counts
from .den_tls import confirm, owners
from .qualify_lg import TARGETS, profile, record


def select_device(path, endpoint):
    info = path.lstat()
    if (not path.is_absolute() or path.is_symlink() or not path.is_file()
            or info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise PermissionError
    # Only a reviewed primary. Never silently switch to an older backup.
    with path.open("rb") as stream:
        config = device_config.prepare(config_json.from_json(
            stream.read(config_json.MAX_CONFIG_BYTES + 1)))
    device, = (d for room in config.rooms.values() for d in room.devices.values()
               if d.type == "lg-webos" and d.endpoint
               and destination(d.endpoint) == (endpoint.host, endpoint.port))
    return device


async def qualify(device, repetitions):
    baseline = owners()
    record("baseline", counts=counts(baseline))
    owner = Adapter(device)
    previous = None
    for attempt in range(repetitions):
        try:
            async with owner.registered() as channel:
                if not channel.is_open or owner.generation == previous:
                    raise ConnectionError
                previous = owner.generation
                record("registered", attempt=attempt + 1, status=101)
            record("closed", code=channel.close_code)
            if channel.close_code != 1000 or owner.generation is not None:
                raise ConnectionError
        finally:
            await asyncio.sleep(.05)
            after = owners()
            record("drain", counts=counts(after), restored=after == baseline)
            if after != baseline:
                raise RuntimeError("resources")


def main():
    try:
        _, target, gate, path = sys.argv
        repetitions = {"REGISTER": 1, "REOPEN": 2}[gate]
        device = select_device(Path(path), profile(target))
        confirm(sys.stdin.fileno(), ((TARGETS[target][0], 30), (gate, 30), ("START", 15)))
        asyncio.run(qualify(device, repetitions))
        record("complete", gate=gate)
    except Failure as exc:
        record("stopped", stage=exc.stage, kind=exc.kind, code=exc.code)
        return 1
    except (Exception, KeyboardInterrupt) as exc:
        record("stopped", error=type(exc).__name__)
        return 1


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    sys.exit(main())
