# The Clonker 20000
# clonker/dumb_queue.py
# Clonker Designed by David Jacobson

"""Bound outstanding work on one event loop.

All transitions are synchronous. The dispatcher owns eligibility, execution
and cancellation. Only return work to pending when it is safe to discard.
"""

from collections import deque
from dataclasses import dataclass
from itertools import chain
from time import monotonic


@dataclass(frozen=True, eq=False)
class WorkItem:
    """Each admission has its own identity, even for the same payload."""

    payload: object
    admitted_at: float


class DumbQueue:
    """Pending and in-flight items share one capacity limit."""

    def __init__(self, capacity=128):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("capacity must be a positive integer")
        self._capacity = capacity
        self._pending = deque()
        self._active = set()
        self._peak = 0

    @property
    def outstanding(self):
        return len(self._pending) + len(self._active)

    def admit(self, payload):
        """Keep the original payload reference or reject without eviction."""
        if self.outstanding >= self._capacity:
            raise OverflowError("Dumb Queue full")
        item = WorkItem(payload, monotonic())
        self._pending.append(item)
        self._peak = max(self._peak, self.outstanding)
        return item

    def take(self, eligible=None):
        """Claim the first eligible item or return None.

        The optional predicate receives a WorkItem and must leave the
        queue unchanged. Skipped items retain their relative order.
        """
        if not self._pending:
            return None
        if eligible is None:
            item = self._pending.popleft()
        else:
            for index, item in enumerate(self._pending):
                if eligible(item):
                    del self._pending[index]
                    break
            else:
                return None
        self._active.add(item)
        return item

    def requeue(self, item):
        """Return an in-flight item to the tail without new admission."""
        self._active.remove(item)
        self._pending.append(item)

    def retire(self, item):
        """Release capacity once the dispatcher has finished with the item."""
        self._active.remove(item)

    def drain_pending(self):
        """Detach the pending FIFO atomically for dispatcher retirement."""
        pending, self._pending = self._pending, deque()
        return pending

    def clear_pending(self):
        """Discard pending items only and return the number removed."""
        count = len(self._pending)
        self._pending.clear()
        return count

    def items(self):
        """Iterate outstanding items synchronously without changing ownership."""
        return chain(self._pending, self._active)

    def status(self):
        """Report lifetime peak outstanding and age since original admission."""
        oldest = min((item.admitted_at for item in self.items()),
                     default=None)
        return {
            "pending": len(self._pending),
            "outstanding": self.outstanding,
            "capacity": self._capacity,
            "peak_outstanding": self._peak,
            "oldest_age_seconds": None if oldest is None else monotonic() - oldest,
        }
