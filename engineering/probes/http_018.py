"""Disposable HTTP/1.1 recording peer. Run with optional case names."""
import argparse
import asyncio as aio
import gzip
import os
import platform
import socket
import struct
import tracemalloc
from importlib.metadata import version

import httpcore
import httpx

OK = b"HTTP/1.1 200 OK\r\n"
EMPTY = OK + b"Content-Length: 0\r\n\r\n"
CHUNK = b"Transfer-Encoding: chunked\r\n"
ZIP = gzip.compress(bytes(1024 * 1024))
FIXED = {
    "info": b"HTTP/1.1 103 Early Hints\r\n\r\n" + EMPTY,
    "empty": b"HTTP/1.1 204 No Content\r\n\r\n",
    "duplicate": OK + b"Content-Length: 0\r\n" + EMPTY[len(OK):],
    "conflict": OK + b"Content-Length: 1\r\n" + EMPTY[len(OK):],
    "bad": OK + b"Content-Length: -1\r\n\r\n",
    "chunk": OK + CHUNK + b"\r\n1\r\na\r\n0\r\nX: end\r\n\r\n",
    "both": OK + CHUNK + b"Content-Length: 5\r\n\r\n0\r\n\r\n",
    "short": OK + b"Content-Length: 2\r\n\r\nx",
    "eof": OK + b"\r\nx",
    "extra": EMPTY + b"junk",
    "surplus": EMPTY + b"HTTP/1.1 403 Unexpected\r\nContent-Length: 0\r\n\r\n",
    "upgrade": b"HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: x\r\n\r\n",
    "large": OK + b"X: " + b"a"*110000 + b"\r\n" + EMPTY[len(OK):],
    "many": OK + b"X: a\r\n"*2000 + EMPTY[len(OK):],
    "gzip": OK + b"Content-Encoding: gzip\r\nContent-Length: %d\r\n\r\n"%len(ZIP) + ZIP,
    "cap": OK + CHUNK + b"\r\n2000\r\n" + bytes(8192) + b"\r\n0\r\n\r\n",
}
UPLOAD = ("stall", "mid-fin", "mid-reset")
CASES = list(FIXED) + list(UPLOAD) + """
fragment drip deadline cancel loss reset warm-loss stale-fin stale-reset
race-fin race-reset fresh expire retire origin pool simultaneous natural queued connect read churn split direct
""".split()


def client(kind, case):
    limits = dict(max_connections=1, max_keepalive_connections=int(case != "fresh"),
                  keepalive_expiry=.02 if case == "expire" else 5)
    if kind == "core":
        return httpcore.AsyncConnectionPool(retries=0, **limits)
    transport = httpx.AsyncHTTPTransport(trust_env=False, retries=0,
                                         limits=httpx.Limits(**limits))
    return httpx.AsyncClient(transport=transport, trust_env=False, follow_redirects=False)


