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
from clonker.net import evidence
from clonker.net.tcp_async import Readiness
from clonker.system import diagnostic_catalog as catalog
from clonker.system.diagnostics import emit, incident


class _Spacing:
    """Consecutive volume events, including long gaps. No gesture heuristic."""

    def __init__(self):
        self.count = 0
        self.last_s = self.gap_s = self.min_s = self.max_s = None

    def add(self, now):
        if self.last_s is not None:
            gap = self.gap_s = now - self.last_s
            self.min_s = gap if self.min_s is None else min(gap, self.min_s)
            self.max_s = gap if self.max_s is None else max(gap, self.max_s)
        self.last_s = now
        self.count += 1


class Receiver:
    def __init__(self, host, *, port=23, adaptive_pacing=False, mode="EVENT"):
        self.adapter = Denon(adaptive_pacing=adaptive_pacing)
        self.adapter.select(host, tcp_port=port)
        self.readiness = Readiness(self.adapter.session, mode)
        self.observed = self.reversals = 0
        self.direction = None
        self.admissions = _Spacing()
        self.executions = _Spacing()
        self.failure = None
        self.command = None
        self.idle_error = None
        self._reader = None

    def observe(self, direction, admitted):
        if admitted is None:
            self.observed += 1
            self.reversals += self.direction is not None and self.direction != direction
            self.direction = direction
        else:
            self.admissions.add(admitted)

    def statistics(self):
        stream = self.adapter.session
        return dict(owner=stream.owner_id, close_failures=stream.close_failures,
                    observed=self.observed, reversals=self.reversals, direction=self.direction,
                    admissions=vars(self.admissions).copy(), executions=vars(self.executions).copy(),
                    reports=self.adapter.reports, connected=stream.connected, fenced=self.fenced,
                    generation=stream.generation, reconnects=max(0, stream.connections - 1),
                    connections=stream.connections, writes=stream.writes,
                    partial_writes=stream.partial_writes, short_sends=stream.short_sends,
                    max_send_s=stream.max_send,
                    readiness=dict(self.readiness.counts), failure=self.failure,
                    tcp_failure=stream.failure, close_failure=stream.close_failure)

    def _failed(self, error):
        op = self.command
        write = op.write if op else None
        delivery = "unsent" if op else None
        if write and write.accepted:
            delivery = "local" if write.outcome == "complete" else "uncertain"
        self.failure = (*evidence.action(), self.adapter.session.generation, evidence.kind(error),
                        delivery, op.deadline if op else None)
        cancelled = isinstance(error, asyncio.CancelledError)
        report = emit if cancelled and delivery != "uncertain" else incident
        report(catalog.DENON_FAILED, *self.failure)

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
            self._failed(error)
            self.idle_error = error
            self.adapter.session.retire(error)

    async def _stop_reader(self):
        if self._reader is not None:
            self._reader.cancel()
            await asyncio.gather(self._reader, return_exceptions=True)
            self._reader = None

    async def send(self, name, observed_ns):
        if name in ("MVUP", "MVDOWN"):
            self.executions.add(monotonic())
        try:
            await self._send(name, observed_ns)
        except BaseException as error:
            self._failed(error)
            raise

    async def _send(self, name, observed_ns):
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
