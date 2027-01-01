"""Production Reader with scripted queue boundaries and monotonic nanoseconds."""

import asyncio
from contextlib import nullcontext
import os
import unittest
from unittest.mock import patch

from clonker.controls import gpio, recovery
from clonker.system import diagnostic_catalog as events
from .gpio_lab import REST, UP
from .test_twitch import Pattern, VOLUME_A, CUSTOM_B


class Rotary(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.now = 1_000_000_000
        self.enterContext(patch.object(gpio, 'clock', lambda: self.now))
        self.log = self.enterContext(patch.object(recovery.diagnostics, 'emit'))

    def setup_reader(self, pin=5, batches=VOLUME_A):
        self.log.reset_mock()
        self.outputs = []
        self.source = source = Pattern(pin, batches)
        r = gpio.Reader(source, lambda *args: self.outputs.append(args),
                        lambda levels: None, ('room-1',))
        r.recovery = recovery.Recovery()
        r.seed(REST.copy(), self.now - 100_000_000)
        r.sample(REST.copy(), set(), self.now)
        return r

    def outcome(self, phase, losses=1):
        records = [c.args for c in self.log.call_args_list if c.args[0] == events.ACQUISITION]
        self.assertEqual([c[2] for c in records if c[2].startswith('rotary ')],
                         ['rotary ' + phase])
        self.assertEqual(sum(c[2] == 'inhibited' for c in records), losses)
        self.assertEqual(sum(k == 'loss' for k, _, _ in self.outputs), losses)
        return next(c[3] for c in records if c[2].startswith('rotary '))

    def exhaust(self, r):
        for _ in range(2):
            self.assertIsNone(r.turn())
            self.assertIsNotNone(r.deferred)
        self.assertIsNotNone(r.deferred.started)

    def test_history(self):
        for pin, batches, pair, other in ((5, VOLUME_A, gpio.VOLUME, gpio.CUSTOM),
                                          (22, CUSTOM_B, gpio.CUSTOM, gpio.VOLUME)):
            r = self.setup_reader(pin, batches)
            d = r.decoder
            self.source.levels[other[1]] = r.predicted[other[1]] = True
            r.sample(self.source.levels.copy(), {other[1]}, self.now)
            d.encoders[pair].travel = -3
            self.exhaust(r)
            self.source.add([pin])
            r.turn()
            self.outcome('verified', 0)
            self.assertIs(d, r.decoder)
            self.assertEqual((d.encoders[pair].state, d.encoders[pair].travel), (d.ab(pair), 0))
            self.assertEqual(d.encoders[other].travel, 1)
            for phase in (other[0], other[1], other[0]):
                self.source.add([phase])
                r.turn()
            expected = [('interlock', 10, None), ('volume', 5, 1)] if pin == 22 else [('scroll', 10, 1)]
            self.assertEqual(self.outputs, expected)

    def test_read_yield_counts(self):
        for n, yields in ((1, 0), (5, 1), (6, 2)):
            r = self.setup_reader(5, [(1, 'busy')] * (n-1) + [(1, 'quiet')])
            with patch.object(self.source, 'get_values', wraps=self.source.get_values) as sample, \
                 patch.object(self.source, 'read_edge_events', wraps=self.source.read_edge_events) as read, \
                 patch.object(self.source, 'wait_edge_events', wraps=self.source.wait_edge_events) as poll:
                for i in range(yields + 1):
                    self.assertIsNone(r.turn())
                    self.assertEqual(r.deferred is not None, i < yields)
                self.assertEqual((read.call_count, sample.call_count, poll.call_count), (n, 1, 2*n+1))
                if n < 6:
                    self.log.assert_not_called()

    def test_requires_first_read_and_single_phase(self):
        for first_read in (False, True):
            r = self.setup_reader(5, [(1, 'busy')]*4)
            if first_read:
                self.source.add([11], 'busy')
            else:
                self.source.polls[:0] = [False, True]  # raced without reading a batch
            r.turn()
            self.assertIsNotNone(r.deferred)
            self.assertEqual(r.turn(), 'queue still ready')
            self.assertIsNone(r.deferred)
            self.assertIn('scope' if first_read else 'no first read', self.outcome('declined'))

    def test_last_read_may_include_other_phase_of_same_pair(self):
        r = self.setup_reader()
        self.exhaust(r)
        self.source.add([11])
        r.turn()
        self.outcome('verified', 0)
        enc = r.decoder.encoders[gpio.VOLUME]
        self.assertEqual((enc.state, enc.travel), (1, 0))
        self.assertFalse(self.outputs)

    def test_seventh_read_never_granted(self):
        r = self.setup_reader(5, [(1, 'busy')]*6 + [(1, 'quiet')])
        self.exhaust(r)
        self.assertEqual(r.turn(), 'queue still ready')
        self.assertIsNone(r.deferred)
        self.assertEqual(self.source.reads, [[5]])
        self.outcome('failed')

    def test_budget(self):
        for count in (192, 193, 256):
            sizes = [64]*4 if count == 256 else [64, 64, 62, 1, count-191]
            r = self.setup_reader(5, [(n, 'busy') for n in sizes])
            self.source.add([5]*64)
            with patch.object(self.source, 'read_edge_events', wraps=self.source.read_edge_events) as read:
                r.turn()
                if count < 256:
                    r.turn()
                if count == 192:
                    self.assertEqual(r.deferred.remaining, 64)
                    r.turn()
                    self.assertIn('n=256', self.outcome('verified', 0))
                elif count == 193:
                    self.assertIn('budget', self.outcome('declined'))
                else:
                    self.assertIsNone(r.decoder)
                self.assertIsNone(r.deferred)
                self.assertEqual(r.lines[5], 193 if count == 193 else 256)
                self.assertTrue(all(c.kwargs == dict(max_events=64) for c in read.call_args_list))

    def test_minimum_in_any_batch(self):
        for index in range(6):
            for age in (4_999_999, 5_000_000, 5_000_001):
                with self.subTest(index=index, age=age):
                    r = self.setup_reader()
                    self.source.add([5])
                    read = self.source.read_edge_events

                    def timed(max_events):
                        edges = read(max_events)
                        if len(self.source.reads) == 5-index:
                            edges[0].timestamp_ns -= age
                        return edges
                    self.source.read_edge_events = timed
                    r.turn()
                    r.turn()
                    if r.deferred:
                        r.turn()
                    if age <= 5_000_000:
                        self.assertIn(f'age_us={age//1000}', self.outcome('verified', 0))
                    else:
                        self.outcome('failed' if index == 5 else 'declined')

    def test_yield_and_verification_expiry(self):
        for during in ('yield', 'snapshot'):
            r = self.setup_reader()
            self.exhaust(r)
            self.source.add([5])
            if during == 'yield':
                self.now += 5_000_001
            else:
                get = self.source.get_values

                def slow(pins):
                    self.now += 5_000_001
                    return get(pins)
                self.source.get_values = slow
            r.turn()
            self.assertIn('age', self.outcome('failed'))
            self.assertEqual(len(self.source.reads), int(during == 'yield'))

    def test_reversed_raced_level(self):
        for pin in (UP, 10, gpio.CONFIG, gpio.ROOMS[0]):
            r = self.setup_reader()
            get = self.source.get_values

            def transient(pins):
                values = get(pins)
                if len(self.source.reads) == 2:
                    values[pins.index(pin)].value = not REST[pin]
                return values
            self.source.get_values = transient
            r.turn()
            if r.deferred:
                r.turn()
                self.outcome('declined')
            self.assertIsNone(r.decoder)
            self.assertEqual(self.outputs, [('loss', None, 'pass limit')])

    def test_recheck_gates(self):
        for fault in ('rearm', 'pending', 'muted', 'live', 'unassigned', 'recovery', 'probe'):
            r = self.setup_reader()
            self.exhaust(r)
            if fault == 'rearm':
                r.rearm(r.room_ids)
            elif fault == 'pending':
                r.decoder.pending['button', UP] = self.now
            elif fault == 'muted':
                r.muted.add(27)
            elif fault == 'live':
                r.live.add(27)
            elif fault == 'unassigned':
                r.room_ids = ()
            elif fault == 'recovery':
                r.recovery.started = self.now
            else:
                r.recovery.probes[gpio.CUSTOM] = recovery.Probe(self.now, self.now)
            r.turn()
            self.outcome('failed')
            self.assertIsNone(r.decoder)

    def test_tail_failures(self):
        for fault in ('busy', 'race', 'gap', 'future', 'before fence', 'mismatch',
                      gpio.CONFIG, gpio.ROOMS[0], 27, UP, 22):
            with self.subTest(fault=fault):
                r = self.setup_reader()
                self.exhaust(r)
                self.source.add([fault, fault] if isinstance(fault, int) else [5], fault)
                if fault == 'gap':
                    self.source.seq[5] += 1
                if fault == 'mismatch':
                    self.source.levels[UP] = True
                if fault in ('future', 'before fence'):
                    read = self.source.read_edge_events

                    def invalid(max_events):
                        batch = read(max_events)
                        batch[0].timestamp_ns = self.now+1 if fault == 'future' else r.fence-1
                        return batch
                    self.source.read_edge_events = invalid
                r.turn()
                self.outcome('failed')
                self.assertIsNone(r.deferred)
                self.assertEqual(len(r.recovery.losses), 1)
                self.assertEqual(len(self.outputs), 1)

    def test_source_error(self):
        r = self.setup_reader()
        self.exhaust(r)
        with patch.object(self.source, 'get_values', side_effect=OSError):
            with self.assertRaises(OSError):
                r.turn()
        self.outcome('failed', 0)
        self.assertIsNone(r.deferred)

    def test_pressure(self):
        r = self.setup_reader(5, [])
        for i in range(16):
            self.log.reset_mock()
            for size, reason in VOLUME_A:
                self.source.add([5]*size, reason)
            self.source.add([5])
            self.exhaust(r)
            if i == 15:
                with self.assertRaisesRegex(gpio.SourceError, 'persistent drain pressure'):
                    r.turn()
                self.outcome('failed')
            else:
                r.turn()
                self.outcome('verified', 0)
            self.assertEqual(len(r.recovery.pressure), i+1)

    async def test_cancel_on_second_yield(self):
        source = Pattern(5, VOLUME_A)
        source.add([5])
        source.fd, writer = os.pipe()
        def attach(reader, wake):
            reader.recovery = recovery.Recovery()
            reader.seed(REST.copy(), self.now - 100_000_000)
            reader.sample(REST.copy(), set(), self.now)
            self.reader = reader
        try:
            task = asyncio.create_task(gpio.listen(self.fail, lambda levels: None,
                                                   lambda: nullcontext(source), attach=attach))
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertIsNotNone(self.reader.deferred.started)
            self.assertEqual(source.reads, [[5]])
            self.log.assert_not_called()
        finally:
            os.close(source.fd)
            os.close(writer)
