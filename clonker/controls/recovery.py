# The Clonker 20000
# clonker/controls/recovery.py
# Clonker Designed by David Jacobson

"""Production GPIO fault budgets and silent, in-request recovery probes.

Only the grouped reader can establish confinement. Quarantine never changes
kernel settings or exempts an edge from timestamp and sequence checks.
"""

from collections import deque
from dataclasses import dataclass

from clonker.system import diagnostic_catalog as events, diagnostics
from .buttons import BUTTONS
from .encoders import CUSTOM, VOLUME
from .selectors import STABLE_NS

SECOND = 1_000_000_000
SUSTAINED = 10 * SECOND
DELAYS = (.25, .5, 1, 2, 5)
GROUPS = {pin: (pin,) for pin in BUTTONS}
for pair in (CUSTOM, VOLUME):
    GROUPS.update(dict.fromkeys(pair, pair))


def report(scope, phase, evidence):
    diagnostics.emit(events.ACQUISITION, str(scope), phase, str(evidence))


def offsets(pins):
    return sum(1 << p for p in pins)


@dataclass
class Evidence:
    """BCM bitsets keep even a whole-request mismatch within recorder limits."""

    first: int = 0
    second: int = 0
    discontinuities: int = 0
    timing: tuple | None = None
    selectors: int = 0
    drain: str = ""
    touched: int = 0

    def gap(self, pin, previous, edge, fence, now):
        self.discontinuities |= 1 << pin
        if self.timing is None:
            self.timing = (pin, previous, edge.line_seqno, fence, edge.timestamp_ns, now)

    def record(self, reason):
        report("all", "inhibited", reason)
        report("all", "mismatch1/2 gaps selectors drain touched",
               (self.first, self.second, self.discontinuities, self.selectors,
                self.drain, self.touched))
        if self.timing:
            report("all", "BCM prev seq fence edge now", self.timing)


@dataclass
class Probe:
    started: int
    due: int
    stage: int = 0
    guard: tuple | None = None
    dirty: bool = False

    def check(self, group, levels, now):
        state = tuple(levels[p] for p in group)
        if self.guard is None and (len(group) == 2 or not state[0]):
            self.guard = state
            self.dirty = False
            self.due = now + STABLE_NS
            report(group, "guard", state)
        elif not self.dirty and state == self.guard:
            report(group, "rejoined", (now - self.started) / SECOND)
            return True
        else:
            self.guard = None
            self.stage = min(self.stage + 1, len(DELAYS) - 1)
            self.due = now + int(DELAYS[self.stage] * SECOND)
            report(group, "probe retry seconds", DELAYS[self.stage])
        return False


class Recovery:
    """One history per physical source, spanning request and graph lifetimes."""

    def __init__(self):
        self.probes = {}
        self.losses = deque(maxlen=4)
        self.pressure = deque(maxlen=16)
        self.stage = 0
        self.started = self.healthy = None

    def loss(self, now):
        self.healthy = None
        if self.started is None:
            self.started = now
        self.losses.append(now)
        return len(self.losses) == 4 and now - self.losses[0] <= 2 * SECOND

    def crowded(self, now):
        self.pressure.append(now)
        return len(self.pressure) == 16 and now - self.pressure[0] <= SECOND

    def retry(self, now, cause):
        self.healthy = None
        if self.started is None:
            self.started = now
        delay = DELAYS[self.stage]
        self.stage = min(self.stage + 1, len(DELAYS) - 1)
        report("all", "reopen", (cause, delay))
        return delay

    def verified(self, now):
        if self.started is not None:
            report("all", "verified after seconds", (now - self.started) / SECOND)
            self.started = None
            self.healthy = now
        # A flapping source can produce a clean sample after each reopen.
        # Keep the backoff and fault history until good input persists.
        if self.healthy is not None and now - self.healthy >= SUSTAINED:
            self.stage = 0
            self.losses.clear()
            self.pressure.clear()
            self.healthy = None

    def isolate(self, reader, group, now, mismatch):
        report(group, "quarantine", mismatch)
        if group not in self.probes:
            reader.emit("quarantine", group[0], group)
        self.probes[group] = Probe(now, now + SECOND // 4)
        pin = group[0]
        if pin in BUTTONS:
            d = reader.decoder
            d.pending.pop(("button", pin), None)
            d.pending.pop(("hold", pin), None)
            d.buttons.stable[pin] = False
            reader.muted.discard(pin)
            if pin in reader.live:
                reader.live.remove(pin)
                reader.emit("cancel", pin, None)
        elif group == CUSTOM:
            reader.emit("interlock", pin, None)

    def mask(self, reader, levels, touched, now):
        # Called only on a drained, verified sample. The last checked line
        # counters become the baseline. Discard the joining sample too.
        for group, probe in tuple(self.probes.items()):
            if now >= probe.due and probe.check(group, levels, now):
                del self.probes[group]
                reader.emit("rejoined", group[0], group)
                for pin in group:
                    reader.joined[pin] = now
            touched.difference_update(group)
            if len(group) == 1:
                levels[group[0]] = False
            else:
                a, b = group
                enc = reader.decoder.encoders[group]
                enc.state, enc.travel = levels[a] << 1 | levels[b], 0
