# The Clonker 20000
# clonker/controls/decode.py
# Clonker Designed by David Jacobson

"""Replay ordered active-low logical levels on a monotonic nanosecond clock.

emit(kind, BCM, value) is synchronous. A hold marks duration only. Application
Controls retains tap admission and native promotion ownership. Custom detents
are local selection deltas, independent of the Run push.
"""

from . import pins
from .selectors import CONFIG, ROOMS, STABLE_NS, Selectors, unique_room

NAV = {
    pins.UP_BUTTON_PIN: "Up", pins.DOWN_BUTTON_PIN: "Down",
    pins.LEFT_BUTTON_PIN: "Left", pins.RIGHT_BUTTON_PIN: "Right",
    pins.SKIP_BACK_BUTTON_PIN: "Skip Back", pins.SKIP_FORWARD_BUTTON_PIN: "Skip Forward",
}
BUTTONS = {
    **NAV,
    pins.SELECT_BUTTON_PIN: "OK", pins.BACK_BUTTON_PIN: "Back",
    pins.HOME_BUTTON_PIN: "Home", pins.POWER_TOGGLE_PIN: "Power",
    pins.PLAY_PAUSE_BUTTON_PIN: "Play/Pause",
    pins.VOLUME_ENCODER_BUTTON_PIN: "Mute (Volume push)",
    pins.ACTION_ENCODER_BUTTON_PIN: "Run (Custom Action push)",
}
VOLUME = (pins.VOLUME_ENCODER_A_PIN, pins.VOLUME_ENCODER_B_PIN)
CUSTOM = (pins.ACTION_ENCODER_A_PIN, pins.ACTION_ENCODER_B_PIN)
INPUTS = (*BUTTONS, *VOLUME, *CUSTOM, *ROOMS, CONFIG)


class Encoder:
    """A is the high bit. Inverting both phases preserves direction."""

    def __init__(self, state):
        self.state = state
        self.travel = 0

    def sample(self, state):
        cycle = (0, 1, 3, 2)
        delta = (cycle.index(state) - cycle.index(self.state)) % 4
        self.state = state
        if delta == 2:
            self.travel = 0
        elif delta:
            self.travel += 1 if delta == 1 else -1
        if abs(self.travel) == 4:
            step = self.travel // 4
            self.travel = 0
            return step
        return 0


class Decoder:
    def __init__(self, levels, now, emit):
        self.emit = emit
        self.levels = levels.copy()
        self.buttons = {pin: levels[pin] for pin in BUTTONS}
        self.selectors = Selectors(levels, emit)
        self.encoders = {pair: Encoder(self.ab(pair)) for pair in (VOLUME, CUSTOM)}
        self.pending = {}
        if levels[CONFIG]:
            self.pending["config", CONFIG] = now + STABLE_NS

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
            key = ("button", pin)
            if active == self.buttons[pin]:
                self.pending.pop(key, None)
            else:
                delay = 10_000_000 if pin in NAV and not active else 30_000_000
                self.pending[key] = now + delay
        elif pin == CONFIG:
            if active:
                self.pending["config", pin] = now + STABLE_NS
            else:
                self.pending.pop(("config", pin), None)
                self.selectors.run()
        elif pin in ROOMS:
            self.pending["room", None] = now + STABLE_NS
        else:
            pair = VOLUME if pin in VOLUME else CUSTOM
            step = self.encoders[pair].sample(self.ab(pair))
            if step:
                self.emit("volume" if pair == VOLUME else "scroll", pin, step)

    def advance(self, now):
        # Reconstruct stable intervals even across delayed batches. At a tie
        # invalidate a released key before considering hold promotion.
        while self.pending:
            due = self.deadline
            if due > now:
                return
            key = min(self.pending, key=lambda k: (self.pending[k], k[0] == "hold"))
            kind, pin = key
            del self.pending[key]
            if kind == "room":
                self.selectors.select(unique_room(self.levels), due)
            elif kind == "config":
                self.selectors.enter_config()
            elif kind == "hold":
                self.emit("hold", pin, None)
            else:
                active = self.buttons[pin] = self.levels[pin]
                if active and pin in NAV:
                    self.pending["hold", pin] = due + 250_000_000
                elif not active:
                    self.pending.pop(("hold", pin), None)
                self.emit("press" if active else "release", pin, None)
