# The Clonker 20000
# clonker/devices/denon_async.py
# Clonker Designed by David Jacobson

"""Drive one Denon on the application loop, including unsolicited idle input.

The caller serializes commands and calls finish even after cancellation.
Keep the command record available until the caller has classified delivery.
"""

import asyncio
from time import monotonic

from clonker.devices.denon import Denon
from clonker.net.tcp_async import Readiness


class Receiver:
    def __init__(self, host, *, port=23, adaptive_pacing=False, mode="EVENT"):
        self.adapter = Denon(adaptive_pacing=adaptive_pacing)
        self.adapter.select(host, tcp_port=port)
        self.readiness = Readiness(self.adapter.session, mode)
        self.command = None
        self.idle_error = None
        self._reader = None

    @property
    def fenced(self):
        # A failed selector removal needs loop-level recovery before reuse.
        return bool(self.readiness.counts["cleanup_failed"])

    async def _idle(self):
        try:
            while True:
                await self.readiness.wait(idle=True)
                self.adapter.service()
        except Exception as error:
            self.idle_error = error
            self.adapter.session.retire(error)

    async def _stop_reader(self):
        if self._reader is not None:
            self._reader.cancel()
            await asyncio.gather(self._reader, return_exceptions=True)
            self._reader = None

    async def send(self, name, observed_ns):
        await self._stop_reader()
        if self.fenced:
            raise RuntimeError("Denon selector ownership unresolved")
        adapter = self.adapter
        self.command = adapter.start(name, monotonic() + 1, observed_ns=observed_ns)
        while adapter.pending:
            adapter.service()
            if adapter.pending:
                limit = self.command.deadline
                if adapter.session.connected and self.command.write is None:
                    # A just-completed connect may already permit the first write.
                    if adapter.eligible <= monotonic():
                        continue
                    limit = min(limit, adapter.eligible)
                await self.readiness.wait(limit)

    def finish(self):
        self.command = None
        self.adapter.cancel()
        if self.fenced:
            raise RuntimeError("Denon selector ownership unresolved")
        if self.adapter.session.connected:
            self._reader = asyncio.create_task(self._idle())

    async def close(self):
        await self._stop_reader()
        self.adapter.close()