async def trial(kind, case, method, args):
    loop = aio.get_running_loop()
    records, tasks, trace = [], set(), []
    arrived = aio.Event()
    closed = aio.Event()
    connections = 0

    async def peer(reader, writer):
        nonlocal connections
        tasks.add(aio.current_task())
        connections += 1
        ident = connections
        try:
            while True:
                head = await reader.readuntil(b"\r\n\r\n")
                verb, path, _ = head.split(b" ", 2)
                key = path[1:].decode()
                size = next((int(h.split(b":")[1]) for h in head.lower().splitlines()
                             if h.startswith(b"content-length:")), 0)
                n = min(4096, size) if key in UPLOAD else size
                await reader.readexactly(n)
                index = len(records)
                records.append((ident, verb.decode(), key, n, size))
                if key == "stall":
                    await aio.sleep(1)
                    return
                if key in ("loss", "warm-loss", "reset", "mid-fin", "mid-reset"):
                    break
                if key in ("cancel", "drip", "deadline", "read", "hold"):
                    writer.write(OK + b"Content-Length: 5\r\n\r\na")
                    arrived.set()
                    for _ in range(4):
                        await aio.sleep(1 if key in ("read", "hold", "cancel") else args.step)
                        writer.write(b"a")
                        await writer.drain()
                elif key == "fragment":
                    for part in (b"HTTP/1.", b"1 200 OK\r\nContent-", b"Length: 0\r\n\r\n"):
                        writer.write(part)
                        await aio.sleep(.003)
                elif key == "split":
                    writer.write(FIXED["large"][:-50])
                    await aio.sleep(.03)
                    writer.write(FIXED["large"][-50:])
                else:
                    writer.write(FIXED.get(key, EMPTY))
                await writer.drain()
                if key in ("short", "eof") or key == "warm" and case.startswith(("race", "stale")):
                    if case.startswith("race"):
                        await aio.sleep(0)
                    break
            if key == "mid-fin":
                writer.write_eof()
                while part := await reader.read(65536):
                    n += len(part)
                    records[index] = (ident, verb.decode(), key, n, size)
            if case.endswith("reset"):
                writer.get_extra_info("socket").setsockopt(
                    socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        except (ConnectionError, aio.IncompleteReadError):
            pass
        finally:
            writer.close()
            closed.set()
            tasks.discard(aio.current_task())

    async def observe(name, info):
        trace.append((name, round(loop.time(), 6)))

    async def send(key, port, verb="GET"):
        body = bytes(args.upload) if key in UPLOAD else b""
        ext = {"trace": observe, "timeout": dict.fromkeys(("connect", "pool", "read", "write"), .1)}
        url = f"http://127.0.0.1:{port}/{key}"
        if key == "hold" and case == "pool":
            ext["timeout"]["read"] = .5
        start = loop.time()
        status, count = None, 0
        try:
            async with aio.timeout_at(start + (.09 if key == "deadline" else 2)):
                async with owner.stream(verb, url, content=body, extensions=ext) as response:
                    if kind != "httpx":
                        status, chunks = response.status, response.aiter_stream()
                    else:
                        status, chunks = response.status_code, response.aiter_raw()
                    async for chunk in chunks:
                        count += len(chunk)
                        if key == "cap" and count > 4096:
                            raise ValueError("body budget")
            outcome = "ok"
        except (Exception, aio.CancelledError) as exc:
            outcome = type(exc).__name__
            if args.verbose:
                print(repr(exc), repr(exc.__cause__))
        return status, count, outcome, round(1000*(loop.time()-start), 2)

    before = len(os.listdir("/proc/self/fd"))
    host = "127.0.0.1"
    async with await aio.start_server(peer, host, 0) as server, await aio.start_server(peer, host, 0) as other:
        port = server.sockets[0].getsockname()[1]
        owner = client(kind, case)
        if kind == "direct":
            owner = httpcore.AsyncHTTPConnection(httpcore.Origin(b"http", b"127.0.0.1", port))
        async with owner:
            if case in ("fresh", "expire", "origin", "retire", "warm-loss") or case.startswith(("race", "stale")):
                assert (await send("warm", port))[0] == 200
                if case == "expire" or case.startswith("stale"):
                    await aio.sleep(.04)
                if case in ("expire", "retire"):
                    if case == "retire":
                        await owner.aclose()
                        await aio.wait_for(closed.wait(), 1)
                    print(case, "peer closed before next", closed.is_set())
                if case == "origin":
                    port = other.sockets[0].getsockname()[1]
            trace.clear()
            if case == "direct":
                assert (await send("first", port))[0] == 200
                result = await send("wrong", other.sockets[0].getsockname()[1])
            elif case in ("pool", "simultaneous", "natural", "queued", "cancel"):
                first = aio.create_task(send("cancel" if case == "cancel" else "hold", port))
                await aio.wait_for(arrived.wait(), 1)
                if case == "cancel":
                    first.cancel()
                    result = await first
                else:
                    second = aio.create_task(send(case, port, method))
                    if case == "queued":
                        await aio.sleep(.01)
                        second.cancel()
                    result = await second
                    if case != "natural":
                        first.cancel()
                    print("holder", await first)
            elif case == "connect":
                with socket.socket() as listener, socket.socket() as filler:
                    listener.bind((host, 0))
                    listener.listen(0)
                    filler.settimeout(1)
                    filler.connect(listener.getsockname())
                    result = await send(case, listener.getsockname()[1], method)
            elif case == "churn":
                tracemalloc.start()
                baseline = tracemalloc.get_traced_memory()[0]
                for _ in range(args.repeat):
                    trace.clear()
                    result = await send(case, port)
                    assert result[:3] == (200, 0, "ok")
                current, peak = tracemalloc.get_traced_memory()
                print("traced delta/peak", current-baseline, peak)
                tracemalloc.stop()
            elif case == "retire":
                async with client(kind, case) as owner:
                    result = await send(case, port)
                    check = await send("check", port)
            else:
                result = await send(case, port, method)
            events = trace.copy()
            if case != "retire":
                check = await send("check", port)
            close_start = loop.time()
        close_ms = round((loop.time()-close_start)*1000, 3)
        await aio.sleep(.01)  # let peer record even when a surplus reply won
        for task in list(tasks):
            task.cancel()
        await aio.gather(*tasks, return_exceptions=True)
    await aio.sleep(.01)
    if args.verbose:
        print(events)
    print(kind, case, method, result, "check", check, "peer", len(records), records[-4:],
          "fd", len(os.listdir("/proc/self/fd"))-before, "close ms", close_ms)


async def main(args):
    print(platform.platform(), platform.python_version(),
          {p: version(p) for p in ("httpx", "httpcore", "h11", "anyio", "certifi", "idna")}, len(ZIP))
    for case in args.cases or CASES:
        if case not in CASES:
            raise ValueError(case)
        methods = ["POST"] if case in UPLOAD else ["GET"]
        if case in ("loss", "reset", "warm-loss", "race-fin", "race-reset"):
            methods.append("POST")
        for method in methods:
            for kind in (("direct",) if case == "direct" else ("httpx", "core")):
                await trial(kind, case, method, args)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--step", type=float, default=.04)
    parser.add_argument("--upload", type=int, default=16 << 20)
    parser.add_argument("--repeat", type=int, default=100)
    parser.add_argument("--verbose", action="store_true")
    aio.run(main(parser.parse_args()))
