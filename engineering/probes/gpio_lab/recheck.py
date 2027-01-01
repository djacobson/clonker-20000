"""One lab-only verification after an actual production pass-limit veto."""

from time import monotonic_ns

from clonker.controls import gpio
from . import UP

MAX_AGE_NS = 5_000_000


class Rejected(Exception):
    """Abort before advancing any decoder deadline."""


class Recheck:
    def __init__(self, trace):
        self.trace = trace
        self.reader = r = trace.reader
        self.invalidate, self.sample = r.invalidate, r.sample
        r.invalidate, r.sample = self.veto, self.commit
        self.started = None
        self.verified = False
        self.result = 'not exercised'

    def turn(self):
        r = self.reader
        if r.deferred is None:
            self.oldest = self.trace.start
            self.count = 0
        try:
            return self.trace.original()
        except Rejected as error:
            self.invalidate(str(error))
            return str(error)

    def batch(self, edges):
        self.count += len(edges)
        for edge in edges:
            self.oldest = min(self.oldest, edge.timestamp_ns)

    def eligible(self):
        r = self.reader
        return (r.decoder and r.eligible() and not r.reset_inputs
                and not r.recovery.probes and not r.live and not r.muted
                and not r.decoder.pending)

    def veto(self, reason):
        r = self.reader
        if (not self.trace.loss and self.started is None
                and reason == 'pass limit' and self.trace.resume):
            e = r.evidence
            self.result = f'baseline exhausted ({e.drain}), declined'
            pair = next((p for _, p in gpio.PAIRS if e.touched in
                         (1 << p[0], 1 << p[1])), None)
            now = monotonic_ns()
            if (pair and self.eligible() and not e.first and not e.discontinuities
                    and e.drain in ('queue still ready', 'snapshot race')
                    and self.count + gpio.BATCH <= gpio.PASSES * gpio.BATCH
                    and now - self.oldest <= MAX_AGE_NS):
                self.started = now
                self.pair = pair
                self.result = f'baseline exhausted ({e.drain}), recheck pending'
                # listen yields once. A nonempty deferred slot gives Reader
                # exactly one pass and retains predictions across the yield.
                r.deferred = gpio.Deferred({pin for pin in pair if e.touched & (1 << pin)},
                                           e.drain, gpio.PASSES * gpio.BATCH - self.count,
                                           self.oldest, set())
                return
        if self.started is not None and self.reader.decoder:
            self.result = f'baseline exhausted, global fallback ({reason})'
        self.invalidate(reason)

    def commit(self, levels, touched, now):
        if self.started is not None and not self.trace.loss:
            age = now - self.oldest
            self.age = age
            if (not self.eligible() or age > MAX_AGE_NS
                    or not touched <= {*self.pair, UP}):
                self.result = 'baseline exhausted, global fallback (age or scope)'
                raise Rejected('recheck age or scope')
            # Reader has checked sequence, timestamps, queue and predictions.
            # No detent may bridge the uncertain interval.
            a, b = self.pair
            enc = self.reader.decoder.encoders[self.pair]
            enc.state, enc.travel = (levels[a] << 1) | levels[b], 0
            self.result = (f'baseline exhausted, verified {self.pair} reset '
                           f'after {(now - self.started)/1e6:.3f} ms, '
                           f'oldest {age/1e6:.3f} ms, {self.count} events')
            self.verified = True
            self.reader.invalidate, self.reader.sample = self.invalidate, self.sample
        self.sample(levels, touched, now)
        if self.verified:
            self.completed = monotonic_ns()
            print('VERIFIED — stop turning, tap Up once or Ctrl-C.')
