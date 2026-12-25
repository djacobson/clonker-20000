"""Fixed two-slot h11 feasibility fixture on cooperative Linux Session."""
import argparse
import asyncio
from time import monotonic, sleep

import h11

from clonker.net.tcp import Session

FIRST = (b"HTTP/1.1 103 Early Hints\r\n\r\n"
         b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n"
         b"1\r\na\r\n0\r\nX: t\r\n\r\n")
SECOND = b"HTTP/1.1 204 No Content\r\n\r\n"
CASES = ("ok", "short", "bad", "before", "after", "late", "block")


async def run(case, args):
    arrivals, completed, sent, gaps = [], [], [], []
    done = asyncio.Event()

    async def peer(reader, writer):
        try:
            for _ in range(1 if case == "before" else 2):
                head = await reader.readuntil(b"\r\n\r\n")
                arrivals.append(head.split()[1])
            if case == "late":
                await reader.read()
                return
            if case == "block":
                sleep(.03)  # simulate synchronous work on the shared loop
            tail = {"short": b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nx",
                    "bad": b"invalid\r\n\r\n", "before": b""}.get(case, SECOND)
            writer.write(FIRST + tail)
            await writer.drain()
        finally:
            writer.close()
            done.set()

    async def tick():
        while True:
            start = monotonic()
            await asyncio.sleep(.001)
            gaps.append(monotonic()-start)

    slots, wire = [], b""
    for target in ([b"/1"] if case == "before" else [b"/1", b"/2"]):
        parser = h11.Connection(h11.CLIENT)
        request = parser.send(h11.Request(method=b"GET", target=target, headers=[("Host", "test")]))
        request += parser.send(h11.EndOfMessage())
        if len(slots) >= 2 or len(wire) + len(request) > 512:
            raise ValueError("batch full")
        wire += request
        slots.append((target, parser, len(wire) - len(request)))

    async with await asyncio.start_server(peer, "127.0.0.1", 0) as server:
        clock = asyncio.create_task(tick())
        start = monotonic()
        end = start + args.budget
        outcome = "complete"
        op = None
        try:
            with Session() as session:
                session.begin(server.sockets[0].getsockname(), end)
                while slots:
                    if monotonic() >= end:
                        raise TimeoutError
                    if session.connected and op is None:
                        op = session.start_write(wire, end)
                    try:
                        data = session.service()
                    except EOFError:
                        data = b""
                    while slots and data is not None:
                        target, parser, _ = slots[0]
                        parser.receive_data(data)
                        data = None
                        while True:
                            event = parser.next_event()
                            if event is h11.NEED_DATA:
                                break
                            if isinstance(event, h11.Response):
                                status = event.status_code
                            elif isinstance(event, h11.EndOfMessage):
                                completed.append((target, "drained" if case == "after"
                                                  and target == b"/1" else status))
                                slots.pop(0)
                                data = parser.trailing_data[0] or None
                                if data and not slots:
                                    raise ValueError("surplus")
                                break
                            elif not isinstance(event, (h11.Data, h11.InformationalResponse)):
                                raise ValueError(event)
                    if slots:
                        await asyncio.sleep(args.poll)
        except (TimeoutError, h11.RemoteProtocolError) as error:
            outcome = type(error).__name__
        elapsed = monotonic()-start
        await asyncio.wait_for(done.wait(), 1)
        await asyncio.sleep(.002)  # let an overdue heartbeat run before stopping
        clock.cancel()
        await asyncio.gather(clock, return_exceptions=True)
        for target, _, boundary in slots:
            if op and op.accepted > boundary:
                sent.append(target)
        print(case, outcome, "peer", arrivals, "final", completed, "uncertain", sent,
              "ms", round(elapsed*1000, 2), "max tick ms", round(max(gaps, default=0)*1000, 2))


async def main(args):
    for case in args.cases or CASES:
        await run(case, args)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--poll", type=float, default=.001)
    parser.add_argument("--budget", type=float, default=.1)
    asyncio.run(main(parser.parse_args()))
