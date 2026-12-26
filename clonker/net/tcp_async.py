# The Clonker 20000
# clonker/net/tcp_async.py
# Clonker Designed by David Jacobson

"""Schedule bounded nonblocking Session turns on one Linux asyncio loop.

One owner awaits directly, then checks cancellation, admission and policy
before servicing once through Session or its adapter. No other descriptor
watchers or mutation during wait. Producers publish work before wake().
Cancellation unwinds registrations, leaving operation disposition to owner.
"""

import asyncio
import math
from collections import Counter
from time import monotonic

from clonker.net.tcp import Session


class Readiness:
    """Select EVENT or POLL once. Times and intervals are monotonic seconds."""

    def __init__(self, session, mode="EVENT", *, active=.002, idle=.050):
        if type(session) is not Session:
            raise TypeError("requires plain nonblocking Session")
        if mode not in ("EVENT", "POLL"):
            raise ValueError("expected EVENT or POLL")
        if not all(math.isfinite(v) and v > 0 for v in (active, idle)):
            raise ValueError("expected finite positive intervals")
        self._session = session
        self._mode = mode
        self._active, self._idle = active, idle
        self._ticket = None
        self._signalled = False
        self.counts = Counter()

    @property
    def mode(self):
        return self._mode

    def wake(self):
        """Same-loop signal. Coalesce through owner resumption, even before arm."""
        self.counts["signals"] += 1
        self._signalled = True
        if self._ticket is not None:
            self._notify(self._ticket, "owner")

    def _notify(self, ticket, reason):
        if reason != "owner":
            self.counts["callbacks"] += 1
        if ticket is not self._ticket:
            self.counts["stale"] += 1
        elif not ticket.done():
            self.counts[reason] += 1
            ticket.set_result(monotonic())

    async def wait(self, limit=None, *, idle=False):
        """Return winning wake timestamp after disarming all interests.

        Pass the earliest absolute owner deadline. Pending TCP always uses
        active cadence and clips either mode. Recheck clocks after waking.
        """
        if self._ticket is not None:
            raise RuntimeError("already waiting")
        if limit is not None and not math.isfinite(limit):
            raise ValueError("expected finite deadline")
        loop = asyncio.get_running_loop()
        s = self._session
        pending = s.pending
        if pending:
            limit = pending.deadline if limit is None else min(limit, pending.deadline)
        ticket = self._ticket = loop.create_future()
        reader = writer = False
        timer = primary = None
        try:
            try:
                if self._signalled:
                    timer = loop.call_soon(self._notify, ticket, "owner")
                elif self.mode == "POLL":
                    due = monotonic() + (self._idle if idle and not pending else self._active)
                    limit = due if limit is None else min(limit, due)
                elif s.endpoint is not None:
                    fd = s.fileno()
                    if s.connected:
                        reader = True
                        loop.add_reader(fd, self._notify, ticket, "read")
                    if pending:
                        writer = True
                        loop.add_writer(fd, self._notify, ticket, "write")
                if timer is None and limit is not None:
                    timer = loop.call_later(max(0, limit - monotonic()),
                                            self._notify, ticket, "timer")
            except Exception:
                self.counts["registration_failed"] += 1
                raise
            stamp = await ticket
            self._signalled = False
            return stamp
        except BaseException as error:
            primary = error
            raise
        finally:
            self._ticket = None
            if timer:
                timer.cancel()
            failure = None
            for installed, remove in ((writer, loop.remove_writer),
                                      (reader, loop.remove_reader)):
                if installed:
                    try:
                        remove(fd)
                    except Exception as error:
                        self.counts["cleanup_failed"] += 1
                        if primary is None and failure is None:
                            failure = error
                        else:
                            target = primary if primary is not None else failure
                            name = getattr(remove, "__name__", "unregister")
                            target.add_note(f"{name}: {type(error).__name__}")
            if failure is not None:
                raise failure
