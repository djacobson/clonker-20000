"""Portable raw edge and grouped acquisition checks."""

import asyncio
from contextlib import redirect_stdout
from enum import Enum
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os
import time
from types import SimpleNamespace
import unittest

from engineering.probes import gpio_086 as probe
from engineering.probes.test_controls import Request


class Type(Enum):
    RISING_EDGE = 1
    FALLING_EDGE = 2


def edge(total=1, line=1, kind=Type.RISING_EDGE, when=100, pin=17):
    return SimpleNamespace(Type=Type, event_type=kind, line_offset=pin,
                           global_seqno=total, line_seqno=line, timestamp_ns=when)


class Evidence(unittest.TestCase):
    def test_independent_checks_including_tie_and_simultaneous_loss(self):
        for seq in (False, True):
            for late in (False, True):
                for repeated in (False, True):
                    event = edge(line=1 + seq, when=100 - late)
                    rows = probe.batch_lines(probe.gpio.Sequence(), [event], 120, 100,
                                             {17: repeated})
                    row = next(rows)
                    self.assertIn(f"sequence_fail={seq} timestamp_fail={late} level_fail={repeated}", row)
                    self.assertIn("BCM17 Up edge=RISING_EDGE(1)", row)
                    self.assertIn(f"observed_ns=120 baseline_delta_ns={-int(late)}", row)

    def test_drain_gap_reseed_and_frozen_batch(self):
        seq = probe.gpio.Sequence()
        drain = next(probe.batch_lines(seq, [edge()], 90, None, None))
        self.assertIn("timestamp_fail=None level_fail=None", drain)
        rows = list(probe.batch_lines(seq, [
            edge(2, 2, Type.FALLING_EDGE), edge(4, 3), edge(5, 8, pin=4),
            edge(6, 4, Type.FALLING_EDGE)
        ], 150, 100, {17: True, 4: False}))
        self.assertIn("previous=True inferred=False", rows[0])
        self.assertIn("global=4 prev_global=2 expected_global=3", rows[1])
        self.assertIn("sequence_fail=True", rows[1])
        self.assertIn("prev_line=None expected_line=None", rows[2])
        self.assertIn("sequence_fail=False", rows[2])
        self.assertIn("level_fail=True already_lost=True", rows[3])


class Session(unittest.IsolatedAsyncioTestCase):
    async def test_real_consumer_loss_recovery_and_cancel(self):
        records = []
        request = Request()
        with redirect_stdout(StringIO()):
            task = asyncio.create_task(probe.run(records, lambda: request))
            async with asyncio.timeout(2):
                while not records:
                    await asyncio.sleep(.001)
                request.edges.extend([edge(when=time.monotonic_ns()),
                                      edge(2, 2, when=time.monotonic_ns())])
                request.levels[17] = True
                os.write(request.writer, b"xx")
                while sum(r[0] == "baseline" for r in records) < 2:
                    await asyncio.sleep(.001)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
        self.assertTrue(request.closed)
        output = "\n".join(probe.report(records))
        self.assertEqual(output.count("edge=RISING_EDGE"), 2)
        self.assertIn("level_fail=True", output)
        self.assertIn("sample_end_ns=", output)
        self.assertIn("17=1", output)
        self.assertIn("decoder ['loss'", output)


class Output(unittest.TestCase):
    def test_limit_keeps_last_sample(self):
        records = []
        with Request() as request:
            request.edges.append(edge())
            os.write(request.writer, b"x")
            tap = probe.Capture(request, records)
            tap.remaining = 1
            with self.assertRaises(probe.Full):
                tap.read_edge_events(64)
        self.assertEqual([r[0] for r in records], ["batch", "sample"])

    def test_interrupt_writes_capture(self):
        async def interrupted(records):
            records.append(("baseline", 123, dict.fromkeys(probe.INPUTS, False)))
            raise KeyboardInterrupt

        with TemporaryDirectory() as home, redirect_stdout(StringIO()) as console:
            (Path(home) / "clonker-20000").mkdir()
            with (patch.object(Path, "home", return_value=Path(home)),
                  patch.object(probe, "version", return_value="2.6.0"),
                  patch.object(probe.platform, "freedesktop_os_release",
                               return_value={"PRETTY_NAME": "Test OS"}),
                  patch.object(probe, "run", interrupted)):
                probe.main()
            path, = Path(home).rglob("gpio-086-*.txt")
            self.assertIn(str(path), console.getvalue())
            content = path.read_text()
            self.assertIn("baseline_ns=123", content)
            self.assertTrue(content.endswith("Ctrl-C\n"))
