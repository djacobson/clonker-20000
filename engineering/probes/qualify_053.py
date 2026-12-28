"""Linux loopback qualification. Run as a module with assertions enabled."""

import argparse
import asyncio
import errno
import gc
import importlib.metadata
import os
import platform
import socket
import ssl
import time
from collections import Counter, defaultdict

from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake

from .peer_053 import BAD, BULK, DATA, HOST, Peer, identities

COMMON = "expired_budget refused tcp cancel_tcp cancel_transfer cancel_open cancel_read blocked cancel_send reset drop idle_drop trickle close cancel_close write_error allocation"
SECURE = "issuer name expiry rotation handshake cancel_handshake"
FRAMED = "accept redirect upgrade cancel_upgrade flood " + " ".join(BAD)
LIMIT = 0.06


def now():
    return asyncio.get_running_loop().time()


def resources():
    fds = os.listdir("/proc/self/fd")
    sockets = sum(
        os.path.islink("/proc/self/fd/" + fd)
        and os.readlink("/proc/self/fd/" + fd).startswith("socket:")
        for fd in fds
    )
    with open("/proc/self/status") as status:
        memory = {
            k: int(v.split()[0])
            for k, v in (line.split(":") for line in status)
            if k in ("VmRSS", "VmSwap", "VmHWM")
        }
    return len(fds), sockets, len(asyncio.all_tasks()), memory


async def ticker(samples, stage, observer=None):
    last = now()
    due = last + 0.02
    while True:
        await asyncio.sleep(max(0, due - now()))
        current = now()
        if current - last > 0.1:
            print("long gap", stage, current - last, flush=True)
        samples["gap"].append(current - last)
        samples["late"].append(current - due)
        if observer:
            observer.tick(stage, current - last)
        last = current
        due += 0.02


async def receive(reader):
    length = int.from_bytes(await reader.readexactly(4), "big")
    assert length == 6
    return (await reader.readexactly(length)).decode()


async def correlated(ws):
    while True:
        reply = await ws.recv()
        if reply.startswith("id=1:"):
            return reply[5:]
        assert reply in ("?", "id=0")


def cancel_at(event):
    owner = asyncio.current_task()

    async def interrupt():
        await event.wait()
        owner.cancel()

    return asyncio.create_task(interrupt())


