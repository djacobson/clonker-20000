"""Standalone Denon qualification. Only ephemeral IPv4 loopback peers."""

import socket
import unittest
from time import monotonic
from unittest.mock import patch

from clonker.devices.denon import Command, Denon, route, spacing_ns
from clonker.net.tcp_native import NativeSession


class Timing(unittest.TestCase):
    def test_curve(self):
        first = Command("MVUP", 0, 0, 1)
        for ms, expected in [
            (1, 25000000), (20, 25000000), (30, 32638889), (40, 38888889),
            (50, 43750000), (60, 47222223), (79, 49993056), (80, 50000000),
            (200, 50000000), (201, 50000000), (0, 50000000), (-1, 50000000),
        ]:
            current = Command("MVUP", ms * 1000000, 0, 1)
            self.assertEqual(spacing_ns(first, current), expected)
        for name, stamp in [("MVUP", None), ("MVDOWN", 1), ("MUON", 1)]:
            other = Command(name, stamp, 0, 1)
            self.assertEqual(spacing_ns(first, other), 50000000)
            self.assertEqual(spacing_ns(other, first), 50000000)

    def test_routes(self):
        path = "/goform/formiPhoneAppDirect.xml?MVUP"
        for kind, method, target in [
            ("toggle", "GET", path), ("custom", "POST", path),
            ("custom", "GET", path + "&x"), ("fundamental", "GET", path.lower()),
            ("custom", "GET", "/goform/formiPhoneAppDirect.xml?MV?"),
        ]:
            self.assertIsNone(route(kind, method, target))
        d = Denon()
        d.select("127.0.0.1:8080")
        self.assertEqual(d.endpoint, ("127.0.0.1", 23))
        with self.assertRaises(ValueError):
            d.start("MVUP\rMUON", monotonic() + 1)


