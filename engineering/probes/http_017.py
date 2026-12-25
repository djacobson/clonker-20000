"""Exploratory Linux loopback only. Run with --help for case selection."""

import argparse
import asyncio
import os
import platform
from importlib.metadata import version
from time import monotonic

import aiohttp
import httpx

CASES = "lost post warm stale partial malformed drip deadline cancel redirect pipeline".split()
OK = b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\n"


async def probe(case, library):
    seen, events, peers = [], [], set()
    started = asyncio.Event()
    connections = 0

    async def peer(reader, writer):
        nonlocal connections
        connections += 1
        number = connections
        peers.add(asyncio.current_task())
        try:
            while True:
                request = await reader.readuntil(b"\r\n\r\n")
                method, path, _ = request.split(b"\r\n", 1)[0].decode().split()
                seen.append((number, method, path))
                if path == "/warm" and case == "stale":
                    writer.write(OK + b"warm")
                    return
                if path == "/act":
                    if case in ("lost", "post", "warm"):
                        return
                    if case == "redirect":
                        writer.write(b"HTTP/1.1 307 Temporary Redirect\r\nLocation: /again\r\nContent-Length: 0\r\n\r\n")
                        continue
                    if case == "malformed":
                        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: x\r\n\r\n")
                        return
                    if case in ("partial", "cancel", "drip", "deadline"):
                        writer.write(OK + b"a")
                        started.set()
                        if case == "partial":
                            return
                        for byte in (b"b", b"c", b"d"):
                            await asyncio.sleep(.05)
                            writer.write(byte)
                        continue
                if case == "pipeline":
                    if path == "/one":
                        continue  # Withhold both responses until both requests arrive.
                    writer.write(OK + b"one!" + OK + b"tw")
                    return
                writer.write(OK + b"done")
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
            peers.discard(asyncio.current_task())

    server = await asyncio.start_server(peer, "127.0.0.1", 0)
    host, port = server.sockets[0].getsockname()
    url = f"http://{host}:{port}"

    async def trace(name, info):
        events.append(name)

    async def signal(session, context, params):
        events.append(type(params).__name__)

    async with server:
        if case == "pipeline":
            reader, writer = await asyncio.open_connection(host, port)
            try:
                for path in ("one", "two"):
                    writer.write(f"GET /{path} HTTP/1.1\r\nHost: {host}:{port}\r\n\r\n".encode())
                await writer.drain()
                for _ in range(2):
                    if await reader.readuntil(b"\r\n\r\n") != OK:
                        raise ValueError("unexpected fixture headers")
                    print(await reader.readexactly(4))
            except asyncio.IncompleteReadError as error:
                print("incomplete", error.partial)
            finally:
                writer.close()
                await writer.wait_closed()
            print(seen)
            return

        if library == "httpx":
            client = httpx.AsyncClient(trust_env=False, follow_redirects=False,
                                       limits=httpx.Limits(max_connections=1),
                                       timeout=httpx.Timeout(1, read=.1))

            async def request(path):
                response = await client.request(method, url + path, extensions={"trace": trace})
                return response.status_code, response.content
        else:
            config = aiohttp.TraceConfig()
            for hook in (config.on_connection_create_start, config.on_connection_reuseconn,
                         config.on_request_headers_sent, config.on_request_exception):
                hook.append(signal)
            client = aiohttp.ClientSession(connector=aiohttp.TCPConnector(limit=1),
                                           timeout=aiohttp.ClientTimeout(total=1, sock_read=.1),
                                           trace_configs=[config])

            async def request(path):
                async with client.request(method, url + path, allow_redirects=False) as response:
                    return response.status, await response.read()

        async with client:
            method = "POST" if case == "post" else "GET"
            if case in ("warm", "stale"):
                await request("/warm")
                await asyncio.sleep(.03)
            start = monotonic()
            try:
                async with asyncio.timeout_at(start + (.085 if case == "deadline" else 2)):
                    if case == "cancel":
                        async with asyncio.TaskGroup() as group:
                            task = group.create_task(request("/act"))
                            await started.wait()
                            await asyncio.sleep(.01)
                            task.cancel()
                            await task
                    else:
                        print(await request("/act"), end=" ")
            except (httpx.HTTPError, aiohttp.ClientError, TimeoutError, asyncio.CancelledError) as error:
                if isinstance(error, asyncio.CancelledError) and asyncio.current_task().cancelling():
                    raise
                print(type(error).__name__, str(error)[:80], end=" ")
            elapsed = round(1000 * (monotonic() - start))
            print(elapsed, "ms", await request("/check"), seen)
            print(*events)
    if peers:
        await asyncio.gather(*peers)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", choices=["all", *CASES], default="all", nargs="?")
    args = parser.parse_args()
    print(platform.python_version(), {p: version(p) for p in ("aiohttp", "httpx", "httpcore", "h11")})
    for case in CASES if args.case == "all" else [args.case]:
        for library in ["streams"] if case == "pipeline" else ["httpx", "aiohttp"]:
            before = len(os.listdir("/proc/self/fd"))
            print(case, library, end=" ")
            await asyncio.wait_for(probe(case, library), 5)
            await asyncio.sleep(.02)
            print("fd delta", len(os.listdir("/proc/self/fd")) - before)


if __name__ == "__main__":
    asyncio.run(main())