async def trial(scheme, case, roots, sink, metrics, counts, launched, observer=None):
    ws = scheme if scheme != "tls" else None
    secure = scheme != "ws"
    client, server, expired = roots[0]
    if case == "rotation":
        client, server, _ = roots[1]
    if case == "issuer":
        server = roots[1][1]
    if case == "expiry":
        server = expired
    if not secure or case in ("handshake", "cancel_handshake"):
        server = None
    identity = "bad.invalid" if case == "name" else HOST
    peer = Peer(ws, case, sink)
    listener = await asyncio.start_server(peer.accept, HOST, 0, ssl=server)
    listener.sockets[0].setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8192)
    address = listener.sockets[0].getsockname()
    raw = socket.socket()
    raw.setblocking(False)
    raw.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 8192)
    writer = channel = interrupt = filler = backlog = None
    loop = asyncio.get_running_loop()
    initial_ticks = len(metrics["gap"])
    start = now()
    deadline = start + 2
    phase = "tcp"
    if observer:
        observer.mark(case, phase)
    outcome = "ok"
    expected = {
        "refused": ConnectionRefusedError,
        "issuer": ssl.SSLCertVerificationError,
        "name": ssl.SSLCertVerificationError,
        "expiry": ssl.SSLCertVerificationError,
        "allocation": MemoryError,
        "write_error": OSError,
        "reset": (ConnectionError, ConnectionClosed),
        "drop": (asyncio.IncompleteReadError, ConnectionClosed),
        "idle_drop": (asyncio.IncompleteReadError, ConnectionClosed),
        "truncated": asyncio.IncompleteReadError,
        "accept": InvalidHandshake,
        "redirect": ValueError,
        "downgrade": ValueError,
    }.get(case, asyncio.TimeoutError)
    if case.startswith("cancel"):
        expected = asyncio.CancelledError
    if case in BAD:
        expected = ConnectionClosed
    try:
        if case == "refused":
            listener.close()
        if case in ("tcp", "cancel_tcp"):
            # One queued connection fills a Linux zero-backlog listener.
            backlog = socket.socket()
            backlog.bind((HOST, 0))
            backlog.listen(0)
            address = backlog.getsockname()
            filler = socket.socket()
            filler.setblocking(False)
            await loop.sock_connect(filler, address)
            deadline = now() + LIMIT
            if case == "cancel_tcp":
                loop.call_later(0.02, asyncio.current_task().cancel)
        if case == "expired_budget":
            deadline = now()
            if deadline <= now():
                raise TimeoutError
        async with asyncio.timeout_at(deadline):
            await loop.sock_connect(raw, address)
            counts["tcp"] += 1
            phase = "transfer"
            if observer:
                observer.mark(case, phase)
            if case == "cancel_transfer":
                loop.call_soon(asyncio.current_task().cancel)
                await asyncio.sleep(0)
            if case == "allocation":
                await launched.wait()
                raise MemoryError
            if case in ("cancel_handshake", "cancel_upgrade"):
                interrupt = cancel_at(peer.ready)
            phase = "open"
            if observer:
                observer.mark(case, phase)
            if case in ("handshake", "upgrade"):
                deadline = now() + LIMIT
            options = (
                {
                    "ssl": client,
                    "server_hostname": identity,
                    "ssl_handshake_timeout": 1,
                    "ssl_shutdown_timeout": 0.4,
                }
                if secure
                else {}
            )
            async with asyncio.timeout_at(deadline):
                if ws:
                    channel = await connect(
                        f"{ws}://{HOST}:{address[1]}/",
                        sock=raw,
                        proxy=None,
                        compression=None,
                        ping_interval=None,
                        max_size=8192,
                        max_queue=4,
                        write_limit=8192,
                        close_timeout=LIMIT,
                        open_timeout=None,
                        **options,
                    )
                    transport = channel.transport
                else:
                    reader, writer = await asyncio.open_connection(sock=raw, **options)
                    transport = writer.transport
                    transport.set_write_buffer_limits(high=8192)
            metrics["setup"].append(now() - start)
            if observer:
                observer.mark(case, "established")
            if secure:
                tls = transport.get_extra_info("ssl_object")
                counts[tls.version(), tls.cipher()[0]] += 1
            if case == "cancel_open":
                loop.call_soon(asyncio.current_task().cancel)
                await asyncio.sleep(0)
            if case in BAD or case == "idle_drop":
                phase = "receive"
                if observer:
                    observer.mark(case, phase)
                if ws:
                    await channel.recv()
                else:
                    await receive(reader)
                raise AssertionError(case)
            if case in ("close", "cancel_close"):
                await peer.ready.wait()
                phase = "close"
                if observer:
                    observer.mark(case, phase)
                if case == "cancel_close":
                    loop.call_later(0.02, asyncio.current_task().cancel)
                deadline = now() + LIMIT
                if ws:
                    await channel.close()
                    assert channel.close_code == 1006
                    assert case == "close" and peer.upgrades == 1 and not peer.messages
                    outcome = "abnormal-close"
                    metrics["overrun"].append(now() - deadline)
                    return
                writer.close()
                async with asyncio.timeout_at(deadline):
                    await asyncio.shield(writer.wait_closed())
            if ws and case == "pair":
                assert await channel.recv() == DATA
                await peer.ready.wait()
            phase = "send"
            if observer:
                observer.mark(case, phase)
            if case == "write_error":
                raise OSError(errno.EINVAL, "injected")
            bulk = case in ("blocked", "cancel_send", "reset")
            if case == "cancel_send":
                interrupt = cancel_at(peer.ready)
            if bulk:
                deadline = now() + LIMIT
            async with asyncio.timeout_at(deadline):
                if ws:
                    if bulk:
                        await channel.send([BULK[:65536]] * 64)
                    else:
                        if case == "pair":

                            async def fragments():
                                yield "id=1:cl"
                                await peer.busy.wait()
                                yield DATA[2:]

                            await channel.send(fragments())
                        else:
                            await channel.send(
                                "id=1:" + DATA if case in ("fresh", "rotation") else DATA
                            )
                else:
                    data = BULK if bulk else DATA.encode()
                    writer.write(len(data).to_bytes(4, "big"))
                    for offset in range(0, len(data), 65536):
                        writer.write(data[offset : offset + 65536])
                        await writer.drain()
            assert not bulk, transport.get_write_buffer_size()
            if case == "pair":
                launched.set()
            phase = "receive"
            if observer:
                observer.mark(case, phase)
            if case == "cancel_read":
                interrupt = cancel_at(peer.ready)
            if case in ("trickle", "flood"):
                deadline = now() + LIMIT
            ticks = len(metrics["gap"])
            async with asyncio.timeout_at(deadline):
                reply = await correlated(channel) if ws else await receive(reader)
            assert reply == DATA and case in ("pair", "fresh", "rotation")
            assert len(metrics["gap"]) > ticks
            if not ws:
                assert await reader.read(1) == b""
    except BaseException as exc:
        if not isinstance(exc, expected) or case in ("pair", "fresh", "rotation"):
            raise
        outcome = type(exc).__name__
        if isinstance(exc, TimeoutError):
            assert case in (
                "tcp",
                "expired_budget",
                "handshake",
                "upgrade",
                "trickle",
                "blocked",
                "flood",
                "close",
            )
            if case != "expired_budget":
                assert len(metrics["gap"]) > initial_ticks
            assert now() >= deadline
            metrics["overrun"].append(now() - deadline)
        if isinstance(exc, ssl.SSLCertVerificationError):
            assert exc.verify_code == {"issuer": 20, "name": 62, "expiry": 10}[case]
            outcome += str(exc.verify_code)
        if case == "write_error":
            assert exc.errno == errno.EINVAL
        if case in ("blocked", "cancel_send"):
            size = transport.get_write_buffer_size()
            assert size > 8192
            counts["buffered"] += size
            counts["prefix"] += peer.partial
        if case == "truncated":
            assert exc.partial == b"cl"
    finally:
        cleanup = now()
        if observer:
            observer.mark(case, "cleanup")
        listener.close()
        if interrupt:
            interrupt.cancel()
            await asyncio.gather(interrupt, return_exceptions=True)
        if channel:
            try:
                async with asyncio.timeout(0.12):
                    await channel.close()
            except TimeoutError:
                counts["abort"] += 1
                channel.transport.abort()
            await channel.wait_closed()
        if writer:
            if outcome != "ok":
                writer.transport.abort()
            writer.close()
            try:
                await writer.wait_closed()
            except (OSError, ssl.SSLError) as error:
                counts["cleanup", type(error).__name__] += 1
        for sock in (raw, filler, backlog):
            if sock is not None and sock.fileno() >= 0:
                sock.close()
        peer.release.set()
        await asyncio.gather(*peer.tasks)
        await listener.wait_closed()
        metrics["cleanup"].append(now() - cleanup)
        counts[case, phase, outcome] += 1
        counts["upgrades"] += peer.upgrades
        counts["messages"] += peer.messages
        counts["pongs"] += peer.pongs
        if observer:
            observer.mark(case, None)
    assert (outcome == "ok") == (case in ("pair", "fresh", "rotation"))
    assert peer.messages == int(
        case
        in ("pair", "fresh", "rotation", "drop", "truncated", "cancel_read", "trickle", "flood")
    )
    assert peer.partial == (1024 if case in ("blocked", "cancel_send", "reset") else 0)
    if ws:
        assert peer.upgrades == int(
            case
            not in (
                "expired_budget",
                "tcp",
                "cancel_tcp",
                "refused",
                "cancel_transfer",
                "allocation",
                "handshake",
                "cancel_handshake",
                "issuer",
                "name",
                "expiry",
            )
        )
    if case in BAD:
        assert peer.code == {"utf8": 1007, "oversize": 1009, "length": 1009}.get(case, 1002)
    if ws and outcome == "ok":
        assert peer.closed and peer.pongs == 1 + 2 * (case == "pair")
        assert len(set(peer.masks)) == len(peer.masks)


