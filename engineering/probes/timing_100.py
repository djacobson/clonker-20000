"""Process-local observers for a single qualification run."""

from collections import Counter, defaultdict, deque
from functools import wraps
from math import ceil
from statistics import median
from time import monotonic, process_time
from unittest.mock import patch

from clonker import display, main
from clonker.controls import gpio
from clonker.controls.encoders import CUSTOM, VOLUME
from clonker.display import oled


def distribution(values):
    ordered = sorted(values)
    n = len(values)
    return (n, median(values), *(ordered[ceil(n * p) - 1] for p in (.95, .99, 1)))


class Window:
    def __init__(self, label):
        self.label = label
        self.samples = defaultdict(list)
        self.counts = Counter()
        self.start = monotonic()
        self.cpu = process_time()

    def add(self, name, seconds):
        self.samples[name].append(seconds * 1000)

    def report(self):
        elapsed = monotonic() - self.start
        cpu = 100 * (process_time() - self.cpu) / elapsed
        print(self.label, f"{elapsed:.2f}s {cpu:.2f}% of one core", dict(self.counts))
        with open("/proc/self/status") as status:
            print(*(line.strip() for line in status if line.startswith(("VmRSS:", "VmHWM:"))))
        print("ms: n median p95 p99 max")
        for key, values in list(self.samples.items()):
            if values:
                print(key, *(round(x, 3) for x in distribution(values)))


class Timing:
    def __init__(self):
        self.window = Window("startup")
        self.edges = {}
        self.recent = deque(maxlen=4)
        self.decoded = None
        self.pending = {}
        self.ready = 0
        self.history = []

    def record(self, *event):
        self.history.append((round(monotonic(), 3), *event))

    def read(self, batch):
        self.recent.append(batch)
        for edge in batch:
            self.edges[edge.line_offset] = edge.timestamp_ns / 1e9
        return batch

    def inputs(self, stack, physical):
        turn = gpio.Reader.turn

        def measure(reader):
            reason = turn(reader)
            if reader.deferred is not None:
                cause = reader.deferred.reason
                self.window.counts["yield " + cause] += 1
            return reason

        stack.enter_context(patch.object(gpio.Reader, "turn", measure))
        drain = gpio.Reader.drain_evidence

        def pressure(reader, reason, touched):
            drain(reader, reason, touched)
            # Summarize only after the decision, never print in the reader.
            batches = [(len(batch), batch[0].timestamp_ns, batch[-1].timestamp_ns)
                       for batch in self.recent if batch]
            self.record("drain", reader.evidence, batches)

        stack.enter_context(patch.object(gpio.Reader, "drain_evidence", pressure))
        handle = physical.handle
        admit = main.Dispatcher._admit

        def decoded(kind, pin, value):
            now = monotonic()
            self.record(kind, pin, value)
            if kind in ("scroll", "volume", "press"):
                group = {"scroll": CUSTOM, "volume": VOLUME}.get(kind, (pin,))
                edge = max(self.edges.get(p, 0) for p in group)
                if edge:
                    self.window.add(kind + ".edge-decode", now - edge)
                self.decoded = kind, now
            try:
                return handle(kind, pin, value)
            finally:
                self.decoded = None

        def admitted(dispatcher, room, name, *args):
            try:
                ticket = admit(dispatcher, room, name, *args)
            except Exception:
                self.window.counts["failed." + name] += 1
                raise
            if self.decoded:
                kind, start = self.decoded
                self.window.add(kind + ".decode-admit", monotonic() - start)
            self.window.counts["admitted." + name] += 1
            self.record(ticket.source, ticket.room_id, name)
            return ticket

        stack.enter_context(patch.object(physical, "handle", decoded))
        stack.enter_context(patch.object(main.Dispatcher, "_admit", admitted))

    def screen(self, stack, bus):
        post = display.State.post
        current = display.State.current
        update = oled.Panel.update
        render = oled.render

        def publish(state, frame, now, duration=None, important=False):
            post(state, frame, now, duration, important)
            for key in tuple(self.pending):
                if key not in (id(state.notice), id(state.message)):
                    self.pending.pop(key)[0].counts["superseded"] += 1
            w = self.window
            w.counts["posts"] += 1
            if self.decoded and self.decoded[0] == "scroll":
                w.add("scroll.decode-post", now - self.decoded[1])
            # State.post and current both run under the worker condition.
            self.pending[id(frame)] = [w, now, None]

        def choose(state, now):
            frame, deadline = current(state, now)
            stamp = self.pending.get(id(frame))
            if stamp and stamp[2] is None:
                stamp[2] = now
            self.check_time = now
            if now >= self.ready:
                self.selected = self.pending.pop(id(frame), None)
            return frame, deadline

        def draw(frame):
            start = monotonic()
            image = render(frame)
            self.pillow = monotonic() - start
            return image

        def transfer(write, category, *args, **kw):
            start = monotonic()
            try:
                return write(*args, **kw)
            finally:
                self.end = monotonic()
                elapsed = self.end - start
                self.bus += elapsed
                if category == "command":
                    self.commands += elapsed

        def present(panel, frame):
            start = monotonic()
            self.commands = self.bus = self.pillow = self.end = 0
            stamp = self.selected
            w = stamp[0] if stamp else self.window
            self.ready, ready = self.check_time + display.REFRESH, self.ready
            try:
                update(panel, frame)
            except OSError:
                w.counts["transfer errors"] += 1
                raise
            done = monotonic()
            self.record("output", frame)
            if frame is None:
                return
            w.add("render", self.pillow)
            if self.bus:
                w.counts["writes (frames)"] += 1
                w.add("SMBus", self.bus)
                w.add("command blocks", self.commands)
                w.add("data writes", self.bus - self.commands)
                w.add("conversion+overhead", done - start - self.bus - self.pillow)
            else:
                w.counts["pixel matches"] += 1
            if stamp:
                _, posted, seen = stamp
                w.add("post-worker", seen - posted)
                w.add("governor remaining", max(0, ready - seen))
                w.add("worker-update", start - seen)
                w.add("post-output", done - posted)
                if self.bus:
                    w.add("post-last-write", self.end - posted)

        def timed(write, category):
            @wraps(write)
            def wrapper(*args, **kw):
                return transfer(write, category, *args, **kw)
            return wrapper

        self.commands = self.bus = 0
        self.check_time = 0
        self.selected = None
        for owner, name, wrapper in (
                (display.State, "post", publish), (display.State, "current", choose),
                (oled.Panel, "update", present), (oled, "render", draw),
                (bus, "write_i2c_block_data", timed(bus.write_i2c_block_data, "command")),
                (bus, "i2c_rdwr", timed(bus.i2c_rdwr, "data"))):
            stack.enter_context(patch.object(owner, name, wrapper))
