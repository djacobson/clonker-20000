"""Portable GPIO laboratory tests. No hardware import or access."""

import asyncio
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from engineering.probes import legacy_gpio as gpio
from engineering.probes.test_controls import Request
from engineering.probes.test_gpio_086 import edge, Type
from engineering.probes.gpio_lab import Block, REST, CONFIG, UP, VOLUME, FILTER, plan
from engineering.probes.gpio_lab.__main__ import main
from engineering.probes.gpio_lab.platform import acquire
from engineering.probes.gpio_lab.report import report, score
from engineering.probes.gpio_lab import session as live
from engineering.probes.gpio_lab.session import Journal, Stream, Terminal, session
from engineering.probes.gpio_lab.shadows import Candidate, Control, Integrity, MASK, MS

A, B = VOLUME
F = Type.FALLING_EDGE
CYCLE = [edge(1, 1, when=10, pin=B), edge(2, 1, when=20, pin=A),
         edge(3, 2, F, 30, B), edge(4, 2, F, 40, A)]


def log_to(rows):
    return lambda *args: rows.append(args)


class Replay(unittest.TestCase):
    def test_lifetime(self):
        h = Integrity()
        flags, _ = h.check([edge(4), edge(4, 2), edge(2, 3)], 110)
        self.assertEqual(flags, dict(gap=1, duplicate=1, inversion=1, repeat=2))
        self.assertEqual(h.check([edge(3, 5)], 110)[0]["line_loss"], 1)
        h.total = h.lines[UP] = MASK
        self.assertFalse(h.check([edge(0, 0)], 110)[0]["line_loss"])
        self.assertTrue(Integrity().check([edge(line=2)], 110)[0]["line_loss"])

    def candidate(self, paired=False, mixed=False):
        self.out = []
        c = Candidate(paired, mixed, log_to(self.out))
        c.seed(REST.copy(), 1)
        self.out.clear()
        return c

    def test_clean_both_and_partial_reversal(self):
        for paired in (False, True):
            c = self.candidate(paired)
            levels = REST.copy()
            for e in CYCLE:
                levels[e.line_offset] = e.event_type != F
                c.apply([e], levels, e.timestamp_ns, set())
            self.assertEqual(self.out, [("volume", A, 1)])
            c.apply([CYCLE[0], edge(6, 4, F, 60, B)], REST, 70, set())
            self.assertEqual(sum(k == "volume" for k, *_ in self.out), 1)

    def test_reorder_and_diagonal(self):
        reversed_pair = [CYCLE[1], CYCLE[0], *CYCLE[2:]]
        flags, uncertain = Integrity().check(reversed_pair, 100)
        self.assertTrue(flags["time_regression"])
        c = self.candidate()
        c.apply(reversed_pair, REST, 100, uncertain)
        self.assertEqual(self.out[0][0], "local")
        self.assertFalse(any(k == "volume" for k, *_ in self.out))
        c = self.candidate(True)
        c.apply(CYCLE[:2], REST | {A: True, B: True}, 100, set())
        self.assertIn(("local", A, "diagonal"), self.out)
        self.assertIn("volume", c.blocked)

    def test_repeat_quiet_and_missing_release(self):
        c = self.candidate()
        down = REST | {UP: True}
        c.apply([edge()], down, MS, set())
        c.apply([edge(2, 2)], down, 20*MS, set())
        c.apply([], down, 32*MS, set())
        self.assertFalse(self.out)
        c.apply([], down, 51*MS, set())
        c.apply([], REST, 60*MS, set())
        c.loss("again")
        self.assertEqual([k for k, *_ in self.out], ["press", "cancel", "loss"])
        c.seed(down, 61*MS)
        c.apply([edge(3, 3, F, 62*MS)], REST, 62*MS, set())
        c.apply([], REST, 80*MS, set())
        self.assertEqual(self.out[-1][0], "baseline")

    def test_config_veto_and_exit(self):
        c = self.candidate(mixed=True)
        levels = REST | {UP: True}
        c.apply([edge()], levels, MS, set())
        c.apply([], levels, 260*MS, set())
        c.apply([edge(pin=CONFIG)], levels | {CONFIG: True}, 270*MS, set())
        c.apply([], levels | {CONFIG: True}, 330*MS, set())
        c.apply([*CYCLE, edge(kind=F, pin=CONFIG)], levels, 340*MS, set())
        self.assertEqual([k for k, *_ in self.out][:5], ["press", "held", "cancel", "config", "run"])
        self.assertFalse(c.held)
        self.assertFalse(c.d.selectors.config)
        self.assertFalse(any(k == "volume" for k, *_ in self.out))

    def test_stale_tail_invalidates_whole_drain(self):
        c = self.candidate()
        c.apply([*CYCLE, edge(when=0)], REST | {UP: True}, MS, set())
        self.assertEqual(self.out, [("loss", None, "stale fence")])

    def test_score(self):
        b = Block("cw", 2)
        ok, text = score(b, [("volume", A, n) for n in (1, -1)])
        self.assertFalse(ok)
        self.assertIn("wrong=1 missed=1", text)
        self.assertFalse(score(Block("partial"), [("volume", A, 1)])[0])
        self.assertTrue(score(b, [("volume", A, 1)]*2)[0])


