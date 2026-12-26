"""One endpoint, one admitted operation, one retained retirement. Loopback only."""
import argparse
import asyncio as aio
from collections import deque
import multiprocessing as mp
import os
from pathlib import Path
import tempfile
import threading
from time import monotonic

import httpcore as core

from http_019 import HOST, owner, peer, request

CASES = ("normal", "headers", "body", "response-close", "retire", "delay", "stall")


async def trial(port, kind, case, evidence):
    phase = aio.Event()
    gate = aio.Event()
    closing = aio.Event()
    interrupted = []
    key = case if case in ("body", "headers") else "normal"
    state = "busy"

    async def trace(name, info):
        if case == "response-close" and name == "http11.response_closed.started":
            phase.set()
            await gate.wait()  # injected pause at real trace boundary

    async def send():
        async with client.stream("GET", f"http://{HOST}:{port}/{key}",
                                 extensions={"trace": trace}) as response:
            async for chunk in response.aiter_stream():
                if chunk:
                    phase.set()
            return response.status

    async def inject():
        closing.set()
        if case in ("stall", "delay", "retire"):
            while not gate.is_set():
                try:
                    await gate.wait()  # synthetic fault inside owner close, before stream close
                except aio.CancelledError:
                    interrupted.append("close")

    class Stream(core.AsyncNetworkStream):
        def __init__(self, stream):
            self.read = stream.read
            self.write = stream.write
            self.get_extra_info = stream.get_extra_info
            self.stream = stream

        async def aclose(self):
            await inject()
            await self.stream.aclose()

    class Backend(core.AnyIOBackend):
        async def connect_tcp(self, *args, **kwargs):
            return Stream(await super().connect_tcp(*args, **kwargs))

    fault = case in ("stall", "delay", "retire")
    if not fault:
        client = owner(kind, port)
    elif kind == "pool":
        client = core.AsyncConnectionPool(max_connections=1, retries=0, network_backend=Backend())
    else:
        origin = core.Origin(b"http", HOST.encode(), port)
        client = core.AsyncHTTPConnection(origin, retries=0, network_backend=Backend())

    async def retire():
        assert writer.done()
        if not fault:
            closing.set()
        await client.aclose()

    async def supervise():
        await aio.shield(cleanup)

    async def admit():
        if state != "ready":
            return "blocked"
        fresh = owner(kind, port)
        try:
            return (await request(fresh, port, "next"))[0]
        finally:
            await fresh.aclose()

    writer = aio.create_task(send())
    if case == "headers":
        await aio.sleep(.015)
    elif case in ("body", "response-close"):
        await aio.wait_for(phase.wait(), 1)
    start = monotonic()
    if case in ("headers", "body", "response-close"):
        state = "suspect"
        writer.cancel()
        writer.cancel()
    try:
        primary = await writer
    except aio.CancelledError:
        primary = "uncertain"
    assert primary == ("uncertain" if state == "suspect" else 200)
    stopped = monotonic()
    state = "retiring"
    cleanup = aio.create_task(retire())
    supervisor = aio.create_task(supervise())
    await aio.wait_for(closing.wait(), 1)
    assert await admit() == "blocked"
    if case in ("retire", "stall", "delay"):
        await aio.sleep(0)
        supervisor.cancel()
        await aio.gather(supervisor, return_exceptions=True)
        assert supervisor.cancelled() and not cleanup.done()
        if case == "delay":
            aio.get_running_loop().call_later(.005, gate.set)
        if case == "retire":
            for _ in range(2):
                cleanup.cancel()
                await aio.sleep(0)
            assert len(interrupted) == 2
            gate.set()
        _, pending = await aio.wait({cleanup}, timeout=.02)
        if pending:
            assert await admit() == "blocked"
            gate.set()  # fixture releases stall after shutdown observation
    else:
        await supervisor
        pending = set()
    await cleanup
    end = monotonic()
    state = "ready"
    assert await admit() == 200
    evidence.append((case, primary, bool(pending), len(interrupted)))
    print(kind, *evidence[-1], round(1000*(stopped-start), 3), round(1000*(end-stopped), 3))
    return [key, "next"]


async def suite(port, repeat):
    evidence = deque(maxlen=8)
    expected = []
    for kind in ("direct", "pool"):
        for _ in range(repeat):
            for case in CASES:
                expected.extend(await trial(port, kind, case, evidence))
        print(kind, "fds", len(os.listdir("/proc/self/fd")), "history", len(evidence))
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("A", "B"))
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"arrivals"
        parent, child = mp.Pipe()
        proc = mp.Process(target=peer, args=(child, path), daemon=True)
        proc.start()
        child.close()
        port = parent.recv()[0]
        try:
            if args.model == "A":
                expected = aio.run(suite(port, args.repeat))
            else:
                loop = aio.new_event_loop()
                thread = threading.Thread(target=loop.run_forever)
                thread.start()
                try:
                    expected = aio.run_coroutine_threadsafe(suite(port, args.repeat), loop).result(30)
                finally:
                    loop.call_soon_threadsafe(loop.stop)
                    thread.join()
                    loop.close()
            arrivals = [line.split() for line in path.read_text().splitlines()]
            assert [key for _, key in arrivals] == expected
            assert len(set(n for n, _ in arrivals)) == len(expected)
            print("verified", len(expected))
        finally:
            proc.terminate()
            proc.join()


if __name__ == "__main__":
    main()
