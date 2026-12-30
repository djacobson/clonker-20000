# The Clonker 20000
# clonker/controls/encoders.py
# Clonker Designed by David Jacobson

"""Decode both rotary phase pairs directly. Pushes belong to buttons."""

from . import pins

VOLUME = (pins.VOLUME_ENCODER_A_PIN, pins.VOLUME_ENCODER_B_PIN)
CUSTOM = (pins.ACTION_ENCODER_A_PIN, pins.ACTION_ENCODER_B_PIN)

CLOCKWISE = (0, 1, 3, 2)
TRANSITIONS_PER_DETENT = 4


class Encoder:
    """A is the high bit. Inverting both phases preserves direction."""

    def __init__(self, state):
        self.state = state
        self.travel = 0

    def sample(self, state):
        delta = (CLOCKWISE.index(state) - CLOCKWISE.index(self.state)) % 4
        self.state = state
        if delta == 2:
            self.travel = 0
        elif delta:
            self.travel += 1 if delta == 1 else -1
        if abs(self.travel) == TRANSITIONS_PER_DETENT:
            step = self.travel // TRANSITIONS_PER_DETENT
            self.travel = 0
            return step
        return 0
