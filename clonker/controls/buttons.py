# The Clonker 20000
# clonker/controls/buttons.py
# Clonker Designed by David Jacobson

"""Debounce all physical pushes, including both knobs.

Optional hold observation measures time since a stable press. Only
application Controls can turn a successful tap into a native command.
"""

from . import pins

DEBOUNCE_NS = 30_000_000
NAV_RELEASE_NS = 10_000_000
MONITOR_HOLD_NS = 250_000_000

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


class Buttons:
    """Seed held buttons silently and wait for stable release before rearming."""

    def __init__(self, levels, emit, observe_hold):
        self.stable = {pin: levels[pin] for pin in BUTTONS}
        self.emit = emit
        self.observe_hold = observe_hold

    def edge(self, pin, active, now, pending):
        key = ("button", pin)
        if active == self.stable[pin]:
            pending.pop(key, None)
        else:
            delay = NAV_RELEASE_NS if pin in NAV and not active else DEBOUNCE_NS
            pending[key] = now + delay

    def commit(self, pin, active, due, pending):
        self.stable[pin] = active
        if not active:
            pending.pop(("hold", pin), None)
        elif self.observe_hold is not None and pin in NAV:
            pending["hold", pin] = due + MONITOR_HOLD_NS
        self.emit("press" if active else "release", pin, None)
