"""Normalized button edges through prepared rooms and real loopback peers."""

import asyncio
from unittest.mock import patch

import httpcore

from clonker.actions import Outcome
from engineering.probes import qualify_038 as base
from engineering.probes.qualify_036 import Loopback

UP = "nav-up"
TAP = "/keypress/Up"
DOWN = "/keydown/Up"
STOP = "/keyup/Up"
HOME = "/keypress/Home"
KEYS = dict(zip("nav-up nav-down nav-left nav-right skip-back skip-forward".split(),
                "Up Down Left Right Rev Fwd".split(), strict=True))


class Gestures(Loopback):
    web = base.Integration.web
    paths = base.Integration.paths
    until = base.Integration.until

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.second = self.data["rooms"]["room-2"]
        self.keys = self.second["actions"]
        self.gate = self.drop = self.reject = self.disconnect = None
        self.times = []
        self.loop = asyncio.get_running_loop()
        self.events = []
        self.acceptance = []

    def start(self, capacity=128, **options):
        base.Integration.start(self, capacity, **options)
        self.c._feedback = lambda *args: self.events.append(args)

        def record(op, result):
            self.results.append((op, result))
            self.acceptance.append(self.loop.time())

        self.d._feedback = record

    async def sustained(self):
        self.c.press(UP)
        await self.until(lambda: len(self.results) >= 2)
        await self.run_actions()
        self.assertEqual(self.paths, [TAP, DOWN])

    async def stopped(self):
        await self.until(lambda: self.owner.button is None)
        self.assertEqual(self.paths, [TAP, DOWN, STOP])

    async def test_six_short_duplicate_edges(self):
        self.start()
        for name in KEYS:
            self.c.release(name)
            self.assertIsNotNone(self.c.press(name))
            self.assertIsNone(self.c.press(name))
            self.c.release(name)
            self.c.release(name)
        await self.run_actions()
        await asyncio.sleep(.27)
        self.assertEqual(self.paths, ["/keypress/" + key for key in KEYS.values()])
        self.assertFalse(self.owner.starts)

    async def test_threshold_and_original_selection(self):
        self.start()
        room = self.d.room
        observed = self.loop.time()
        self.c.press(UP)
        due = self.c._gestures[UP].due
        self.c.select("room-1")
        self.c.scroll(1)
        await self.until(lambda: len(self.results) == 2)
        tap, down = (op for op, _ in self.results)
        self.assertTrue(observed <= due - .250 <= tap.admitted_at <= self.times[0]
                        <= self.acceptance[0] <= down.admitted_at <= self.times[1]
                        <= self.acceptance[1])
        self.assertGreaterEqual(down.admitted_at, due)
        self.assertIs(down.room, room)
        self.assertIs(down.command, tap.command)
        self.assertTrue(down.promotion)
        self.assertIs(self.events[-1][1], room)
        self.c.release(UP)
        await self.stopped()

    async def test_release_same_turn(self):
        self.start()
        self.c.press(UP)
        await self.run_actions()
        gesture = self.c._gestures[UP]
        self.loop.call_at(gesture.due, self.c.release, UP)
        await self.until(lambda: UP not in self.c._gestures)
        await self.run_actions()
        self.assertEqual(self.paths, [TAP])
        self.assertEqual(len(self.results), 1)

    async def test_slow_tap(self):
        self.gate = TAP
        self.start()
        self.c.press(UP)
        await self.until(self.blocked.is_set)
        await asyncio.sleep(.26)
        self.assertEqual(self.paths, [TAP])
        self.assertFalse(self.results)
        self.release.set()
        await self.until(lambda: len(self.results) == 2)
        self.assertGreaterEqual(self.results[1][0].admitted_at, self.acceptance[0])
        self.c.release(UP)
        await self.stopped()

    async def test_release_pending_tap_independent_denon(self):
        self.gate = TAP
        for room in self.data["rooms"].values():
            room["devices"]["device-2"]["endpoint"] = "127.0.0.1:8080"
        self.start()
        self.c.press(UP)
        await self.until(self.blocked.is_set)
        self.c.select("room-1")
        for _ in range(100):
            self.assertIsNotNone(self.c.scroll(1))
        self.c.volume(1)
        await self.wire(b"MVUP")
        self.c.release(UP)
        await asyncio.sleep(.26)
        self.release.set()
        await self.run_actions()
        self.assertEqual(self.paths, [TAP])
        self.assertFalse(self.owner.starts)

    async def test_pending_down_withdrawn(self):
        self.gate = HOME
        self.start()
        self.c.press(UP)
        self.c.activate("home")
        await self.until(self.blocked.is_set)
        await self.until(lambda: self.d.status()["pending"] == 1)
        self.c.release(UP)
        self.assertEqual(self.d.status()["pending"], 0)
        self.release.set()
        await self.run_actions()
        self.assertEqual(self.paths, [TAP, HOME])

    async def test_release_in_exchange(self):
        self.gate = DOWN
        self.start()
        self.c.press(UP)
        await self.until(self.blocked.is_set)
        self.c.release(UP)
        self.assertTrue(self.owner.button.releasing)
        self.assertEqual(self.paths, [TAP, DOWN])
        self.release.set()
        await self.stopped()
        self.assertIs(self.results[-1][1].outcome, Outcome.ACCEPTED)

    async def test_remap_and_fallback(self):
        self.keys[UP]["command"]["path"] = "/keypress/Fwd"
        self.keys["nav-left"]["command"]["path"] = "/keypress/Home"
        self.start()
        self.c.press("nav-left")
        self.c.press(UP)
        await self.until(lambda: len(self.results) == 3)
        self.c.release("nav-left")
        self.c.release(UP)
        await self.until(lambda: self.owner.button is None)
        self.assertEqual(self.paths, [HOME, "/keypress/Fwd", "/keydown/Fwd", "/keyup/Fwd"])

    async def test_rejected_press(self):
        self.start(1)
        self.d.submit("home", delay=10)
        self.assertRaises(OverflowError, self.c.press, UP)
        self.assertEqual(self.events[-1][0], "full")
        self.d.cancel(lambda op: True)
        await asyncio.sleep(.27)
        self.c.release(UP)
        self.assertFalse(self.paths or self.c._gestures)

    async def fill(self):
        self.start(1)
        self.c.press(UP)
        await self.run_actions()
        self.d.submit("home", delay=10)
        await self.until(lambda: self.events[-1][0] == "deferred")
        self.assertEqual(self.paths, [TAP])
        self.assertEqual(self.d.status()["peak_outstanding"], 1)

    async def test_resume_on_capacity(self):
        await self.fill()
        self.d.cancel(lambda op: op.action_id == "home")
        await self.until(lambda: len(self.results) == 2)
        self.c.release(UP)
        await self.stopped()

    async def test_release_deferred(self):
        await self.fill()
        self.d.cancel(lambda op: True)
        self.c.release(UP)
        await asyncio.sleep(0)
        await self.run_actions()
        self.assertEqual(self.paths, [TAP])

    async def test_full_release_and_repress(self):
        self.gate = STOP
        self.start(1)
        await self.sustained()
        self.d.submit("home", delay=10)
        self.c.release(UP)
        await self.until(self.blocked.is_set)
        self.assertEqual(self.d.status()["outstanding"], 1)
        self.d.cancel(lambda op: True)
        self.c.select("room-1")
        self.assertIsNone(self.c.press(UP))
        self.assertEqual(self.events[-1][0], "blocked")
        self.release.set()
        await self.stopped()
        self.c.release(UP)
        self.c.select("room-2")
        self.c.press(UP)
        self.c.release(UP)
        await self.run_actions()
        self.assertEqual(self.paths, [TAP, DOWN, STOP, TAP])

    async def test_competing_same_key_and_volume(self):
        self.keys["nav-left"]["command"]["path"] = TAP
        self.start()
        await self.sustained()
        self.c.press("nav-left")
        await self.until(lambda: len(self.results) == 4)
        self.assertIs(self.results[-1][1].outcome, Outcome.FAILED)
        self.c.release("nav-left")
        self.c.volume(1)
        await self.run_actions()
        self.assertTrue(self.owner.button and self.owner.volume)
        self.c.release(UP)
        await self.until(lambda: not (self.owner.button or self.owner.volume))
        self.assertEqual(self.paths, [TAP, DOWN, TAP, base.START, STOP, base.STOP])

    async def test_failed_and_uncertain_taps(self):
        self.start()
        self.reject = TAP
        self.c.press(UP)
        await self.run_actions()
        self.assertNotIn(UP, self.c._gestures)
        self.drop = TAP
        self.c.press("nav-left")
        self.c.release("nav-left")
        self.c.release(UP)
        self.c.press(UP)
        await self.run_actions()
        await asyncio.sleep(.27)
        self.assertEqual(self.paths, [TAP, "/keypress/Left", TAP])
        self.assertEqual([r.outcome for _, r in self.results],
                         [Outcome.FAILED, Outcome.ACCEPTED, Outcome.UNCERTAIN])

    async def test_rejected_down(self):
        self.reject = DOWN
        self.start()
        self.c.press(UP)
        await self.until(lambda: len(self.paths) == 3)
        await self.stopped()
        self.assertIs(self.results[-1][1].outcome, Outcome.FAILED)

    async def test_lost_down(self):
        self.drop = DOWN
        self.start()
        self.c.press(UP)
        await self.until(lambda: len(self.paths) == 3)
        await self.stopped()
        self.assertIs(self.results[-1][1].outcome, Outcome.UNCERTAIN)

    async def test_cancel_timer_latches_and_recovers(self):
        self.start()
        self.c.press(UP)
        await self.run_actions()
        timer = self.c._gestures[UP].timer
        self.d.cancel()
        self.assertTrue(timer.cancelled())
        self.assertIsNone(self.c.press(UP))
        self.c.release(UP)
        self.c.press(UP)
        self.c.release(UP)
        await self.run_actions()
        self.assertEqual(self.paths, [TAP, TAP])

    async def test_cancel_in_down(self):
        self.gate = DOWN
        self.start()
        self.c.press(UP)
        await self.until(self.blocked.is_set)
        self.d.cancel()
        self.release.set()
        await self.stopped()
        self.assertIs(self.results[-1][1].outcome, Outcome.UNCERTAIN)

    async def test_cancel_retired(self):
        self.start()
        await self.sustained()
        self.c.select("room-3")
        self.d.cancel()
        await self.stopped()

    async def test_selective_cancel(self):
        self.start()
        self.c.press(UP)
        other = self.c.press("nav-left")
        self.d.cancel(lambda op: op.ticket is other)
        await self.until(lambda: len(self.results) == 2)
        self.c.release(UP)
        await self.stopped()
        self.assertNotIn("nav-left", self.c._gestures)

    async def test_retry_abandonment(self):
        self.reject = STOP
        self.start(expect_error=True)
        await self.sustained()
        with patch.object(self.loop, "call_exception_handler") as report:
            self.c.release(UP)
            await self.until(lambda: self.owner.button.attempts == 2)
            self.d.cancel()
            async with asyncio.timeout(3):
                while not self.owner.unknown:
                    await asyncio.sleep(.01)
            self.assertIn("unknown", report.call_args.args[0]["message"])
        self.assertGreaterEqual(self.times[3] - self.times[2], .5)
        self.assertGreaterEqual(self.times[4] - self.times[3], 2)
        self.c.press(UP)
        await self.until(lambda: len(self.results) == 4)
        self.assertIs(self.results[-1][1].outcome, Outcome.FAILED)
        self.assertEqual(self.paths, [TAP, DOWN, STOP, STOP, STOP, TAP])
        await self.d.close()
        with self.assertRaises(ExceptionGroup):
            await self.router.close()

    async def test_fence_preserves_acceptance(self):
        self.disconnect = DOWN
        self.start()
        close = httpcore.AsyncHTTPConnection.aclose

        async def delayed(connection):
            await self.release.wait()
            await close(connection)

        with patch.object(httpcore.AsyncHTTPConnection, "aclose", delayed):
            try:
                self.c.press(UP)
                await self.until(lambda: self.d.last_cleanup_error)
                self.d.cancel()
                self.assertIs(self.results[-1][1].outcome, Outcome.ACCEPTED)
                self.assertTrue(self.owner.button.releasing)
                self.assertEqual(self.owner.attempts, 0)
            finally:
                self.release.set()
            await self.stopped()

    async def test_fidget(self):
        self.start()
        room = self.c.select("room-3")
        for _ in range(100):
            for name in room.actions:
                self.assertIsNone(self.c.press(name))
                self.c.release(name)
        self.assertFalse(self.c._gestures or self.owner.button or self.paths or self.results)
        self.assertEqual(self.d.status()["peak_outstanding"], 0)
        self.assertIsNone(self.d.last_failure)

    async def test_activate_recipe_and_mute(self):
        self.start()
        self.c.activate(UP)
        self.c.activate("mute-toggle")
        self.c.select("room-1")
        self.assertIsNotNone(self.c.run_selected())
        await self.run_actions()
        await asyncio.sleep(.26)
        self.assertEqual(self.paths, [TAP, "/keypress/VolumeMute", HOME])
        await self.wire(b"MSQUICK1")

    async def test_shutdown(self):
        self.start()
        await self.sustained()
        self.c.press("nav-left")
        await self.run_actions()
        timer = self.c._gestures["nav-left"].timer
        await self.d.close()
        await self.router.close()
        self.assertTrue(timer.cancelled())
        self.assertFalse(self.c._gestures or self.owner._timer or self.owner._worker)
        self.assertEqual(self.paths, [TAP, DOWN, "/keypress/Left", STOP])
        await self.stop_peers()

    async def test_global_cancel_deferred(self):
        await self.fill()
        self.d.cancel()
        self.assertFalse(self.c._gestures)
        self.assertIsNone(self.c.press(UP))
        self.c.release(UP)
        await self.run_actions("home")
        self.assertEqual(self.paths, [TAP, HOME])

    async def test_cancel_slow_tap(self):
        self.gate = TAP
        self.start()
        ticket = self.c.press(UP)
        await self.until(self.blocked.is_set)
        self.d.cancel(lambda op: op.ticket is ticket)
        self.release.set()
        await self.run_actions()
        await asyncio.sleep(.26)
        self.assertFalse(self.c._gestures)
        self.assertEqual(self.paths, [TAP])

    async def test_distinct_competitor_cannot_stop_first(self):
        self.start()
        await self.sustained()
        self.c.press("nav-right")
        await self.until(lambda: len(self.results) == 4)
        self.assertIs(self.results[-1][1].outcome, Outcome.FAILED)
        self.c.release("nav-right")
        self.assertFalse(self.owner.button.releasing)
        self.c.release(UP)
        await self.until(lambda: self.owner.button is None)
        self.assertEqual(self.paths, [TAP, DOWN, "/keypress/Right", STOP])

    async def test_retry_preserves_deadline_and_gate(self):
        self.reject = STOP
        self.start()
        await self.sustained()
        self.c.release(UP)
        await self.until(lambda: self.owner.last_failure)
        deadline = self.owner.button.due
        self.d.cancel()
        self.assertEqual(self.owner.button.due, deadline)
        self.assertIsNone(self.c.press(UP))
        self.c.select("room-1")
        self.assertIsNotNone(self.c.scroll(1))
        self.reject = None
        await self.until(lambda: self.owner.button is None)
        self.assertGreaterEqual(self.times[-1], deadline)
        self.assertEqual(self.paths, [TAP, DOWN, STOP, STOP])

    async def test_tap_cleanup_failure(self):
        self.disconnect = TAP
        self.start()
        close = httpcore.AsyncHTTPConnection.aclose

        async def delayed(connection):
            await self.release.wait()
            await close(connection)

        with patch.object(httpcore.AsyncHTTPConnection, "aclose", delayed):
            try:
                self.c.press(UP)
                await self.run_actions()
                self.assertIs(self.results[0][1].outcome, Outcome.ACCEPTED)
                self.assertIsNotNone(self.d.last_cleanup_error)
                self.assertFalse(self.c._gestures)
            finally:
                self.release.set()
            await self.until(lambda: not self.owner.session.recovery_required)
        await asyncio.sleep(.26)
        self.assertEqual(self.paths, [TAP])

    async def test_release_before_capacity(self):
        await self.fill()
        self.c.release(UP)
        self.d.cancel(lambda op: op.action_id == "home")
        await self.run_actions("back")
        self.assertEqual(self.paths, [TAP, "/keypress/Back"])

    def assert_obsolete(self, old):
        # Force the admission branch if the identity guard is missing.
        old.due = self.loop.time()
        outstanding = self.d.status()["outstanding"]
        events = list(self.events)
        with patch.object(self.loop, "call_soon") as soon, patch.object(self.loop, "call_at") as at:
            self.c._eligible(UP, old)
            self.c._promote(UP, old)
            soon.assert_not_called()
            at.assert_not_called()
        self.assertEqual(self.d.status()["outstanding"], outstanding)
        self.assertEqual(self.events, events)
        self.assertIsNone(old.down)

    async def test_obsolete_callbacks_and_replacement(self):
        self.start()
        for reason in ("release", "cancel", "failure"):
            with self.subTest(reason=reason):
                self.reject = TAP if reason == "failure" else None
                self.c.press(UP)
                old = self.c._gestures[UP]
                await self.run_actions()
                if reason == "release":
                    self.c.release(UP)
                elif reason == "cancel":
                    self.d.cancel()
                else:
                    self.assertIs(self.results[-1][1].outcome, Outcome.FAILED)
                self.assertNotIn(UP, self.c._gestures)
                self.assert_obsolete(old)
                self.c.release(UP)

        self.assertEqual(self.paths, [TAP] * 3)
        self.reject = None
        self.c.press(UP)
        replacement = self.c._gestures[UP]
        await self.run_actions()
        timer = replacement.timer
        self.assert_obsolete(old)
        self.assertIs(self.c._gestures[UP], replacement)
        self.assertIs(replacement.timer, timer)
        self.assertFalse(timer.cancelled())
        await self.until(lambda: len(self.results) == 5)
        self.assertIs(self.results[-1][0].ticket, replacement.down)
        self.assertIs(self.results[-1][1].outcome, Outcome.ACCEPTED)
        self.c.release(UP)
        await self.until(lambda: self.owner.button is None)
        self.assertEqual(self.paths, [TAP] * 4 + [DOWN, STOP])
