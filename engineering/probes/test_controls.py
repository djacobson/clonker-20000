"""Timestamp replay and pipe-backed asyncio GPIO tests. No hardware required."""

import asyncio
import os
import time
import unittest
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from clonker.controls import monitor
from clonker.controls.buttons import NAV
from clonker.controls.decode import Decoder, INPUTS
from clonker.controls.encoders import Encoder, VOLUME, CUSTOM
from engineering.probes.legacy_gpio import baseline, consume, listen, Sequence
from clonker.controls.selectors import CONFIG, ROOMS

MS = 1_000_000


class Replay(unittest.TestCase):
    def start(self, *active, observe_hold=None):
        self.events = []
        levels = {p: p in active for p in INPUTS}
        self.d = Decoder(levels, 0, lambda *event: self.events.append(event),
                         observe_hold=observe_hold)

    def test_inventory(self):
        self.assertEqual(len(INPUTS), 21)
        self.assertEqual(set(INPUTS), set(range(4, 28)) - {14, 15, 21})
        self.assertEqual((VOLUME, CUSTOM, ROOMS, CONFIG), ((5, 11), (10, 22), (19, 13, 6), 23))

    def test_bounce_and_startup(self):
        self.start(17)
        self.d.edge(17, False, 500 * MS)
        self.d.edge(25, True, 520 * MS)
        self.d.edge(25, False, 540 * MS)
        self.d.edge(25, True, 545 * MS)
        self.d.advance(574 * MS)
        self.assertEqual(self.events, [("release", 17, None)])
        self.d.edge(25, False, 1000 * MS)
        self.d.advance(1029 * MS)
        self.assertEqual(self.events[-1], ("press", 25, None))
        self.d.advance(1030 * MS)
        self.assertEqual([e[0] for e in self.events], ["release", "press", "release"])

    def test_nav_release_wins_tie(self):
        for pin in NAV:
            for duration in (249, 250, 251):
                self.start(observe_hold=lambda p: self.events.append(("hold", p, None)))
                self.d.edge(pin, True, 0)
                self.d.edge(pin, False, (duration + 20) * MS)
                self.d.advance(600 * MS)
                expected = ["press"] + ["hold"] * (duration > 250) + ["release"]
                self.assertEqual([e[0] for e in self.events], expected)

    def test_default_stream_has_no_hold_deadline_or_notification(self):
        self.start()
        self.d.edge(17, True, 0)
        self.d.advance(30 * MS)
        self.assertIsNone(self.d.deadline)
        self.d.edge(17, False, 900 * MS)
        self.d.advance(910 * MS)
        self.assertEqual(self.events, [("press", 17, None), ("release", 17, None)])

    def test_delayed_batch_deadlines_before_detent(self):
        self.start()
        self.d.edge(17, True, 0)
        self.d.edge(CONFIG, True, MS)
        for pin, t in zip((11, 5, 11, 5), (2, 3, 4, 51)):
            self.d.edge(pin, not self.d.levels[pin], t * MS)
        self.assertEqual(self.events, [("press", 17, None), ("config", CONFIG, None),
                                       ("volume", 5, 1)])

    def test_rotaries_and_pushes(self):
        self.start()
        for (a, b), name, push in ((VOLUME, "volume", 9), (CUSTOM, "scroll", 27)):
            for i, pin in enumerate((b, a, b, a, a, b, a, b)):
                self.d.edge(pin, not self.d.levels[pin], i + push * MS)
            self.d.edge(push, True, push * MS + 10)
            self.assertEqual(self.events[-2:], [(name, a, 1), (name, b, -1)])
        self.d.advance(100 * MS)
        self.assertEqual(self.events[-2:], [("press", 9, None), ("press", 27, None)])

    def test_diagonal_repeat_and_backtrack(self):
        encoder = Encoder(0)
        self.assertEqual([encoder.sample(i) for i in (1, 2, 0, 0, 2, 0, 1, 3, 2)],
                         [0] * 8 + [1])

    def test_break_overlap_and_unassigned(self):
        self.start(19)
        s = self.d.selectors
        self.assertEqual(s.assigned_room({"room-1"}), "room-1")
        self.d.edge(13, True, 0)
        self.d.edge(19, False, 100 * MS)
        self.d.edge(13, False, 140 * MS)
        self.d.edge(13, True, 210 * MS)
        self.d.advance(259 * MS)
        self.assertEqual(s.room, 1)
        self.d.advance(260 * MS)
        self.assertEqual(s.room, 2)
        self.assertIsNone(s.assigned_room({"room-1"}))

    def test_handshake(self):
        for end, interrupt, expected in ((10100, False, 1), (10101, False, 0),
                                         (10100, True, 0)):
            self.start(CONFIG)
            self.d.advance(49 * MS)
            self.assertFalse(self.d.selectors.config)
            for i, t in enumerate((100, 200, 300, 400, 500, end)):
                if i:
                    self.d.edge((6, 13)[i % 2], False, t * MS)
                self.d.edge((13, 6)[i % 2], True, t * MS)
                self.d.advance((t + 50) * MS)
                if interrupt and i == 2:
                    self.d.edge(CONFIG, False, 351 * MS)
                    self.assertFalse(self.d.selectors.config)
                    self.d.edge(CONFIG, True, 352 * MS)
            kinds = [e[0] for e in self.events]
            self.assertEqual(kinds.count("handshake"), expected)
            if expected:
                self.assertEqual(kinds[-2:], ["room", "handshake"])

    def test_startup_and_mismatch(self):
        self.start(CONFIG, 13)
        self.d.advance(50 * MS)
        s = self.d.selectors
        for i, room in enumerate((3, 2, 3, 2, 3, 1, 3)):
            s.select(room, (100 + i * 100) * MS)
        self.assertEqual(s.progress, 0)
        self.assertNotIn("handshake", [e[0] for e in self.events])


