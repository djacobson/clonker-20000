"""Scripted buttons and application loopback only."""

import asyncio
import json
import unittest
from unittest.mock import patch

from clonker.controls import gpio
from .buttons_117 import Trace, report
from .gpio_lab import REST
from .qualify_097 import PipeFixture
from .test_controls import Request
from .test_twitch import Pattern, Edge


class Source(Pattern):
    def read_edge_events(self, max_events):
        batch = super().read_edge_events(max_events)
        for edge in batch:
            edge.global_seqno = edge.line_seqno
        return batch


class Buttons(unittest.TestCase):
    def setUp(self):
        self.now = 1_000_000_000
        self.enterContext(patch.object(gpio, "clock", lambda: self.now))
        self.trace = t = Trace()
        t.block = 1
        self.source = Source(7, [])
        self.reader = r = gpio.Reader(self.source, lambda *a: t.log("emit", *a),
                                      t.seed, ("room-1",), observe=lambda *a: t.log("gate", *a))
        t.attach(r, None)
        r.seed(REST.copy(), self.now - 100_000_000)
        r.turn()

    def tick(self, ms=0, edge=False):
        self.now += ms * 1_000_000
        if edge:
            self.source.add([7])
        return self.reader.turn()

    def summary(self):
        rows = list(report(self.trace.rows))
        json.dumps(rows)
        return next(row for row in rows if row[:2] == (1, "target/press/release"))

    def test_cancel_then_press(self):
        self.tick(edge=True)
        self.tick(5, True)
        self.tick(40)
        self.assertEqual(self.summary()[-2:], (0, 0))
        self.tick(edge=True)
        self.tick(30)
        self.tick(edge=True)
        self.tick(30)
        self.assertEqual(self.summary()[-2:], (1, 1))
        edges = [row for row in report(self.trace.rows) if row[2] == "edge"]
        self.assertEqual([row[9] for row in edges], [[]] * 4)
        self.assertEqual(edges[1][10], 5_000_000)

    def test_raced_first_snapshot_and_ten_home_reports(self):
        self.source.polls.extend([False, True])
        for size in (2, 3, 2, 3):
            self.source.add([7] * size, "busy")
        self.source.add([7])
        with patch.object(gpio, "report") as outcome:
            self.tick()
            self.assertFalse(self.reader.deferred.anchored)
            self.assertEqual(self.tick(), "queue still ready")
            scope, phase, detail = outcome.call_args.args
            self.assertEqual((scope, phase), ("all", "rotary declined"))
            self.assertIn("n=10 ", detail)
            self.assertIn("no first read", detail)
        self.assertIsNone(self.reader.decoder)
        self.tick(30)
        self.tick(50)
        self.assertIn(7, self.reader.muted)
        self.tick(edge=True)
        self.tick(30)
        self.assertEqual(self.summary()[-2:], (0, 0))
        self.tick(edge=True)
        self.tick(30)
        self.assertEqual(self.summary()[-2:], (1, 0))
        reads = [row[3:] for row in report(self.trace.rows) if row[2] == "read"]
        self.assertEqual(reads[:4], [(2, 2), (3, 3), (4, 2), (5, 3)])


class Admission(PipeFixture):
    async def test_pending_home_survives_gap(self):
        await self.boot()
        self.tap(7)
        dispatcher = self.graph.dispatcher
        self.assertEqual(dispatcher.status()["pending"], 1)
        self.edge(8, True, increment=2)
        self.assertIsNone(self.input.room)
        self.assertEqual(dispatcher.status()["pending"], 1)
        await dispatcher.join()
        self.assertEqual(self.paths(), [b"POST /keypress/Home"])


class Listener(unittest.IsolatedAsyncioTestCase):
    async def test_real_deadlines_and_cleanup(self):
        class Pipe(Request):
            def __enter__(self):
                super().__enter__()
                self.levels.update(REST)
                return self

        pipe = Pipe()
        trace = Trace()
        trace.block = 1
        events = asyncio.Queue()
        task = asyncio.create_task(gpio.listen(
            lambda kind, *_: events.put_nowait(kind), trace.seed, lambda: pipe,
            attach=trace.attach, observe=lambda status, _: events.put_nowait(status)))
        try:
            async with asyncio.timeout(2):
                while await events.get() != "enabled":
                    pass
                for n, expected in enumerate(("press", "release"), 1):
                    pipe.send(n, n, 7, n == 1, gpio.clock())
                    pipe.edges[-1].Type = Edge
                    pipe.edges[-1].event_type = Edge(n == 1)
                    self.assertEqual(await events.get(), expected)
        finally:
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertTrue(pipe.closed)
        json.dumps(list(report(trace.rows)))
