"""A small, continuous stream can exhaust production verification."""

import asyncio
from contextlib import redirect_stdout
from enum import Enum
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from clonker.controls import gpio
from .gpio_lab import REST, CUSTOM, UP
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
            reader.defer_rotary = lambda work: False  # historical boundary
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


class Pattern:
    """Script readiness separately from snapshot values and edge counts."""

    def __init__(self, pin, batches):
        self.levels = REST.copy()
        self.seq = dict.fromkeys(REST, 0)
        self.polls = []
        self.reads = []
        for size, race in batches:
            self.add([pin] * size, race)

    def add(self, pins, race='quiet'):
        self.reads.append(pins)
        self.polls.append(True)
        if race == 'busy':
            self.polls.append(True)
        else:
            self.polls.extend([False, race == 'race'])

    def wait_edge_events(self, timeout):
        return self.polls.pop(0) if self.polls else False

    def read_edge_events(self, max_events):
        edges = []
        for pin in self.reads.pop(0):
            self.seq[pin] += 1
            self.levels[pin] = not self.levels[pin]
            edges.append(SimpleNamespace(line_offset=pin, timestamp_ns=gpio.clock(),
                                         line_seqno=self.seq[pin], Type=Edge,
                                         event_type=Edge(self.levels[pin])))
        assert len(edges) <= max_events
        return edges

    def get_values(self, pins):
        return [SimpleNamespace(value=self.levels[p]) for p in pins]


VOLUME_A = [(5, 'busy'), (1, 'busy'), (2, 'race'), (2, 'race'), (2, 'busy')]
CUSTOM_B = [(1, 'busy')] * 4 + [(1, 'race')]


class RecheckTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 1_000_000_000
        self.enterContext(redirect_stdout(StringIO()))
        for target in ('clonker.controls.gpio.clock',
                       'engineering.probes.gpio_lab.recheck.monotonic_ns',
                       'engineering.probes.gpio_lab.twitch.monotonic_ns'):
            self.enterContext(patch(target, lambda: self.now))

    def setup_reader(self, pin, batches, experiment=True):
        self.source = Pattern(pin, batches)
        self.trace = t = Trace(experiment)
        self.reader = r = gpio.Reader(self.source, t.emit, lambda levels: None, ('room-1',))
        t.attach(r, None)
        if not experiment:
            r.defer_rotary = lambda work: False  # historical baseline
        r.seed(REST.copy(), self.now - 100_000_000)
        r.sample(REST.copy(), set(), self.now)
        return r

    def exhaust(self):
        self.reader.turn()
        self.assertIsNotNone(self.reader.deferred)
        self.now += 100_000
        self.reader.turn()
        self.assertIsNotNone(self.reader.deferred)
        self.assertIsNone(self.trace.loss)

    async def test_both_patterns(self):
        for pair, pin, batches, drain in (
                (gpio.VOLUME, 5, VOLUME_A, 'queue still ready'),
                (CUSTOM, 22, CUSTOM_B, 'snapshot race')):
            r = self.setup_reader(pin, batches, False)
            r.turn()
            self.assertEqual(r.turn(), drain)
            self.assertTrue(self.trace.loss)
            self.assertEqual(r.evidence.touched, 1 << pin)
            self.assertEqual(self.trace.counts[pin], sum(n for n, _ in batches))

            r = self.setup_reader(pin, batches)
            other = CUSTOM if pin == 5 else gpio.VOLUME
            self.source.levels[other[1]] = True
            r.predicted[other[1]] = True
            r.sample(self.source.levels.copy(), {other[1]}, self.now)
            r.decoder.encoders[pair].travel = -3
            self.exhaust()
            self.source.add([pin, UP])
            self.now += 500_000
            r.turn()
            self.assertTrue(self.trace.check.verified)
            self.assertIsNone(self.trace.loss)
            self.assertEqual(r.decoder.encoders[pair].travel, 0)
            self.assertEqual(r.decoder.encoders[pair].state, r.decoder.ab(pair))
            self.assertEqual(r.decoder.encoders[other].travel, 1)
            self.assertFalse(r.live)
            for phase in (other[0], other[1], other[0]):
                self.source.add([phase])
                r.turn()
            self.now += 31_000_000
            r.turn()
            self.source.add([UP])
            r.turn()
            self.now += 11_000_000
            r.turn()
            outputs = [v for row in (*self.trace.before, *self.trace.after)
                       for k, v in row[3] if k == 'output']
            kind = 'scroll' if pin == 5 else 'volume'
            self.assertEqual(outputs, [(kind, other[0], 1), ('press', UP, None),
                                       ('release', UP, None)])
            self.assertTrue(self.trace.stop.is_set())

    async def test_global_fallback(self):
        for fault in ('busy', 'race', 'gap', 'old', 'config', 'room', 'mismatch', 'push'):
            with self.subTest(fault=fault):
                r = self.setup_reader(5, VOLUME_A)
                self.exhaust()
                if fault == 'old':
                    self.now += 6_000_000
                if fault == 'gap':
                    self.source.seq[5] += 1
                if fault == 'mismatch':
                    self.source.levels[UP] = True
                pin = {'config': gpio.CONFIG, 'room': gpio.ROOMS[0], 'push': 27}.get(fault, 5)
                self.source.add([pin], fault)
                r.turn()
                self.assertTrue(self.trace.loss)
                self.assertFalse(self.trace.check.verified)
                self.assertIsNone(r.deferred)
                self.assertFalse(r.live)
                self.assertEqual(self.trace.counts.total(), 13)

    async def test_declines_live_gesture_and_budget(self):
        for live in (True, False):
            r = self.setup_reader(5, [] if live else [(48, 'busy')] * 5)
            if live:
                self.source.add([27])
                r.turn()
                self.now += 31_000_000
                r.turn()
                self.assertEqual(r.live, {27})
                for count, race in VOLUME_A:
                    self.source.add([5] * count, race)
            r.turn()
            r.turn()
            self.assertTrue(self.trace.loss)
            self.assertIsNone(self.trace.check.started)
            self.assertIsNone(r.deferred)
            self.assertFalse(r.live)

    async def test_same_direction_is_not_a_sequence_gap(self):
        r = self.setup_reader(5, [(1, 'quiet')])
        r.turn()
        self.now += 12_000
        self.source.levels[5] = False  # reversal with no delivered notification
        self.source.add([5])
        r.turn()
        self.assertEqual(self.trace.repeats[5], 1)
        self.assertEqual(self.trace.shortest[5], 12_000)
        self.assertFalse(self.trace.gaps)
        self.assertEqual(r.decoder.encoders[gpio.VOLUME].travel, -1)
