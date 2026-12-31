"""One fd loop. Terminal reads never wait for the rest of a line."""

import os
import select
import sys
from time import monotonic_ns as clock, process_time_ns

from clonker.controls.selectors import unique_room
from . import CONFIG, PAIRS, INPUTS, MODES, REST, ROOMS, SAFETY, UP, plan
from .platform import acquire, fingerprint, matching, read
from .shadows import Candidate, Control, Integrity, MS

LIMIT = 60000
SETTLE = 100 * MS


class Journal:
    def __init__(self):
        self.info = {}
        self.rows = []
        self.mode = "-"
        self.attempt = 0
        self.blocks = {}
        self.remaining = LIMIT

    def add(self, kind, *data):
        self.remaining -= 1
        if self.remaining < 0:
            raise RuntimeError("record capacity reached")
        self.rows.append((self.mode, self.attempt, clock(), kind, *data))


class Terminal:
    def __init__(self):
        self.fd = sys.stdin.fileno()
        self.buf = bytearray()

    def read(self, allowed):
        char = os.read(self.fd, 1)
        if not char:
            raise EOFError("terminal closed")
        if char != b"\n":
            if len(self.buf) >= 64:
                raise ValueError("token too long")
            self.buf.extend(char)
            return
        token = self.buf.decode(errors="replace").strip()
        self.buf.clear()
        if token == "STOP":
            raise InterruptedError("STOP")
        if token in allowed:
            return token
        print("Type", *allowed, "or STOP. No deadline.", flush=True)


