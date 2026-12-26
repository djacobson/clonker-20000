"""Loopback only. One fresh interpreter per trial. PYTHONPATH=. python ... A mixed"""
import argparse
import asyncio as aio
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
import json
import math
import multiprocessing as mp
import os
import resource
import select
import socket
import threading
from time import monotonic as now, process_time, sleep
import tracemalloc

from http_019 import HOST, OK, Session, owner

# Absolute offsets in ms. A switch selects a room. Page requests are synthetic
# handler invocations. A separate lane represents a second HTTP device.
CASES = {
    "normal": [(30, "button"), (60, "switch"), (80, "button")],
    "burst": [(i*2, "encoder") for i in range(70)],
    "slow": [(10, "slow"), (15, "button"), (20, "tcp"), (25, "http")],
    "recipe": [(5, "recipe"), (20, "button"), (30, "tcp")],
    "config": [(i*5, "page") for i in range(20)],
    "oled": [(40, "display")],
    "storage": [(55, "save"), (105, "export")],
    "room": [(10, "slow"), (20, "switch"), (30, "http")],
    "replace": [(10, "slow"), (25, "publish"), (35, "http")],
    "cancel": [(5, "down"), (15, "http"), (25, "switch"), (30, "cancel"),
               (35, "publish"), (90, "button")],
    "shutdown": [(10, "slow"), (20, "http"), (30, "stop")],
}
CASES["mixed"] = sum((CASES[k] for k in ("burst", "config", "oled", "storage", "cancel", "recipe")), [])
CASES["mixed"] += [(150, "slow"), (160, "button"), (170, "publish"), (175, "http")]
CASES["gil"] = CASES["burst"] + [(40, "cpu")]