class Equivalence(unittest.IsolatedAsyncioTestCase):
    async def test_actual_consume_vs_control(self):
        for tail in [edge(9), edge(5, 3, F, 50, A), edge(5, when=0), edge(5, 2)]:
            real, shadow = [], []
            seq = gpio.Sequence()
            d = gpio.Decoder(REST, 1, log_to(real))
            control = Control(log_to(shadow))
            control.seed(REST, 1)
            shadow.clear()
            batch = [*CYCLE, tail]
            with Request() as r:
                r.edges.extend(batch)
                os.write(r.writer, b"x"*len(batch))
                await asyncio.wait_for(gpio.consume(r, d, seq, asyncio.Event(), 1), 1)
            old = control.decoder
            control.batch(batch, 100)
            self.assertEqual(real, shadow)
            self.assertEqual(old.levels, d.levels)
            self.assertEqual(old.pending, d.pending)
            self.assertEqual(vars(seq), vars(control.seq))
            self.assertIsNone(control.decoder)
            control.quiet(REST, 6*MS, 6*MS)
            self.assertEqual(control.decoder.levels, REST)


class Lifecycle(unittest.TestCase):
    def test_config(self):
        line = SimpleNamespace(Bias=SimpleNamespace(PULL_UP=1), Clock=SimpleNamespace(MONOTONIC=1),
                               Direction=SimpleNamespace(INPUT=1), Edge=SimpleNamespace(BOTH=1))
        fake = SimpleNamespace(LineSettings=SimpleNamespace, request_lines=lambda *a, **k: k["config"])
        with patch.dict(sys.modules, {"gpiod": fake, "gpiod.line": line}):
            self.assertEqual(tuple(acquire("A")), (tuple(REST),))
            self.assertEqual(tuple(acquire("B")), (UP,))
            lines = acquire("C")
            self.assertEqual(set(lines), set(REST))
            for p, settings in lines.items():
                self.assertEqual(settings.debounce_period.microseconds, 5000 if p in FILTER else 0)

    def test_tokens(self):
        with Request() as pipe, patch("sys.stdin", SimpleNamespace(fileno=lambda: pipe.fd)):
            term = Terminal()
            os.write(pipe.writer, b"READY\nSTOP\n")
            for _ in range(5):
                self.assertIsNone(term.read(("READY",)))
            self.assertEqual(term.read(("READY",)), "READY")
            with self.assertRaises(InterruptedError):
                for _ in range(5):
                    term.read(())

    def test_session_repeat_and_cleanup(self):
        requests = []
        now = 100
        j = Journal()

        class RestRequest(Request):
            def __enter__(self):
                super().__enter__()
                self.levels.update(REST)
                return self

        def opener(mode):
            if requests:
                self.assertTrue(requests[-1].closed)
            requests.append(RestRequest())
            return requests[-1]

        def wait(readers, write, exc, timeout=None):
            nonlocal now
            now += int((timeout or 0)*1e9) + 1
            return [readers[-1]], [], []

        def answer(allowed):
            if allowed:
                return "READY" if "READY" in allowed else "REPEAT" if j.attempt == 1 else "DONE"

        with patch.object(live, "Terminal") as term, patch("select.select", wait), \
                patch.object(live, "clock", lambda: now), redirect_stdout(StringIO()):
            term.return_value.read.side_effect = answer
            session(j, opener, lambda info: None)
        self.assertEqual(len(j.blocks), 1 + sum(len(list(plan(mode))) for mode in "ABC"))
        self.assertEqual(j.blocks[1][2], "REPEAT")
        self.assertEqual(j.blocks[2][2], "DONE")
        self.assertTrue(all(r.closed for r in requests))
        self.assertIn("REPEAT", "\n".join(report(j, "complete")))

    def test_race_and_backlog(self):
        with Request() as r:
            r.levels.update(REST)
            s = Stream(r, Journal())
            with patch.object(r, "wait_edge_events", side_effect=[False, True]):
                s.drain()
            self.assertEqual(s.busy, 1)
            self.assertIsNone(s.tests[0].d)
            r.edges.extend([edge()]*256)
            os.write(r.writer, b"x"*256)
            with self.assertRaisesRegex(RuntimeError, "backlog"):
                s.drain()

    def test_partial_file_and_cleanup(self):
        for error in (KeyboardInterrupt(), OSError("read failed")):
            r = Request()

            def run(j):
                with patch("engineering.probes.gpio_lab.session.Terminal"), patch("select.select"), \
                        patch.object(Stream, "run", side_effect=error):
                    session(j, lambda mode: r, lambda info: None)

            with TemporaryDirectory() as folder, redirect_stdout(StringIO()) as console:
                self.assertEqual(main(Path(folder), run), 1)
                path, = Path(folder).glob("*.txt")
                self.assertIn("partial", path.read_text())
                self.assertIn(str(path), console.getvalue())
                self.assertTrue(r.closed)

    def test_capacity(self):
        j = Journal()
        j.remaining = 1
        j.add("last")
        with self.assertRaisesRegex(RuntimeError, "capacity"):
            j.add("extra")
        self.assertIn("last", "\n".join(report(j, "partial")))


