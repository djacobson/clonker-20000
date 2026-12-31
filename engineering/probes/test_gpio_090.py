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
from .rhythm import Reader, MS, clock, evidence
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
        self.assertIsNone(self.r.decoder)
        self.r.turn()
        self.assertFalse(self.r.room())
        self.advance(51)
        self.assertTrue(self.r.room())
        self.assertFalse(self.out)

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


class Operator(unittest.TestCase):
    def test_retry_skip_silence(self):
        with Request() as req, redirect_stdout(StringIO()) as output:
            req.levels.update(REST)
            r = Reader(req, evidence())
            report = dict(attempts=[], skipped=[])
            tokens = iter(["SKIP", "READY", "DONE", "RETRY", "READY", "DONE", "SKIP"]
                          + ["SKIP"]*6)

            async def answer(*allowed):
                token = next(tokens)
                self.assertIn(token, allowed)
                return token

            asyncio.run(self.drive(r, report, answer))
        self.assertIn("NO TARGET", output.getvalue())
        self.assertEqual(len(report["attempts"]), 2)
        self.assertEqual(report["skipped"], list(range(1, 9)))

    async def drive(self, r, report, answer):
        r.turn()
        await probe.guide(r, report, answer)

    def test_partial_report(self):
        for error in (InterruptedError("STOP"), RuntimeError("fault"), KeyboardInterrupt()):
            async def fail(report):
                report["attempts"].append(evidence())
                raise error
            with TemporaryDirectory() as tmp, redirect_stdout(StringIO()):
                self.assertEqual(probe.main(Path(tmp), fail), 1)
                data = json.loads(next(Path(tmp).glob("*.json")).read_text())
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

    def test_reversal_needs_evidence_and_no_output(self):
        a = self.attempt(4, 0)
        self.assertFalse(probe.score(a))
        a["outputs"] = [("volume", A, 1), ("volume", A, -1)]
        self.assertTrue(probe.score(a))
        self.assertEqual(a["volume"]["excess"], 2)
        a["outputs"].clear()
        a["stats"].clear()
        self.assertTrue(probe.score(a))

    def test_confirmed_count_and_concurrency(self):
        a = self.attempt(6, -24)
        a["confirmed"] = -23
        step = ("volume", A, -1)
        a["outputs"] = [step]*10 + [("press", UP, "room-1"), step,
                                     ("release", UP, "room-1")] + [step]*12
        self.assertFalse(probe.score(a))
        a["outputs"].remove(("release", UP, "room-1"))
        self.assertTrue(probe.score(a))
        a["outputs"][-1] = ("volume", A, 1)
        probe.score(a)
        self.assertEqual((a["volume"]["missed"], a["volume"]["opposite"]), (1, 1))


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
