"""Synthetic Denon turns with a manual monotonic clock and no sockets."""

import unittest
from unittest.mock import Mock, patch

from clonker.devices.denon import Denon
from clonker.net.tcp import Operation


class Pacing(unittest.TestCase):
    def setUp(self):
        self.clock = self.enterContext(patch("clonker.devices.denon.monotonic"))
        self.clock.return_value = 10.0
        self.stream = Mock(endpoint=None, pending=None)
        self.stream.service.return_value = b""
        self.stream.start_write.side_effect = self.write

    def write(self, data, deadline):
        return Operation(self.clock(), deadline, len(data), len(data),
                         outcome="complete", ended=self.clock())

    def select(self, **options):
        self.d = Denon(self.stream, **options)
        self.d.select("127.0.0.1")
        self.stream.endpoint = self.d.endpoint
        self.stream.connected = True

    def send(self, name, ms, delay_ns):
        op = self.d.start(name, 20, observed_ns=ms * 1_000_000)
        count = self.stream.start_write.call_count
        if op.eligible:
            self.clock.return_value = op.eligible - .000001
            self.d.service(20)
            self.stream.service.assert_called_with(op.eligible)
            self.assertEqual(self.stream.start_write.call_count, count)
            self.clock.return_value = op.eligible

        self.d.service()
        self.assertEqual(op.outcome, "complete")
        self.assertEqual(self.stream.start_write.call_count, count + 1)
        self.stream.start_write.assert_called_with((name + "\r").encode(), 20)
        expected = op.write.ended + delay_ns / 1e9 if delay_ns else 0
        self.assertEqual(self.d.eligible, expected)

    def test_default_immediate(self):
        self.select()
        with patch("clonker.devices.denon.spacing_ns") as curve:
            for ms, name in enumerate(("MVUP", "MVUP", "MUON", "MVDOWN")):
                self.send(name, ms, 0)
            curve.assert_not_called()

    def test_gesture(self):
        self.select(adaptive_pacing=True)
        for name, ms, delay in [
            ("MVUP", 0, 50_000_000),
            ("MVUP", 40, 38_888_889),
            ("MVUP", 41, 25_000_000),
            ("MVDOWN", 42, 50_000_000),
            ("MVDOWN", 62, 25_000_000),
            ("MVDOWN", 262, 50_000_000),
            ("MVDOWN", 282, 25_000_000),
            ("MUOFF", 283, 50_000_000),
            ("MVDOWN", 284, 50_000_000),
        ]:
            self.send(name, ms, delay)
        self.d.service()
        self.assertEqual(self.stream.start_write.call_count, 9)

    def test_close(self):
        self.select(adaptive_pacing=True)
        self.send("MVUP", 0, 50_000_000)
        self.d.close()
        self.stream.endpoint = None
        self.assertEqual(self.d.eligible, 0)
        self.d.select("127.0.0.1")
        self.stream.endpoint = self.d.endpoint
        self.send("MVUP", 10, 50_000_000)

    def test_uncertain_prefix(self):
        self.select(adaptive_pacing=True)
        self.send("MVUP", 0, 50_000_000)
        self.clock.return_value = self.d.eligible
        op = self.d.start("MVUP", 20, observed_ns=10_000_000)
        self.stream.start_write.side_effect = None
        self.stream.start_write.return_value = Operation(
            self.clock(), 20, requested=5, accepted=2, outcome="failed")
        self.stream.service.side_effect = OSError("lost stream")
        with self.assertRaises(OSError):
            self.d.service()
        self.assertEqual(op.outcome, "failed")
        self.assertEqual(op.write.accepted, 2)
        self.assertIsNone(self.d.pending)
        self.assertEqual(self.d.eligible, 0)
        self.stream.endpoint = None
        self.d.service()
        self.stream.begin.assert_not_called()
        self.assertEqual(self.stream.start_write.call_count, 2)
