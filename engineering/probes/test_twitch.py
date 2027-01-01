"""A small, continuous stream can exhaust production verification."""

import asyncio
from contextlib import redirect_stdout
from enum import Enum
from io import StringIO
from types import SimpleNamespace
import unittest

from clonker.controls import gpio
from .gpio_lab import REST, CUSTOM
from .gpio_lab.twitch import Trace


class Edge(Enum):
    FALLING_EDGE = 0
    RISING_EDGE = 1


class Stream:
    def __init__(self, count):
        self.count = count
        self.seq = 0

    def wait_edge_events(self, timeout):
        return self.seq < self.count

    def read_edge_events(self, max_events):
        self.seq += 1
        return [SimpleNamespace(line_offset=CUSTOM[0], timestamp_ns=gpio.clock(),
                                line_seqno=self.seq, global_seqno=self.seq,
                                Type=Edge,
                                event_type=Edge(self.seq % 2))]

    def get_values(self, pins):
        return [SimpleNamespace(value=self.seq % 2 if p == CUSTOM[0] else REST[p])
                for p in pins]


class Twitch(unittest.IsolatedAsyncioTestCase):
    async def test_boundary(self):
        for count in (5, 6):
            trace = Trace()
            reader = gpio.Reader(Stream(count), trace.emit, lambda levels: None, ('room-1',))
            trace.attach(reader, None)
            reader.seed(REST.copy(), gpio.clock() - 100_000_000)
            reader.sample(REST.copy(), set(), gpio.clock())
            self.assertIsNone(reader.turn())
            self.assertIsNotNone(reader.deferred)
            await asyncio.sleep(0)
            result = reader.turn()
            self.assertEqual(trace.counts[CUSTOM[0]], 5)
            if count == 5:
                self.assertIsNone(result)
                self.assertIsNone(trace.loss)
            else:
                self.assertEqual(result, 'queue still ready')
                self.assertIn(('output', ('loss', None, 'pass limit')), trace.before[-1][3])
                self.assertIsNone(reader.decoder)
                reader.turn()
                await asyncio.sleep(.055)
                reader.turn()
                self.assertTrue(trace.restored)
                with redirect_stdout(StringIO()) as output:
                    trace.show()
                self.assertIn("Custom Action A RISING_EDGE 5 5", output.getvalue())
                self.assertIn("queue still ready", output.getvalue())
                self.assertFalse(trace.gaps)
