"""Disposable HTTP/1.1 ownership comparisons. Run with PYTHONPATH=."""
import argparse
import asyncio as aio
import multiprocessing as mp
import os
import statistics
import tempfile
from time import monotonic, sleep

import h11
import httpcore as core

from clonker.net.tcp import Session

HOST = "127.0.0.1"
OK = b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"
EXTRA = OK.replace(b"200", b"403")
REPLIES = {
    "pair": OK + EXTRA,
    "junk": OK + b"junk\r\n\r\n",
    "idle": OK,
    "race": OK,
    "info": b"HTTP/1.1 103 Early Hints\r\n\r\n" + OK,
    "both": OK[:-2] + b"Transfer-Encoding: chunked\r\n\r\n0\r\n\r\n",
    "conflict": OK[:-2] + b"Content-Length: 1\r\n\r\n",
    "headers": b"H",
    "body": OK.replace(b": 0", b": 2") + b"x",
}


def peer(channel, path):
    serial = 0

    async def handle(reader, writer):
        nonlocal serial
        serial += 1
        number = serial
        try:
            while True:
                head = await reader.readuntil(b"\r\n\r\n")
                key = head.split()[1][1:].decode()
                if key == "upload":
                    await reader.readexactly(4096)
                with open(path, "a") as log:
                    print(number, key, file=log)
                if key == "upload":
                    await aio.sleep(.3)
                    return
                writer.write(REPLIES.get(key, OK))
                await writer.drain()
                if key in ("idle", "race"):
                    await aio.sleep(.02)
                    writer.write(EXTRA)
                    await writer.drain()
        except (aio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    async def serve():
        servers = [await aio.start_server(handle, HOST, 0) for _ in range(3)]
        channel.send([s.sockets[0].getsockname()[1] for s in servers])
        await aio.Future()

    aio.run(serve())


def owner(kind, port, expiry=5):
    if kind == "pool":
        return core.AsyncConnectionPool(max_connections=1, max_keepalive_connections=1,
                                        keepalive_expiry=expiry, retries=0)
    return core.AsyncHTTPConnection(core.Origin(b"http", HOST.encode(), port),
                                    keepalive_expiry=expiry, retries=0)


async def request(client, port, key, inject=False, pool=.025):
    start = monotonic()
    phases = []

    async def trace(name, info):
        phases.append(name.split(".", 1)[-1])
        if inject and name == "http11.response_closed.started":
            aio.current_task().cancel()

    timeout = dict(connect=.5, read=.06, write=.5, pool=pool)
    ext = dict(timeout=timeout, trace=trace)
    body = bytes(16 << 20) if key == "upload" else b""
    count = 0
    try:
        async with aio.timeout(1):
            async with client.stream("POST" if body else "GET", f"http://{HOST}:{port}/{key}",
                                     content=body, extensions=ext) as response:
                async for chunk in response.aiter_stream():
                    count += len(chunk)
                    if count > 4096:
                        raise ValueError("body")
                result = response.status
    except (Exception, aio.CancelledError) as error:
        result = type(error).__name__
    return result, round(1000*(monotonic()-start), 3), count, phases[-4:]


def strict(port, case):
    results = []
    with Session() as s:
        for key in (case, "check"):
            if key == "check" and case == "idle":
                sleep(.05)
            end = monotonic()+1
            if s.connected:
                results.append(("queued", s.snapshot()[1]))
                if s.service():
                    s.retire()
            s.begin((HOST, port), end)
            while not s.connected:
                s.service(end)
            parser = h11.Connection(h11.CLIENT)
            wire = parser.send(h11.Request(method="GET", target="/"+key, headers=[("Host", HOST)]))
            op = s.start_write(wire + parser.send(h11.EndOfMessage()), end)
            initial = s.received
            try:
                while True:
                    if monotonic() >= end or s.received-initial > 16384:
                        raise TimeoutError
                    event = parser.next_event()
                    if event is h11.NEED_DATA:
                        chunk = s.service(end)
                        if chunk:
                            parser.receive_data(chunk)
                    elif isinstance(event, h11.Response):
                        status = event.status_code
                        fields = dict(event.headers)
                        if b"transfer-encoding" in fields and b"content-length" in fields:
                            raise ValueError("ambiguous")
                    elif isinstance(event, h11.EndOfMessage):
                        surplus = len(parser.trailing_data[0])
                        results.append((status, surplus, s.snapshot()[1], op.accepted))
                        if surplus or op.outcome != "complete":
                            raise ValueError("dirty")
                        break
                    elif isinstance(event, h11.InformationalResponse):
                        results.append(event.status_code)
                    elif not isinstance(event, h11.Data):
                        raise ValueError("unsupported")
            except (ValueError, h11.RemoteProtocolError) as error:
                results.append(str(error)[:48])
                s.retire(error)
    return results


async def integrity(kind, port, case):
    if kind == "strict":
        return strict(port, case)
    client = owner(kind, port)
    first = await request(client, port, case)
    if case == "idle":
        await aio.sleep(.05)
    conn = next(iter(client.connections), None) if kind == "pool" else client
    expired = conn.has_expired() if conn else None
    if kind == "once" or (kind == "direct" and (expired or client.is_closed())):
        await client.aclose()
        client = owner(kind, port)
    second = await request(client, port, "check")
    await client.aclose()
    return first[0], expired, second[0]


async def cancel(kind, port, case, delay):
    client = owner(kind, port)
    key = case if case in ("upload", "body", "before", "close") else "headers"
    if case in ("body-overlap", "body-inject"):
        key = "body"
    task = aio.create_task(request(client, port, key, case in ("inject", "close", "body-inject")))
    waiter = None
    if case in ("queued", "overlap", "body-overlap"):
        await aio.sleep(.005)
        other = aio.create_task(request(client, port, "wait", pool=delay))
        if case == "queued":
            await aio.sleep(.01)
            other.cancel()
        waiter = (await other)[0]
    elif delay:
        await aio.sleep(delay)
    if case not in ("inject", "close", "body-inject", "natural", "queued"):
        task.cancel()
    try:
        primary = await task
    except aio.CancelledError:
        primary = "before start"
    state = (repr(client), [repr(c) for c in client.connections] if kind == "pool" else [])
    if case in ("body-overlap", "body-inject"):
        await aio.sleep(.15)  # longer than read and waiter budgets
    checks = []
    for i in range(3):
        checks.append((await request(client, port, f"old{i}"))[0])
    start = monotonic()
    await client.aclose()
    cleanup = round((monotonic()-start)*1000, 3)
    async with owner(kind, port) as fresh:
        recovery = [(await request(fresh, port, f"new{i}"))[:2] for i in range(3)]
    assert all(code == 200 for code, _ in recovery)
    return primary, waiter, state, checks, cleanup, recovery


def resources():
    with open("/proc/self/statm") as stats:
        return len(os.listdir("/proc/self/fd")), int(stats.read().split()[1])*os.sysconf("SC_PAGE_SIZE")//1024


async def lifecycle(kind, ports, policy, rounds):
    live = {}
    times, samples = [], [resources()]
    for i in range(rounds):
        for index in (0, 0, 1, 2, 0):
            port = ports[index]
            for target, (client, last) in list(live.items()):
                if ((policy == "switch" and target != port) or
                        (policy == "idle" and monotonic()-last >= .03)):
                    await client.aclose()
                    del live[target]
            client = live[port][0] if port in live else owner(kind, port)
            result, elapsed, *_ = await request(client, port, "ping")
            assert result == 200
            live[port] = client, monotonic()
            times.append(elapsed)
            samples.append(resources())
        if i % 5 == 4:
            await aio.sleep(.05)
    for client, _ in live.values():
        await client.aclose()
    await aio.sleep(.01)
    return (statistics.median(times), sorted(times)[int(.95*len(times))], samples[0],
            tuple(map(max, zip(*samples))), resources())


async def run(args, ports, log):
    async def report(label, trial):
        result = await trial
        await aio.sleep(.01)
        rows = log.readlines()
        ids = {row.split()[0] for row in rows}
        print(*label, result, "peer", len(ids), len(rows), "".join(rows[:10]).splitlines())

    for kind in ("direct", "pool"):
        async with owner(kind, ports[0]) as warm:
            assert (await request(warm, ports[0], "warm"))[0] == 200
    log.readlines()
    if args.mode in ("all", "integrity"):
        for case in list(REPLIES)[:-2]:
            for kind in ("once", "pool", "direct", "strict"):
                await report((case, kind), integrity(kind, ports[0], case))
    if args.mode in ("all", "cancel"):
        for _ in range(args.repeat):
            for kind in ("direct", "pool"):
                cases = [("before", 0), ("upload", .03), ("body", .025), ("natural", 0),
                         ("inject", 0), ("close", 0)]
                cases += [("headers", d) for d in args.offsets]
                if kind == "pool":
                    cases += [("queued", .1)] + [("overlap", d-.005) for d in args.offsets]
                for case, delay in cases:
                    await report((case, kind, delay), cancel(kind, ports[0], case, delay))
    if args.mode == "body-overlap":
        for _ in range(args.repeat):
            await report(("body-inject", "pool", 0), cancel("pool", ports[0], "body-inject", 0))
            for delay in args.offsets:
                await report(("body-overlap", "pool", delay),
                             cancel("pool", ports[0], "body-overlap", delay))
    if args.mode in ("all", "life"):
        for kind in ("direct", "pool"):
            for policy in ("switch", "idle", "long"):
                await report((kind, policy), lifecycle(kind, ports, policy, args.rounds))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", nargs="?", default="all", choices=("all", "cancel", "life", "integrity", "body-overlap"))
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--rounds", type=int, default=100)
    parser.add_argument("--offsets", type=float, nargs="+", default=[.055, .060, .061, .065])
    parent, child = mp.Pipe()
    with tempfile.NamedTemporaryFile("r") as log:
        process = mp.Process(target=peer, args=(child, log.name))
        process.start()
        try:
            if not parent.poll(3):
                raise TimeoutError("peer startup")
            aio.run(run(parser.parse_args(), parent.recv(), log))
        finally:
            process.terminate()
            process.join()
