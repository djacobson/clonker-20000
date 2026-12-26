"""Run directly with assertions enabled. No remote targets."""

import asyncio
import fcntl
import multiprocessing
import os
import platform
import selectors
import socket
import struct
import termios
from contextlib import contextmanager
from pathlib import Path
from time import monotonic
from timeit import timeit

from tcp_009 import Session

LOCAL = ("127.0.0.1", 0)


@contextmanager
def listener(backlog=8):
    with socket.socket() as server:
        server.bind(LOCAL)
        server.listen(backlog)
        server.settimeout(3)
        yield server


def accept(server):
    peer, _ = server.accept()
    peer.settimeout(3)
    return peer


def exact(sock, size):
    data = b""
    while len(data) < size:
        part = sock.recv(size - len(data))
        assert part
        data += part
    return data


def snapshot(sock):
    state = sock.getsockopt(socket.IPPROTO_TCP, socket.TCP_INFO, 104)[0]

    def queue(request):
        return struct.unpack("i", fcntl.ioctl(sock, request, bytes(4)))[0]

    return state, queue(termios.FIONREAD), queue(termios.TIOCOUTQ)


def lifecycle():
    end = monotonic() + 3
    with listener() as a, listener() as b, Session() as c:
        c.connect(a.getsockname(), end)
        with accept(a) as peer:
            original = c.sock
            for value in (b"A", b"B"):
                c.connect(a.getsockname(), end)
                assert c.sock is original
                c.send(value, end)
                assert exact(peer, 1) == value
            peer.sendall(b"S")
            c.wait(selectors.EVENT_READ, end)
            print("state/in/out", snapshot(c.sock))
            print("10000 snapshots seconds", timeit(lambda: snapshot(c.sock), number=10000))
            assert c.read(end) == b"S"
            c.connect(b.getsockname(), end)
            assert peer.recv(1) == b""
        with accept(b) as peer:
            c.send(b"?", end)
            assert exact(peer, 1) == b"?"
            # Lose the reply after the peer saw the whole command.
        try:
            c.read(end)
        except EOFError:
            print("FIN", snapshot(c.sock))
            c.retire()
            c.retire()
        else:
            raise AssertionError("missing EOF")
        c.connect(b.getsockname(), end)
        with accept(b) as peer:
            c.send(b"N", end)
            c.retire()
            assert exact(peer, 1) == b"N" and peer.recv(1) == b""


def cleanup_failure():
    class BrokenClose:
        def close(self):
            raise OSError("injected close failure")

    try:
        with Session() as c:
            c.sock = BrokenClose()
            raise TimeoutError("primary")
    except TimeoutError as error:
        assert [note[:4] for note in error.__notes__] == ["9001", "9002"]
        assert c.sock is None


def faults():
    with socket.socket() as reserved:
        reserved.bind(LOCAL)
        try:
            with Session() as c:
                c.connect(reserved.getsockname(), monotonic() + 2)
        except ConnectionRefusedError as error:
            print(error, error.__notes__)
        else:
            raise AssertionError("expected refusal")

    # Linux backlog zero accepts one completed connection, delaying the next.
    with listener(0) as server, Session() as first, Session() as pending:
        end = monotonic() + 2
        first.connect(server.getsockname(), end)
        pending.begin(server.getsockname(), end)
        raw = pending.sock
        assert pending.pending and snapshot(raw)[0] == 2  # SYN_SENT
        pending.retire()
        assert raw.fileno() == -1
        try:
            with Session() as c:
                c.connect(server.getsockname(), monotonic() + .05)
        except TimeoutError:
            assert c.sock is None
        else:
            raise AssertionError("expected setup timeout")


def pressure():
    with listener() as server, Session() as c:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
        c.connect(server.getsockname(), monotonic() + 2)
        with accept(server) as peer:
            c.sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
            payload = memoryview(bytes(2**20))
            end = monotonic() + 2
            first = c.send_step(payload, end)
            assert 0 < first < len(payload)
            while c.accepted < len(payload):
                if not c.send_step(payload[c.accepted:], end):
                    break
            assert c.accepted < len(payload)
            peer.sendall(b"R")
            assert c.read(end) == b"R"
            print("partial, blocked at, queues", first, c.accepted, snapshot(c.sock))
            start = monotonic()
            try:
                c.wait(selectors.EVENT_WRITE, start + .1)
            except TimeoutError:
                print("write wait seconds", monotonic() - start)
            else:
                raise AssertionError("pressure did not persist")


async def transfer():
    with listener() as server, Session() as c:
        c.connect(server.getsockname(), monotonic() + 2)
        with accept(server) as peer:
            raw = c.take()
            reader, writer = await asyncio.open_connection(sock=raw)
            try:
                c.retire()
                writer.write(b"T")
                await writer.drain()
                assert exact(peer, 1) == b"T"
                peer.sendall(b"Y")
                assert await reader.readexactly(1) == b"Y"
            finally:
                writer.close()
                await writer.wait_closed()
            assert raw.fileno() == -1


def modes():
    with listener() as server:
        for timeout in (None, 1):
            with socket.socket() as client:
                client.settimeout(timeout)
                client.connect(server.getsockname())
                with accept(server) as peer:
                    client.sendall(b"M")
                    assert exact(peer, 1) == b"M"
                    peer.sendall(b"K")
                    assert client.recv(1) == b"K"
                    if timeout:
                        client.settimeout(.02)
                        try:
                            client.recv(1)
                        except TimeoutError:
                            continue
                        raise AssertionError("expected idle timeout")


def sample(role, index):
    pss = next(line for line in Path("/proc/self/smaps_rollup").read_text().splitlines()
               if line.startswith("Pss:"))
    tcp = Path("/proc/net/sockstat").read_text().splitlines()[1]
    count = len(os.listdir("/proc/self/fd"))
    print(role, index, count, pss, tcp, flush=True)
    return count


def serve(server, cycles):
    with server:
        server.settimeout(3)  # Reapply Python timeout after descriptor transfer.
        baseline = sample("peer", 0)
        for i in range(1, cycles + 1):
            with accept(server) as peer:
                assert exact(peer, 1) == b"x"
                peer.sendall(b"y")
                assert peer.recv(1) == b""
            if i % 250 == 0:
                assert sample("peer", i) == baseline


def churn():
    cycles = 1000
    with listener() as server:
        address = server.getsockname()
        child = multiprocessing.get_context("spawn").Process(target=serve, args=(server, cycles))
        child.start()
        server.close()
        baseline = sample("client", 0)
        for i in range(1, cycles + 1):
            with Session() as c:
                end = monotonic() + 2
                c.connect(address, end)
                c.send(b"x", end)
                assert c.read(end) == b"y"
            if i % 250 == 0:
                assert sample("client", i) == baseline
        child.join(5)
        assert child.exitcode == 0
        child.close()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    print(platform.platform(), platform.python_version(), selectors.DefaultSelector)
    lifecycle()
    cleanup_failure()
    faults()
    pressure()
    modes()
    asyncio.run(asyncio.wait_for(transfer(), 3))
    churn()
    print("PASS")
