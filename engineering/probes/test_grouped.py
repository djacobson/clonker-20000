"""Permanent GPIO path with a pipe in place of the Pi request."""

import asyncio
import unittest
from unittest.mock import patch

from clonker.controls import gpio
from clonker.controls.buttons import BUTTONS, NAV
from clonker.controls.encoders import CUSTOM, VOLUME
from clonker.controls.selectors import CONFIG, ROOMS
from .test_controls import Request, MS

UP = 17
A, B = VOLUME


class Grouped(unittest.TestCase):
    def setUp(self):
        self.now = MS
        self.enterContext(patch.object(gpio, "clock", lambda: self.now))
        self.req = self.enterContext(Request())
        self.req.levels[ROOMS[0]] = True
        self.events, self.status, self.holds, self.seeds = [], [], [], []
        self.r = gpio.Reader(self.req, lambda *e: self.events.append(e), self.seeds.append,
                             {"room-1"}, self.holds.append, lambda *e: self.status.append(e))
        self.tick(0)
        self.tick(50)

    def tick(self, ms):
        self.now += ms * MS
        self.r.turn()

    def send(self, pin, active):
        self.req.send(99, (self.r.lines[pin]+1) % 2**32, pin, active, self.now)
        self.tick(0)

    def test_buttons_and_quiet(self):
        for pin in BUTTONS:
            self.send(pin, True)
            self.tick(29)
            self.assertFalse(self.events)
            self.tick(1)
            self.tick(250)
            self.send(pin, False)
            self.tick(30)
            self.assertEqual(self.events, [("press", pin, None), ("release", pin, None)])
            self.events.clear()
            self.assertIsNone(self.r.due)
        self.assertEqual(self.holds, list(NAV))

    def test_repeats_and_both_encoders_from_nonzero(self):
        for name, (a, b) in (("volume", VOLUME), ("scroll", CUSTOM)):
            self.req.levels[b] = True
            self.r.seed(self.req.levels, self.now)
            self.tick(50)
            self.r.lines[a] = 0xffffffff
            for first, second, sign in ((a, b, 1), (b, a, -1)):
                self.send(first, not self.req.levels[first])
                self.send(first, self.req.levels[first])
                self.send(ROOMS[0], True)
                for pin in (second, first, second):
                    self.send(pin, not self.req.levels[pin])
                self.assertEqual(self.events.pop(), (name, a, sign))
        self.assertFalse(self.events)

    def test_partial_bounce_reversal_and_push(self):
        for name, (a, b), push in (("volume", VOLUME, 9), ("scroll", CUSTOM, 27)):
            # Begin a click, bounce back, pause halfway and finish during
            # button stabilization. Reverse immediately after release.
            for pin in (b, b, b, a):
                self.send(pin, not self.req.levels[pin])
            self.tick(2000)
            self.assertFalse(self.events)
            self.send(push, True)
            self.send(b, False)
            self.send(a, False)
            self.tick(30)
            self.send(push, False)
            self.tick(30)
            for pin in (a, b, a, b):
                self.send(pin, not self.req.levels[pin])
            self.assertEqual(self.events, [
                (name, a, 1), ("press", push, None),
                ("release", push, None), (name, a, -1)])
            self.events.clear()

    def test_config_repeat_cancels_and_requires_fresh_push(self):
        self.send(UP, True)
        self.tick(30)
        self.send(B, True)
        self.send(CONFIG, False)
        self.assertEqual(self.r.decoder.encoders[VOLUME].travel, 0)
        self.tick(49)
        self.assertFalse(self.r.eligible())
        self.tick(251)
        self.assertTrue(self.r.eligible())
        self.assertFalse(self.holds)
        self.send(UP, False)
        self.tick(10)
        self.assertEqual(self.events, [("press", UP, None), ("cancel", UP, None)])

    def test_inhibition_and_recovery(self):
        for room in (1, 2, 0):
            for i, pin in enumerate(ROOMS):
                if self.req.levels[pin] != (i == room):
                    self.send(pin, i == room)
            self.tick(50)
            self.tap()
        self.send(CONFIG, True)
        self.tick(50)
        self.tap()
        self.send(CONFIG, False)
        self.tap()
        self.tick(50)
        self.tap()
        self.assertEqual([e[0] for e in self.events],
                         ["room", "room", "room", "press", "release", "config", "run",
                          "press", "release"])
        self.assertEqual(self.status.count(("inhibited press", UP)), 4)
        self.assertEqual(self.status[-1], ("enabled", None))

    def tap(self):
        self.send(UP, True)
        self.tick(30)
        self.send(UP, False)
        self.tick(10)

    def test_discarded_snapshot_still_vetoes(self):
        read = self.req.get_values

        def race(pins):
            values = read(pins)
            values[pins.index(CONFIG)].value = 1
            self.req.send(1, 1, B, True, self.now)
            self.req.get_values = read
            return values

        self.req.get_values = race
        self.tick(1)
        self.assertFalse(self.r.eligible())
        self.assertEqual(self.r.decoder.encoders[VOLUME].travel, 0)

    def test_gap_mismatch_timestamp_and_held_reseed(self):
        self.req.send(1, 2, UP, True, self.now)
        self.tick(0)
        self.tick(300)
        self.send(UP, False)
        self.tick(10)
        self.req.levels[B] = True
        self.tick(1)
        self.req.send(2, 1, A, True, self.now-1)
        self.tick(0)
        self.assertEqual([e[0] for e in self.events], ["loss"]*3)
        self.assertEqual(len(self.seeds), 4)
        self.assertFalse(self.holds)

    def test_multiple_room_reports_and_hidden_cycle(self):
        for i, pin in enumerate((B, A, B, A)):
            self.req.send(i, i//2+1, pin, i < 2, self.now)
        self.tick(1)
        self.assertFalse(self.events)
        self.send(B, True)
        for n in (1, 2):
            self.req.send(n, n, ROOMS[0], True, self.now)
        self.tick(1)
        self.assertFalse(self.r.eligible())
        self.assertEqual(self.r.decoder.encoders[VOLUME].travel, 0)

    def test_transient_selector_veto_without_stable_change(self):
        for pin, cause in ((ROOMS[0], "room"), (CONFIG, "CONFIG")):
            active = self.req.levels[pin]
            self.req.send(1, 1, pin, not active, self.now)
            self.req.send(2, 2, pin, active, self.now)
            self.tick(0)
            self.assertEqual(self.status[-1], (f"inhibited ({cause} activity)", None))
            self.tap()
            self.tick(10)
            self.assertEqual(self.status[-1], ("enabled", None))
            self.assertFalse(self.events)

    def test_bounded_backlog(self):
        for n in range(257):
            self.req.send(n, n+1, B, n % 2 == 0, self.now)
        self.tick(1)
        self.assertIsNone(self.r.decoder)
        self.assertEqual(len(self.req.edges), 1)
        self.tick(0)
        self.assertFalse(self.r.eligible())
        self.assertEqual(self.events, [("loss", None, "pass limit")])


class Lifecycle(unittest.IsolatedAsyncioTestCase):
    async def test_wake_deadlines_and_idle(self):
        req = Request()
        events = asyncio.Queue()

        def initial(levels):
            req.send(1, 1, ROOMS[0], True, gpio.clock())

        with patch.object(req, "get_values", wraps=req.get_values) as read:
            task = asyncio.create_task(gpio.listen(lambda *e: events.put_nowait(e),
                                                   initial, lambda: req))
            try:
                async with asyncio.timeout(2):
                    self.assertEqual(await events.get(), ("room", ROOMS[0], 1))
                    count = read.call_count
                    await asyncio.sleep(.12)
                    self.assertEqual(read.call_count, count)
                    req.send(1, 1, UP, True, gpio.clock())
                    self.assertEqual(await events.get(), ("press", UP, None))
            finally:
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertTrue(req.closed)

    async def test_idle_cancel_and_reopen(self):
        req = Request()
        for _ in range(2):
            started = asyncio.Event()
            task = asyncio.create_task(gpio.listen(self.fail, lambda _: started.set(), lambda: req))
            await asyncio.wait_for(started.wait(), 1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertTrue(req.closed)


class Recovery(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.req = Request()
        self.events = []
        self.status = asyncio.Queue()
        self.races = 0
        self.settle = None
        self.read_times = []
        read = self.req.get_values

        def race(pins):
            values = read(pins)
            self.read_times.append(gpio.clock())
            if self.settle is None or self.races < self.settle:
                self.races += 1
                self.req.send(self.races, self.races, B, self.races % 2 == 1, gpio.clock())
            return values

        def initial(levels):
            if not self.races:
                self.req.get_values = race
                self.req.send(0, 1, UP, True, gpio.clock())

        def observe(message, pin):
            self.status.put_nowait(message)

        self.task = asyncio.create_task(gpio.listen(
            lambda *e: self.events.append(e), initial, lambda: self.req, observe=observe))
        self.addAsyncCleanup(self.stop)

    async def stop(self):
        if not self.task.done():
            self.task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await self.task
        self.assertTrue(self.req.closed)

    async def next_status(self):
        return await asyncio.wait_for(self.status.get(), 1)

    async def test_contact_burst_settles_with_up_held(self):
        self.settle = 8
        self.assertEqual(await self.next_status(), "inhibited")
        self.assertIn("snapshot race", await self.next_status())
        self.req.send(1, 1, ROOMS[0], True, gpio.clock())
        self.assertIn("snapshot race", await self.next_status())
        self.assertEqual(await self.next_status(), "inhibited")
        self.assertIn("reseeded", await self.next_status())
        self.assertEqual(await self.next_status(), "enabled")
        self.assertEqual(self.races, 8)
        for i in (4, 8):
            self.assertGreaterEqual(self.read_times[i] - self.read_times[i-1], 29 * MS)
        self.assertEqual(self.events, [("loss", None, "pass limit")])
        self.req.send(2, 2, UP, False, gpio.clock())
        self.assertEqual(await self.next_status(), "inhibited release")
        self.assertEqual(len(self.events), 1)

    async def test_sustained_snapshot_races_are_bounded(self):
        with self.assertRaisesRegex(RuntimeError, "four exhausted GPIO turns.*snapshot race"):
            await asyncio.wait_for(self.task, 1)
        self.assertEqual(self.races, 16)
        self.assertEqual(self.events, [("loss", None, "pass limit")])

    async def test_cancel_while_readable_during_recovery(self):
        await self.next_status()
        self.assertIn("recovering", await self.next_status())
        self.assertTrue(self.req.edges)
        await self.stop()
        self.assertEqual(self.races, 4)
