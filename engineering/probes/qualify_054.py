"""Linux loopback diagnostics. Run one experiment per process with assertions."""

import argparse
import asyncio
import gc
import os
import platform
import socket
import ssl
import time
from collections import Counter, defaultdict
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from websockets.asyncio.client import ClientConnection, connect
from websockets.asyncio.server import serve

from . import qualify_053 as matrix
from .peer_053 import HOST, identities


def system():
    with open("/proc/meminfo") as source:
        return {k: int(v.split()[0]) for k, v in (line.split(":") for line in source)
                if k in ("MemAvailable", "SwapFree", "SwapTotal")}


def checkpoint(label):
    owners = matrix.resources()
    states = Counter(line.split()[3] for line in
                     Path("/proc/net/tcp").read_text().splitlines()[1:])
    print(label, owners, "system_KiB", system(), "host_TCP4", states, gc.get_stats())
    return owners[:3]


def report(samples):
    for name, values in samples.items():
        values.sort()
        n = len(values)
        print(name, n, "ms", {
            key: round(1000 * values[int((n - 1) * q)], 3)
            for key, q, minimum in (("median", .5, 1), ("p95", .95, 20),
                                    ("p99", .99, 100), ("max", 1, 1))
            if n >= minimum
        })


class Monitor:
    """Keep only the current tick's phase history and aggregate costs."""

    def __init__(self, light):
        self.active = {}
        self.seen = set()
        self.light = light
        self.sample_cost = self.gc_time = self.total_cost = 0
        self.gc_start = self.start = time.monotonic()
        self.last = self.start
        self.cpu = time.thread_time()
        self.process = time.process_time()
        self.wait = self.runqueue()
        self.next_sample = self.start + 1
        self.collections = Counter()

    def runqueue(self):
        if not self.light:
            try:
                return int(Path("/proc/thread-self/schedstat").read_text().split()[1])
            except (OSError, IndexError):
                pass

    def collection(self, event, info):
        if event == "start":
            self.gc_start = time.monotonic()
        else:
            self.gc_time += time.monotonic() - self.gc_start
            self.collections[info["generation"]] += 1

    def mark(self, case, phase):
        task = asyncio.current_task()
        if phase:
            self.active[task] = (case, phase)
            self.seen.add((case, phase))
        else:
            del self.active[task]

    def tick(self, stage, gap):
        t = time.monotonic()
        cpu, wait = time.thread_time(), self.runqueue()
        if gap > .1:
            print("excursion", stage, "elapsed", t - self.start, "gap_ms", gap * 1000,
                  "phases", self.seen, "thread_ms", (cpu - self.cpu) * 1000,
                  "runqueue_ms", (wait - self.wait) / 1e6
                  if wait is not None and self.wait is not None else None,
                  "gc_ms", self.gc_time * 1000, self.collections,
                  "sampling_ms", self.sample_cost * 1000, system())
        self.seen = set(self.active.values())
        self.cpu, self.wait = cpu, wait
        self.gc_time = 0
        self.collections.clear()
        if t >= self.next_sample:
            process = time.process_time()
            print("sample", round(t - self.start, 3), "cpu_pct",
                  round(100 * (process - self.process) / (t - self.last), 2),
                  system(), matrix.resources(), gc.get_count())
            self.process, self.last = process, t
            self.next_sample = t + (5 if self.light else 1)
        self.sample_cost = time.monotonic() - t
        self.total_cost += self.sample_cost


async def rest(seconds, observer):
    samples = defaultdict(list)
    clock = asyncio.create_task(matrix.ticker(samples, {"case": "idle"}, observer))
    await asyncio.sleep(seconds)
    clock.cancel()
    try:
        await clock
    except asyncio.CancelledError:
        pass
    report(samples)


async def churn(scheme, roots, observer, quick):
    baseline = checkpoint("baseline")
    for block in range(1, 4):
        print("block", block)
        observer.light = False
        await matrix.run(scheme, 0, 2 if quick else 500, roots,
                         observer=observer, pairs_only=True)
        assert checkpoint("closed") == baseline
        observer.light = True
        await rest(1 if quick else 600, observer)
        assert checkpoint("drained") == baseline
    matrix.inspect_growth()
    assert checkpoint("diagnostic") == baseline


class TimedConnection(ClientConnection):
    async def ping(self, data=None):
        pong = await super().ping(data)
        self.heartbeats.put_nowait(pong)
        return pong

    async def handshake(self, *args, **kwargs):
        # websockets 16 calls this after asyncio transport/TLS setup.
        self.upgrade_start = time.monotonic()
        await super().handshake(*args, **kwargs)
        self.upgrade_end = time.monotonic()


