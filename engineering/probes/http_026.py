"""Non-interactive Linux loopback measurements for ordinary HTTP."""

import argparse
import asyncio
import json
import math
import os
import statistics
import time
from array import array
from pathlib import Path

import httpcore

from clonker.net.http import Session
from engineering.probes.http_019 import HOST, OK


def check(condition, evidence):
    if not condition:
        raise AssertionError(evidence)


def snapshot():
    status = Path("/proc/self/status").read_text()
    rss = int(status.split("VmRSS:")[1].split()[0])
    return dict(rss_kib=rss, fds=len(os.listdir("/proc/self/fd")),
                other_tasks=len(asyncio.all_tasks()) - 1)


def summary(samples):
    if not samples:
        return dict(n=0)
    values = sorted(samples)
    return dict(n=len(values), median=statistics.median(values),
                p95=values[math.ceil(.95 * len(values)) - 1], maximum=values[-1])


class Peer:
    """Check unique zero-body POSTs in order, including stalled requests."""

    def __init__(self):
        self.connections = self.requests = 0
        self.expected = None
        self.arrived = asyncio.Event()
        self.errors = []
        self.handlers = set()

    async def handle(self, reader, writer):
        self.connections += 1
        serial = self.connections
        self.handlers.add(asyncio.current_task())
        try:
            while True:
                head = await reader.readuntil(b"\r\n\r\n")
                self.requests += 1
                line = head.splitlines()[0]
                check((serial, line) == self.expected, (serial, line, self.expected))
                self.expected = None
                self.arrived.set()
                if line.startswith(b"POST /ok/"):
                    writer.write(OK)
                    await writer.drain()
        except asyncio.IncompleteReadError as exc:
            if exc.partial:
                self.errors.append("partial request")
        except Exception as exc:
            self.errors.append(repr(exc))
        finally:
            writer.close()
            self.handlers.remove(asyncio.current_task())


async def exercise(mode, count, peer, session):
    success, timeout, cancel, retirement = (array("d") for _ in range(4))
    reused = generation = sent = 0
    during = {}
    sequence = ("timeout", "ok", "cancel", "ok") if mode == "recovery" else ("ok",)
    fresh = True
    for i in range(1, count + 1):
        for kind in sequence:
            sent += 1
            generation += int(fresh)
            path = f"/{kind}/{sent}".encode()
            peer.expected = generation, b"POST " + path + b" HTTP/1.1"
            peer.arrived.clear()
            start = time.monotonic()
            request = session.request("POST", path)
            if kind == "ok":
                response = await request
                success.append(1000 * (time.monotonic() - start))
                check((response.status, response.body) == (200, b""), response.status)
            elif kind == "timeout":
                try:
                    await request
                except httpcore.ReadTimeout:
                    timeout.append(1000 * (time.monotonic() - start))
                else:
                    raise AssertionError("expected read timeout")
            else:
                task = asyncio.create_task(request)
                await asyncio.wait_for(peer.arrived.wait(), 3)
                start = time.monotonic()
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    cancel.append(1000 * (time.monotonic() - start))
                else:
                    raise AssertionError("expected cancellation")

            op = session.last
            check(peer.requests == sent and not peer.errors, (sent, peer.requests, peer.errors))
            check(op.generation == generation and op.reused == (not fresh), op)
            reused += int(op.reused)
            fresh = mode == "one-shot" or kind != "ok"
            if fresh:
                check(op.cleanup == "closed" and not session.recovery_required, op)
                retirement.append(op.cleanup_elapsed * 1000)
        if i in (1, max(1, count // 2), count):
            during[i] = snapshot()
    await session.aclose()
    if not fresh:
        check(session.last.cleanup == "closed", session.last)
        retirement.append(session.last.cleanup_elapsed * 1000)
    return dict(sent=sent, generations=generation, reused=reused, during=during), {
        "success_ms": success, "timeout_ms": timeout, "cancel_ms": cancel,
        "retirement_ms": retirement,
    }


async def phase(mode, args):
    before = snapshot()
    loop = asyncio.get_running_loop()
    lag = array("d")

    def tick(due):
        nonlocal timer
        now = loop.time()
        lag.append(max(0, now - due) * 1000)
        timer = loop.call_at(now + .01, tick, now + .01)

    result, samples = {}, {}
    if mode != "idle":
        peer = Peer()
        server = await asyncio.start_server(peer.handle, HOST, 0)
        session = Session(server.sockets[0].getsockname(), persistent=mode != "one-shot")
    timer = loop.call_later(.01, tick, loop.time() + .01)
    start, cpu = loop.time(), time.process_time()
    try:
        if mode == "idle":
            await asyncio.sleep(args.idle)
        else:
            async with server:
                count = args.cycles if mode == "recovery" else args.count
                try:
                    result, samples = await exercise(mode, count, peer, session)
                finally:
                    await session.aclose()
                async with asyncio.timeout(5):
                    while peer.handlers:
                        await asyncio.sleep(.001)
            result.update(peer_requests=peer.requests, connections=peer.connections)
            check(not peer.errors and peer.requests == result["sent"]
                  and peer.connections == result["generations"], (result, peer.errors))
    finally:
        timer.cancel()
    wall, cpu = loop.time() - start, time.process_time() - cpu
    after = snapshot()
    print(json.dumps(dict(mode=mode, wall_s=wall, cpu_s=cpu, cpu_pct=100 * cpu / wall,
                          before=before, after=after, lag_ms=summary(lag), **result,
                          **{k: summary(v) for k, v in samples.items()})), flush=True)
    check(after["other_tasks"] == 0, after)


async def main(args):
    for mode in ("one-shot", "persistent", "recovery", "idle"):
        await phase(mode, args)
    print("PASS loopback checks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=25, help="successes per mode")
    parser.add_argument("--cycles", type=int, default=1, help="timeout and cancel pairs")
    parser.add_argument("--idle", type=float, default=2, help="idle seconds after cleanup")
    options = parser.parse_args()
    if min(options.count, options.cycles) < 1 or not 0 < options.idle < math.inf:
        parser.error("use positive finite settings")
    asyncio.run(main(options))
