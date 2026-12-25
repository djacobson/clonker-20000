"""Linux loopback only. PYTHONPATH=. timeout -k 2 30 python3 -B engineering/probes/qualify_011.py"""

import os
import platform
import select
import socket
import unittest
from concurrent.futures import ThreadPoolExecutor
from statistics import median
from time import sleep
from time import monotonic
from timeit import repeat
from unittest.mock import patch

from qualify_010 import Session, accept, establish, exact, exchange, listener
from clonker.net.tcp_native import NativeSession

MODES = ("nonblocking", "blocking", 0.5)


def check_mode(sock, mode="nonblocking"):
    expected = {"nonblocking": 0, "blocking": None}.get(mode, mode)
    assert sock.gettimeout() == expected
    assert os.get_blocking(sock.fileno()) == (mode == "blocking")


def observed_call(name, mode):
    original = getattr(socket.socket, name)

    def observed(sock, *args):
        check_mode(sock, mode)
        return original(sock, *args)

    return patch.object(socket.socket, name, observed)


def delayed(call, delay, *args):
    sleep(delay)
    return call(*args)


class Comparison(unittest.TestCase):
    def test_persistent(self):
        for mode in MODES:
            with self.subTest(mode=mode), listener() as server, NativeSession(mode) as c:
                method = "connect_ex" if mode == "nonblocking" else "connect"
                with observed_call(method, mode):
                    establish(c, server.getsockname())
                with accept(server) as peer:
                    raw = c._sock
                    check_mode(raw)
                    peer.sendall(b"!")
                    with observed_call("recv", mode):
                        assert c.service(monotonic() + 1) == b"!"
                    check_mode(raw)
                    for _ in range(100):
                        exchange(c, b"V+\r")
                    assert exact(peer, 300) == b"V+\r" * 100
                    for _ in range(10):
                        for selected in MODES:
                            op = c.start_write(b"SET\r", monotonic() + 2, mode=selected)
                            self.assertRaises(RuntimeError, c.take)
                            self.assertRaises(RuntimeError, c.start_write, b"x", op.deadline)
                            with observed_call("send", selected):
                                while c.pending:
                                    c.service(op.deadline)
                            assert op.accepted == 4 and exact(peer, 4) == b"SET\r"
                            check_mode(raw)
                            peer.sendall(b"K")
                            assert c.service(monotonic() + 1) == b"K"
                    with c.take() as transferred:
                        assert transferred is raw
                        check_mode(transferred)
                        self.assertRaises(RuntimeError, c.take)

    def test_admission_and_continuity(self):
        invalid = (False, 1, 0.0, -1.0, float("nan"), float("inf"), 1e30, "auto", [])
        for mode in invalid:
            self.assertRaises(ValueError, NativeSession, mode)
        with listener() as server, NativeSession(0.5) as c:
            establish(c, server.getsockname())
            with accept(server) as peer:
                end = monotonic() + 3
                for mode in invalid:
                    self.assertRaises(ValueError, c.start_write, b"x", end, mode=mode)
                self.assertRaises(TimeoutError, c.start_write, b"x", 0, mode="blocking")
                op = c.start_write(b"ABC", end, mode="blocking")
                send = socket.socket.send

                def short(sock, data):
                    check_mode(sock, "blocking")
                    return send(sock, data[:1])

                with patch.object(socket.socket, "send", short):
                    c.service(end)
                    assert op.accepted == 1
                    check_mode(c._sock)
                    self.assertRaises(RuntimeError, c.start_write, b"x", end, mode="nonblocking")
                    self.assertRaises(ValueError, c.start_write, b"x", end, mode="bad")
                    peer.sendall(b"!")
                    with observed_call("recv", 0.5):
                        assert c.service(end) == b"!"
                    while c.pending:
                        c.service(end)
                assert op.accepted == op.calls == 3
                with observed_call("send", 0.5):
                    exchange(c, b"D")
                assert exact(peer, 4) == b"ABCD"
                check_mode(c._sock)

    def test_receive_transition_failure(self):
        for method, mode in (("setblocking", "blocking"), ("settimeout", 0.5)):
            with self.subTest(mode=mode), listener() as server, NativeSession(mode) as c:
                establish(c, server.getsockname())
                with accept(server) as peer:
                    raw = c._sock
                    peer.sendall(b"!")
                    op = c.start_write(b"x", monotonic() + 2)
                    fault = BlockingIOError("mode change")
                    with patch.object(socket.socket, method, side_effect=fault):
                        with self.assertRaises(RuntimeError) as caught:
                            c.service(op.deadline)
                    assert caught.exception.__cause__ is fault
                    assert "receive" in caught.exception.__notes__[0]
                    assert op.outcome == "failed" and op.accepted == op.calls == 0
                    assert raw.fileno() == -1
                    self.assertRaises(RuntimeError, c.take)

    def test_primary_send_failure(self):
        with listener() as server, NativeSession() as c:
            establish(c, server.getsockname())
            with accept(server):
                raw = c._sock
                op = c.start_write(b"x", monotonic() + 2, mode=0.5)
                fault = BrokenPipeError("primary")
                with patch.object(socket.socket, "send", side_effect=fault), patch.object(
                        socket.socket, "setblocking", side_effect=OSError("restore")):
                    with self.assertRaises(BrokenPipeError) as caught:
                        c.service(op.deadline)
                assert caught.exception is fault and raw.fileno() == -1
                assert op.accepted == 0 and op.outcome == "failed"

    def test_pressure_cancel_and_recover(self):
        for mode in MODES:
            with self.subTest(mode=mode), listener() as server, NativeSession() as c:
                server.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
                establish(c, server.getsockname())
                with accept(server) as peer:
                    raw = c._sock
                    raw.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 4096)
                    op = c.start_write(b"x" * 200000, monotonic() + 3, mode=mode)
                    # Blocking send needs an independently draining peer.
                    if mode == "blocking":
                        with ThreadPoolExecutor(1) as pool:
                            drain = pool.submit(delayed, exact, .06, peer, 65536)
                            c.service(op.deadline)
                            assert drain.result() == b"x" * 65536
                        assert op.accepted == 65536
                    else:
                        c.service(op.deadline)
                        assert 0 < op.accepted < 65536
                    print(mode, "first accepted / send ms", op.accepted, op.longest_send * 1000)
                    check_mode(raw)
                    assert c.pending is op
                    c.retire()
                    assert op.outcome == "cancelled" and raw.fileno() == -1
                establish(c, server.getsockname())
                with accept(server) as fresh:
                    exchange(c, b"N")
                    assert exact(fresh, 1) == b"N"
                self.assertRaises(EOFError, c.service, monotonic() + 1)
                assert not c.connected

    def test_stale_readiness(self):
        # Force a false readable indication. All recv calls are real.
        for mode in MODES:
            with self.subTest(mode=mode), listener() as server, NativeSession(mode) as c:
                establish(c, server.getsockname())
                with accept(server) as peer, patch("select.poll") as poll:
                    raw = c._sock
                    poll.return_value.poll.return_value = [(raw.fileno(), select.POLLIN)]
                    op = c.start_write(b"x", monotonic() + .05)
                    if mode == "nonblocking":
                        assert c.service() is None and c.pending is op
                        check_mode(raw)
                        c.retire()
                        assert op.outcome == "cancelled"
                        continue
                    with ThreadPoolExecutor(1) as pool:
                        if mode == "blocking":
                            release = pool.submit(delayed, peer.sendall, .15, b"R")
                        with self.assertRaises(TimeoutError) as caught:
                            c.service()
                        if mode == "blocking":
                            release.result()
                    if mode == "blocking":
                        assert c.received == 1
                    else:
                        assert c.received == 0 and op.ended - op.started < mode
                    print(mode, "elapsed ms", (op.ended - op.started) * 1000)
                    assert op.ended >= op.deadline and op.outcome == "failed"
                    assert op.accepted == 0 and raw.fileno() == -1
                    assert "receive" in caught.exception.__notes__[0]

    def test_restore_failure(self):
        with listener() as server, NativeSession() as c:
            establish(c, server.getsockname())
            with accept(server) as peer:
                raw = c._sock
                original = socket.socket.setblocking

                def fail_restore(sock, flag):
                    if not flag:
                        raise OSError("injected restore failure")
                    original(sock, flag)

                op = c.start_write(b"A", monotonic() + 2, mode="blocking")
                with patch.object(socket.socket, "setblocking", fail_restore):
                    with self.assertRaisesRegex(OSError, "restore failure") as caught:
                        c.service(op.deadline)
                assert f"operation={op}" in caught.exception.__notes__[0]
                assert op.accepted == 1 and op.outcome == "complete"
                assert raw.fileno() == -1 and not c.connected
                assert exact(peer, 1) == b"A" and peer.recv(1) == b""

    def test_idle(self):
        print(platform.platform(), platform.python_version())
        with listener() as server, Session() as c:
            establish(c, server.getsockname())
            with accept(server):
                poll = select.poll()
                poll.register(c._sock, select.POLLIN)

                def fresh():
                    current = select.poll()
                    current.register(c._sock, select.POLLIN)
                    return current.poll(0)

                for label, call in (("reused", lambda: poll.poll(0)),
                                    ("fresh", fresh), ("service", c.service)):
                    assert not call()
                    print(label, "ns/call", round(median(repeat(call, number=20000, repeat=5)) * 50000))


if __name__ == "__main__":
    unittest.main(verbosity=2)