def inspect_growth():
    # Separate diagnostic only. Collection materially changes normal timing.
    def live():
        objects = gc.get_objects()
        return Counter(
            type(obj).__name__
            for obj in objects
            if isinstance(obj, (ClientConnection, ssl.SSLObject))
        )

    before = live()
    collected = gc.collect()
    print("growth", before, collected, live(), resources(), flush=True)


async def run(scheme, n, pairs, roots, growth=False, light=False, observer=None, pairs_only=False):
    metrics, counts = defaultdict(list), Counter()
    diverted = []

    def record(reader, writer):
        diverted.append(True)
        writer.close()

    sink = await asyncio.start_server(record, HOST, 0)
    port = sink.sockets[0].getsockname()[1]
    stage = {}
    clock = asyncio.create_task(ticker(metrics, stage, observer))
    baseline = resources()
    print(scheme, baseline)
    cases = COMMON.split()
    if scheme != "ws":
        cases.extend(SECURE.split())
    if scheme != "tls":
        cases.extend(FRAMED.split())
    else:
        cases.append("truncated")
    if scheme == "wss":
        cases.append("downgrade")

    async def one(case, contexts=roots):
        async with asyncio.timeout(3):
            await trial(scheme, case, contexts, port, metrics, counts, launched, observer)

    started, cpu = now(), time.process_time()
    for case in ["pair"] if growth or pairs_only else ["pair", *cases]:
        print(scheme, case, end=" ", flush=True)
        for i in range(pairs if case == "pair" else n):
            stage.update(case=case, iteration=i + 1)
            launched = asyncio.Event()
            async with asyncio.TaskGroup() as group:
                if case in ("pair", "allocation"):
                    group.create_task(one("pair", roots[::-1]))
                group.create_task(one(case))
            if case != "pair":
                await one("fresh")
            await asyncio.sleep(0.002)
            if light and i + 1 < (pairs if case == "pair" else n):
                continue
            if observer:
                sample_start = now()
            snapshot = resources()
            if observer:
                observer.sample_cost += now() - sample_start
            if case == "pair" and i in (9, 39, 69, 99):
                print(i + 1, snapshot, end=" ")
                if growth:
                    inspect_growth()
            assert snapshot[:3] == baseline[:3] and not diverted, (snapshot, baseline, diverted)
        print(snapshot, round(now() - started, 3), round(time.process_time() - cpu, 3))
    clock.cancel()
    try:
        await clock
    except asyncio.CancelledError:
        pass
    sink.close()
    await sink.wait_closed()
    print(scheme, counts)
    for name, values in metrics.items():
        values.sort()
        print(
            scheme,
            name,
            len(values),
            *(round(values[int((len(values) - 1) * q)] * 1000, 3) for q in (0.5, 0.95, 0.99, 1)),
        )
    assert max(metrics["overrun"], default=0) <= 0.1 and max(metrics["cleanup"]) <= 1


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scheme", choices=("tls", "ws", "wss"))
    parser.add_argument("--quick", action="store_true")
    parser.add_argument(
        "--growth", action="store_true", help="pairs only, inspect GC between blocks"
    )
    parser.add_argument("--light", action="store_true", help="sample resources once per case")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Assertions required")
    print(
        platform.platform(),
        platform.python_version(),
        ssl.OPENSSL_VERSION,
        *(importlib.metadata.version(p) for p in ("websockets", "cryptography")),
    )
    roots = identities("A"), identities("B")
    for scheme in [args.scheme] if args.scheme else ["tls", "ws", "wss"]:
        await run(
            scheme,
            1 if args.quick else 20,
            1 if args.quick else 100,
            roots,
            args.growth,
            args.light,
        )


if __name__ == "__main__":
    asyncio.run(main())
