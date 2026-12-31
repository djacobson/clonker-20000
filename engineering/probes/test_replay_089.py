"""Offline regression for report replay and exceptional request teardown."""

from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from .gpio_lab import Block, REST, VOLUME
from .gpio_lab import session as live
from .gpio_lab.report import report
from .replay_089 import Replay, replay
from .test_controls import Request
from .test_gpio_lab import CYCLE


class Evidence(unittest.TestCase):
    def test_round_trip_burst(self):
        j = live.Journal()
        j.mode = "A"
        with Request() as request:
            request.levels.update(REST)
            stream = live.Stream(request, j)
            stream.recovering = None
            j.add("sample", 0, 1, REST, False)
            stream.control.seed(REST, 1)
            for candidate in stream.tests:
                candidate.seed(REST, 1)
            j.attempt = 1
            j.blocks[1] = ["A", Block("one click", 1), "DONE"]
            request.edges.extend(CYCLE)
            os.write(request.writer, b"xxxx")
            stream.drain()
            stream.boundary()
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()) as output:
            path = Path(folder) / "synthetic.txt"
            path.write_text("\n".join(report(j, "complete")))
            replay(path)
            self.assertIn("fifo [('volume', 5, 1)]", output.getvalue())
            self.assertIn("possible skipped states", output.getvalue())
            self.assertNotIn("volume samples", output.getvalue())
            path.write_text(path.read_text().replace("'fifo', 'volume', 5, 1,", "'fifo', 'volume', 5, -1,"))
            with self.assertRaisesRegex(ValueError, "divergence"):
                replay(path)

    def test_samples_from_both_active(self):
        decoder = Replay("A")
        states = [[5, 11], [5], [5, 11], [5], [], [11], [5, 11]]
        rows = [(("A", 1, t, "sample"), [t, t, [19, *pins], False])
                for t, pins in enumerate(states)]
        with redirect_stdout(StringIO()):
            decoder.window(rows)
        self.assertEqual(decoder.steps["volume"], [1])
        self.assertEqual(decoder.samples["volume"].travel, 0)

    def test_exceptional_context_exit(self):
        j = live.Journal()
        requests = [Request() for _ in range(3)]
        clock = 0

        def wait(*args):
            nonlocal clock
            clock += live.SETTLE
            return [], [], []

        def run(stream, terminal):
            if stream.j.mode == "C":
                stream.r.levels.update(REST)
                stream.r.levels.update(dict.fromkeys(VOLUME, True))
                stream.settle(terminal)

        with patch.object(live, "Terminal") as terminal, patch.object(live, "read", return_value=""), \
                patch.object(live.Stream, "run", run), patch("select.select", wait), \
                patch.object(live, "clock", lambda: clock), redirect_stdout(StringIO()):
            terminal.return_value.read.return_value = "READY"
            with self.assertRaisesRegex(RuntimeError, r"Unexpected BCM \[5, 11\]"):
                live.session(j, lambda m: requests["ABC".index(m)], lambda info: None)
        self.assertTrue(all(r.closed for r in requests))
        self.assertEqual([m for m, _, _, k, *_ in j.rows if k == "released"], ["A", "B"])
