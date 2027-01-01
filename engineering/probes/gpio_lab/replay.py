"""Run scripted Twitch inputs through the real listener without opening GPIO."""

import asyncio
from contextlib import nullcontext, redirect_stdout
from io import StringIO
import os
import platform
import unittest

from clonker.controls import gpio
from ..test_twitch import CUSTOM_B, VOLUME_A, Pattern, RecheckTests
from .recheck import MAX_AGE_NS
from .twitch import Trace, capture


class Replay(Trace):
    def __init__(self, pin, batches, experiment):
        super().__init__(experiment)
        self.pin = pin
        self.batches = batches
        self.initial = None

    def attach(self, reader, wake):
        super().attach(reader, wake)
        self.wake = wake

    def observe(self, status, pin):
        if status == 'enabled' and self.initial is None:
            self.initial = self.reader.decoder
            for count, reason in self.batches:
                self.source.add([self.pin] * count, reason)
            self.source.add([self.pin])  # identical quiet tail in both arms
            self.wake()

    def turn(self):
        result = super().turn()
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
        assert rows[i + 1][1] and evidence is not None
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
        if self.loss:
            assert outputs == [('loss', None, 'pass limit')]
            assert self.restored and r.decoder is not self.initial
            print(f'global loss attempt={(self.loss-start)/1e6:.3f} '
                  f'loss-to-RUN={(self.restored-self.loss)/1e6:.3f} ms '
                  f'events={n}+1 recovery, reseeded')
            if self.check:
                raise AssertionError(self.check.result)
        else:
            c = self.check
            assert len(rows) == i + 3 and rows[-1][1]
            assert c and c.started and c.verified and not outputs
            assert r.decoder is self.initial and c.count == n + 1
            assert c.age <= MAX_AGE_NS
            print(f'verified attempt={(c.started-start)/1e6:.3f} '
                  f'yield+check={(c.completed-c.started)/1e6:.3f} '
                  f'total={(c.completed-start)/1e6:.3f} ms '
                  f'age={c.age/1e6:.3f}/5 ms events={c.count}/256 pair reset, no loss')


async def run():
    print(platform.node(), platform.machine(), platform.release(), platform.python_version())
    print('Simulated GPIO, real monotonic ms. Four passes + continuation.')
    failures = 0
    for pin, batches in ((5, VOLUME_A), (22, CUSTOM_B)):
        for trial in range(1, 4):
            for experiment in (False, True):
                print(f'BCM {pin} #{trial}', 'recheck' if experiment else 'baseline', end=' ')
                trace = Replay(pin, batches, experiment)
                source = Pattern(pin, [])
                # listen registers a real fd. Only wake() triggers scripted work.
                source.fd, writer = os.pipe()
                try:
                    with redirect_stdout(StringIO()):
                        await asyncio.wait_for(capture(trace, lambda: nullcontext(source)), 2)
                    trace.report()
                except (AssertionError, StopIteration, TimeoutError) as error:
                    failures += 1
                    print('UNEXPECTED', repr(error))
                    trace.show()
                finally:
                    os.close(source.fd)
                    os.close(writer)
    print('Untimed controls (mock clocks): busy/race, gap, mismatch, CONFIG, '
          'room, push, live gesture, age, budget and decoder checks', flush=True)
    return failures


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required. Run without -O.')
    failures = asyncio.run(run())
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RecheckTests)
    ok = unittest.TextTestRunner().run(suite).wasSuccessful()
    if failures or not ok:
        raise SystemExit('UNEXPECTED replay or control result. Review log.')
    print('PASS — both baseline failures and both rescues exercised 3/3. Controls passed.')