class Integrated(unittest.TestCase):
    def test_same_burst_three_outcomes_and_raw_report(self):
        j = Journal()
        j.mode = "A"
        j.attempt = 1
        j.blocks[1] = ["A", Block("one click", 1), "DONE"]
        with Request() as r:
            r.levels.update(REST)
            s = Stream(r, j)
            s.recovering = None
            s.control.seed(REST, 1)
            for c in s.tests:
                c.seed(REST.copy(), 1)
            r.edges.extend(CYCLE)
            os.write(r.writer, b"xxxx")
            s.drain()
            self.assertFalse(s.tests[1].blocked)
            # A missing report on the last line invalidates even a
            # complete earlier cycle in this drain for both candidates.
            r.edges.extend([edge(5+i, e.line_seqno+2, e.event_type, 100+i, e.line_offset)
                            for i, e in enumerate(CYCLE)])
            r.edges.append(edge(9, 2, F, 110))
            os.write(r.writer, b"xxxxx")
            s.drain()
            self.assertTrue(all(c.d is None for c in s.tests))
        output = "\n".join(report(j, "complete"))
        self.assertIn("fifo REVIEW volume=[1]", output)
        self.assertIn("paired REVIEW volume=[]", output)
        self.assertIn("control REVIEW volume=[1, 1]", output)
        self.assertIn("FALLING_EDGE 9 2 110", output)
        self.assertIn("kernel to receipt ns n=9", output)

    def test_control_startup_drains_and_quiet_mismatch(self):
        out = []
        c = Control(log_to(out))
        c.retry = 5*MS
        c.batch([edge()], MS)
        c.quiet(REST, 5*MS, 5*MS)
        self.assertIsNone(c.decoder)
        c.quiet(REST, 10*MS, 10*MS)
        c.batch([edge(2, 2, when=11*MS)], 11*MS)
        c.quiet(REST, 42*MS, 42*MS)
        self.assertEqual(out[-1], ("loss", None, "level mismatch"))

    def test_wrong_rest_and_no_old_epoch_state(self):
        with Request() as r:
            j = Journal()
            s = Stream(r, j)
            with self.assertRaisesRegex(RuntimeError, "Unexpected BCM"):
                s.settle(SimpleNamespace(fd=r.writer))
            s.history.check([edge()], 101)
            fresh = Stream(r, j)
            self.assertFalse(fresh.history.check([edge()], 101)[0])
            self.assertTrue(all(c.d is None for c in fresh.tests))

    def test_partial_terminal_line_does_not_block_gpio(self):
        with Request() as r, Request() as pipe, patch("sys.stdin", SimpleNamespace(fileno=lambda: pipe.fd)):
            j = Journal()
            r.levels.update(REST)
            s = Stream(r, j)
            os.write(pipe.writer, b"REA")
            term = Terminal()
            self.assertIsNone(term.read(("READY",)))
            r.edges.append(edge())
            os.write(r.writer, b"x")
            s.drain()
            self.assertEqual(s.history.lines[UP], 1)
            os.write(pipe.writer, b"DY\n")
            with redirect_stdout(StringIO()):
                self.assertEqual(s.prompt(term, "READY"), "READY")