class Peer(unittest.TestCase):
    def listen(self):
        server = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(server.close)
        server.settimeout(2)
        return server

    def select(self, server, http=80):
        self.d.select(f"127.0.0.1:{http}", tcp_port=server.getsockname()[1])

    def setUp(self):
        self.server = self.listen()
        self.d = Denon(adaptive_pacing=True)
        self.addCleanup(lambda: self.d.close())
        self.select(self.server)
        self.peer = None
        self.reports = []

    def send(self, name, stamp=None):
        op = self.d.start(name, monotonic() + 2, observed_ns=stamp)
        while self.d.pending:
            self.reports.extend(self.d.service(op.deadline))
        self.assertEqual(op.outcome, "complete")
        self.assertGreaterEqual(op.write.started, op.eligible)
        if self.peer is None:
            self.peer, _ = self.server.accept()
            self.addCleanup(self.peer.close)
            self.peer.settimeout(2)
        wire = self.peer.recv(len(name) + 1, socket.MSG_WAITALL)
        print("input_ns", stamp, "eligible", op.eligible, "ended", op.write.ended,
              "peer", monotonic(), wire)
        self.assertEqual(wire, name.encode("ascii") + b"\r")
        return op

    def receive(self, data):
        target = self.d.session.received + len(data)
        self.peer.sendall(data)
        limit = monotonic() + 2
        while self.d.session.received < target:
            self.assertLess(monotonic(), limit)
            self.reports.extend(self.d.service(limit))

    def test_default_unpaced(self):
        self.d.close()
        self.d = Denon()
        self.select(self.server)
        for name in ("MVUP", "MVUP", "MUOFF", "MVDOWN"):
            self.assertEqual(self.send(name).eligible, 0)
        self.d.close()
        self.assertEqual(self.peer.recv(1), b"")

    def test_mapping_and_reuse(self):
        for kind in ("fundamental", "custom"):
            for name in "MVUP MVDOWN MUON MUOFF MSQUICK1 MSQUICK2 MSQUICK3 MSMOVIE".split():
                self.select(self.server, 8080 if kind == "custom" else 80)
                mapped = route(kind, "GET", "/goform/formiPhoneAppDirect.xml?" + name)
                self.assertEqual(mapped, name)
                self.send(mapped)
        self.d.close()
        self.assertEqual(self.peer.recv(1), b"")

    def test_burst(self):
        self.send("MV?")
        self.receive(b"MV4")
        self.assertEqual(self.reports, [])
        self.receive(b"05\rMUOFF\r" + b"x" * 257)
        self.receive(b"MV99\rMV")
        self.assertEqual(self.reports, [b"MV405", b"MUOFF"])
        for name, ms, delay in [
            ("MVUP", 0, .05), ("MVUP", 20, .025), ("MVUP", 40, .025),
            ("MVDOWN", 60, .05), ("MVDOWN", 80, .025), ("MVDOWN", 280, .05),
            ("MUON", 290, .05), ("MVDOWN", 300, .05),
        ]:
            self.peer.sendall(b"40\rMV")
            op = self.send(name, ms * 1000000)
            self.assertEqual(self.d.eligible, op.write.ended + delay)
        self.assertEqual(self.reports[2:], [b"MV40"] * 8)

    def test_replace(self):
        self.send("MV?")
        self.receive(b"old")
        pending = self.d.start("MVUP", monotonic() + 2)
        with self.assertRaises(RuntimeError):
            self.d.start("MVDOWN", monotonic() + 2)
        self.server = self.listen()
        self.select(self.server)
        self.assertEqual(pending.outcome, "cancelled")
        self.assertEqual(self.peer.recv(1), b"")
        self.peer = None
        self.send("MUOFF")
        self.receive(b"new\r")
        self.assertEqual(self.reports, [b"new"])

    def test_cancel_and_expire(self):
        self.send("MV?")
        op = self.d.start("MVUP", monotonic() + 2)
        self.d.cancel()
        self.assertEqual(op.outcome, "cancelled")
        self.assertEqual(self.peer.recv(1), b"")
        self.peer = None
        self.send("MV?")
        ended = self.d.session.write.ended
        with patch("clonker.devices.denon.monotonic", return_value=ended) as clock:
            op = self.d.start("MUON", ended + .01)
            self.d.service()
            self.assertIsNone(op.write)
            clock.return_value = op.deadline
            with self.assertRaises(TimeoutError):
                self.d.service()
        self.assertEqual(op.outcome, "failed")
        self.assertIsNone(op.write)
        self.assertEqual(self.peer.recv(1), b"")

    def test_replace_partial(self):
        self.send("MV?")
        stream = self.d.session

        def send_prefix():
            stream.write.accepted = stream._sock.send(b"MV")
            stream.write.calls += 1

        op = self.d.start("MVUP", monotonic() + 2)
        with patch.object(stream, "_send", send_prefix):
            while not op.write or not op.write.accepted:
                self.d.service(op.deadline)
        self.server = self.listen()
        self.select(self.server)
        self.assertEqual((op.outcome, op.write.outcome), ("cancelled", "cancelled"))
        self.assertEqual(self.peer.recv(2, socket.MSG_WAITALL), b"MV")
        self.assertEqual(self.peer.recv(1), b"")
        self.peer = None
        self.send("MUOFF")
        self.d.close()
        self.assertEqual(self.peer.recv(1), b"")

    def test_disconnect(self):
        self.send("MV?")
        self.peer.shutdown(socket.SHUT_WR)
        with self.assertRaises(EOFError):
            self.d.service(monotonic() + 2)
        self.assertIsNone(self.d.session.endpoint)
        self.peer = None
        self.send("MUON")

    def test_uncertain(self):
        self.send("MV?")
        stream = self.d.session
        send = stream._send

        def fail_after_send():
            send()
            raise OSError("injected after acceptance")

        op = self.d.start("MVUP", monotonic() + 2)
        with patch.object(stream, "_send", fail_after_send), self.assertRaises(OSError):
            while self.d.pending:
                self.d.service(op.deadline)
        self.assertEqual((op.outcome, op.write.accepted), ("failed", 5))
        self.assertEqual(self.peer.recv(5, socket.MSG_WAITALL), b"MVUP\r")
        self.assertEqual(self.peer.recv(1), b"")
        self.assertEqual(self.d.service(), [])
        self.peer = None
        self.send("MV?")
        self.d.close()
        self.assertEqual(self.peer.recv(1), b"")

    def test_native(self):
        session = NativeSession()
        self.d = Denon(session, adaptive_pacing=True,
                       volume_mode="nonblocking", discrete_mode=.1)
        self.select(self.server)
        with patch.object(session, "start_write", wraps=session.start_write) as start:
            self.send("MUON")
            self.send("MVDOWN")
            self.assertEqual([call.kwargs["mode"] for call in start.call_args_list],
                             [.1, "nonblocking"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
