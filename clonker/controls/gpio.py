# The Clonker 20000
# clonker/controls/gpio.py
# Clonker Designed by David Jacobson

"""Own one libgpiod v2 request on the asyncio loop.

A baseline replaces all previous input state. On loss the consumer must
cancel outstanding gestures and invalidate CONFIG before accepting a new
baseline. No hardware imports are needed for replay.
"""

import asyncio
from time import monotonic_ns as clock

from .buttons import BUTTONS
from .decode import Decoder, INPUTS
from .encoders import CUSTOM, VOLUME
from .recovery import Evidence, GROUPS, SECOND, SUSTAINED, offsets, report
from .selectors import CONFIG, ROOMS, STABLE_NS, unique_room

CHIP = "/dev/gpiochip0"


class SourceError(RuntimeError):
    """The request can no longer supply verified input."""


def acquire():
    import gpiod
    from gpiod.line import Bias, Clock, Direction, Edge

    settings = gpiod.LineSettings(
        direction=Direction.INPUT, bias=Bias.PULL_UP, active_low=True,
        edge_detection=Edge.BOTH, event_clock=Clock.MONOTONIC,
    )
    return gpiod.request_lines(CHIP, consumer="clonker", config={INPUTS: settings})


def snapshot(request):
    return dict(zip(INPUTS, (bool(v.value) for v in request.get_values(INPUTS)), strict=True))


SELECTORS = {*ROOMS, CONFIG}
PAIRS = (("volume", VOLUME), ("scroll", CUSTOM))
WATCH_NS = 50_000_000
RECOVERY_SECONDS = 0.030
PASSES = 4
BATCH = 64


