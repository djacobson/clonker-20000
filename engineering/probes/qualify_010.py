"""Linux loopback only. PYTHONPATH=. timeout 60 python3 -B engineering/probes/qualify_010.py"""

import errno
import multiprocessing
import os
import platform
import socket
import struct
import unittest
from time import monotonic, sleep
from unittest.mock import patch

from clonker.net.tcp import Diagnostic, Session
from qualify_009 import LOCAL, accept, exact, listener, modes, sample, serve


def establish(client, address):
    op = client.begin(address, monotonic() + 3)
    while client.pending:
        client.service(op.deadline)
    assert client.connected and op.outcome == "complete"
    return op


def exchange(client, value):
    end = monotonic() + 3
    op = client.start_write(value, end)
    while client.pending:
        assert client.service(end) is None
    assert op.accepted == len(value) and op.outcome == "complete"
    return op


class Transport(unittest.TestCase):
    def test_order_transfer(self):
        with Session() as c, listener() as server:
            for invalid in (c.service, c.take, c.snapshot, lambda: c.start_write(b"x", 0)):
                self.assertRaises(RuntimeError, invalid)
            self.assertRaises(OSError, c.begin, ("localhost", 23), monotonic() + 1)
            establish(c, server.getsockname())
            with accept(server) as peer:
                self.assertRaises(TimeoutError, c.start_write, b"x", monotonic())
                op = c.start_write(b"x", monotonic() + 2)
                self.assertRaises(RuntimeError, c.start_write, b"y", op.deadline)
                self.assertRaises(RuntimeError, c.take)
                while c.pending:
                    c.service(op.deadline)
                with c.take() as raw:
                    c.retire()
                    self.assertRaises(RuntimeError, c.take)
                    assert not os.get_blocking(raw.fileno())
                    assert raw.send(b"y") == 1 and exact(peer, 2) == b"xy"

    def test_reuse_replace_lost_reply(self):
        with Session() as c, listener() as a, listener() as b:
            setup = establish(c, a.getsockname())
            with accept(a) as peer:
                assert c.service(monotonic() + .01) is None and c.last_receive is None
                for command in (b"MVUP\r", b"MVDOWN\r"):
                    assert establish(c, a.getsockname()) is setup
                    exchange(c, command)
                    assert exact(peer, len(command)) == command
                    peer.sendall(b"S")
                    assert c.service(monotonic() + 1) == b"S"
                assert c.received == 2
                establish(c, b.getsockname())
                assert peer.recv(1) == b""
            with accept(b) as peer:
                exchange(c, b"?")
                assert exact(peer, 1) == b"?"
            self.assertRaises(EOFError, c.service, monotonic() + 1)
            assert c.write.outcome == "complete" and not c.connected
            establish(c, b.getsockname())
            with accept(b) as peer:
                exchange(c, b"N")
                c.retire()
                c.retire()
                assert exact(peer, 1) == b"N" and peer.recv(1) == b""

    def test_refusal_reset_and_cleanup(self):
        assert [(d.name, d.value) for d in Diagnostic] == [
            ("TCP_OPERATION_FAILED", 9001), ("TCP_CLOSE_FAILED", 9002)]
        with Session() as c, socket.socket() as reserved, listener() as server:
            reserved.bind(LOCAL)
            with self.assertRaises(ConnectionRefusedError) as caught:
                establish(c, reserved.getsockname())
            assert caught.exception.errno == errno.ECONNREFUSED
            establish(c, server.getsockname())
            with accept(server) as peer:
                peer.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            original = socket.socket.close

            def broken_close(sock):
                original(sock)
                raise OSError(errno.EIO, "injected")

            with patch.object(socket.socket, "close", broken_close):
                with self.assertRaises(ConnectionResetError) as caught:
                    c.service(monotonic() + 1)
            assert [n[:4] for n in caught.exception.__notes__] == ["9001", "9002"]
            assert "cleanup=OSError" in caught.exception.__notes__[1]
            assert "injected" not in str(caught.exception.__notes__)
            assert "127.0.0.1" not in str(caught.exception.__notes__)
            assert c.endpoint is None

    def test_pending(self):
        with listener(0) as server, Session() as first, Session() as c:
            address = server.getsockname()
            establish(first, address)
            attempt = c.begin(address, monotonic() + 2)
            assert c.snapshot()[0] == 2
            c.service(monotonic() + .005)
            self.assertRaises(RuntimeError, c.take)
            self.assertRaises(RuntimeError, c.start_write, b"x", attempt.deadline)
            c.retire()
            assert attempt.outcome == "cancelled"
            attempt = c.begin(address, monotonic() + .05)
            assert c.begin(address, monotonic() + 3) is attempt
            with self.assertRaises(TimeoutError):
                while c.pending:
                    c.service(monotonic() + 2)
            assert attempt.outcome == "failed" and attempt.ended >= attempt.deadline

    def test_late_full_send(self):
        # A complete kernel write can still miss its application deadline.
        with listener() as server, Session() as c:
            establish(c, server.getsockname())
            with accept(server) as peer:
                original = socket.socket.send

                def delayed(sock, data):
                    count = original(sock, data)
                    sleep(.06)
                    return count

                with patch.object(socket.socket, "send", delayed):
                    op = c.start_write(b"x", monotonic() + .04)
                    self.assertRaises(TimeoutError, c.service, op.deadline)
                assert op.outcome == "failed" and op.accepted == op.requested == 1
                assert op.longest_send >= .06 and not c.connected
                assert exact(peer, 1) == b"x" and peer.recv(1) == b""

    def test_pressure(self):
        for action in ("resume", "expire", "replace"):
            with self.subTest(action=action), listener() as server, Session() as c:
                server.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
                establish(c, server.getsockname())
                with accept(server) as peer:
                    # Test-only buffer control. Production keeps OS defaults.
                    c._sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
                    payload = bytes(range(251)) * 4096
                    op = c.start_write(payload, monotonic() + (.15 if action == "expire" else 5))
                    c.service(op.deadline)
                    first = op.accepted
                    assert 0 < first < 65536
                    while True:
                        previous = op.accepted
                        c.service(monotonic() + .02)
                        if previous == op.accepted:
                            break
                        assert c.pending
                    assert 0 < previous < len(payload) and c.snapshot()[2] > 0
                    peer.sendall(b"R")
                    assert c.service(op.deadline) == b"R"
                    print(action, "first/pause/after RX/state+queues",
                          first, previous, op.accepted, c.snapshot())
                    if action == "resume":
                        data = bytearray()
                        while c.pending:
                            data.extend(peer.recv(65536))
                            c.service(monotonic() + .005)
                        data.extend(exact(peer, len(payload) - len(data)))
                        assert data == payload
                        c.retire()
                        assert peer.recv(1) == b""
                    elif action == "expire":
                        with self.assertRaises(TimeoutError):
                            while c.pending:
                                peer.sendall(b"S")
                                c.service(monotonic() + 1)
                        print("overrun ms", (op.ended - op.deadline) * 1000)
                        assert op.outcome == "failed" and not c.connected
                    else:
                        with listener() as other:
                            establish(c, other.getsockname())
                            assert op.outcome == "cancelled"
                            with accept(other) as fresh:
                                exchange(c, b"N")
                                c.retire()
                                assert exact(fresh, 1) == b"N" and fresh.recv(1) == b""

    def test_modes(self):
        modes()  # Actual blocking and CPython timeout controls from 009.
        with listener() as server, Session() as c:
            establish(c, server.getsockname())
            with accept(server) as peer:
                exchange(c, b"M")
                assert exact(peer, 1) == b"M"
                peer.sendall(b"K")
                assert c.service(monotonic() + 1) == b"K"
                assert c.service(monotonic() + .02) is None

    def test_churn(self):
        with listener() as server, Session() as c:
            address = server.getsockname()
            child = multiprocessing.get_context("spawn").Process(target=serve, args=(server, 1000))
            child.start()
            server.close()
            baseline = sample("client", 0)
            for i in range(1, 1001):
                establish(c, address)
                exchange(c, b"x")
                assert c.service(monotonic() + 2) == b"y"
                c.retire()
                if i % 250 == 0:
                    assert sample("client", i) == baseline
            child.join(5)
            assert child.exitcode == 0
            child.close()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    print(platform.platform(), platform.python_version())
    unittest.main(verbosity=2)
