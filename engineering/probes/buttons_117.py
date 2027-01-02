"""One grouped request, production listener, memory-only observation until close."""

import asyncio
from collections import Counter
from importlib.metadata import version
import json
import platform
import subprocess
import sys
from time import monotonic_ns
from unittest.mock import patch

from clonker.controls import gpio, recovery
from .gpio_lab import NAMES

PLAN = [
    ("Wait 15 s then Home once. Repeat once including idle", 7, 2),
    ("Home normally, 1 s apart", 7, 5),
    ("Home rapid distinct taps, fully release", 7, 6),
    ("Home slowly, hold 1 s, release for 1 s", 7, 3),
    ("Home brisk taps, 1 s apart", 7, 4),
    ("Back normally", 8, 3),
    ("OK normally", 25, 3),
    ("Play/Pause normally", 16, 3),
    ("Select Den, wait 1 s, select Sunroom then immediately Home. Repeat", 7, 2),
    ("Custom 2 clicks then immediately Home, twice", 7, 2),
    ("Volume 2 clicks then immediately Home, twice", 7, 2),
    ("During 4 continuous Custom clicks tap Home midway, twice", 7, 2),
    ("During 4 continuous Volume clicks tap Home midway, twice", 7, 2),
]


class Trace:
    def __init__(self):
        self.rows = []
        self.block = 0

    def log(self, kind, *data):
        if len(self.rows) >= 60000:
            raise RuntimeError("Trace full, incomplete exercise")
        self.rows.append((self.block, monotonic_ns(), kind, data))

    def attach(self, reader, wake):
        self.reader = reader
        self.source = reader.request
        reader.request = self
        reader.recovery = recovery.Recovery()
        self.original = reader.turn
        reader.turn = self.turn
        reader.position = lambda number: self.log("position", number)

    def seed(self, levels):
        self.log("seed", levels.copy())
        buttons = self.reader.decoder.buttons
        original = buttons.edge

        def edge(pin, active, now, pending):
            key = ("button", pin)
            old = pending.get(key)
            original(pin, active, now, pending)
            self.log("debounce", pin, active, buttons.stable[pin], old, pending.get(key))

        buttons.edge = edge

    def turn(self):
        r = self.reader
        work = r.deferred
        self.number = 0 if not work else 5 if work.started is not None else 4
        self.phase = "start"
        self.log("turn", self.number + 1)
        result = self.original()
        pending = tuple(r.decoder.pending.items()) if r.decoder else ()
        self.log("end", self.number, result, bool(r.deferred), pending,
                 tuple(r.live), tuple(r.muted) if r.decoder else ())
        return result

    def wait_edge_events(self, timeout):
        ready = self.source.wait_edge_events(timeout)
        if self.phase == "start":
            self.number += 1
        self.log("poll", self.number, self.phase, ready)
        self.phase = "start"
        return ready

    def read_edge_events(self, max_events):
        edges = self.source.read_edge_events(max_events=max_events)
        self.log("read", self.number, edges)
        self.phase = "after read"
        return edges

    def get_values(self, pins):
        values = self.source.get_values(pins)
        self.log("snapshot", self.number, values)
        self.phase = "after snapshot"
        return values


def report(rows):
    previous = Counter()
    last = {}
    counts = Counter()
    clusters = {}
    directions = Counter()
    for block, now, kind, data in rows:
        prefix = (block, now, kind)
        if kind == "snapshot":
            data = data[0], [p for p, v in zip(gpio.INPUTS, data[1]) if v.value]
        elif kind == "read":
            number, edges = data
            yield (*prefix, number, len(edges))
            for e in edges:
                p, t = e.line_offset, e.timestamp_ns
                dt = t - last[p] if p in last else None
                last[p] = t
                seq = (e.global_seqno, e.line_seqno)
                jumps = [key for key, n in zip(("global", p), seq)
                         if n != (previous[key] + 1) % 2**32]
                previous["global"], previous[p] = seq
                direction = e.event_type.name
                directions[block, p, direction] += 1
                yield (block, now, "edge", p, NAMES[p], direction, t, *seq, jumps, dt, now-t)
                if p in gpio.BUTTONS:
                    group = clusters.setdefault((block, p), [])
                    if not group or not 0 <= dt < 10_000_000:
                        group.append([t, t, 1])
                    else:
                        group[-1][1] = t
                        group[-1][2] += 1
            continue
        elif kind == "emit":
            counts[block, data[1], data[0]] += 1
        yield (*prefix, *data)
    for (b, p, direction), n in sorted(directions.items()):
        yield (b, "total", p, direction, n)
    for (b, p), groups in clusters.items():
        yield (b, "clusters", p, [(start, end-start, n) for start, end, n in groups])
    for b, (_, p, target) in enumerate(PLAN, 1):
        yield (b, "target/press/release", p, target, counts[b, p, "press"], counts[b, p, "release"])


async def enter():
    loop = asyncio.get_running_loop()
    ready = loop.create_future()
    loop.add_reader(sys.stdin, ready.set_result, None)
    try:
        await ready
        if sys.stdin.readline() != "\n":
            raise ValueError("Expected empty line")
    finally:
        loop.remove_reader(sys.stdin)


async def exercise(trace):
    await asyncio.sleep(.3)
    for trace.block, (task, pin, n) in enumerate(PLAN, 1):
        r = trace.reader
        if not r.decoder or not r.eligible() or r.live or r.muted:
            raise RuntimeError("Not ready at block boundary")
        print(trace.block, task, "target", NAMES[pin], n, "then rest 1 s and Enter", flush=True)
        trace.log("begin")
        await enter()
        trace.log("done")
        await asyncio.sleep(.3)


async def run(trace):
    listener = asyncio.create_task(gpio.listen(
        lambda *args: trace.log("emit", *args), trace.seed,
        observe=lambda *args: trace.log("gate", *args), attach=trace.attach))
    guide = asyncio.create_task(exercise(trace))
    try:
        done, _ = await asyncio.wait([listener, guide], return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in (listener, guide):
            task.cancel()
        await asyncio.gather(listener, guide, return_exceptions=True)


def main(path):
    print("Sunroom, RUN, all released. Enter once AFTER each block. No deadlines. Ctrl-C abort.")
    for i, (task, pin, n) in enumerate(PLAN, 1):
        print(i, task, NAMES[pin], n)
    print(platform.uname(), sys.version, "gpiod", version("gpiod"))
    if not sys.stdin.isatty() or input("Type READY with service and other probes stopped: ") != "READY":
        return
    state = subprocess.check_output(
        ["systemctl", "show", "clonker.service", "-p", "ActiveState", "--value"], text=True)
    if state.strip() != "inactive":
        raise SystemExit("Service must be inactive")
    trace = Trace()
    with open(path, "x") as output:
        def diagnostic(*args):
            trace.log("recovery", *args)

        try:
            with patch.object(gpio, "report", diagnostic), patch.object(recovery, "report", diagnostic):
                asyncio.run(run(trace))
            trace.log("complete")
        finally:
            for row in report(trace.rows):
                print(json.dumps(row), file=output)
                if row[1] == "target/press/release":
                    print(*row)


if __name__ == "__main__":
    main(sys.argv[1])
