"""Run scripted Twitch inputs through the real listener without opening GPIO."""

import argparse
import asyncio
from contextlib import nullcontext, redirect_stdout
from io import StringIO
import os
import platform
from time import monotonic_ns
import unittest
from unittest.mock import patch

from clonker.controls import gpio
from ..test_twitch import CUSTOM_B, VOLUME_A, Pattern, RecheckTests
from .twitch import Trace, capture


class Replay(Trace):
    def __init__(self, pin, batches, mode):
        super().__init__(mode == 'experimental')
        self.mode = mode
        self.verified = None
        self.pin = pin
        self.batches = batches
        self.initial = None

    def attach(self, reader, wake):
        super().attach(reader, wake)
        self.wake = wake
        if self.mode == 'baseline' and hasattr(reader, 'defer_rotary'):
            raise AssertionError("Use the original production package for baseline")

    def outcome(self, scope, phase, evidence):
        if phase == "rotary verified":
            self.verified = scope, evidence
        gpio_report(scope, phase, evidence)

    def observe(self, status, pin):
        if status == 'enabled' and self.initial is None:
            self.initial = self.reader.decoder
            for count, reason in self.batches:
                self.source.add([self.pin] * count, reason)
            self.source.add([self.pin])  # identical quiet tail in both arms
            self.wake()

    def turn(self):
        result = super().turn()
        if self.mode == 'native':
            if self.reader.deferred:
                self.work = self.reader.deferred
            if self.verified:
                self.completed = monotonic_ns()
                self.stop.set()
        if self.check and self.check.verified:
            self.stop.set()
        return result

    def report(self):
        # The fifth pass must fail in both arms, even when the sixth succeeds.
        rows = list(self.before)
        i = next(i for i, row in enumerate(rows) if row[4])
        start = rows[i][0]
        evidence = rows[i + 1][-1]
        drain = 'queue still ready' if self.pin == 5 else 'snapshot race'
        assert rows[i + 1][1]
        if self.verified:
            assert self.work.reason == drain and self.work.touched == {self.pin}
        else:
            assert evidence is not None
            assert evidence.drain == drain and evidence.touched == 1 << self.pin
        retries = [v for row in rows[i:i+2] for k, v in row[3] if k == 'retry']
        assert retries == ['queue still ready' if b == 'busy' else 'snapshot race'
                           for _, b in self.batches]
        outputs = [v for row in (*rows, *self.after) for k, v in row[3] if k == 'output']
        r = self.reader
        assert r.decoder and r.eligible() and not r.live and not r.deferred
        assert not self.gaps and not self.source.reads and not self.source.polls
        assert r.decoder.levels == r.predicted == self.source.levels
        pair = gpio.VOLUME if self.pin == 5 else gpio.CUSTOM
        enc = r.decoder.encoders[pair]
        assert enc.state == r.decoder.ab(pair) and enc.travel == 0
        n = sum(size for size, _ in self.batches)
        assert self.counts.total() == n + 1 <= gpio.PASSES * gpio.BATCH == 256
        reads = [v for row in (*rows, *self.after) for k, v in row[3] if k == 'read']
        samples = sum(k == 'sample' for row in (*rows, *self.after) for k, _ in row[3])
        yields = sum(row[4] for row in rows)
        assert len(reads) == 6 and yields == (1 if self.loss else 2)
        print(f'reads={len(reads)} snapshots={samples} deferred-yields={yields}', end=' ')
        if self.loss:
            assert outputs == [('loss', None, 'pass limit')]
            assert self.restored and r.decoder is not self.initial
            print(f'global loss attempt={(self.loss-start)/1e6:.3f} '
                  f'loss-to-RUN={(self.restored-self.loss)/1e6:.3f} ms '
                  f'age-at-loss={(self.loss-reads[0][0].timestamp_ns)/1e6:.3f} ms '
                  f'events={n}+1 recovery, reseeded')
            assert self.mode == 'baseline'
        elif self.verified:
            assert self.check is None and self.work.pair == pair
            assert r.decoder is self.initial and len(rows) == i + 3
            assert outputs == ([('interlock', pair[0], None)] if pair == gpio.CUSTOM else [])
            scope, evidence = self.verified
            assert scope == ('Custom' if pair == gpio.CUSTOM else 'Volume')
            assert f'n={n+1} ' in evidence
            assert int(evidence.split('age_us=')[1].split()[0]) <= 5000
            print(f'verified attempt={(self.work.started-start)/1e6:.3f} '
                  f'yield+check={(self.completed-self.work.started)/1e6:.3f} '
                  f'total={(self.completed-start)/1e6:.3f} ms {evidence}')
        else:
            c = self.check
            assert len(rows) == i + 3 and rows[-1][1]
            assert c and c.started and c.verified and not outputs
            assert r.decoder is self.initial and c.count == n + 1
            assert c.age <= 5_000_000
            print(f'verified attempt={(c.started-start)/1e6:.3f} '
                  f'yield+check={(c.completed-c.started)/1e6:.3f} '
                  f'total={(c.completed-start)/1e6:.3f} ms '
                  f'age={c.age/1e6:.3f}/5 ms events={c.count}/256 pair reset, no loss')


gpio_report = gpio.report


async def run(mode):
    print(platform.node(), platform.machine(), platform.release(), platform.python_version())
    print('Simulated GPIO, real monotonic ms. Four passes + continuation.')
    failures = 0
    for pin, batches in ((5, VOLUME_A), (22, CUSTOM_B)):
        for trial in range(1, 4):
            print(f'BCM {pin} #{trial}', mode, end=' ')
            trace = Replay(pin, batches, mode)
            source = Pattern(pin, [])
            # listen registers a real fd. Only wake() triggers scripted work.
            source.fd, writer = os.pipe()
            try:
                with redirect_stdout(StringIO()), patch.object(gpio, "report", trace.outcome):
                    await asyncio.wait_for(capture(trace, lambda: nullcontext(source)), 2)
                trace.report()
            except (AssertionError, StopIteration, TimeoutError) as error:
                failures += 1
                print('UNEXPECTED', repr(error))
                trace.show()
            finally:
                os.close(source.fd)
                os.close(writer)
    return failures


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required. Run without -O.')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('native', 'baseline', 'experimental'), nargs='?',
                        default='native')
    mode = parser.parse_args().mode
    failures = asyncio.run(run(mode))
    if mode != 'baseline':
        from ..test_rotary_recovery import Rotary
        controls = Rotary if mode == 'native' else RecheckTests
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(controls)
        if not unittest.TextTestRunner().run(suite).wasSuccessful():
            failures += 1
    if failures:
        raise SystemExit('UNEXPECTED replay or control result. Review log.')
    print('PASS', mode, '3/3 per pin')
