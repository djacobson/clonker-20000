"""Physical application, controlled GPIO, loopback and worker-owned fake panels."""

import asyncio
import threading
from functools import partial
from time import monotonic
from unittest.mock import patch

from clonker import config_json, main
from clonker.actions import Outcome, Result, Terminal
from clonker.controls.encoders import CUSTOM, VOLUME
from clonker.controls.selectors import CONFIG
from clonker.display import Frame
from clonker.system import diagnostic_catalog as events
from .qualify_046 import until
from .qualify_097 import PipeFixture
from .test_display import Fake


class Feedback(PipeFixture):
    async def boot(self, *args):
        await super().boot(*args)
        self.display = self.r.feedback.display
        self.state = self.display._state
        self.d = self.graph.dispatcher

    def ordinary(self, text, heading="", inverted=False):
        self.assertEqual(self.state.message, Frame(text, heading, inverted=inverted))

    def pressure(self, pin):
        # One notification per pass, ending at the original phase.
        start = self.reader.lines[pin]
        for i in range(1, 7):
            self.pipe.send(i, start+i, pin, bool(i % 2), self.now)
        read = self.pipe.read_edge_events
        with patch.object(self.pipe, "read_edge_events", lambda max_events: read(1)):
            self.tick()
            self.tick()
            self.assertIsNotNone(self.reader.deferred.started)
            self.tick()
        self.assertFalse(self.input.recovery.losses)
        self.assertEqual(self.input.room, "room-1")

    async def test_rotary_selection_guard(self):
        self.room["custom_actions"] = self.room["custom_actions"][:1]
        await self.boot()
        self.pressure(VOLUME[0])
        self.assertFalse(self.input.interlocked)
        self.pressure(CUSTOM[1])
        self.assertTrue(self.input.interlocked)
        self.pressure(VOLUME[0])
        self.assertTrue(self.input.interlocked)
        self.edge(CUSTOM[1], True)
        self.tap(27)
        self.ordinary("Scroll first", "Den")
        self.assertFalse(self.d.progress())
        for pin in (CUSTOM[0], CUSTOM[1], CUSTOM[0]):
            self.edge(pin, not self.pipe.levels[pin])
        self.assertTrue(self.input.snapshot and self.input.interlocked)
        self.turn(CUSTOM)
        self.assertFalse(self.input.interlocked)
        self.tap(27)
        self.assertEqual(len(self.d.progress()), 1)
        self.d.cancel()

    async def test_run_on_release_only(self):
        await self.boot()
        self.button(27, True)
        self.tick(5000)
        self.ordinary("RUN", "Den")
        self.assertFalse(self.d.progress())
        self.button(27, False)
        self.input.emit("release", 27, None)
        self.assertEqual(len(self.d.progress()), 1)
        self.d.cancel()

    async def test_shift_predictions_without_selection(self):
        self.room["custom_actions"] = []
        await self.boot()
        with patch("clonker.actions.emit") as record:
            self.button(27, True)
            self.button(26, True)
            self.tick(1000)
            self.ordinary("Next Pwr: OFF", "Den")
            record.assert_called_once_with(events.LOCAL_CORRECTION, "room-1",
                                           "power-toggle", "applied", True, False)
            self.button(26, False)
            self.tap(26)
            self.ordinary("Next Pwr: ON", "Den")
            self.tap(9)
            self.button(27, False)
            self.ordinary("Next Mute: OFF", "Den")
            self.assertEqual(record.call_count, 3)
        self.select(3)
        with patch("clonker.actions.emit") as record:
            self.button(27, True)
            self.tap(9)
            self.button(27, False)
            self.ordinary("Mute unavailable", "Room 3")
            record.assert_called_once_with(events.LOCAL_CORRECTION, "room-3",
                                           "mute-toggle", "unavailable", None, None)
        self.assertFalse(self.d.status()["peak_outstanding"])
        self.assertFalse(self.requests)
        self.assertTrue(self.commands.empty())

    async def test_unavailable_consumes_selected_recipe(self):
        self.actions["power-toggle"] = self.data["rooms"]["room-3"]["actions"]["power-toggle"]
        await self.boot()
        self.assertTrue(self.d.scroll().configured)
        self.button(27, True)
        self.tap(26)
        self.button(27, False)
        self.ordinary("Pwr unavailable", "Den")
        self.assertFalse(self.d.status()["peak_outstanding"])

    async def test_hold_preserves_ordinary_controls(self):
        await self.boot()
        with patch.object(self.d, "submit", wraps=self.d.submit) as submit:
            self.button(27, True)
            self.tap(17)
            submit.assert_called_once_with("nav-up", source="controls")
            self.button(27, False)
            self.button(27, True)
            self.turn(VOLUME)
            self.assertEqual(submit.call_count, 2)
            self.button(27, False)
            self.button(27, True)
            self.turn(CUSTOM)
            self.button(27, False)
            self.button(27, True)
            self.tap(26)
            self.button(27, False)
            self.assertEqual([c.args[0] for c in submit.call_args_list], ["nav-up", "volume-up"])
            self.assertEqual(self.d.scroll().name, "Music")
            self.ordinary("Next Pwr: OFF", "Den")
        self.d.cancel()

    async def test_cancel_requires_fresh_shift(self):
        await self.boot()
        self.button(27, True)
        self.input.emit("cancel", 27, None)
        with patch.object(self.d, "correct_toggle") as correct, patch.object(self.d, "submit") as submit:
            self.tap(26)
            correct.assert_not_called()
            self.button(27, False)
            submit.assert_called_once_with("power-toggle", source="controls")

    async def test_shift_invalidation(self):
        await self.boot(1, (27,))
        self.button(27, False)
        self.button(27, True)
        self.select(None)
        self.tap(26)
        self.select(1)
        self.button(27, False)
        self.button(27, True)
        self.edge(CONFIG, True)
        self.tick(50)
        self.tap(9)
        self.button(27, False)
        self.edge(CONFIG, False)
        self.tick(50)
        self.button(27, True)
        self.input.rearm()
        self.tick()
        self.tick(50)
        self.button(27, False)
        self.button(27, True)
        self.edge(17, True, 2)
        self.tick(50)
        self.button(27, False)
        self.assertTrue(self.input.interlocked)
        self.assertFalse(self.d.status()["peak_outstanding"])
        self.button(27, True)
        self.tap(9)
        self.ordinary("Next Mute: OFF", "Den")
        self.button(27, False)
        self.turn(CUSTOM)
        self.turn(CUSTOM, -1)
        self.button(27, True)
        self.r.shutdown()
        self.input.emit("release", 27, None)
        self.assertFalse(self.d.status()["peak_outstanding"])

    async def test_selection_and_handshake(self):
        del self.data["rooms"]["room-2"]
        await self.boot()
        self.ordinary("RUN", "Den")
        self.turn(CUSTOM)
        self.ordinary("Music", "Den")
        self.assertEqual(self.d.status()["peak_outstanding"], 0)
        self.assertFalse(self.requests)
        self.select(2)
        self.ordinary("Unassigned", "RUN")
        self.select(3)
        self.tap(7)
        self.ordinary("No action", "Room 3")
        self.edge(CONFIG, True)
        self.tick(50)
        await until(lambda: self.r.admin)
        self.ordinary("CONFIG")
        with patch.object(self.r.reports, "trigger") as capture:
            for n in (2, 3, 2, 3, 2, 3):
                self.select(n)
                if n == 2:
                    self.ordinary("Unassigned", "CONFIG")
                elif not self.input.handshakes:
                    self.ordinary("CONFIG")
            self.ordinary("DAVID SENT ME")
            capture.assert_not_called()
        await self.action()
        await self.d.join()
        self.ordinary("DAVID SENT ME")
        self.edge(CONFIG, False)
        await until(lambda: self.r.actual == "run")
        self.tick()
        self.tick(50)
        self.ordinary("RUN", "Room 3")

    async def test_slow_output_and_release(self):
        fake = Fake()
        fake.gate.clear()
        self.open_panel.side_effect = fake.open
        try:
            await self.boot()
            await until(lambda: "display" in fake.events)
            for _ in range(12):
                self.turn(VOLUME)
            self.ordinary("volume up", "Den", True)
            self.assertEqual(self.d.status()["pending"], 12)
            await self.d.join()
            self.ordinary("volume up", "Den")
            for _ in range(12):
                await self.wire(b"MVUP")
            self.r.shutdown()
            await until(lambda: self.display._stop)
            self.assertTrue(self.pipe.closed)
            self.assertFalse(self.task.done())
        finally:
            fake.gate.set()
        self.assertEqual(await self.finish(), 0)
        self.assertEqual(fake.events[-2:], ["hide", "close"])
        self.assertEqual(len(fake.threads), 1)
        self.assertNotIn(threading.get_ident(), fake.threads)
        self.assertIsNone(self.r.feedback.display)

    async def test_idle_and_admission(self):
        with patch.object(main, "Dispatcher", partial(main.Dispatcher, capacity=1)):
            await self.boot()
        with self.display._changed:
            self.state.blank = 0
            self.display._changed.notify()
        await until(lambda: self.panel.hide.called)
        self.tap(7)
        self.ordinary("home", "Den", True)
        self.turn(VOLUME)
        self.ordinary("Queue full", "Den")
        await self.d.join()
        await until(lambda: self.panel.show.called)
        self.assertEqual(self.paths(), [b"POST /keypress/Home"])
        self.ordinary("Queue full", "Den")
        self.d.exclude(lambda command: True)
        self.tap(27)
        self.ordinary("Unavailable", "Den")
        self.assertIsNone(self.state.notice)

    async def test_step_before_cleanup_and_done(self):
        self.steps.pop()
        self.steps[0]["wait_after_ms"] = 0
        await self.boot()
        gate = asyncio.Event()

        async def cleanup(op, result):
            await gate.wait()

        with patch.object(self.graph.router, "cleanup", cleanup):
            self.tap(27)
            self.ordinary("Movie", "Den", True)
            try:
                await until(lambda: self.state.message.text == "1/1 accepted")
                self.ordinary("1/1 accepted", "Den")
            finally:
                gate.set()
            await self.d.join()
        self.ordinary("Done: Movie", "Den")

    async def test_uncertain_and_cleanup(self):
        self.steps.append(self.steps[-1].copy())
        await self.boot()
        with patch.object(self.graph.router, "execute", side_effect=[
                Result(Outcome.ACCEPTED), Result(Outcome.UNCERTAIN)]), patch.object(
                self.graph.router, "cleanup", side_effect=[None, OSError()]):
            self.tap(27)
            self.select(2)
            await self.d.join()
        self.assertEqual(self.state.notice, Frame("Cleanup! Movie", "Den", "1/3 OK 2? 1 skip"))
        self.ordinary("RUN", "Sunroom")

    async def test_cleanup_after_all_accepted(self):
        await self.boot()
        with patch.object(self.graph.router, "cleanup", side_effect=[None, OSError()]):
            self.tap(27)
            await self.d.join()
        self.assertEqual(self.state.notice, Frame("Cleanup! Movie", "Den", "2/2 OK"))
        self.assertEqual(self.state.message, self.state.room)

    async def test_promotion_and_stale_success(self):
        await self.boot()
        self.tap(27)
        self.button(17, True)
        self.turn(CUSTOM)
        await until(lambda: b"POST /keydown/Up" in self.paths())
        self.button(17, False)
        await self.d.join()
        self.ordinary("Music", "Den")

    async def test_replacement_and_latest_ordinary(self):
        fake = Fake()
        fake.gate.clear()
        self.open_panel.side_effect = fake.open
        try:
            await self.boot()
            await until(lambda: "display" in fake.events)
            self.tap(27)
            self.d.cancel()
            first = self.state.notice
            self.assertEqual(first.detail, "0/2 OK halt 2 skip")
            self.turn(CUSTOM)
            self.tap(27)
            self.d.cancel()
            latest = self.state.notice
            self.assertIsNot(first, latest)
            self.assertEqual(latest.text, "Stopped: Music")
            self.select(2)
            self.turn(VOLUME)
            await self.d.join()
            self.assertIsNone(self.state.dismiss)
            self.ordinary("volume up", "Sunroom")
        finally:
            released = monotonic()
            fake.gate.set()
        await until(lambda: self.state.dismiss is not None)
        end = self.state.dismiss
        self.assertGreaterEqual(end, released + 4)
        self.assertLessEqual(end, monotonic() + 4)
        self.assertIs(self.state.current(end - .001)[0], latest)
        self.assertIs(self.state.current(end)[0], self.state.message)

    async def test_fault_scopes_and_recovery(self):
        await self.boot()
        self.pipe.levels[CUSTOM[0]] = True
        self.tick()
        self.ordinary("Custom paused")
        self.turn(VOLUME)
        self.ordinary("volume up", "Den", True)
        self.tick(250)
        self.tick(50)
        self.ordinary("Custom ready")
        self.tap(27)
        self.ordinary("Scroll first", "Den")
        self.edge(7, True, 2)
        self.ordinary("Inputs paused")
        self.tick(50)
        self.ordinary("RUN", "Den")
        self.turn(CUSTOM)
        self.assertTrue(self.input.snapshot and self.input.interlocked)
        self.turn(CUSTOM)
        self.assertFalse(self.input.interlocked)
        await self.d.join()
        self.assertIsNone(self.state.notice)

    async def test_graphs_and_late_terminal(self):
        await self.boot()
        self.tap(27)
        ticket = self.r.feedback.owner
        self.edge(CONFIG, True)
        self.tick(50)
        await until(lambda: self.r.admin)
        await self.d.join()
        visit, revision = self.r.admin, self.form["revision"]
        save = partial(self.r.save, visit, revision)
        self.assertEqual((await save(self.graph.candidate.canonical)).status, "unchanged")
        self.room["name"] = "New"
        raw = config_json.to_json(self.data).encode()
        with patch.object(main, "_persist", return_value=("failed", "backup")):
            self.assertEqual((await save(raw)).status, "failed")
        self.tick()
        self.tick(50)
        self.ordinary("CONFIG")
        self.assertEqual((await save(raw)).status, "saved")
        self.tick()
        self.tick(50)
        self.assertIs(self.r.feedback.display, self.display)
        self.open_panel.assert_called_once()
        # Replay the old observer boundary after publication (normally drained).
        self.graph.controls.scroll(1)
        self.d._terminal(Terminal(ticket, "completed", 2, None, "ACCEPTED", 0, False))
        self.ordinary("CONFIG")
        self.d._terminal(Terminal(ticket, "failed", 1, 1, "FAILED", 0, False))
        self.assertEqual(self.state.notice, Frame("Stopped: Movie", "Den", "1/2 OK 2!"))
        self.ordinary("CONFIG")
        self.assertEqual(await self.finish(), 0)
        self.release_panel.assert_called_once()

    async def test_open_failure(self):
        self.open_panel.side_effect = OSError()
        await self.boot()
        await until(lambda: self.r.feedback.failure)
        self.tap(7)
        await self.d.join()
        self.assertTrue(self.requests)
        self.edge(CONFIG, True)
        self.tick(50)
        await until(lambda: self.r.admin)
        self.assertEqual(main._statistics()["oled"]["error"], "OSError")

    async def test_bus_failure(self):
        self.panel.display.side_effect = OSError()
        await self.boot()
        await until(lambda: self.r.feedback.failure)
        self.assertEqual(self.panel.display.call_count, 2)
        self.assertEqual(main._statistics()["oled"]["retries"], 1)
        self.release_panel.assert_called_once()
        self.turn(VOLUME)
        await self.d.join()
        await self.wire(b"MVUP")

    async def test_output_callback_failure_is_local(self):
        await self.boot()
        with patch.object(self.display, "show", side_effect=ValueError()) as show:
            self.turn(CUSTOM)
            self.turn(VOLUME)
            await self.d.join()
            show.assert_called_once()
        self.assertEqual(self.r.feedback.failure, "ValueError")
        await self.wire(b"MVUP")
        self.assertEqual(await self.finish(), 0)

    async def test_shutdown_keeps_terminal_through_cleanup(self):
        self.steps.pop()
        self.steps[0]["wait_after_ms"] = 0
        await self.boot()
        gate = asyncio.Event()

        async def cleanup(op, result):
            await gate.wait()
            raise OSError()

        with patch.object(self.graph.router, "cleanup", cleanup):
            self.tap(27)
            try:
                await until(lambda: self.state.message.text == "1/1 accepted")
                self.r.shutdown()
                await until(lambda: getattr(self.pipe, "closed", False))
                self.assertFalse(self.display._stop)
            finally:
                gate.set()
            await self.finish()
        self.assertEqual(self.state.notice, Frame("Cleanup! Movie", "Den", "1/1 OK"))
        self.release_panel.assert_called_once()

    async def test_simulated_skips_display(self):
        await self.launch()
        self.assertIsNone(self.r.feedback)
        self.open_panel.assert_not_called()

    async def test_switch_focus_under_alert_and_browser_failure(self):
        await self.boot()
        self.tap(9)
        await self.d.join()
        self.ordinary("mute on accepted", "Den")
        self.tap(27)
        self.d.cancel()
        notice = self.state.notice
        self.edge(CONFIG, True)
        self.tick(50)
        await until(lambda: self.r.admin)
        for n in (2, 3, 2, 3, 2, 3):
            self.select(n)
        self.ordinary("DAVID SENT ME")
        self.assertIs(self.state.current(monotonic())[0], notice)
        with patch.object(self.graph.router, "execute", return_value=Result(Outcome.FAILED)):
            await self.action("custom-action-1")
            await self.d.join()
        self.assertIs(self.state.notice, notice)
        self.ordinary("DAVID SENT ME")

    async def test_local_intent_during_blocked_render(self):
        from clonker.display import oled
        started, resume = threading.Event(), threading.Event()
        render = oled.render

        def stalled(frame):
            started.set()
            if not resume.wait(3):
                raise AssertionError("render stalled the event loop")
            return render(frame)

        with patch.object(oled, "render", stalled):
            try:
                await self.boot()
                await until(started.is_set)
                for _ in range(20):
                    self.turn(CUSTOM)
                self.assertEqual(self.d.status()["peak_outstanding"], 0)
                self.turn(VOLUME)
                await self.d.join()
                await self.wire(b"MVUP")
                self.ordinary("volume up", "Den")
                self.assertIsNone(self.display.error)
            finally:
                resume.set()