class Reader:
    """Validate notifications against grouped levels before advancing any input."""

    def __init__(self, request, emit, initial, room_ids, observe_hold=None, observe=None):
        self.request = request
        self.emit = emit
        self.initial = initial
        self.room_ids = room_ids
        self.observe_hold = observe_hold
        self.observe = observe
        self.lines = dict.fromkeys(INPUTS, 0)
        self.fence = 0
        self.decoder = None
        self.live = set()
        self.position = None
        self.recovery = None
        self.joined = {}
        self.deferred = None
        self.evidence = None
        self.reset_inputs = False

    def rearm(self, room_ids):
        """Discard command history on the next verified sample, keeping switches."""
        self.room_ids = room_ids
        self.reset_inputs = True

    @property
    def due(self):
        if not self.decoder:
            return None
        due = min((t for t in (self.decoder.deadline, self.watch, self.run_due)
                   if t is not None), default=None)
        policy = self.recovery
        if policy:
            if policy.healthy is not None:
                reset = policy.healthy + SUSTAINED
                due = reset if due is None else min(due, reset)
            for probe in policy.probes.values():
                due = probe.due if due is None else min(due, probe.due)
        return due

    def seed(self, levels, now):
        self.reset_inputs = False
        self.fence = now
        self.joined.clear()
        self.predicted = levels.copy()
        if self.recovery:
            for group, probe in self.recovery.probes.items():
                probe.guard = None
                probe.due = max(probe.due, now + SECOND // 4)
                if len(group) == 1:
                    levels[group[0]] = False
        self.run_due = None
        self.muted = {p for p in BUTTONS if levels[p]}
        self.watch = now + WATCH_NS if self.muted else None
        self.decoder = d = Decoder(levels, now, self.output,
                                   observe_hold=self.held if self.observe_hold else None)
        d.pending["room", None] = now + STABLE_NS
        self.initial(levels)
        if self.observe:
            self.observe("inhibited", None)

    def invalidate(self, reason):
        if self.decoder:
            self.decoder = None
            self.live.clear()
            self.emit("loss", None, reason)
            if self.recovery:
                (self.evidence or Evidence()).record(reason)
                if self.recovery.loss(clock()):
                    raise SourceError("recurring GPIO loss")

    def eligible(self):
        d = self.decoder
        return (self.run_due is None and not d.levels[CONFIG] and not d.selectors.config
                and ("room", None) not in d.pending and unique_room(d.levels) is not None
                and d.selectors.assigned_room(self.room_ids) is not None)

    def held(self, pin):
        if pin in self.live:
            self.observe_hold(pin)

    def output(self, kind, pin, value):
        if kind == "press":
            if pin in self.muted or not self.eligible():
                if self.observe:
                    self.observe("inhibited press", pin)
                return
            self.live.add(pin)
        elif kind == "release":
            self.muted.discard(pin)
            if pin not in self.live:
                if self.observe:
                    self.observe("inhibited release", pin)
                return
            self.live.remove(pin)
        self.emit(kind, pin, value)

    def sample(self, levels, touched, now):
        d = self.decoder
        enabled = self.eligible()
        selectors = touched & SELECTORS
        veto = not enabled or bool(selectors)
        d.levels.update(levels)
        if self.reset_inputs:
            # Preserve switch deadlines, CONFIG visit and handshake history.
            self.reset_inputs = False
            self.live.clear()
            self.muted.clear()
            for pin in BUTTONS:
                d.pending.pop(("button", pin), None)
                d.pending.pop(("hold", pin), None)
                d.buttons.stable[pin] = levels[pin]
            d.pending["room", None] = now + STABLE_NS
            veto = True
        if selectors:
            if self.position and selectors.intersection(ROOMS):
                self.position(None)
            for pin in self.live:
                self.emit("cancel", pin, None)
            self.live.clear()
            if CONFIG in selectors:
                d.selectors.run()
                self.run_due = None if levels[CONFIG] else now + STABLE_NS
            for pin in selectors:
                d.selectors.edge(pin, levels[pin], now, d.pending)
        if veto:
            self.muted.update(p for p in BUTTONS if levels[p])
        for pin in touched & BUTTONS.keys():
            if not levels[pin] and not d.buttons.stable[pin]:
                self.muted.discard(pin)
            d.buttons.edge(pin, levels[pin], now, d.pending)
        settling = ("room", None) in d.pending
        d.advance(now)
        if self.position and settling and ("room", None) not in d.pending:
            self.position(unique_room(levels))
        if self.run_due is not None and now >= self.run_due:
            self.run_due = None
        if not any(d.buttons.stable.values()):
            self.watch = None
        elif self.watch is None or now >= self.watch:
            self.watch = now + WATCH_NS

        # Discard travel even on the sample that completes a guard.
        for name, pair in PAIRS:
            enc = d.encoders[pair]
            ab = d.ab(pair)
            if veto:
                enc.state, enc.travel = ab, 0
            elif ab != enc.state and (step := enc.sample(ab)):
                self.emit(name, pair[0], step)
        if self.observe and (ready := self.eligible()) != enabled:
            if ready:
                self.observe("enabled", None)
            else:
                cause = "CONFIG" if CONFIG in selectors else "room"
                self.observe(f"inhibited ({cause} activity)", None)

    def drain_evidence(self, reason, touched):
        if self.evidence is None:
            self.evidence = Evidence()
        self.evidence.drain = reason
        self.evidence.touched = offsets(touched)
        self.evidence.selectors = offsets(touched & SELECTORS)

    def turn(self):
        """Return a loss reason on exhaustion. Resume deferred work after yielding."""
        r = self.request
        resume = self.deferred is not None
        if resume:
            touched, reason = self.deferred
            attempts = (PASSES,)
        else:
            touched = set()
            attempts = range(PASSES)
        self.deferred = None
        remaining = PASSES * BATCH
        policy = self.recovery
        mismatch = None
        self.evidence = None
        reports = 0
        # A continuation gets one verification opportunity, never a new turn.
        for attempt in attempts:
            if r.wait_edge_events(0):
                batch = r.read_edge_events(max_events=BATCH)
                if not batch:
                    raise SourceError("GPIO stream closed")
                remaining -= len(batch)
                now = clock()
                for edge in batch:
                    pin = edge.line_offset
                    if pin not in self.lines:
                        raise SourceError(f"Unknown GPIO offset {pin}")
                    touched.add(pin)
                    reports += pin in SELECTORS
                    # Request-wide numbering is irregular on this platform.
                    if (edge.line_seqno != (self.lines[pin] + 1) % 2**32
                            or not self.fence <= edge.timestamp_ns <= now
                            or (self.joined and edge.timestamp_ns < self.joined.get(pin, 0))):
                        if policy:
                            if self.evidence is None:
                                self.evidence = Evidence()
                            self.evidence.gap(pin, self.lines[pin], edge,
                                              self.joined.get(pin, self.fence), now)
                            self.evidence.selectors = offsets(touched & SELECTORS)
                        self.invalidate("line sequence or timestamp")
                    self.lines[pin] = edge.line_seqno
                    if self.decoder:
                        self.predicted[pin] = edge.event_type == edge.Type.RISING_EDGE
                if r.wait_edge_events(0):
                    reason = "queue still ready"
                    continue
            try:
                levels = snapshot(r)
            except ValueError as error:
                raise SourceError("Invalid GPIO snapshot") from error
            now = clock()
            raced = r.wait_edge_events(0)
            if self.decoder:
                # A discarded snapshot can still prove selector movement.
                for pin in SELECTORS:
                    if levels[pin] != self.decoder.levels[pin]:
                        touched.add(pin)
            if policy and policy.probes and self.decoder:
                for group, probe in policy.probes.items():
                    for pin in group:
                        if pin in touched or levels[pin] != self.predicted[pin]:
                            probe.dirty = True
                        self.predicted[pin] = levels[pin]
            if raced:
                reason = "snapshot race"
                continue
            if self.decoder and levels != self.predicted:
                wrong = {p: levels[p] for p in INPUTS if levels[p] != self.predicted[p]}
                if mismatch is None:
                    mismatch = wrong
                    if policy:
                        self.evidence = Evidence(first=offsets(wrong))
                    reason = "level mismatch"
                    continue
                group = GROUPS.get(next(iter(wrong)))
                if policy:
                    self.evidence.second = offsets(wrong)
                    self.evidence.selectors = offsets(touched & SELECTORS)
                # Only the first two clean passes can establish confinement.
                # Any intervening drain race or selector activity widens loss.
                if (policy and group and mismatch == wrong and wrong.keys() <= set(group)
                        and touched.isdisjoint(SELECTORS) and attempt == 1):
                    policy.isolate(self, group, now, wrong)
                    self.predicted.update(wrong)
                else:
                    self.invalidate("persistent level mismatch")
            if policy and attempt >= PASSES - 1 and policy.crowded(now):
                self.drain_evidence(reason, touched)
                self.invalidate("persistent drain pressure")
                raise SourceError("persistent drain pressure")
            if not self.decoder:
                if policy and self.evidence and self.evidence.discontinuities:
                    # Further bad offsets can follow the first immediate veto.
                    report("all", "gap mask after drain", self.evidence.discontinuities)
                self.seed(levels, now)
                return
            # Only a single redundant room notification in verified RUN.
            if (attempt == 0 and reports == 1 and CONFIG not in touched
                    and self.eligible() and all(levels[p] == self.decoder.levels[p] for p in ROOMS)):
                touched.difference_update(ROOMS)
            if policy and policy.probes:
                policy.mask(self, levels, touched, now)
            self.sample(levels, touched, now)
            if policy and (policy.started is not None or policy.healthy is not None):
                pending = self.decoder.pending
                settled = (("room", None) not in pending and ("config", CONFIG) not in pending
                           and self.run_due is None)
                if policy.healthy is not None or settled:
                    policy.verified(now)
            return
        # A ready queue alone does not prove loss. Keep the prediction and
        # touched buttons, but never advance a deadline on unverified levels.
        # Reserve a full read within the original event budget. Selector
        # evidence or even one quiet disagreement rules out deferral.
        if (policy and not resume and remaining >= BATCH and self.decoder
                and mismatch is None and touched.isdisjoint(SELECTORS)
                and self.eligible() and not self.reset_inputs):
            self.deferred = touched, reason
            return
        if policy:
            self.drain_evidence(reason, touched)
            if not self.decoder:
                self.evidence.record("pass limit")
        self.invalidate("pass limit")
        return reason


async def listen(emit, initial, opener=acquire, *, observe_hold=None, observe=None,
                 room_ids=("room-1", "room-2", "room-3"), attach=None):
    """Emit stable inputs. Cancel ends a press on selector activity, loss ends all.

    The caller supplies assigned IDs and owns cleanup on shutdown. Optional
    observe(status, pin) exposes the gate and suppressed buttons separately.
    attach(reader, wake) lets the application register position(number or
    None) and request a fresh sample without replacing the GPIO owner.
    """
    loop = asyncio.get_running_loop()
    wake = asyncio.Event()
    with opener() as request:
        reader = Reader(request, emit, initial, room_ids, observe_hold, observe)
        if attach:
            attach(reader, wake.set)
        loop.add_reader(request.fd, wake.set)
        try:
            failures = 0
            while True:
                wake.clear()
                exhausted = reader.turn()
                if reader.deferred is not None:
                    await asyncio.sleep(0)
                    continue
                if exhausted:
                    failures += 1
                    if failures >= 4:
                        raise SourceError(f"four exhausted GPIO turns, last pass: {exhausted}")
                    # A readable fd would spin the loop even during sleep.
                    # Keep the request open and retry even if it goes quiet.
                    loop.remove_reader(request.fd)
                    if reader.recovery:
                        report("all", "short retry", (failures, exhausted, RECOVERY_SECONDS))
                    if observe:
                        observe(f"recovering ({failures}/3, last pass: {exhausted})", None)
                    await asyncio.sleep(RECOVERY_SECONDS)
                    loop.add_reader(request.fd, wake.set)
                    continue
                if failures and observe:
                    observe("reseeded, awaiting selector stability", None)
                failures = 0
                await asyncio.sleep(0)
                due = reader.due
                timer = None
                if due is not None:
                    timer = loop.call_later(max(0, (due - clock()) / 1e9), wake.set)
                try:
                    await wake.wait()
                finally:
                    if timer:
                        timer.cancel()
        finally:
            loop.remove_reader(request.fd)
