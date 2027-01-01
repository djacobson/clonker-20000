# The Clonker 20000
# clonker/power.py
# Clonker Designed by David Jacobson

"""One physical poweroff request. Only systemd initiates application shutdown.

The retained task is the one-shot latch for this process only.
"""

import asyncio
import logging

COMMAND = ("/usr/bin/busctl", "--system", "--allow-interactive-authorization=no",
           "--timeout=5s", "call", "org.freedesktop.login1",
           "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
           "PowerOff", "b", "false")


async def drain_errors(stream, prefix):
    # Drain the pipe so a verbose failure cannot stall the client.
    while chunk := await stream.read(4096):
        prefix.extend(chunk[:256 - len(prefix)])


class PowerOff:
    def __init__(self, requests):
        self.requests = requests
        self.task = None

    def request(self):
        if self.task is None and self.requests.deadline is None:
            self.requests.feedback.message("REQUESTING OFF")
            self.task = asyncio.create_task(self._request())

    def cancel(self):
        if self.task is not None:
            self.task.cancel()

    async def join(self):
        if self.task is not None:
            try:
                await self.task
            except asyncio.CancelledError:
                if not self.task.cancelled():
                    raise

    async def _request(self):
        await asyncio.sleep(0.4)  # Give the OLED worker a chance to render.
        if self.requests.deadline is not None:
            return
        message = "OFF UNCONFIRMED"
        detail = "timeout"
        prefix = bytearray()
        try:
            process = await asyncio.create_subprocess_exec(
                *COMMAND, stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
            try:
                async with asyncio.timeout(7):
                    await drain_errors(process.stderr, prefix)
                    result = await process.wait()
            finally:
                # SIGTERM can arrive before busctl returns. Retire only our
                # client. An already delivered request cannot be withdrawn.
                if process.returncode is None:
                    try:
                        process.kill()
                    except ProcessLookupError:
                        pass
                    await drain_errors(process.stderr, prefix)
                    await process.wait()
            detail = f"exit={result}"
            if result == 0:
                await asyncio.sleep(15)  # Wait for systemd to stop us.
            else:
                message = "SHUTDOWN FAILED"
        except TimeoutError:
            pass
        except OSError as error:
            detail = f"{type(error).__name__} errno={error.errno}"
            message = "SHUTDOWN FAILED"
        if self.requests.deadline is None:
            text = "".join(chr(b) if 32 <= b < 127 else " " for b in prefix).strip()
            logging.error("Poweroff request: %s (busctl %s) %s", message, detail, text)
            self.requests.feedback.message(message)
