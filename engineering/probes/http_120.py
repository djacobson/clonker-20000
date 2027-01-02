"""Cancel the Session caller when AnyIO's asyncio backend returns a live stream."""

import asyncio
import gc
import os
import socket
from unittest.mock import patch

from anyio._backends._asyncio import AsyncIOBackend

from clonker.net.http import Limits, Session


async def handoff(budget):
    loop = asyncio.get_running_loop()
    connect = AsyncIOBackend.connect_tcp

    async def completed(*args, **kwargs):
        stream = await connect(*args, **kwargs)
        caller.cancel()
        return stream

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.setblocking(False)
        session = Session(listener.getsockname(), persistent=True, limits=Limits(connect=budget))
        with patch.object(AsyncIOBackend, "connect_tcp", completed):
            caller = asyncio.create_task(session.request("POST", b"/test"))
            try:
                await caller
            except asyncio.CancelledError:
                print(budget, session.failure, session.last.cleanup)
        await session.aclose()
        peer, _ = await loop.sock_accept(listener)
        with peer:
            peer.setblocking(False)
            try:
                print("peer received", await asyncio.wait_for(loop.sock_recv(peer, 4096), 2))
            except TimeoutError:
                print("no data or EOF after 2 s")


async def main():
    gc.disable()  # Observe ownership before cyclic collection.
    for budget in (.5, 1.5):
        gc.collect()
        before = set(os.listdir("/proc/self/fd"))
        async with asyncio.timeout(5):
            await handoff(budget)
        await asyncio.sleep(.05)
        print("extra tasks", len(asyncio.all_tasks()) - 1,
              "fd delta", len(os.listdir("/proc/self/fd")) - len(before))
        gc.collect()
        await asyncio.sleep(.05)
        print("after GC", len(os.listdir("/proc/self/fd")) - len(before))


if __name__ == "__main__":
    asyncio.run(main())
