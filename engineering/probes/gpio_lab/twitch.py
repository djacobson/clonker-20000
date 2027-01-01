"""Capture one production GPIO interruption without starting the application."""

import argparse
import asyncio
from collections import Counter, deque
from contextlib import suppress
from time import monotonic_ns

from clonker.controls import gpio
from clonker.controls.recovery import Recovery
from . import NAMES, UP
from .recheck import Recheck


class Trace:
    """Tap the reader's existing calls. Never probe readiness independently."""

    def __init__(self, recheck=False):
        self.experiment = recheck
        self.check = None
        self.last_edge = {}
        self.repeats = Counter()
        self.shortest = {}
        self.before = deque(maxlen=12)
        self.after = deque(maxlen=8)
        self.counts = Counter()
        self.passes = Counter()
        self.stop = asyncio.Event()
        self.loss = self.restored = None
        self.gaps = Counter()

    def attach(self, reader, wake):
        self.reader = reader
        self.source = reader.request
        reader.request = self
        reader.recovery = Recovery()
        self.original = reader.turn
        reader.turn = self.turn
        if self.experiment:
            # The historical experiment owns its own extra pass.
            reader.defer_rotary = lambda work: False
            self.check = Recheck(self)

    def turn(self):
        r = self.reader
        history = self.after if self.loss or (self.check and self.check.verified) else self.before
        self.rows = []
        self.resume = r.deferred is not None
        self.start = monotonic_ns()
        self.previous = r.lines.copy()
        self.attempts = 0
        self.phase = 'start'
        try:
            return self.check.turn() if self.check else self.original()
        finally:
            for kind, data in self.rows:
                if kind == "read":
                    for edge in data:
                        pin = edge.line_offset
                        self.counts[pin] += 1
                        last = self.last_edge.get(pin)
                        expected = (last.line_seqno + 1) % 2**32 if last else 1
                        if edge.line_seqno != expected:
                            self.gaps[pin] += 1
                        elif last and edge.event_type == last.event_type:
                            delta = edge.timestamp_ns - last.timestamp_ns
                            self.repeats[pin] += 1
                            self.shortest[pin] = min(delta, self.shortest.get(pin, delta))
                        self.last_edge[pin] = edge
            self.passes[self.resume, self.attempts] += 1
            d = r.decoder
            travel = tuple(e.travel for e in d.encoders.values()) if d else None
            history.append((self.start, self.resume, self.previous, self.rows,
                            bool(r.deferred), travel, r.evidence))
            if self.loss and not self.restored and d and r.eligible():
                self.restored = monotonic_ns()
                self.stop.set()

    def wait_edge_events(self, timeout):
        ready = self.source.wait_edge_events(timeout)
        if self.phase == 'start':
            self.attempts += 1
        elif ready:
            self.rows.append(('retry', self.phase))
        self.phase = 'start'
        return ready

    def read_edge_events(self, max_events):
        edges = self.source.read_edge_events(max_events=max_events)
        self.phase = 'queue still ready'
        self.rows.append(('read', edges))
        if self.check:
            self.check.batch(edges)
        return edges

    def get_values(self, pins):
        values = self.source.get_values(pins)
        self.phase = 'snapshot race'
        predicted = self.reader.predicted.copy() if self.reader.decoder else {}
        self.rows.append(('sample', (values, predicted)))
        return values

    def emit(self, kind, pin, value):
        self.rows.append(('output', (kind, pin, value)))
        if (kind == 'release' and pin == UP and self.check and self.check.verified
                and not self.loss):
            self.stop.set()
        if kind == 'loss' and not self.loss:
            self.loss = monotonic_ns()
            self.rows.append(("loss ns", self.loss))
            print(f'STOP moving — all inputs inhibited ({value}). Watching recovery.')
            asyncio.get_running_loop().call_later(1, self.stop.set)

    def observe(self, status, pin):
        self.rows.append(('gate', (status, pin)))
        if status == 'enabled' and not self.loss:
            print('GO — Ctrl-C finishes early.')

    def show(self):
        if self.check:
            print('STOP —', self.check.result)
        print('same direction consecutive BCM counts', dict(self.repeats),
              'minimum signed ns', self.shortest)
        print('passes (continuation, count)', dict(self.passes))
        print('line sequence discontinuities', dict(self.gaps))
        print('edge totals', {NAMES[p]: n for p, n in self.counts.items()})
        if self.loss:
            print('RUN restored ms', (self.restored - self.loss) / 1e6
                  if self.restored else 'unverified')
        print('monotonic ns | snapshot active BCM | travel Volume, Custom')
        for start, resume, previous, rows, deferred, travel, evidence in (
                *self.before, *self.after):
            print(start, 'continuation' if resume else 'turn')
            for kind, data in rows:
                if kind == 'read':
                    print(' read', len(data), dict(Counter(e.line_offset for e in data)))
                    for i, edge in enumerate(data):
                        pin = edge.line_offset
                        gap = edge.line_seqno != (previous[pin] + 1) % 2**32
                        if i < 6 or gap or i == len(data) - 1:
                            print(' ', edge.timestamp_ns, pin, NAMES[pin], edge.event_type.name,
                                  edge.line_seqno, edge.global_seqno,
                                  f'GAP after {previous[pin]}' if gap else '')
                        previous[pin] = edge.line_seqno
                elif kind == 'sample':
                    levels = dict(zip(gpio.INPUTS, (bool(v.value) for v in data[0])))
                    print(' active', [p for p, v in levels.items() if v],
                          'diff', [p for p in data[1] if data[1][p] != levels[p]])
                else:
                    print('', kind, data)
            print(' deferred' if deferred else ' end', travel, evidence or '')


async def capture(trace, opener=gpio.acquire):
    task = asyncio.create_task(gpio.listen(
        trace.emit, lambda levels: None, opener=opener, attach=trace.attach, observe=trace.observe))
    done = asyncio.create_task(trace.stop.wait())
    try:
        await asyncio.wait((task, done), return_when=asyncio.FIRST_COMPLETED)
    finally:
        done.cancel()
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--recheck', action='store_true',
                       help='Try one bounded rotary recheck at baseline exhaustion')
    modes.add_argument('--passes', type=int, choices=(4, 5), default=gpio.PASSES)
    args = parser.parse_args()
    gpio.PASSES = args.passes
    print('Recheck', args.recheck, 'passes', gpio.PASSES, 'batch', gpio.BATCH, 'BCM', NAMES)
    trace = Trace(args.recheck)
    try:
        asyncio.run(capture(trace))
    except KeyboardInterrupt:
        pass
    finally:
        trace.show()