class Request:
    def __enter__(self):
        self.fd, self.writer = os.pipe()
        self.edges = []
        self.levels = dict.fromkeys(INPUTS, False)
        return self

    def __exit__(self, *exc):
        os.close(self.fd)
        os.close(self.writer)
        self.closed = True

    def get_values(self, pins):
        return [SimpleNamespace(value=int(self.levels[p])) for p in pins]

    def wait_edge_events(self, timeout):
        assert timeout == 0
        return bool(self.edges)

    def read_edge_events(self, max_events):
        count = len(os.read(self.fd, max_events))
        batch, self.edges = self.edges[:count], self.edges[count:]
        return batch

    def send(self, seq, line, pin, active, when):
        self.levels[pin] = active
        self.edges.append(SimpleNamespace(
            global_seqno=seq, line_seqno=line, line_offset=pin,
            event_type=active, Type=SimpleNamespace(RISING_EDGE=True), timestamp_ns=when))
        os.write(self.writer, b"x")


class LegacyAcquisition(unittest.IsolatedAsyncioTestCase):
    def test_wrap_and_line_gap(self):
        seq = Sequence()
        seq.total = seq.lines[4] = 0xffffffff
        edge = SimpleNamespace(line_offset=4, global_seqno=0, line_seqno=0)
        self.assertTrue(seq.accept(edge))
        edge.global_seqno, edge.line_seqno = 1, 2
        self.assertFalse(seq.accept(edge))

    async def test_burst_loss_cancel_restart(self):
        for _ in range(2):
            request = Request()
            events = asyncio.Queue()
            task = asyncio.create_task(listen(lambda *e: events.put_nowait(e),
                                               events.put_nowait, lambda: request))
            async with asyncio.timeout(2):
                self.assertFalse(any((await events.get()).values()))
                now = time.monotonic_ns()
                for i in range(68):
                    request.send(i + 1, i // 2 + 1, (11, 5)[i % 2], i % 4 < 2, now + i)
                for _ in range(17):
                    self.assertEqual(await events.get(), ("volume", 5, 1))
                request.send(69, 1, 17, True, time.monotonic_ns())
                self.assertEqual(await events.get(), ("press", 17, None))
                request.send(71, 2, 17, False, time.monotonic_ns())
                self.assertEqual((await events.get())[0], "loss")
                self.assertFalse(any((await events.get()).values()))
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                self.assertTrue(request.closed)

    async def test_cross_line_loss_reseeds_once(self):
        sequence = Sequence()
        events = []
        with Request() as request:
            request.send(1, 1, 17, True, 10)
            # Missing release on 17, first evidence arrives on 25.
            request.levels[17] = False
            request.send(3, 1, 25, True, 30)
            decoder = Decoder(dict.fromkeys(INPUTS, False), 0, lambda *e: events.append(e))
            await consume(request, decoder, sequence, asyncio.Event(), 0)
            self.assertEqual([e[0] for e in events], ["loss"])
            levels, now = await baseline(request, sequence)
            self.assertTrue(levels[25])
            self.assertFalse(levels[17])
            request.send(4, 3, 17, True, now)
            request.send(5, 4, 17, False, now + 40 * MS)
            request.send(6, 6, 17, True, now + 80 * MS)  # fresh line gap
            decoder = Decoder(levels, now, lambda *e: events.append(e))
            await consume(request, decoder, sequence, asyncio.Event(), now)
            self.assertEqual([e[0] for e in events], ["loss", "press", "loss"])

    async def test_snapshot_race_and_late_interrupt(self):
        sequence = Sequence()
        events = []
        with Request() as request:
            read = request.get_values

            def racing_read(pins):
                values = read(pins)
                request.send(1, 1, 17, True, 1)
                request.get_values = read
                return values

            request.get_values = racing_read
            levels, now = await baseline(request, sequence)
            self.assertTrue(levels[17])
            self.assertEqual(sequence.total, 1)
            decoder = Decoder(levels, now, lambda *e: events.append(e))
            request.send(2, 1, 25, True, now - 1)
            await consume(request, decoder, sequence, asyncio.Event(), now)
            self.assertEqual([e[0] for e in events], ["loss"])
            self.assertIsNone(decoder.deadline)

    async def test_setup_failure_releases(self):
        request = Request()
        request.get_values = lambda pins: []
        with self.assertRaises(ValueError):
            await listen(None, None, lambda: request)
        self.assertTrue(request.closed)


class Monitor(unittest.TestCase):
    def test_standalone_output_and_interrupt(self):
        async def replay(emit, initial, *, observe_hold, observe, room_ids):
            self.assertEqual(room_ids, {"room-1"})
            observe("inhibited", None)
            observe("inhibited press", 17)
            observe("enabled", None)
            initial(dict.fromkeys(INPUTS, False))
            emit("press", 17, None)
            observe_hold(17)
            emit("release", 17, None)
            emit("volume", 11, 1)
            emit("scroll", 10, -1)
            emit("config", CONFIG, None)
            emit("room", 6, 3)
            emit("handshake", CONFIG, None)
            raise KeyboardInterrupt

        output = StringIO()
        with patch.object(monitor, "listen", replay), redirect_stdout(output):
            monitor.main()
        for line in ("Controls inhibited", "Up BCM 17 inhibited press", "Controls enabled",
                     "Rooms 2 and 3 unassigned", "Room open", "Mute (Volume push)", "Run (Custom Action push)",
                     "Up BCM 17 press", "held 250 ms", "Up BCM 17 release",
                     "Volume BCM 5/11 +1 detent clockwise",
                     "Custom Action BCM 10/22 -1 detent counterclockwise",
                     "CONFIG BCM 23", "Room 3 BCM 6", "DAVID SENT ME", "Stopped."):
            self.assertIn(line, output.getvalue())