@asynccontextmanager
async def opened(address, client, timings, label):
    raw = socket.socket()
    raw.setblocking(False)
    channel = None
    try:
        scheme = "wss" if client else "ws"
        options = dict(ssl=client, server_hostname=HOST, ssl_handshake_timeout=1,
                       ssl_shutdown_timeout=.4) if client else {}
        async with asyncio.timeout(2):
            start = time.monotonic()
            await asyncio.get_running_loop().sock_connect(raw, address)
            tcp = time.monotonic()
            channel = await connect(
                f"{scheme}://{HOST}:{address[1]}/", sock=raw, proxy=None,
                compression=None, ping_interval=None, max_size=8192, max_queue=4,
                write_limit=8192, open_timeout=None, close_timeout=.06,
                create_connection=TimedConnection, **options)
            ready = time.monotonic()
        timings[label + ".tcp"].append(tcp - start)
        timings[label + ".transport"].append(channel.upgrade_start - tcp)
        timings[label + ".upgrade"].append(channel.upgrade_end - channel.upgrade_start)
        timings[label + ".setup"].append(ready - start)
        yield channel, start
    finally:
        if channel:
            try:
                async with asyncio.timeout(.12):
                    await channel.close()
            except BaseException:
                channel.transport.abort()
                async with asyncio.timeout(1):
                    await channel.wait_closed()
                raise
        elif raw.fileno() >= 0:
            raw.close()


async def echo(channel):
    async for message in channel:
        await channel.send(message)


async def performance(scheme, roots, quick):
    timings = defaultdict(list)
    n = 100
    serial = 0

    async def exchange(connection, label, first=False):
        nonlocal serial
        channel, opened_at = connection
        serial += 1
        message = f"id={serial:06d}"
        async with asyncio.timeout(2):
            start = time.monotonic()
            await channel.send(message)
            sent = time.monotonic()
            response = await channel.recv()
            received = time.monotonic()
            assert response == message
        timings[label + ".local"].append(sent - start)
        timings[label + ".matched"].append(received - start)
        if first:
            timings[label + ".total"].append(received - opened_at)

    baseline = checkpoint("before")
    async with AsyncExitStack() as servers:
        endpoints = []
        for client, server, _ in roots:
            if scheme == "ws":
                client = server = None
            listener = await servers.enter_async_context(
                serve(echo, HOST, 0, ssl=server, ping_interval=None, compression=None))
            endpoints.append((listener.sockets[0].getsockname(), client, timings))
        for i in range(n + 1):
            label = "initial" if i == 0 else "cold"
            async with opened(*endpoints[0], label) as fresh:
                await exchange(fresh, label + ".first", True)

        async with opened(*endpoints[0], "control") as control:
            await exchange(control, "control.first", True)
            for _ in range(5 * n):
                await exchange(control, "warm")
            async with opened(*endpoints[1], "pointer") as pointer:
                await exchange(pointer, "pointer.first", True)
                for _ in range(n):
                    await exchange(control, "alternate.control")
                    await exchange(pointer, "alternate.pointer")
            report(timings)
            timings.clear()
            for heartbeat in (False, True):
                label = "ping_idle" if heartbeat else "silent_idle"
                print("begin", label)
                start = time.monotonic()
                interval = .1 if quick else 30
                if heartbeat:
                    # Enable the library scheduler only after the silent control.
                    channel = control[0]
                    channel.heartbeats = asyncio.Queue()
                    channel.ping_interval = interval
                    channel.ping_timeout = 2
                    channel.start_keepalive()
                    for _ in range(10):
                        async with asyncio.timeout(interval + 3):
                            pong = await channel.heartbeats.get()
                            timings["auto_pong"].append(await pong)
                else:
                    await asyncio.sleep(10 * interval)
                print(label, "seconds", time.monotonic() - start)
                await exchange(control, label)
            report(timings)
    assert checkpoint("after") == baseline


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("test", choices=("idle", "matrix", "churn", "performance"))
    parser.add_argument("scheme", choices=("tls", "ws", "wss"))
    parser.add_argument("--light", action="store_true")
    parser.add_argument("--quick", action="store_true")
    args = parser.parse_args()
    if not __debug__ or (args.test == "performance" and args.scheme == "tls"):
        parser.error("enable assertions and use WS or WSS for performance")
    roots = identities("A"), identities("B")
    print(args, os.getpid(), platform.platform(), platform.python_version(),
          ssl.OPENSSL_VERSION, ssl.VerifyFlags(roots[0][0].verify_flags).name)
    if args.test == "performance":
        await performance(args.scheme, roots, args.quick)
    else:
        observer = Monitor(args.light)
        gc.callbacks.append(observer.collection)
        try:
            if args.test == "idle":
                await rest(2 if args.quick else 600, observer)
            elif args.test == "churn":
                await churn(args.scheme, roots, observer, args.quick)
            else:
                n, pairs = (1, 1) if args.quick else (20, 100)
                await matrix.run(args.scheme, n, pairs, roots,
                                 light=args.light, observer=observer)
        finally:
            gc.callbacks.remove(observer.collection)
        print("tick observer seconds", observer.total_cost)
    print("COMPLETE", args)


if __name__ == "__main__":
    asyncio.run(main())
