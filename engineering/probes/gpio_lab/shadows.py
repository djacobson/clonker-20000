"""Synchronous live shadows. Feed in delivery order, including recovery drains."""

from collections import Counter

from engineering.probes import legacy_gpio as gpio
from clonker.controls.decode import BUTTONS, Decoder
from clonker.controls.encoders import Encoder
from clonker.controls.selectors import unique_room
from . import CONFIG, FILTER, INPUTS, PAIRS, ROOMS

MASK = 2**32 - 1
MS = 1_000_000


def rising(e):
    return e.event_type == e.Type.RISING_EDGE


class Integrity:
    """Persistent request history, independent of legacy relearning."""

    def __init__(self):
        self.lines = dict.fromkeys(INPUTS, 0)
        self.total = self.last = 0
        self.levels = {}
        self.phase = {}

    def check(self, edges, receipt):
        flags = Counter()
        uncertain = set()
        for e in edges:
            p, n, t = e.line_offset, e.global_seqno, e.timestamp_ns
            delta = (n - self.total) & MASK
            if delta != 1:
                flags["duplicate" if not delta else "inversion" if delta > MASK//2 else "gap"] += 1
            if (e.line_seqno - self.lines[p]) & MASK != 1:
                flags["line_loss"] += 1
            if t < self.last:
                flags["time_regression"] += 1
            if t > receipt:
                flags["future"] += 1
            if self.levels.get(p) == rising(e):
                flags["repeat"] += 1
            for name, pair in PAIRS.items():
                if p in pair:
                    if name in self.phase:
                        old_p, old_t, old_n = self.phase[name]
                        if t < old_t or (old_p != p and
                                (t == old_t or not 0 < ((n-old_n) & MASK) <= MASK//2)):
                            uncertain.add(name)
                    self.phase[name] = p, t, n
            self.levels[p] = rising(e)
            self.total, self.lines[p], self.last = n, e.line_seqno, t
        return flags, uncertain


class Control:
    """One turn of gpio.consume, with shared I/O and an independent baseline clock."""

    def __init__(self, emit):
        self.emit = emit
        self.seq = gpio.Sequence()
        self.decoder = None
        self.drained = 0
        self.retry = 0
        self.tries = 0

    def seed(self, levels, now):
        self.fence = now
        self.decoder = Decoder(levels, now, self.emit,
                               observe_hold=lambda p: self.emit("held", p, None))
        self.emit("baseline", None, now)
        self.tries = 0

    def lost(self, why, now):
        self.emit("loss", None, why)
        self.decoder = None
        self.retry = now + 5*MS

    def batch(self, edges, now):
        if self.decoder is None:
            for e in edges:
                self.seq.accept(e)
            self.drained += len(edges)
            return
        lost = False
        for e in edges:
            p = e.line_offset
            if (not self.seq.accept(e) or e.timestamp_ns < self.fence
                    or self.decoder.levels[p] == rising(e)):
                lost = True
            if not lost:
                self.decoder.edge(p, rising(e), e.timestamp_ns)
        if lost:
            self.lost("sequence, timestamp or level discontinuity", now)

    def quiet(self, levels, now, fence):
        if self.decoder is None:
            if now >= self.retry:
                # Simulate the 64-record drains the legacy reader would perform
                # after each sleep while the common reader kept running.
                if self.drained:
                    self.drained = max(0, self.drained - 64)
                    self.retry = now + 5*MS
                    self.tries += 1
                    if self.tries >= 100:
                        raise RuntimeError("control baseline did not settle")
                else:
                    self.seed(levels, fence)
        elif self.decoder.deadline is not None and self.decoder.deadline <= now:
            if levels != self.decoder.levels:
                self.lost("level mismatch", now)
            else:
                self.decoder.advance(now)


class Candidate:
    """Only commit after a drained, bracketed sample. No phase timers."""

    def __init__(self, paired, mixed, emit, detent=None):
        self.detent = detent
        self.paired, self.mixed, self.emit = paired, mixed, emit
        self.d = None
        self.held = set()
        self.blocked = set()
        self.muted = set()

    def seed(self, levels, fence):
        self.d = Decoder(levels, fence, self.action,
                         observe_hold=lambda p: self.action("held", p, None))
        self.fence = fence
        self.blocked.clear()
        self.muted = {p for p in BUTTONS if levels[p]}
        self.emit("baseline", None, fence)

    def action(self, kind, p, value):
        if kind in ("press", "held", "release"):
            if kind == "held" and p not in self.held:
                return
            if kind == "release":
                self.muted.discard(p)
                if p not in self.held:
                    return
                self.held.remove(p)
            elif p in self.muted or not self.allowed():
                self.muted.add(p)
                return
            else:
                self.held.add(p)
        self.emit(kind, p, value)

    def allowed(self):
        return (not self.d.levels[CONFIG] and unique_room(self.d.levels) is not None
                and ("room", None) not in self.d.pending)

    def cancel(self, why):
        for p in self.held:
            self.emit("cancel", p, why)
        self.muted.update(self.held)
        self.held.clear()

    def loss(self, why):
        if self.d:
            self.cancel(why)
            self.emit("loss", None, why)
            self.d = None

    def apply(self, edges, levels, now, uncertain):
        d = self.d
        if d is None:
            return
        if any(e.timestamp_ns < self.fence for e in edges):
            self.loss("stale fence")
            return
        predicted = d.levels.copy()
        for e in edges:
            predicted[e.line_offset] = rising(e)
        if predicted != levels:
            self.loss("quiet mismatch")
            return

        # Selector activity vetoes the entire drain, including earlier travel.
        veto = any(e.line_offset in (*ROOMS, CONFIG) for e in edges)
        if veto:
            self.cancel("selector activity")
            self.muted.update(p for p in BUTTONS if levels[p] or d.levels[p])
        for e in edges:
            p, active = e.line_offset, rising(e)
            if p in BUTTONS:
                d.buttons.edge(p, active, now, d.pending)
                if self.mixed and p in FILTER and ("button", p) in d.pending:
                    d.pending["button", p] = now
            elif p in ROOMS or p == CONFIG:
                if p != CONFIG or not active or not d.selectors.config:
                    d.selectors.edge(p, active, now, d.pending)
            else:
                continue
            d.levels[p] = active

        self.rotary(edges, levels, veto, uncertain)
        d.advance(now)

    def rotary(self, edges, levels, veto, uncertain):
        d = self.d
        for name, pair in PAIRS.items():
            enc = d.encoders[pair]
            states = []
            for index, e in enumerate(edges):
                if e.line_offset in pair:
                    d.levels[e.line_offset] = rising(e)
                    states.append((d.ab(pair), index))
            if not states:
                if veto and enc.travel:
                    self.blocked.add(name)
                    self.emit("local", pair[0], "selector interrupted travel")
                    enc.travel = 0
                continue
            if veto or not self.allowed() or name in uncertain:
                self.blocked.add(name)
                self.emit("local", pair[0], "selector or phase order")
            if self.paired:
                path = [state for state, _ in states]
                changes = sum(a != b for a, b in zip([enc.state] + path, path))
                if changes > 1:
                    self.blocked.add(name)
                    self.emit("local", pair[0], "possible skipped states")
                a, b = pair
                states = [((levels[a] << 1) | levels[b], None)]
            steps = []
            for state, index in states:
                if enc.state ^ state == 3:
                    self.blocked.add(name)
                    self.emit("local", pair[0], "diagonal")
                step = enc.sample(state)
                if step:
                    steps.append((step, index))
            if name in self.blocked:
                d.encoders[pair] = Encoder(d.ab(pair))
                if d.ab(pair) == 0:
                    self.blocked.remove(name)
                    self.emit("anchor", pair[0], 0)
            else:
                for step, index in steps:
                    if self.detent:
                        self.detent(name, pair[0], step, index)
                    else:
                        self.emit(name, pair[0], step)