class Boundaries(unittest.TestCase):
    def setUp(self):
        self.j = Journal()
        self.j.mode = "A"
        self.s = Stream(None, self.j)
        self.s.previous = REST.copy()
        self.s.last_sample = 100
        self.s.recovering = None
        for shadow in (self.s.control, *self.s.tests):
            shadow.seed(REST.copy(), 1)
        self.j.attempt = 1
        self.j.blocks[1] = ["A", Block("partial"), "DONE"]
        self.j.add("GO", 0)

    def finish(self, result="DONE"):
        repairs = self.s.boundary()
        self.j.add("end", 1)
        self.j.blocks[1][2] = result
        self.j.attempt = 0
        self.s.reanchor(repairs, 1)
        return "\n".join(report(self.j, "partial" if result == "incomplete" else "complete"))

    def test_reanchor_preserves_state_evidence_and_counters(self):
        s = self.s
        s.history.check([edge()], 100)
        s.control.seq.accept(edge())
        s.control.decoder.pending["hold", UP] = 500
        s.control.decoder.buttons.stable[UP] = True
        fifo, paired = s.tests
        fifo.d.encoders[VOLUME].travel = 2
        fifo.blocked.add("volume")
        fifo.held.add(UP)
        paired.d.selectors.room = 2
        paired.d.selectors.config = True
        paired.d.pending["room", None] = 500
        output = self.finish("REPEAT")
        self.assertIn("attempt 1 REPEAT", output)
        self.assertIn("boundary intervention after attempt 1", output)
        for key in ("pending", "held", "blocked", "encoders", "selectors", "pressed"):
            self.assertIn(key, output)
        self.assertFalse(s.boundary())
        self.assertEqual(s.history.lines[UP], 1)
        self.assertEqual(s.control.seq.lines[UP], 1)
        self.assertTrue(all(r[1] == 0 for r in self.j.rows if r[3] == "reanchor"))

    def test_recovery_and_unresolved_accepted_attempt(self):
        self.s.recovering = 1
        with self.assertRaisesRegex(RuntimeError, "recovery"):
            self.s.boundary()
        self.s.recovering = None
        self.s.tests[0].muted.add(UP)
        output = self.finish()
        self.assertIn("fifo REVIEW", output)
        self.assertIn("paired match", output)
        self.assertIn("REVIEW attempts [1]", output)

    def test_incomplete_and_repeat_cannot_match(self):
        for disposition in ("incomplete", "REPEAT"):
            self.j.blocks[1][2] = disposition
            output = "\n".join(report(self.j, "partial"))
            self.assertNotIn(" match ", output)
            self.assertIn("incomplete measurement", output)
        output = self.finish("REPEAT")
        self.assertNotIn(" match ", output)
        self.assertIn("accuracy=counts/order agree", output)

    def test_late_pre_go_activity_requires_review(self):
        self.j.add("batch", 100, [edge()], {}, set())
        output = self.finish()
        self.assertIn("late pre-GO evidence", output)
        self.assertNotIn(" match ", output)

    def test_idle_activity_in_summary(self):
        self.j.blocks[1][1] = next(plan("A"))
        self.j.add("batch", 100, [edge()], {}, set())
        output = self.finish()
        self.assertIn("REVIEW stationary activity", output)
        self.assertNotIn(" match ", output)
        self.assertIn("REVIEW attempts [1]", output)

    def test_concurrent_overlap_required_even_with_correct_counts(self):
        self.j.blocks[1][1] = Block("concurrent", steps=1, taps=1)
        start = self.j.rows[-1][2]
        for name in ("control", "fifo", "paired"):
            for kind, pin, value in [("volume", A, 1), ("press", UP, None), ("release", UP, None)]:
                self.j.add("emit", name, kind, pin, value, 100, 90)
        events = [edge(when=start+10, pin=A), edge(when=start+40, pin=B), edge(when=start+100)]
        self.j.add("batch", start+120, events, {}, set())
        output = self.finish()
        self.assertIn("REVIEW concurrency unverified", output)
        self.assertNotIn(" match ", output)
        self.assertIn("accuracy=counts/order agree", output)
        self.assertIn("paired grouped sample end to volume", output)
        self.assertIn("fifo drain start to volume", output)

    def test_fifo_receipts_survive_snapshot_race_and_later_batch(self):
        with Request() as r, patch.object(live, "clock", side_effect=range(1000, 2000)):
            r.levels.update(REST)
            self.s.r = r
            r.edges.extend(CYCLE)
            os.write(r.writer, b"xxxx")
            with patch.object(r, "wait_edge_events", side_effect=[True, False, True]):
                self.s.drain()
            start = self.s.drain_start
            r.edges.append(edge(5, 1, when=50))
            r.levels[UP] = True
            os.write(r.writer, b"x")
            self.s.drain()
        first, last = [r[4] for r in self.j.rows if r[3] == "batch"]
        emission, = [r for r in self.j.rows if r[3:6] == ("emit", "fifo", "volume")]
        self.assertLess(first, last)
        self.assertEqual(emission[-2:], (first, start))
        self.assertGreater(emission[2], last)

    def test_private_exclusive_partial_report(self):
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()), \
                patch("engineering.probes.gpio_lab.__main__.datetime") as date:
            date.now.return_value.strftime.return_value = "fixed"
            def stop(j):
                raise KeyboardInterrupt

            self.assertEqual(main(Path(folder), stop), 1)
            path, = Path(folder).iterdir()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                main(Path(folder), stop)
            self.assertIn("partial Ctrl-C", path.read_text())