class Stream:
    def __init__(self, request, journal):
        self.r, self.j = request, journal
        self.pins = (UP,) if journal.mode == "B" else INPUTS
        self.history = Integrity()
        self.receipt = {}
        self.last_batch = None
        self.control = Control(self.sink("control"))
        self.control.retry = clock() + (SETTLE if journal.mode == "C" else 5*MS)
        self.tests = [Candidate(name == "paired", journal.mode == "C", self.sink(name))
                      for name in ("fifo", "paired")]
        self.changed = self.recovering = clock()
        self.next_check = self.changed + SETTLE
        self.previous = None
        self.last_sample = None
        self.busy = 0
        self.clear()

    def sink(self, name):
        def record(kind, pin, value):
            source = pin
            if kind in ("volume", "scroll", "room"):
                source = kind
            seen = self.receipt.get(source) if kind not in ("loss", "baseline") else None
            # FIFO may complete several steps from different reads at once.
            # Use the end of the validating drain for all rotary comparisons.
            if kind in PAIRS and name != "control":
                seen = self.last_batch
            self.j.add("emit", name, kind, pin, value, seen)
        return record

    def timeout(self):
        d = self.control.decoder
        times = [self.next_check, d.deadline if d else self.control.retry]
        times.extend(c.d.deadline for c in self.tests if c.d)
        return max(0, (min(t for t in times if t is not None) - clock()) / 1e9)

    def batches(self):
        edges = []
        uncertain = set()
        loss = None
        while self.r.wait_edge_events(0):
            if self.j.remaining < 65:
                raise RuntimeError("edge capacity reached")
            batch = self.r.read_edge_events(max_events=64)
            now = clock()
            if not batch:
                raise RuntimeError("GPIO stream closed")
            self.j.remaining -= len(batch)
            self.last_batch = now
            flags, ambiguous = self.history.check(batch, now)
            self.j.add("batch", now, batch, flags, ambiguous)
            for e in batch:
                self.receipt[e.line_offset] = now
                if e.line_offset in ROOMS:
                    self.receipt["room"] = now
                for name, pair in PAIRS.items():
                    if e.line_offset in pair:
                        self.receipt[name] = now
            control_start = clock()
            self.control.batch(batch, now)
            self.j.add("control_ns", clock() - control_start, control_start-now)
            edges.extend(batch)
            uncertain.update(ambiguous)
            if flags["line_loss"] or flags["future"]:
                loss = "line discontinuity or future time"
            if len(self.pending) + len(edges) >= 256:
                raise RuntimeError("sustained backlog, shared loss")
        return edges, uncertain, loss

    def drain(self):
        start = clock()
        edges, uncertain, loss = self.batches()
        before = clock()
        levels = REST.copy()
        levels.update(zip(self.pins, (bool(v.value) for v in self.r.get_values(self.pins)), strict=True))
        end = clock()
        race = self.r.wait_edge_events(0)
        timers = any(d and d.pending for d in [self.control.decoder, *(c.d for c in self.tests)])
        if (edges or race or levels != self.previous or self.recovering or timers
                or self.control.decoder is None or self.pending):
            self.j.add("sample", before, end, levels, race)
        if edges or race or levels != self.previous:
            self.changed = end
        self.previous = levels
        self.last_sample = end
        if race:
            # Retain uncommitted activity until an uncontested read.
            self.busy += 1
            if self.busy >= 8:
                raise RuntimeError("sustained snapshot races")
            if not self.pending:
                self.pending_start = start
            self.pending.extend(edges)
            self.uncertain.update(uncertain)
            self.loss = loss or self.loss
            self.next_check = end
            return
        self.busy = 0
        if self.pending:
            start = self.pending_start
        edges = self.pending + edges
        uncertain.update(self.uncertain)
        loss = loss or self.loss
        self.clear()
        if not self.history.levels or self.recovering:
            self.history.levels.update(levels)
        self.control.quiet(levels, before, end)
        for c in self.tests:
            t = clock()
            if loss:
                c.loss(loss)
            else:
                c.apply(edges, levels, end, uncertain)
            if edges:
                self.j.add("cost", c.paired, clock()-t)
        if edges or timers:
            self.j.add("turn", start, end, len(edges))
        self.next_check = end + 50*MS
        self.recover(levels, end)

    def recover(self, levels, end):
        if any(c.d is None for c in self.tests):
            self.recovering = self.recovering or end
            if end - self.recovering > 5_000*MS:
                raise RuntimeError("no quiet recovery within five seconds")
            if end - self.changed >= SETTLE and not levels[CONFIG] and unique_room(levels):
                for c in self.tests:
                    if not c.d:
                        c.seed(levels, end)
                self.recovering = None

    def clear(self):
        self.pending, self.uncertain, self.loss = [], set(), None

    def settle(self, terminal, minimum=0):
        start = clock()
        while True:
            ready, _, _ = select.select([self.r.fd, terminal.fd], [], [], self.timeout())
            if terminal.fd in ready:
                terminal.read(())
            self.drain()
            if (not self.busy and self.last_sample - max(start, self.changed) >= SETTLE
                    and self.last_sample - start >= minimum):
                if self.previous != REST:
                    bad = [p for p in self.pins if self.previous[p] != REST[p]]
                    raise RuntimeError(f"Unexpected BCM {bad}. Restore Room 1, RUN, released, 00. Review before retry.")
                if not self.recovering and self.control.decoder:
                    self.j.add("rest", self.previous)
                    return
            if clock() - start > 5_000*MS:
                raise RuntimeError("inputs failed to settle")

    def prompt(self, terminal, *tokens):
        print("Type", *tokens, "or STOP. No deadline.", flush=True)
        while True:
            ready, _, _ = select.select([self.r.fd, terminal.fd], [], [], self.timeout())
            if self.r.fd in ready or not ready or not self.timeout():
                self.drain()
            if terminal.fd in ready:
                token = terminal.read(tokens)
                if token:
                    return token

    def run(self, terminal):
        self.settle(terminal)
        print("Rest verified", self.pins, "active BCM", [p for p in self.pins if REST[p]])
        for block in plan(self.j.mode):
            while True:
                print("Stage 9 repeat" if self.j.mode == "C" else self.j.mode, block.task, "\nExpect", block.expected(),
                      "\nFinish Room 1, RUN, released, both knobs at stops. Pause one second."
                      "\nREADY then wait for GO. DONE accepts, REPEAT retries. No deadlines.")
                self.prompt(terminal, "READY")
                self.settle(terminal)
                j = self.j
                j.attempt = len(j.blocks)+1
                j.blocks[j.attempt] = [j.mode, block, "incomplete"]
                j.add("GO", process_time_ns())
                minimum = clock() + 3_000*MS if block.task.startswith("1 ") else 0
                print("GO", flush=True)
                result = self.prompt(terminal, "DONE", "REPEAT")
                # Include a minimum stationary window even on early DONE.
                self.settle(terminal, max(0, minimum - clock()))
                for name, c in zip(("fifo", "paired"), self.tests):
                    j.add("state", name, c.d.selectors.room, c.d.selectors.config,
                          sorted(c.blocked), sorted(c.held), [e.travel for e in c.d.encoders.values()])
                d = self.control.decoder
                j.add("state", "control", d.selectors.room, d.selectors.config, [], [],
                      [e.travel for e in d.encoders.values()])
                j.add("end", process_time_ns())
                j.blocks[j.attempt][2] = result
                j.attempt = 0
                if result == "DONE":
                    break


def session(j, opener=acquire, inspect=fingerprint):
    terminal = Terminal()
    print("0", SAFETY, "\nREADY confirms all. STOP aborts. No deadline.", flush=True)
    while True:
        select.select([terminal.fd], [], [])
        if terminal.read(("READY",)):
            break
    j.add("confirmed", SAFETY)
    inspect(j.info)
    for j.mode, label in MODES.items():
        print("Acquiring", label, "Stay still.", flush=True)
        j.add("request", label)
        with opener(j.mode) as request:
            j.add("opened")
            j.info[j.mode + " requested IRQs"] = matching(
                read("/proc/interrupts"), ["clonker", "gpio", "pinctrl"])
            stream = Stream(request, j)
            try:
                stream.run(terminal)
            finally:
                # Reserve shutdown space even if the normal evidence budget ran out.
                j.remaining += 32
                for c in stream.tests:
                    c.loss("shutdown")
                j.remaining -= 32
        j.add("released")
