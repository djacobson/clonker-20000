"""Experimental raw grouped acquisition. No dispatch or native hold promotion."""

import asyncio
from collections import Counter
from time import monotonic_ns as clock

from clonker.controls.buttons import BUTTONS
from clonker.controls.decode import Decoder, INPUTS
from clonker.controls.gpio import snapshot
from clonker.controls.selectors import CONFIG, ROOMS, STABLE_NS, unique_room
from .gpio_lab import PAIRS

MS = 1_000_000
WATCH = 50 * MS
LIMIT = 1024
SELECTORS = {*ROOMS, CONFIG}


def evidence():
    return dict(stats=Counter(), trace=[], path=[], outputs=[], latency_ns=[], button_ns=[], max_turn_ns=0)


def record(rows, item):
    if len(rows) >= LIMIT:
        raise RuntimeError("evidence capacity reached")
    rows.append(item)


class Reader:
    def __init__(self, request, data):
        self.request = request
        self.data = self.outside = data
        self.wake = asyncio.Event()
        self.command = None
        self.run_due = None
        self.lines = dict.fromkeys(INPUTS, 0)
        self.total = self.fence = self.changed = 0
        self.decoder = self.watch = None
        self.live = {}
        self.muted = set()
        self.start = 0

    def trace(self, kind, *values):
        if len(self.data["trace"]) < LIMIT:
            self.data["trace"].append((kind, *values))
        else:
            self.data["stats"]["trace_full"] += 1

    def travel(self):
        return tuple(self.decoder.encoders[p].travel for p in PAIRS.values())

    @property
    def due(self):
        if not self.decoder:
            return 0
        return min((t for t in (self.decoder.deadline, self.watch, self.run_due) if t is not None),
                   default=None)

    def seed(self, levels, now):
        self.trace("seed", now, tuple(p for p in INPUTS if levels[p]))
        self.run_due = None
        self.decoder = d = Decoder(levels, now, self.emit)
        d.selectors.edge(ROOMS[0], levels[ROOMS[0]], now, d.pending)
        self.muted = {p for p in BUTTONS if levels[p]}
        self.watch = now + WATCH if self.muted else None
        self.predicted = levels.copy()
        self.fence = self.changed = now
        self.data["stats"]["seeds"] += 1

    def cancel(self):
        for pin, room in self.live.items():
            record(self.data["outputs"], ("cancel", pin, room))
        self.live.clear()

    def invalidate(self, reason="shutdown"):
        if self.decoder:
            self.trace("invalidate", clock(), reason, self.travel())
        self.decoder = self.watch = None
        self.cancel()

    def room(self):
        d = self.decoder
        if (not d or self.run_due is not None or d.levels[CONFIG] or d.selectors.config
                or ("room", None) in d.pending or not unique_room(d.levels)):
            return None
        # Only the installed exercise position is authorized.
        return d.selectors.assigned_room({"room-1"})

    def emit(self, kind, pin, value):
        if kind == "press":
            if pin in self.muted or not self.room():
                d = self.decoder
                self.trace("muted", clock(), pin, unique_room(d.levels), d.selectors.config,
                           d.selectors.room, self.run_due is None and ("room", None) not in d.pending)
                return
            self.live[pin] = value = self.room()
        elif kind == "release":
            self.muted.discard(pin)
            if pin not in self.live:
                return
            value = self.live.pop(pin)
        elif kind in PAIRS:
            record(self.data["latency_ns"], clock() - self.start)
        if kind in ("press", "release"):
            record(self.data["button_ns"], (kind, clock(), clock() - self.start))
        record(self.data["outputs"], (kind, pin, value))

    def sample(self, levels, touched, now):
        d = self.decoder
        stats = self.data["stats"]
        eligible = self.room()
        selectors = touched & SELECTORS
        veto = not eligible or bool(selectors)
        if selectors:
            reason = ("config" if CONFIG in selectors else
                      "changed" if any(levels[p] != d.levels[p] for p in selectors)
                      else "uncertain")
            self.trace("veto", now, reason, self.travel())
            stats["veto"] += 1
        d.levels.update(levels)
        if touched & SELECTORS:
            self.cancel()
            if CONFIG in touched:
                d.selectors.run()
                # Revoke immediately, but require quiet RUN before rearming.
                self.run_due = None if levels[CONFIG] else now + STABLE_NS
            for pin in touched & SELECTORS:
                d.selectors.edge(pin, levels[pin], now, d.pending)
        if veto:
            self.muted.update(p for p in BUTTONS if levels[p])
        for pin in touched & BUTTONS.keys():
            if not levels[pin] and not d.buttons.stable[pin]:
                self.muted.discard(pin)
            d.buttons.edge(pin, levels[pin], now, d.pending)
        d.advance(now)
        if self.run_due is not None and now >= self.run_due:
            self.run_due = None
        if not any(d.buttons.stable.values()):
            self.watch = None
        elif self.watch is None or now >= self.watch:
            self.watch = now + WATCH

        for name, pair in PAIRS.items():
            enc = d.encoders[pair]
            ab = d.ab(pair)
            if ab != enc.state:
                record(self.data["path"], (now, name, ab))
                stats[name] += 1
                if ab ^ enc.state == 3:
                    stats["diagonal"] += 1
                    self.trace("diagonal", now, name, enc.state, ab, enc.travel, veto)
            if veto:
                enc.state, enc.travel = ab, 0
            else:
                step = enc.sample(ab)
                if step:
                    self.emit(name, pair[0], step)

        if veto and self.room():
            self.trace("eligible", now)

    def inspect(self, batch, touched):
        stats = self.data["stats"]
        now = clock()
        bad = False
        for edge in batch:
            pin = edge.line_offset
            touched.add(pin)
            stats["edges"] += 1
            if pin in SELECTORS:
                stats["selector"] += 1
                self.trace("selector", now, pin, edge.event_type == edge.Type.RISING_EDGE,
                           edge.timestamp_ns, self.predicted[pin] if self.decoder else None,
                           self.decoder.levels[pin] if self.decoder else None, edge.line_seqno)
            if pin in BUTTONS:
                stats[f"BCM{pin}"] += 1
            if edge.global_seqno != (self.total + 1) % 2**32:
                stats["global"] += 1
            self.total = edge.global_seqno
            if edge.line_seqno != (self.lines[pin] + 1) % 2**32:
                stats["line_gap"] += 1
                bad = True
            self.lines[pin] = edge.line_seqno
            if edge.timestamp_ns < self.data.get("go_ns", 0):
                stats["before_go"] += 1
                bad = True
            if not self.fence <= edge.timestamp_ns <= now:
                stats["timestamp"] += 1
                bad = True
            active = edge.event_type == edge.Type.RISING_EDGE
            if self.decoder:
                if self.predicted[pin] == active:
                    stats["repeat"] += 1
                self.predicted[pin] = active
        return bad

    def turn(self):
        self.start = clock()
        try:
            self.drain()
        finally:
            self.data["max_turn_ns"] = max(self.data["max_turn_ns"], clock() - self.start)

    def drain(self):
        r = self.request
        stats = self.data["stats"]
        touched = set()
        mismatch = False
        prior = stats["selector"]
        for attempt in range(1, 5):
            if r.wait_edge_events(0):
                batch = r.read_edge_events(max_events=64)
                if not batch:
                    raise EOFError("GPIO stream closed")
                self.changed = clock()
                if self.inspect(batch, touched):
                    self.invalidate("sequence/time")
                if r.wait_edge_events(0):
                    self.trace("backlog", self.start, attempt, clock(), len(batch))
                    stats["backlog"] += 1
                    continue
            levels = snapshot(r)
            now = clock()
            raced = r.wait_edge_events(0)
            self.trace("read", self.start, attempt, now, tuple(p for p in INPUTS if levels[p]), raced)
            # Even a discarded read can show selector activity without a
            # corresponding report. Carry the veto through final verification.
            if self.decoder:
                for pin in SELECTORS:
                    if levels[pin] != self.decoder.levels[pin]:
                        touched.add(pin)
            if raced:
                stats["race"] += 1
                continue
            if not self.decoder:
                self.seed(levels, now)
            elif levels != self.predicted:
                self.trace("mismatch", now, tuple(p for p in INPUTS if levels[p] != self.predicted[p]))
                stats["mismatch"] += 1
                if not mismatch:
                    mismatch = True
                    continue
                stats["loss"] += 1
                self.invalidate("persistent mismatch")
                self.seed(levels, now)
            else:
                # One report, matching prediction and prior verified room.
                # Never waive CONFIG, pending guards, retries or out-and-back activity.
                if (attempt == 1 and stats["selector"] == prior + 1 and CONFIG not in touched
                        and self.room() and all(levels[p] == self.decoder.levels[p] for p in ROOMS)):
                    touched.difference_update(ROOMS)
                    stats["redundant"] += 1
                    self.trace("redundant", now)
                self.sample(levels, touched, now)
            return
        stats["overflow"] += 1
        self.trace("exhausted", self.start, clock(), attempt)
        self.invalidate("pass limit")

    def state(self):
        d = self.decoder
        if not d:
            return {"ready": False}
        return dict(ready=bool(self.room() and not self.live and not d.pending
                               and not any(d.buttons.stable.values())),
                    phases={k: f"{d.ab(p):02b}" for k, p in PAIRS.items()},
                    travel={k: d.encoders[p].travel for k, p in PAIRS.items()},
                    active=[p for p in INPUTS if d.levels[p]], pending=list(d.pending))

    def outside_activity(self):
        stats = self.outside["stats"]
        return stats["edges"] + stats["loss"] + stats["overflow"]

    async def boundary(self, action, data=None):
        """The guide has one outstanding request. Only the owner services it."""
        future = asyncio.get_running_loop().create_future()
        self.command = (action, data, future, clock())
        self.wake.set()
        return await future

    def service(self):
        if not self.command:
            return None
        action, data, future, requested = self.command
        now = clock()
        state = self.state()
        if action == "arm":
            quiet = max(requested, self.changed) + 100 * MS
            limit = requested + 600 * MS
            if now < min(quiet, limit):
                return min(quiet, limit)
            if now < quiet or not state["ready"]:
                state["ready"] = False
            elif self.outside_activity() != data["checked_activity"]:
                state.update(ready=False, unexpected=True)
            else:
                # Preserve verified selectors, counters and button inhibition.
                data["before_seed"] = state
                for encoder in self.decoder.encoders.values():
                    encoder.travel = 0
                self.fence = now
                self.data = data
                state = self.state()
                data["initial"] = state
        elif action == "finish":
            if now - self.changed < 100 * MS:
                state.update(ready=False, reason="not quiet at DONE")
            self.data["end"] = state
            self.data["seconds"] = (now - self.data["go_ns"]) / 1e9
            self.data = self.outside
        elif action == "route":
            self.data = data
        self.command = None
        if not future.cancelled():
            future.set_result(state)
        return None


async def acquire_loop(reader):
    """Sole GPIO owner. Combine guide requests with ordinary reader deadlines."""
    wake = reader.wake
    loop = asyncio.get_running_loop()
    loop.add_reader(reader.request.fd, wake.set)
    try:
        failures = 0
        while True:
            wake.clear()
            reader.turn()
            failures = 0 if reader.decoder else failures + 1
            if failures >= 4:
                raise RuntimeError("sustained GPIO backlog")
            boundary_due = reader.service()
            await asyncio.sleep(0)
            due = reader.due
            if boundary_due is not None:
                due = min(due, boundary_due) if due is not None else boundary_due
            timer = None
            if due is not None:
                timer = loop.call_later(max(0, (due - clock()) / 1e9), wake.set)
            try:
                await wake.wait()
            finally:
                if timer:
                    timer.cancel()
    finally:
        loop.remove_reader(reader.request.fd)
        reader.invalidate()
