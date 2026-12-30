"""Linux-only offline diagnostic comparison. Run from repository root, see 079."""

import asyncio
from collections import defaultdict, deque
from copy import deepcopy
import json
import logging
import math
import os
from pathlib import Path
import platform
import select
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic as now, process_time, thread_time
import tracemalloc
from weakref import ref

BASE = "49622206ef43c04b12c16c5e91b6fa41c8d84318"
CASES = ["base", "off", "info", "blocked", "capture", "base-fault", "fault"]
VOLUME = ["volume-up"] * 4 + ["volume-down"] * 4
MOVIE = "custom-action-1"


def check(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def distribution(values):
    ordered = sorted(values)
    return dict(n=len(values), p50=ordered[(len(values)-1)//2],
                p99=ordered[math.ceil(.99*len(values))-1], maximum=ordered[-1])


def rss():
    return int(Path("/proc/self/statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")


def writes():
    rows = dict(line.split(": ") for line in Path("/proc/self/io").read_text().splitlines())
    return int(rows["write_bytes"])


def sectors():
    path = Path("/sys/block/mmcblk0/stat")
    return int(path.read_text().split()[6]) if path.exists() else None


class Wire:
    """077's immediate writable TCP fixture, without accumulating mock calls."""

    def setblocking(self, value):
        pass

    def connect_ex(self, endpoint):
        return 0

    def register(self, sock, mask):
        pass

    def poll(self, timeout):
        return [(0, select.POLLOUT)]

    def close(self):
        pass

    def send(self, data):
        if self.input is not None:
            stamp = now()
            self.stamps.append(stamp)
            self.latencies.append((stamp-self.input)*1000)
        self.calls.append(bytes(data).decode().strip())
        return len(data)


class Blocked:
    def __init__(self):
        self.wait = Event()

    def write(self, line):
        self.wait.wait()

    def flush(self):
        pass


async def replay(case, directory, count):
    from clonker import main, config_json
    from clonker.actions import Dispatcher, Outcome, Result
    from clonker.controls import Controls
    from clonker.device_router import DeviceRouter
    from clonker.net import tcp
    from engineering.probes.qualify_033 import MIXED, recipe

    current = not case.startswith("base")
    profile = case == "profile"
    faults = case.endswith("fault") or profile
    # Keep observer memory flat during the separate allocation run.
    samples = defaultdict((lambda: deque(maxlen=128)) if profile else list)
    costs = []
    for _ in range(1000):
        stamp = now()
        costs.append((now()-stamp)*1e9)
    clock_ns = distribution(costs)
    del costs
    memory = []
    wire = Wire()
    tcp.socket.socket = tcp.select.poll = lambda: wire  # disposable child after loop creation

    async def idle(*args):
        pass

    async def request(session, method, target):
        check(target == b"/keypress/Home", target)
        wire.calls.append("Home")
        return Result(Outcome.ACCEPTED)

    DeviceRouter._request = staticmethod(request)
    raw = recipe(MIXED)
    movie = raw["rooms"]["room-1"]["custom_actions"][0]
    movie["steps"] = [deepcopy(step) for step in movie["steps"] * 6]
    for step in movie["steps"][:-1]:
        step["wait_after_ms"] = 5
    candidate = main._candidate(config_json.to_json(raw).encode())
    router = DeviceRouter(candidate.config)
    for receiver in router._receivers.values():
        receiver._idle = receiver.readiness.wait = idle

    outcomes = []
    options = dict(graph=1, revision=candidate.revision) if current else {}
    queue = Dispatcher(candidate.config, router, **options,
                       feedback=lambda op, result: outcomes.append((op.action_id, op.step, result.outcome.name)))
    router.wake = queue.wake
    loop = asyncio.get_running_loop()
    captures = console = None
    if current:
        from clonker.system import diagnostics as d, reports
        if case == "blocked":
            d.console = console = d.Console(logging.DEBUG, stream=Blocked())
        elif case != "off":
            d.console = console = d.Console()
        app = main.Requests()
        main._current = ref(app)
        captures = reports.Captures(directory / "fixture.json", lambda: app.identity)
        d.incident_handler = captures.trigger
        if profile:
            tracemalloc.start()
            reports.QUIET = reports.WRITE_INTERVAL = 0  # separate rotation stress only

        def timed(function, key):
            def measured(*args, **kwargs):
                start = now()
                try:
                    return function(*args, **kwargs)
                finally:
                    duration = (now()-start)*1000
                    samples[key].append(duration)
                    if key == "snapshot" and d.recorder.sequence >= d.recorder.capacity:
                        samples["full_snapshot"].append(duration)
            return measured

        captures.snapshot = timed(captures.snapshot, "snapshot")
        reports.render = timed(reports.render, "render")
        os.fsync = timed(os.fsync, "fsync")
        captures.snapshot("empty")
        empty = samples.pop("snapshot")[0]
        app._publish(main.Graph(candidate, router, queue, Controls(queue)))
        app.actual = main.RUN
        main._tick(loop, app, now())
    original = queue._run
    execute = router.execute
    inputs = {}
    spacing = []
    injected = set()

    def launch(item, op, *args):
        late = (now()-item.payload.due)*1000
        samples["late"].append(late)
        if captures and captures.reader:
            key = "reader_idle" if captures.reader.done() else "reader_busy"
            samples[key].append(late)
        return original(item, op, *args)

    async def measured(op):
        start = now()
        wire.input = inputs[op.ticket] if op.step is None else None
        if op.step is None:
            spacing.append(start)
            samples["input_execution"].append((start-inputs[op.ticket])*1000)
        if op.ticket in injected:
            result = Result(Outcome.FAILED, OSError("private-canary"))
        else:
            result = await execute(op)
        samples["service"].append((now()-start)*1000)
        return result

    router.execute = measured
    queue._run = launch
    busy = 0
    peak = 0
    overlaps = 0

    async def download(slot):
        nonlocal busy
        start = now()
        task = asyncio.create_task(captures.download(slot))
        await asyncio.sleep(0)
        try:
            await captures.download(slot)
        except BlockingIOError:
            busy += 1
        else:
            raise RuntimeError("concurrent report admitted")
        data = await task
        samples[slot].append((now()-start)*1000)
        check(data.startswith(b"Clonker diagnostics") and b"private-canary" not in data, slot)
        sizes.append(len(data))
        for marker in (b"gap before later events", b"oldest records omitted", b"unknown fields omitted"):
            if marker in data:
                incomplete.append([slot, marker.decode()])
        if slot != "capture":
            primary = captures.latest.history[-1]
            check(primary.number == 20105 and f"{primary.sequence} {primary.time_ns} ".encode() in data,
                  "lost pinned failure")
            terminal = f"20108 TERMINAL End i={primary.args[0]} ".encode()
            incident_terminals.append(terminal in data)

    async def batch(fail, slot=None):
        nonlocal peak, overlaps
        wire.calls, wire.stamps = [], []
        wire.latencies = samples["input_write"]
        outcomes.clear()
        inputs.clear()
        injected.clear()
        spacing.clear()
        expected = []
        sends = []
        start = now()
        job = None
        for i, action in enumerate(VOLUME * 8):
            due = start + i * .005
            await asyncio.sleep(max(0, due-now()))
            stamp = now()
            ticket = queue.submit(action)
            admitted = now()
            samples["input_jitter"].append((stamp-due)*1000)
            samples["admission"].append((admitted-stamp)*1000)
            inputs[ticket] = stamp
            if fail and 4 <= i < 12:
                injected.add(ticket)
                expected.append((action, None, "FAILED"))
            else:
                sends.append("MVUP" if action == "volume-up" else "MVDOWN")
                expected.append((action, None, "ACCEPTED"))
            if slot and i == 16:
                job = asyncio.create_task(download(slot))
            if job and not job.done() and i > 16:
                overlaps += 1
            if console:
                peak = max(peak, console._queue.qsize())
        await queue.join()
        samples["spacing"].extend((b-a)*1000 for a, b in zip(spacing, spacing[1:]))
        samples["write_spacing"].extend((b-a)*1000 for a, b in zip(wire.stamps, wire.stamps[1:]))
        for _ in range(2):
            stamp = now()
            queue.submit(MOVIE)
            await queue.join()
            samples["recipe_net"].append((now()-stamp)*1000-55)
            expected.extend((MOVIE, i, "ACCEPTED") for i in range(12))
            sends.extend(["Home", "MSQUICK1"]*6)
        check(outcomes == expected, outcomes[:15] + outcomes[-12:])
        check(wire.calls == sends, wire.calls[:12] + wire.calls[-12:])
        if job:
            await job

    async def heartbeat():
        last = now()
        while True:
            await asyncio.sleep(.005)
            stamp = now()
            samples["gap"].append((stamp-last)*1000)
            last = stamp

    sizes, incomplete, incident_terminals = [], [], []
    burst = 0 if count < 10 else 8
    await batch(False)
    samples.clear()
    peak = 0
    monitor = asyncio.create_task(heartbeat())
    disk, io = sectors(), writes()
    start, cpu, owner = now(), process_time(), thread_time()
    for index in range(count):
        slot = None
        if case == "capture":
            slot = "capture"
        elif case == "fault" and index in (burst+1, burst+4):
            slot = "latest"
        elif case == "fault" and index == burst+6 and captures.state == "saved":
            slot = "1"
        await batch(faults and (index % 4 == 0 if profile else index == burst), slot)
        if profile and index % 4 == 3:
            await captures.writer
            check(captures.state == "saved", captures.state)
        row = dict(batch=index, rss=rss())
        if current:
            history = d.recorder.snapshot()
            row.update(entries=len(history), overwrites=d.recorder.overwrites,
                       seconds=(history[-1].time_ns-history[0].time_ns)/1e9)
            del history
        if profile:
            row["live"] = tracemalloc.get_traced_memory()[0]
        memory.append(row)
    if current and faults:
        await captures.writer
        check(captures.state == "saved" and captures.suppressed >= 7, captures.state)
    await asyncio.sleep(.006)
    monitor.cancel()
    elapsed, total, loop_cpu = now()-start, process_time()-cpu, thread_time()-owner
    result = dict(clock_ns=clock_ns, case=case, seconds=elapsed, cpu_s=total, loop_cpu_s=loop_cpu,
                  write_bytes=writes()-io, mmc_bytes=None if disk is None else (sectors()-disk)*512,
                  memory=memory, busy=busy, overlapping_inputs=overlaps,
                  reports_bytes=sizes, incomplete=incomplete, console_peak=peak,
                  incident_terminals=incident_terminals)
    if current:
        ring = d.recorder
        result.update(empty_ms=empty, rejected=ring.rejected,
                      dropped=console.dropped if console else 0, errors=console.errors if console else 0)
        check(not ring.rejected and len(ring.snapshot()) == min(ring.sequence, ring.capacity)
              and ring.overwrites == max(0, ring.sequence-ring.capacity), "recorder accounting")
        if case == "capture":
            check(busy == count and len(sizes) == count, "missing capture")
        if count >= 16:
            check(ring.overwrites >= ring.capacity, "insufficient history")
            tail = ring.snapshot()
            check(any(r.number == 20101 and MOVIE in r.args for r in tail)
                  and tail[-1].number == 20108 and tail[-1].args[2] == 12, "recipe coverage")
        if case == "blocked":
            check(console.dropped > 0, "no saturation")
        if faults:
            result.update(suppressed=captures.suppressed, persistence=captures.state)
            archives = [await captures.download(str(i+1)) for i in range(3 if profile else 1)]
            check(len(set(archives)) == len(archives) and all(
                b"private-canary" not in a and b"reason=INTERRUPTED" in a
                and b"suppressed=7 " in a for a in archives),
                  "bad archive")
            result["archive_bytes"] = list(map(len, archives))
        else:
            check(captures.latest is None, "unexpected incident")
        if profile:
            check(ring.overwrites >= 3*ring.capacity, "insufficient wraps")
            # Same phase after each archive, well beyond initial fill and first full pin.
            plateau = memory[15::4]
            result["growth_bytes"] = {key: plateau[-1][key]-plateau[0][key]
                                      for key in ("live", "rss")}
        app.tick.cancel()
    await queue.close()
    await router.close()
    if console:
        console.close()
    result["ms"] = {key: distribution(values) for key, values in samples.items() if values}
    return result


def suite(smoke):
    root = Path.cwd()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
    print(json.dumps(dict(base=BASE, head=head, python=sys.version,
                          machine=platform.machine(), kernel=platform.release(), smoke=smoke)), flush=True)
    with TemporaryDirectory() as temp:
        old = Path(temp)
        subprocess.run(["git", "archive", "-o", old/"base.tar", BASE, "clonker", "engineering/probes"], check=True)
        subprocess.run(["tar", "-xf", old/"base.tar", "-C", old], check=True)
        pairs = defaultdict(list)
        for turn in range(1 if smoke else 5):
            runs = {}
            order = CASES[turn:] + CASES[:turn]
            for case in order if turn % 2 == 0 else reversed(order):
                runs[case] = child(old if case.startswith("base") else root, case, 5 if smoke else 16, turn)
            for case, run in runs.items():
                if case.startswith("base"):
                    continue
                reference = runs["base-fault" if case == "fault" else "base"]
                for metric in reference["ms"]:
                    for stat in ("p50", "p99", "maximum"):
                        delta = run["ms"][metric][stat] - reference["ms"][metric][stat]
                        pairs[case, metric+"_"+stat+"_ms"].append(delta)
                pairs[case, "cpu_core_pct"].append(100*(
                    run["cpu_s"]/run["seconds"] - reference["cpu_s"]/reference["seconds"]))
                pairs[case, "rss_bytes"].append(run["memory"][-1]["rss"]-reference["memory"][-1]["rss"])
        child(root, "profile", 32, -1)
        summary = defaultdict(dict)
        for (case, metric), values in pairs.items():
            summary[case][metric] = dict(median=median(values), paired=values)
        print(json.dumps(dict(deltas=summary)))


def child(root, case, count, turn):
    output = subprocess.check_output([sys.executable, "-IB", __file__, "child", root, case, str(count)],
                                     timeout=120)
    result = json.loads(output)
    print(json.dumps(dict(turn=turn, **result)), flush=True)
    return result


if __name__ == "__main__":
    if sys.argv[1:2] == ["child"]:
        _, _, source, case, count = sys.argv
        sys.path.insert(0, source)
        with TemporaryDirectory() as path:
            print(json.dumps(asyncio.run(replay(case, Path(path), int(count)))))
    elif sys.argv[1:] in ([], ["--smoke"]):
        suite(bool(sys.argv[1:]))
    else:
        raise SystemExit("expected --smoke or no arguments")
