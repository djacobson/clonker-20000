"""Time Snapshot through the physical reader, feedback and OLED renderer."""

from datetime import datetime
from unittest import TestCase
from unittest.mock import patch

from clonker.controls.encoders import CUSTOM, VOLUME
from clonker.controls.selectors import CONFIG
from clonker.display import Display, Frame, IDLE
from clonker.display.render import render
from .qualify_097 import PipeFixture


class Clock(TestCase):
    @patch("clonker.display.exists", return_value=True)
    @patch("clonker.display.datetime")
    def test_local_ink_and_idle(self, clock, marker):
        display = Display(None)
        state = display._state
        for hour, minute, digits, suffix in [(0, 0, "12:00", "AM"), (12, 5, "12:05", "PM"),
                                             (21, 29, "9:29", "PM"), (11, 11, "11:11", "AM")]:
            clock.now.return_value = datetime(2026, 1, 1, hour, minute)
            display.snapshot()
            frame = state.message
            self.assertEqual(frame, Frame(digits, meridiem=suffix))
            image = render(frame)
            self.assertEqual(image.size, (128, 64))
            x, y, right, bottom = image.getbbox()
            self.assertAlmostEqual(x + right, 128, delta=2)
            self.assertAlmostEqual(y + bottom, 64, delta=2)
            self.assertGreaterEqual(bottom - y, 48)
            self.assertEqual(state.current(state.blank - IDLE / 2), (frame, state.blank))
            self.assertEqual(state.current(state.blank), (None, None))
        self.assertEqual(clock.now.call_count, 4)

    def test_worker_only_presents_then_blanks(self):
        display = Display(None)
        now = 0
        updates = []

        class Panel:
            def update(self, frame):
                updates.append((now, frame))
                if frame is None:
                    display._stop = True

        def wait(delay):
            nonlocal now
            now += delay
            self.assertLessEqual(now, IDLE)

        with patch("clonker.display.exists", return_value=True), patch(
                "clonker.display.monotonic", lambda: now), patch.object(display._changed, "wait", wait):
            display.snapshot()
            first = display._state.message
            display._refresh(Panel())
        self.assertEqual(updates, [(0, first), (IDLE, None)])

    def test_uncertain(self):
        display = Display(None)
        with patch("clonker.display.exists", return_value=False), patch("clonker.display.datetime") as clock:
            display.snapshot()
            clock.now.assert_not_called()
            self.assertEqual(display._state.message, Frame("Time unavailable"))
        with patch("clonker.display.exists", side_effect=OSError):
            display.snapshot()
            self.assertIsNone(display.error)
            self.assertEqual(display._state.message, Frame("Time unavailable"))


class Selection(PipeFixture):
    async def test_ring_and_silent_release(self):
        await self.boot()
        d = self.graph.dispatcher
        state = self.r.feedback.display._state
        actions = d.room.custom_actions
        self.assertGreater(len(actions), 1)
        with patch("clonker.display.exists", return_value=True), patch("clonker.display.datetime") as clock:
            clock.now.return_value = datetime(2026, 1, 1, 21, 29)
            self.turn(CUSTOM, -1)
            self.assertEqual(state.message, Frame("9:29", meridiem="PM"))
            clock.now.return_value = datetime(2026, 1, 1, 21, 30)
            self.tap(27)
            self.assertEqual(state.message.text, "9:29")
            state.blank = 0
            self.tap(27)
            self.assertEqual(state.current(1), (None, None))
            clock.now.assert_called_once()
            self.turn(CUSTOM, -1)
            self.assertIs(d.scroll(), actions[-1])
            self.turn(CUSTOM)
            self.assertEqual(state.message.text, "9:30")
            self.button(27, True)
            self.turn(CUSTOM)
            self.button(27, False)
            self.assertIs(d.scroll(), actions[0])
            for action in actions[1:]:
                self.turn(CUSTOM)
                self.assertIs(d.scroll(), action)
            self.turn(CUSTOM)
            self.turn(CUSTOM, -1)
            self.assertIs(d.scroll(), actions[-1])
            self.assertEqual(clock.now.call_count, 3)
        self.assertFalse(d.progress())
        self.assertFalse(self.requests)

    async def test_positions_and_config(self):
        del self.data["rooms"]["room-2"]
        self.data["rooms"]["room-3"]["custom_actions"] = []
        await self.boot(None)
        state = self.r.feedback.display._state
        with patch("clonker.display.exists", return_value=False) as marker:
            self.turn(CUSTOM)
            marker.assert_not_called()
            for room in (2, 3):
                self.select(room)
                self.turn(CUSTOM)
                self.assertEqual(state.message, Frame("Time unavailable"))
                self.tap(27)
                if room == 2:
                    self.turn(VOLUME)
                    self.tap(7)
                    self.assertIsNone(self.input.room)
                self.turn(CUSTOM, -1)
                self.assertEqual(state.message.text, "No customs")
                self.turn(CUSTOM)
            self.select(1)
            self.assertFalse(self.input.snapshot)
            self.turn(CUSTOM, -1)
            self.button(27, True)
            self.tap(9)
            self.button(27, False)
            self.assertIn("Mute", state.message.text)
            self.edge(CONFIG, True)
            self.tick(50)
            self.turn(CUSTOM)
            self.assertEqual(state.message.text, "CONFIG")
            self.edge(CONFIG, False)
            self.tick(50)
            self.tap(27)
            self.assertEqual(marker.call_count, 5)
        self.assertFalse(self.graph.dispatcher.progress())
        self.assertFalse(self.requests)
