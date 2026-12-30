# The Clonker 20000
# clonker/controls/decode.py
# Clonker Designed by David Jacobson

"""Coordinate synchronous decoding on one monotonic nanosecond timeline.

emit(kind, BCM, value) carries stable edges and detents. Custom scroll
is local selection. Physical hold observations use a separate opt-in sink.
"""

from .buttons import BUTTONS, Buttons
from .encoders import CUSTOM, VOLUME, Encoder
from .selectors import CONFIG, ROOMS, Selectors

INPUTS = (*BUTTONS, *VOLUME, *CUSTOM, *ROOMS, CONFIG)


class Decoder:
    def __init__(self, levels, now, emit, *, observe_hold=None):
        self.emit = emit
        self.levels = levels.copy()
        self.pending = {}
        self.buttons = Buttons(levels, emit, observe_hold)
        self.selectors = Selectors(levels, emit, now, self.pending)
        self.encoders = {pair: Encoder(self.ab(pair)) for pair in (VOLUME, CUSTOM)}

    def ab(self, pair):
        a, b = pair
        return self.levels[a] << 1 | self.levels[b]

    @property
    def deadline(self):
        return min(self.pending.values(), default=None)

    def edge(self, pin, active, now):
        self.advance(now)
        if self.levels[pin] == active:
            return
        self.levels[pin] = active
        if pin in BUTTONS:
            self.buttons.edge(pin, active, now, self.pending)
        elif pin == CONFIG or pin in ROOMS:
            self.selectors.edge(pin, active, now, self.pending)
        else:
            pair = VOLUME if pin in VOLUME else CUSTOM
            step = self.encoders[pair].sample(self.ab(pair))
            if step:
                self.emit("volume" if pair == VOLUME else "scroll", pin, step)

    def advance(self, now):
        # Reconstruct stable intervals even across delayed batches. At a tie
        # invalidate a released key before considering monitor feedback.
        while self.pending:
            due = self.deadline
            if due > now:
                return
            key = min(self.pending, key=lambda k: (self.pending[k], k[0] == "hold"))
            kind, pin = key
            del self.pending[key]
            if kind == "button":
                self.buttons.commit(pin, self.levels[pin], due, self.pending)
            elif kind == "hold":
                self.buttons.observe_hold(pin)
            else:
                self.selectors.commit(kind, self.levels, due)
