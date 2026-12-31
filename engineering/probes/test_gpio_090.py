"""Portable grouped reader and operator regressions."""

import asyncio
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import gpio_090 as probe
from .gpio_lab import REST, UP, VOLUME, CUSTOM, CONFIG, ROOMS
from .rhythm import Reader, MS, acquire_loop, clock, evidence
from .test_controls import Request

A, B = VOLUME


class Inputs(unittest.TestCase):
    def setUp(self):
        self.req = self.enterContext(Request())
        self.req.levels.update(REST)
        self.r = Reader(self.req, evidence())
        self.r.seed(REST, 0)
        self.r.turn()
        self.stats = self.r.data["stats"]
        self.out = self.r.data["outputs"]

    def send(self, pin, level, total=None, skip=0):
        self.req.send(total or self.r.total+1, self.r.lines[pin]+1+skip, pin, level, clock())
        self.r.turn()

    def advance(self, ms):
        self.r.sample(self.req.levels, set(), clock()+ms*MS)

    def test_all_anchors_directions_and_partial(self):
        for initial in (0, 1, 3, 2):
            self.req.levels.update({A: bool(initial & 2), B: bool(initial & 1)})
            self.r.seed(self.req.levels, 0)
            self.r.turn()
            self.send(A, not self.req.levels[A])
            self.send(A, not self.req.levels[A])
            self.assertEqual(self.r.state()["travel"]["volume"], 0)
            for sign in (1, -1):
                first = B if initial in (0, 3) else A
                if sign < 0:
                    first = A if first == B else B
                for pin in [first, A if first == B else B]*2:
                    self.send(pin, not self.req.levels[pin])
                self.assertEqual(self.out[-1], ("volume", A, sign))
        self.assertEqual(len(self.out), 8)

    def test_global_repeat_line_gap(self):
        self.send(B, True, 5)
        self.send(B, True, 5)
        self.send(A, True, 3)
        self.send(B, False)
        self.send(A, False)
        self.assertEqual((len(self.out), self.stats["global"], self.stats["repeat"]), (1, 3, 1))
        self.send(B, True, skip=1)
        self.assertEqual(self.stats["line_gap"], 1)
        self.assertFalse(self.r.room())
        self.send(B, False)
        self.assertEqual(self.stats["line_gap"], 1)

    def test_hidden_cycle(self):
        for i, pin in enumerate([B, A, B, A]):
            self.req.send(i+1, i//2+1, pin, i < 2, clock())
        self.r.turn()
        self.assertEqual(self.stats["edges"], 4)
        self.assertFalse(self.r.data["path"] or self.out)

    def test_diagonal_local(self):
        self.send(CUSTOM[1], True)
        for pin in VOLUME:
            self.req.send(2, 1, pin, True, clock())
        self.r.turn()
        self.assertEqual(self.stats["diagonal"], 1)
        self.assertEqual(self.r.data["trace"][-1][2:], ("volume", 0, 3, 0, False))
        self.assertEqual(self.r.state()["travel"], {"volume": 0, "scroll": 1})

    def test_race_and_bound(self):
        original = self.req.get_values
        def race(pins):
            values = original(pins)
            self.req.send(1, self.r.lines[B]+1, B, not self.req.levels[B], clock())
            return values
        with patch.object(self.req, "get_values", race):
            self.r.turn()
        self.assertEqual(self.stats["race"], 4)
        self.assertEqual(self.stats["overflow"], 1)
        self.assertEqual(self.stats["line_gap"], 0)
        self.assertEqual([x[0] for x in self.r.data["trace"][-2:]], ["exhausted", "invalidate"])
        self.assertIsNone(self.r.decoder)
        self.r.turn()
        self.assertFalse(self.r.room())
        self.advance(51)
        self.assertTrue(self.r.room())
        self.assertFalse(self.out)

    def test_backlog_exhaustion_cancels_and_preserves_line_history(self):
        self.send(UP, True)
        self.advance(31)
        self.send(B, True)
        for i in range(257):
            self.req.send(i+3, i+2, B, bool(i%2), clock())
        self.r.turn()
        self.assertEqual(self.stats["backlog"], 4)
        self.assertEqual(self.r.data["trace"][-1][2:], ("pass limit", (1, 0)))
        self.assertEqual(self.out[-1], ("cancel", UP, "room-1"))
        self.r.turn()
        self.assertEqual(self.r.lines[B], 258)
        self.assertEqual(self.stats["line_gap"], 0)
        self.assertEqual(self.r.data["trace"][-1][0], "seed")
        self.advance(51)
        self.assertIn(UP, self.r.muted)
        self.assertFalse(self.r.live)

    def test_concurrent_and_release(self):
        self.send(UP, True)
        self.advance(20)
        self.assertFalse(self.out)
        self.advance(31)
        for p in (B, A, B, A):
            self.send(p, not self.req.levels[p])
        self.send(UP, False)
        self.advance(11)
        self.assertEqual([k for k, *_ in self.out], ["press", "volume", "release"])
        self.assertIsNone(self.r.due)

    def test_startup_held_and_lost_release(self):
        self.req.levels[UP] = True
        self.r.seed(self.req.levels, 0)
        self.r.turn()
        self.send(UP, False)
        self.advance(11)
        self.assertFalse(self.out)
        self.send(UP, True)
        self.advance(31)
        self.assertIsNotNone(self.r.due)
        self.req.levels[UP] = False
        self.r.turn()
        self.assertEqual(self.out[-1], ("cancel", UP, "room-1"))
        self.assertFalse(self.r.live)
        self.assertEqual(self.stats["loss"], 1)

    def test_room_and_config(self):
        self.send(ROOMS[1], True)
        self.advance(51)
        self.assertFalse(self.r.room())
        self.send(ROOMS[1], False)
        self.assertFalse(self.r.room())
        self.advance(51)
        self.assertTrue(self.r.room())
        self.send(CONFIG, True)
        self.assertFalse(self.r.room())
        self.send(UP, True)
        self.advance(51)
        self.assertTrue(self.r.decoder.selectors.config)
        self.send(CONFIG, False)
        self.assertFalse(self.r.decoder.selectors.config)
        self.assertFalse(self.r.live)


    def test_watch_preserves_debounce_and_stops(self):
        r = self.r
        levels = self.req.levels
        now = clock()
        levels[UP] = True
        r.sample(levels, {UP}, now)
        self.assertEqual(r.due, now + 30*MS)
        r.sample(levels, set(), now + 30*MS)
        self.assertEqual(r.due, now + 80*MS)
        r.sample(levels, {A}, now + 55*MS)
        self.assertEqual(r.due, now + 80*MS)
        levels[UP] = False
        r.sample(levels, {UP}, now + 75*MS)
        self.assertEqual(r.due, now + 80*MS)
        r.sample(levels, set(), now + 80*MS)
        self.assertIn(UP, r.live)
        self.assertEqual(r.due, now + 85*MS)
        r.sample(levels, set(), now + 85*MS)
        self.assertIsNone(r.due)
        self.assertEqual([x[0] for x in self.out], ["press", "release"])

    def test_interleaved_selector_deadlines(self):
        r = self.r
        levels = self.req.levels
        now = clock()
        levels[CONFIG] = True
        r.sample(levels, {CONFIG}, now)
        levels[CONFIG] = False
        r.sample(levels, {CONFIG}, now + 10*MS)
        self.assertFalse(r.room())
        r.sample(levels, {ROOMS[0]}, now + 30*MS)
        levels[UP] = True
        r.sample(levels, {UP}, now + 40*MS)
        r.sample(levels, set(), now + 60*MS)
        self.assertFalse(r.room())
        r.sample(levels, {CONFIG}, now + 70*MS)
        r.sample(levels, set(), now + 80*MS)
        self.assertFalse(r.room())
        for offset, pin in enumerate([A, B, A, B]):
            levels[pin] = not levels[pin]
            r.sample(levels, {pin}, now + (90+offset)*MS)
        self.assertFalse(self.out)
        r.sample(levels, set(), now + 120*MS)
        self.assertTrue(r.room())
        self.assertFalse(r.live)

    def test_late_pre_go_event_is_not_credited(self):
        self.r.data["go_ns"] = clock()
        self.req.send(1, 1, A, True, self.r.data["go_ns"]-1)
        self.r.turn()
        self.assertEqual(self.stats["before_go"], 1)
        self.assertFalse(self.r.data["path"])
        self.assertFalse(self.r.room())

    def test_startup_watch_without_press(self):
        self.req.levels[UP] = True
        now = clock()
        self.r.seed(self.req.levels, now)
        self.assertEqual(self.r.watch, now + 50*MS)
        self.req.levels[UP] = False
        self.r.turn()
        self.advance(51)
        self.assertFalse(self.out)
        self.assertIsNone(self.r.due)


    def test_repeat_preserves_live_and_signed_travel(self):
        self.send(UP, True)
        self.advance(31)
        self.send(B, True)
        self.send(ROOMS[0], True)
        self.assertEqual(self.stats["redundant"], 1)
        row, = [x for x in self.r.data["trace"] if x[0] == "selector"]
        self.assertEqual(row[2:], (ROOMS[0], True, row[4], True, True, 1))
        self.assertLessEqual(row[4], row[1])
        for pin in (A, B, A, A, B, A, B):
            self.send(pin, not self.req.levels[pin])
        self.assertEqual(self.out, [("press", UP, "room-1"), ("volume", A, 1), ("volume", A, -1)])
        self.send(CONFIG, False)
        self.assertEqual(self.out[-1], ("cancel", UP, "room-1"))
        self.assertFalse(self.r.room())

    def test_out_and_back_is_not_redundant(self):
        self.send(B, True)
        self.req.send(2, 1, ROOMS[0], False, clock())
        self.req.send(3, 2, ROOMS[0], True, clock())
        self.r.turn()
        self.assertEqual(self.r.data["trace"][-1][2:], ("uncertain", (1, 0)))
        self.assertFalse(self.r.room())
        self.send(ROOMS[0], True)
        self.assertEqual(self.stats["veto"], 2)
        self.advance(51)
        self.assertEqual(self.r.data["trace"][-1][0], "eligible")
        self.assertEqual(self.r.travel(), (0, 0))

    def test_transient_config_mismatch_vetoes_without_notification(self):
        self.send(B, True)
        self.send(UP, True)
        self.advance(31)
        read = self.req.get_values
        self.req.levels[CONFIG] = True
        def transient(pins):
            values = read(pins)
            self.req.levels[CONFIG] = False
            return values
        with patch.object(self.req, "get_values", transient):
            self.r.turn()
        self.assertEqual(self.stats["mismatch"], 1)
        self.assertEqual(self.out[-1], ("cancel", UP, "room-1"))
        self.assertFalse(self.r.room())
        self.assertEqual(self.r.travel(), (0, 0))
        self.advance(51)
        self.assertTrue(self.r.room())
        self.assertFalse(self.r.live)

    def test_selector_card(self):
        for index, i in enumerate((2, 3, 2, 1)):
            self.send(ROOMS[self.r.decoder.selectors.room-1], False)
            self.send(ROOMS[i-1], True)
            self.advance(51)
            if index < 2:
                self.tap()
        for active in (True, False):
            self.send(CONFIG, active)
            self.advance(51)
            self.tap()
        a = self.r.data
        a.update(exercise=7, end=self.r.state())
        self.assertFalse(probe.score(a))
        a["trace"].clear()
        self.assertTrue(probe.score(a))

    def tap(self):
        self.send(UP, True)
        self.advance(31)
        self.send(UP, False)
        self.advance(11)

    def test_trace_bound(self):
        for _ in range(1100):
            self.r.turn()
        self.assertEqual(len(self.r.data["trace"]), 1024)
        self.assertGreater(self.stats["trace_full"], 0)


class Operator(unittest.TestCase):
    def test_retry_skip_silence(self):
        with Request() as req, redirect_stdout(StringIO()) as output:
            req.levels.update(REST)
            r = Reader(req, evidence())
            report = dict(attempts=[], skipped=[])
            tokens = iter(["SKIP", "READY", "DONE", "+2", "RETRY", "READY", "DONE", "SKIP"]
                          + ["SKIP"]*5)

            async def answer(*allowed):
                token = next(tokens)
                self.assertIn(token, allowed)
                return token

            asyncio.run(self.drive(r, report, answer))
        self.assertIn("NO TARGET", output.getvalue())
        self.assertEqual(len(report["attempts"]), 2)
        self.assertEqual(report["skipped"], list(range(1, 8)))

    async def drive(self, r, report, answer):
        report["outside"] = r.data
        owner = asyncio.create_task(acquire_loop(r))
        try:
            await asyncio.wait_for(probe.guide(r, report, answer), 3)
        finally:
            owner.cancel()
            await asyncio.gather(owner, return_exceptions=True)

    def test_owner_and_confirmation_movement(self):
        with Request() as req, redirect_stdout(StringIO()) as output:
            req.levels.update(REST)
            r = Reader(req, evidence())
            report = dict(attempts=[], skipped=[])
            tokens = iter(["SKIP", "READY", "DONE", "+2", "ACCEPT",
                           "READY", "DONE", "-2", "RETRY", "SKIP"] + ["SKIP"]*4)
            owners = set()
            original = req.get_values

            def read(pins):
                owners.add(asyncio.current_task())
                return original(pins)

            async def answer(*allowed):
                token = next(tokens)
                self.assertIn(token, allowed)
                if token == "+2":
                    self.assertNotIn("Ordered outputs", output.getvalue())
                if token == "ACCEPT":
                    req.send(1, 1, B, True, clock())
                if token == "SKIP" and len(report["attempts"]) == 2 and req.levels[B]:
                    req.send(2, 2, B, False, clock())
                return token

            with patch.object(req, "get_values", read):
                asyncio.run(self.drive(r, report, answer))
            self.assertEqual(len(owners), 1)
            self.assertIn("unexpected activity outside GO", output.getvalue())
            self.assertEqual(report["outside"]["stats"]["edges"], 1)
            second = report["attempts"][1]
            self.assertEqual(second["initial"]["phases"]["volume"], "01")
            self.assertEqual(second["initial"]["travel"]["volume"], 0)
            self.assertEqual(second["realignment"]["stats"]["edges"], 1)

    def test_reversal_blind_until_both_counts(self):
        with Request() as req, redirect_stdout(StringIO()) as output:
            req.levels.update(REST)
            report = dict(attempts=[], skipped=[])
            tokens = iter(["SKIP"]*4 + ["READY", "DONE", "+3", "-3", "ACCEPT", "SKIP", "SKIP"])

            async def answer(*allowed):
                token = next(tokens)
                self.assertIn(token, allowed)
                if token in ("+3", "-3"):
                    self.assertNotIn("Ordered outputs", output.getvalue())
                return token

            asyncio.run(self.drive(Reader(req, evidence()), report, answer))
            self.assertEqual(report["attempts"][0]["confirmed"], [3, -3])

    def test_zero_accept_without_count(self):
        with Request() as req, redirect_stdout(StringIO()):
            req.levels.update(REST)
            report = dict(attempts=[], skipped=[])
            tokens = iter(["SKIP"]*6 + ["READY", "DONE", "ACCEPT"])

            async def answer(*allowed):
                token = next(tokens)
                self.assertIn(token, allowed)
                return token

            asyncio.run(self.drive(Reader(req, evidence()), report, answer))
            self.assertEqual(report["attempts"][0]["decision"], "ACCEPT")

    def test_outside_movement_refuses_arm(self):
        with Request() as req, redirect_stdout(StringIO()):
            req.levels.update(REST)
            report = dict(attempts=[], skipped=[])
            tokens = iter(["READY"] + ["SKIP"]*7)

            async def answer(*allowed):
                token = next(tokens)
                if token == "READY":
                    req.send(1, 1, A, True, clock())
                self.assertIn(token, allowed)
                return token

            asyncio.run(self.drive(Reader(req, evidence()), report, answer))
            attempt, = report["attempts"]
            self.assertTrue(attempt["refused"]["unexpected"])
            self.assertNotIn("go_ns", attempt)

    def test_partial_report(self):
        for error in (InterruptedError("STOP"), RuntimeError("fault"), KeyboardInterrupt()):
            async def fail(report):
                report["attempts"].append(evidence())
                raise error
            with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
                self.assertEqual(probe.main(Path(tmp), fail), 1)
                path = next(Path(tmp).glob("*.json"))
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                data = json.loads(path.read_text())
                self.assertIn(type(error).__name__, data["status"])
                self.assertEqual(len(data["attempts"]), 1)

    def test_real_loop_and_cleanup(self):
        req = Request().__enter__()
        req.levels.update(REST)
        req.release = lambda: req.__exit__()
        report = dict(outside=evidence())

        async def exercise(r, report):
            await asyncio.sleep(.08)
            self.assertTrue(r.room())
            req.send(1, 1, UP, True, clock())
            await asyncio.sleep(.06)
            self.assertTrue(r.live)
            req.levels[UP] = False
            await asyncio.sleep(.09)
            self.assertFalse(r.live)
            raise InterruptedError("STOP")

        with patch.object(probe, "ask"), redirect_stdout(StringIO()):
            with self.assertRaises(InterruptedError):
                asyncio.run(probe.session(report, lambda: req, exercise))
        self.assertTrue(req.closed and report["released"])


class Scoring(unittest.TestCase):
    def attempt(self, n, goal):
        a = evidence()
        state = dict(ready=True, travel={"volume": 0}, phases={"volume": "11"})
        a.update(exercise=n, target=goal, initial=state, end=state)
        a["stats"]["volume"] = 2
        return a

    def test_ordered_reversal(self):
        a = self.attempt(5, (3, -3))
        a["confirmed"] = [3, -3]
        a["outputs"] = [("volume", A, sign) for sign in [1]*3 + [-1]*3]
        self.assertFalse(probe.score(a))
        a["outputs"].reverse()
        self.assertIn("ordered Volume discrepancy", probe.score(a))

    def test_confirmed_count_and_concurrency(self):
        a = self.attempt(6, (5,))
        a["confirmed"] = [5]
        step = ("volume", A, 1)
        a["outputs"] = [step]*2 + [("press", UP, "room-1"), step,
                                    ("release", UP, "room-1")] + [step]*2
        self.assertFalse(probe.score(a))
        a["outputs"].remove(("release", UP, "room-1"))
        self.assertTrue(probe.score(a))
        a["confirmed"] = [4]
        self.assertIn("invalid movement", probe.score(a))


class TerminalFlow(unittest.TestCase):
    def test_stop_during_attempt_saves_and_releases(self):
        import os
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
            req = Request().__enter__()
            req.levels.update(REST)
            req.release = lambda: req.__exit__()
            read, write = os.pipe()
            os.write(write, b"READY\nREADY\nSTOP\n")
            os.close(write)

            async def run(report):
                await probe.session(report, lambda: req)

            with os.fdopen(read) as source, patch("sys.stdin", source):
                self.assertEqual(probe.main(Path(tmp), run), 1)
            data = json.loads(next(Path(tmp).glob("*.json")).read_text())
            self.assertIn("STOP", data["status"])
            self.assertTrue(data["released"] and req.closed)
            self.assertIn("go_ns", data["attempts"][0])

    def test_io_failure(self):
        req = Request().__enter__()
        req.release = lambda: req.__exit__()
        report = dict(outside=evidence())
        async def wait_for_reader(r, report):
            await asyncio.Event().wait()

        with patch.object(req, "get_values", side_effect=OSError("read failed")), \
                patch.object(probe, "ask"), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(OSError, "read failed"):
                asyncio.run(probe.session(report, lambda: req, wait_for_reader))
        self.assertTrue(req.closed and report["released"])
