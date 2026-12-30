"""Owner-supervised loopback CONFIG exercise with disposable data and no device I/O."""

import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

from clonker import main
from clonker.actions import Outcome, Result
from clonker.device_router import DeviceRouter
from engineering.probes.qualify_033 import MIXED


async def controlled(self, operation):
    if operation.action_id == "home":
        return Result(Outcome.FAILED, OSError("private-canary"))
    return Result(Outcome.ACCEPTED)


def offline(event, args):
    if event in ("socket.connect", "socket.sendto"):
        raise PermissionError("Equipment access disabled")


if __name__ == "__main__":
    sys.addaudithook(offline)
    DeviceRouter.execute = controlled
    with TemporaryDirectory() as directory:
        config = Path(directory) / "fixture.json"
        shutil.copyfile(MIXED, config)
        config.chmod(0o600)
        print(f"Controlled application PID {os.getpid()}", flush=True)
        sys.argv = [__file__, "--config", str(config), "--admin-address", "127.0.0.1",
                    "--admin-subnet", "127.0.0.0/8"]
        raise SystemExit(main.main())
