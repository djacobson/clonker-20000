"""Linux loopback only. Temporarily fill our own accept queue to delay connects."""

import asyncio
import os
import socket
import sys
from contextlib import suppress
from unittest.mock import patch

import httpcore

from clonker.net.http import Limits, Session


async def run(case):
    loop = asyncio.get_running_loop()
    with socket.socket() as listener, socket.socket() as filler:
        listener.bind(("127.0.0.1", 0))
        endpoint = listener.getsockname()
        listener.listen(0)  # Linux normally queues exactly one completed connection here.
        listener.setblocking(False)
        filler.setblocking(False)
        await loop.sock_connect(filler, endpoint)
        requests = []

        async def serve():
            await asyncio.sleep(.35 if case != "outer" else 2.5)
            first, _ = await loop.sock_accept(listener)
            first.close()
            while True:
                peer, _ = await loop.sock_accept(listener)
                with peer:
                    if case == "native":
                        # Let accept finish before teardown. Cancelling a ready
                        # sock_accept can strand its result until cyclic GC.
                        assert await loop.sock_recv(peer, 1) == b""
                        return
                    data = b""
                    while b"\r\n\r\n" not in data:
                        part = await loop.sock_recv(peer, 4096)
                        if not part:
                            break
                        data += part
                    if data:
                        requests.append(data.splitlines()[0])
                        if case == "lost":
                            continue
                        await loop.sock_sendall(peer, b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n")

        attempts = []
        connect = loop.sock_connect

        async def observe(sock, address):
            attempts.append(round(loop.time() - start, 3))
            await connect(sock, address)

        server = asyncio.create_task(serve())
        limits = Limits(connect={"long": 1.5, "outer": 1.5}.get(case, .5))
        session = Session(endpoint, persistent=True, limits=limits)
        factory = httpcore.AsyncHTTPConnection

        def connection(*args, **kwargs):
            if case in ("retry", "lost", "outer"):
                kwargs["retries"] = 1
            return factory(*args, **kwargs)

        start = loop.time()
        try:
            with patch.object(loop, "sock_connect", observe), patch.object(
                    httpcore, "AsyncHTTPConnection", connection):
                if case == "native":
                    with socket.socket() as client:
                        client.setblocking(False)
                        await loop.sock_connect(client, endpoint)
                        result = "TCP_INFO total_retrans=%d" % int.from_bytes(
                            client.getsockopt(socket.IPPROTO_TCP, socket.TCP_INFO, 104)[100:104],
                            byteorder=sys.byteorder)
                    await server
                else:
                    task = asyncio.create_task(session.request("POST", b"/test"))
                    if case == "cancel":
                        loop.call_later(.1, task.cancel)
                    try:
                        result = (await task).status
                    except (Exception, asyncio.CancelledError) as exc:
                        result = type(exc).__name__, session.failure[-1]
            if case in ("current", "long", "cancel"):
                assert len(attempts) == 1
                assert requests == ([b"POST /test HTTP/1.1"] if case == "long" else [])
                assert result == {"long": 200, "current": ("ConnectTimeout", "unsent"),
                                  "cancel": ("CancelledError", "unsent")}[case]
            print(case, round(loop.time() - start, 3), attempts, result, requests,
                  session.last and (session.last.primary, session.last.cleanup))
        finally:
            server.cancel()
            with suppress(asyncio.CancelledError):
                await server
            await session.aclose()


async def main():
    for case in ("current", "long", "native", "retry", "lost", "outer", "cancel"):
        before = len(os.listdir("/proc/self/fd"))
        async with asyncio.timeout(4):
            await run(case)
        await asyncio.sleep(.05)
        delta = len(os.listdir("/proc/self/fd")) - before
        print("fd delta", delta)
        assert delta == 0, (case, delta)


if __name__ == "__main__":
    asyncio.run(main())