def fixture(pipe, events, delay):
    log = []
    connections = 0

    async def serve(reader, writer):
        nonlocal connections
        connections += 1
        number = connections
        try:
            while True:
                data = await reader.readuntil(b"\r\n\r\n")
                key = data.split()[1].decode()[1:]
                log.append((number, key, now()))
                if key.startswith(("slow-", "down-")):
                    await aio.sleep(delay)
                writer.write(OK if data.startswith(b"GET") else b"!")
                await writer.drain()
        except (aio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    async def run():
        server = await aio.start_server(serve, HOST, 0)
        pipe.send(server.sockets[0].getsockname()[1])
        start = pipe.recv()
        for i, (ms, kind) in enumerate(events):
            due = start + ms/1000
            await aio.sleep(max(0, due-now()))
            pipe.send((i, kind, due, now()))
        while not pipe.poll():
            await aio.sleep(.002)
        pipe.recv()
        pipe.send(log)

    aio.run(run())


def turn(s, port, msg, end):
    """One public Session turn. Only the fixture's fixed replies are legal."""
    if not s.endpoint:
        s.begin((HOST, port), end)
    if s.connected and msg:
        s.start_write(msg, end)
        msg = None
    return msg, s.service()


class Network:
    def __init__(self, model, port):
        self.model, self.port = model, port
        self.sessions = defaultdict(Session)
        self.clients, self.jobs, self.sockets = {}, {}, {}
        self.workers = {}
        if model == "B":
            self.loop = aio.new_event_loop()
            self.thread = threading.Thread(target=self.loop.run_forever)
            self.thread.start()

    async def exchange(self, lane, key, msg):
        start = now()
        async with aio.timeout(2):
            if lane == "tcp":
                self.idling = False
                if self.model == "B" and not hasattr(self, "maintenance"):
                    self.maintenance = aio.create_task(self.idle())
                s = self.sessions[lane]
                while True:
                    msg, data = turn(s, self.port, msg, start+2)
                    if data:
                        assert data == b"!"
                        self.idling = True
                        break
                    await aio.sleep(.001)
            else:
                if lane not in self.clients:
                    self.clients[lane] = owner("direct", self.port)
                response = await self.clients[lane].request("GET", f"http://{HOST}:{self.port}/{key}")
                assert response.status == 200
        return start, now()

    def blocking(self, lane, msg):
        start = now()
        if lane not in self.sockets:
            self.sockets[lane] = socket.create_connection((HOST, self.port), 2)
        sock = self.sockets[lane]
        sock.sendall(msg)
        expect = b"!" if lane == "tcp" else OK
        assert sock.recv(len(expect), socket.MSG_WAITALL) == expect
        return start, now()

    def start(self, lane, key):
        verb = "TCP" if lane == "tcp" else "GET"
        msg = f"{verb} /{key} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode()
        if self.model == "C":
            job = [now(), msg, b""]
        elif self.model == "D":
            if lane not in self.workers:
                self.workers[lane] = ThreadPoolExecutor(1)
            job = self.workers[lane].submit(self.blocking, lane, msg)
        else:
            coro = self.exchange(lane, key, msg)
            job = (aio.run_coroutine_threadsafe(coro, self.loop) if self.model == "B"
                   else aio.create_task(coro))
        self.jobs[lane] = job

    def result(self, lane):
        job = self.jobs[lane]
        if self.model == "C":
            start, msg, buf = job
            assert now() < start+2
            job[1], data = turn(self.sessions[lane], self.port, msg, start+2)
            job[2] = buf + (data or b"")
            if job[2] != (b"!" if lane == "tcp" else OK):
                return
            result = start, now()
        else:
            if not job.done():
                return
            result = job.result()
        del self.jobs[lane]
        return result

    async def idle(self):
        while True:
            await aio.sleep(.01)
            if self.idling:
                assert not self.sessions["tcp"].service()

    async def close(self):
        if hasattr(self, "maintenance"):
            self.maintenance.cancel()
            await aio.gather(self.maintenance, return_exceptions=True)
            if not self.maintenance.cancelled():
                self.maintenance.result()
        for client in self.clients.values():
            await client.aclose()
        for s in self.sessions.values():
            s.retire()

    def finish(self):
        if self.model == "B":
            aio.run_coroutine_threadsafe(self.close(), self.loop).result(3)
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join()
            self.loop.close()
        for worker in self.workers.values():
            worker.shutdown()
        for sock in self.sockets.values():
            sock.close()


def hardware(kind, duration, stamp, snapshot):
    if kind == "export":
        json.dumps(snapshot)
    if kind == "cpu":
        end = now()+duration
        while now() < end:
            pass
    else:
        sleep(duration)
    return kind, stamp, now()


def workload(args, pipe, net, count, stats, counts):
    pending, history = deque(), deque(maxlen=64)
    active, tasks, sent = {}, {}, []
    pool = ThreadPoolExecutor(1)
    room = revision = 0
    obligation = display = stopping = None
    seen = []
    cancelled = set()
    start = now()+.02
    pipe.send(start)
    tick = start
    while True:
        t = now()
        assert t < start+5
        if t >= tick:
            stats["late"].append(t-tick)
            tick += (1+int((t-tick)/.005))*.005
        for lane in list(active):
            result = net.result(lane)
            if not result:
                continue
            began, done = result
            kind, i, target, gen, admitted, due, submitted = active.pop(lane)
            stats["start"].append(began-admitted)
            stats["handoff"].append(began-submitted)
            stats["notify"].append(now()-done)
            stats["network"].append(done-began)
            history.append((kind, i, target, gen, done))
            if gen != revision:
                counts["stale"] += 1
            if kind == "recipe" and not stopping and i not in cancelled:
                pending.append(("step", i, target, gen, now(), now()+.05))
            if kind == "up":
                stats["release"].append(now()-admitted)
                obligation = None
        if args.model in ("A", "C") and "tcp" not in active:
            s = net.sessions["tcp"]
            if s.connected:
                assert not s.service()
                counts["idleTurns"] += 1
        if args.model == "D" and "tcp" not in active and "tcp" in net.sockets:
            assert not select.select([net.sockets["tcp"]], [], [], 0)[0]
            counts["idleTurns"] += 1
        while pipe.poll():
            i, kind, due, stamp = pipe.recv()
            seen.append(i)
            stats["source"].append(stamp-due)
            stats["input"].append(now()-stamp)
            history.append((kind, i, room, revision, now()))
            if kind == "switch":
                room ^= 1
            elif kind == "publish":
                revision += 1
            elif kind in ("cancel", "stop"):
                counts["cancelled"] += len(pending)
                pending.clear()
                cancelled.update(v[1] for v in active.values())
                if obligation:
                    obligation = (*obligation[:4], now(), now())
                if kind == "stop":
                    stopping = now()
                    counts["draining"] = len(active)
            elif kind in ("save", "export", "cpu", "page"):
                duration = .0003 if kind == "page" else args.block
                snap = tuple(history) if kind == "export" else ()
                if args.offload and kind != "page":
                    if len(tasks) < 4:
                        tasks[i] = pool.submit(hardware, kind, duration, stamp, snap)
                    else:
                        counts["ioDropped"] += 1
                else:
                    hardware(kind, duration, stamp, snap)
            else:
                if display:
                    counts["overwritten"] += 1
                slow = kind == "display" or (display and display[1] == args.block)
                display = (stamp, args.block if slow else .0004)
                if kind != "display":
                    if len(pending)+len(active) >= args.capacity:
                        counts["dropped"] += 1
                    else:
                        pending.append((kind, i, room, revision, now(), now()))
        for key, task in list(tasks.items()):
            if task.done():
                kind, stamp, end = task.result()
                if kind == "display":
                    stats["oled"].append(end-stamp)
                del tasks[key]
        if display and "display" not in tasks:
            stamp, duration = display
            if now()-stamp > .2:
                counts["expired"] += 1
            elif args.offload and len(tasks) < 4:
                tasks["display"] = pool.submit(hardware, "display", duration, stamp, ())
            elif not args.offload:
                stats["oled"].append(hardware("display", duration, stamp, ())[2]-stamp)
            else:
                yield
                continue
            display = None
        stats["depth"].append(len(pending))
        ready = [obligation] if obligation and obligation[-1] <= now() else []
        for item in ready + list(pending):
            kind, i, target, gen, admitted, due = item
            lane = ("tcp" if kind in ("tcp", "encoder", "step") else
                    "fast" if kind == "button" else "http")
            if lane in active or due > now():
                continue
            if kind != "up":
                pending.remove(item)
            if kind == "down":
                obligation = ("up", i, target, gen, now(), now()+.1)
            if kind == "step":
                stats["overshoot"].append(now()-due)
            key = f"{kind}-{i}-{target}-{gen}"
            sent.append((lane, key))
            active[lane] = (*item, now())
            net.start(lane, key)
        if not stopping and len(seen) == count and now() > start+.32 and not pending and not active and not obligation:
            stopping = now()
        if stopping and not active and not tasks and not obligation and not display:
            break
        counts["threads"] = max(counts["threads"], threading.active_count())
        counts["fds"] = max(counts["fds"], len(os.listdir("/proc/self/fd")))
        stats["turn"].append(now()-t)
        yield
    pool.shutdown()
    counts["inputErrors"] = sum(a != b for a,b in enumerate(seen)) + abs(count-len(seen))
    return sent, stopping


async def drive(net, trial, interval):
    while True:
        try:
            next(trial)
        except StopIteration as finished:
            await net.close()
            return finished.value
        await aio.sleep(interval)


def summary(samples, scale=1000):
    values = sorted(samples)
    return [len(values)] + [round(scale*values[math.ceil(len(values)*q)-1], 3)
                            for q in (.5, .95, .99, 1)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=list("ABCD"))
    parser.add_argument("case", choices=CASES)
    parser.add_argument("--offload", action="store_true")
    parser.add_argument("--block", type=float, default=.04)
    parser.add_argument("--delay", type=float, default=.08)
    parser.add_argument("--tick", type=float, default=.001)
    parser.add_argument("--capacity", type=int, default=64)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    events = sorted(CASES[args.case])
    if args.case in ("oled", "storage", "config"):
        events = sorted(events + [(i, "button") for i in range(5, 180, 10)])
    pipe, child = mp.Pipe()
    peer = mp.Process(target=fixture, args=(child, events, args.delay), daemon=True)
    peer.start()
    child.close()
    port = pipe.recv()
    stats, counts = defaultdict(list), Counter()
    if args.trace:
        tracemalloc.start()
    cpu = process_time()
    net = Network(args.model, port)
    trial = workload(args, pipe, net, len(events), stats, counts)
    if args.model == "A":
        sent, stopping = aio.run(drive(net, trial, args.tick))
    else:
        while True:
            try:
                next(trial)
            except StopIteration as finished:
                sent, stopping = finished.value
                break
            sleep(args.tick)
        if args.model == "C":
            aio.run(net.close())
    net.finish()
    counts.update(shutdown=round((now()-stopping)*1000, 3), cpu=round((process_time()-cpu)*1000, 2),
                  rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  peak=tracemalloc.get_traced_memory()[1]//1024)
    pipe.send(None)
    log = pipe.recv()
    peer.join(2)
    assert peer.exitcode == 0
    expected = [key for _, key in sent]
    actual = [key for _, key, _ in log]
    counts.update(connections=len({n for n, _, _ in log}), arrivals=len(log),
                  missing=sum((Counter(expected)-Counter(actual)).values()),
                  duplicates=len(actual)-len(set(actual)))
    for lane in ("fast", "http", "tcp"):
        keys = [key for l, key in sent if l == lane]
        counts["order"] += keys != [key for key in actual if key in keys]
    for n, key, stamp in log:
        if key.startswith("slow-"):
            counts["independent"] += sum(k.startswith(("tcp-", "button-")) and
                                         stamp < at < stamp+args.delay for _, k, at in log)
        if key.startswith("down-"):
            assert "up-"+key[5:] in actual
    labels = [key.split("-")[0] for key in actual]
    if args.case == "recipe" and not counts["dropped"]:
        assert labels.index("recipe") < labels.index("step")
    if args.case in ("room", "replace") and not counts["dropped"]:
        assert actual[0].endswith("-0-0")
        assert actual[-1].endswith("-1-0" if args.case == "room" else "-0-1")
    if args.verbose:
        print(log)
    print(json.dumps(dict(counts, **{k: summary(v, 1 if k == "depth" else 1000)
                                     for k,v in stats.items()})))
    assert not any(counts[k] for k in ("inputErrors", "missing", "duplicates", "order"))


if __name__ == "__main__":
    main()
