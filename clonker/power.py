# The Clonker 20000
# clonker/power.py
# Clonker Designed by David Jacobson

"""One physical poweroff request. Only systemd initiates application shutdown.

The durable file is an inspection interlock, never a command. An interrupted
request or unclean exit must survive a cold boot and a volatile journal.
"""

import asyncio
import logging
import os

COMMAND = ("/usr/bin/busctl", "--system", "--allow-interactive-authorization=no",
           "--timeout=5s", "call", "org.freedesktop.login1",
           "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
           "PowerOff", "b", "false")


def sync_directory(directory):
    fd = os.open(directory, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class PowerOff:
    def __init__(self, path, requests):
        self.guard = path.parent / ".poweroff-inspect"
        self.requests = requests
        self.task = None
        self.armed = False
        self.terminated = False

    def blocked(self):
        try:
            self.guard.lstat()
        except FileNotFoundError:
            return False
        except OSError:
            pass
        logging.error("INSPECT poweroff interlock before startup")
        return True

    def request(self):
        if self.task is None and self.requests.deadline is None:
            self.requests.feedback.message("SHUTTING DOWN")
            self.task = asyncio.create_task(self._request())

    def arm(self):
        with self.guard.open("xb") as stream:
            os.fsync(stream.fileno())
        sync_directory(self.guard.parent)
        self.armed = True

    async def _request(self):
        try:
            await asyncio.gather(asyncio.sleep(0.4), asyncio.to_thread(self.arm))
            if self.requests.deadline is not None:
                return
            process = await asyncio.create_subprocess_exec(
                *COMMAND, stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
            try:
                result = await asyncio.wait_for(process.wait(), 7)
            finally:
                if process.returncode is None:
                    try:
                        process.kill()
                    except ProcessLookupError:
                        pass
                    await process.wait()
            if result == 0:
                # Acceptance alone does not prove that systemd stopped us.
                await asyncio.sleep(15)
            if self.requests.deadline is not None:
                return
        except (OSError, TimeoutError):
            pass
        logging.error("Poweroff failed or unconfirmed. Inspect before restart.")
        self.requests.feedback.message("SHUTDOWN FAILED")

    def finish(self, status):
        if self.armed and self.terminated and status == 0:
            self.guard.unlink()
            sync_directory(self.guard.parent)
