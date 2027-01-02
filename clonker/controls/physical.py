# The Clonker 20000
# clonker/controls/physical.py
# Clonker Designed by David Jacobson

"""Bind verified GPIO input to the currently published application graph.

All callbacks run synchronously on the application loop. Only outstanding
navigation edges retain a graph owner. Release bypasses command admission.
"""

import asyncio

from clonker.actions import AdmissionClosed
from . import Controls, gpio, pins
from .recovery import Recovery
from .encoders import CUSTOM, VOLUME

GESTURES = {
    pins.UP_BUTTON_PIN: "nav-up", pins.DOWN_BUTTON_PIN: "nav-down",
    pins.LEFT_BUTTON_PIN: "nav-left", pins.RIGHT_BUTTON_PIN: "nav-right",
    pins.SKIP_BACK_BUTTON_PIN: "skip-back", pins.SKIP_FORWARD_BUTTON_PIN: "skip-forward",
}
PUSHES = {
    pins.SELECT_BUTTON_PIN: "select", pins.BACK_BUTTON_PIN: "back",
    pins.HOME_BUTTON_PIN: "home", pins.PLAY_PAUSE_BUTTON_PIN: "play-pause",
    pins.POWER_TOGGLE_PIN: "power-toggle", pins.VOLUME_ENCODER_BUTTON_PIN: "mute-toggle",
}
SHIFT_TARGETS = {pins.POWER_TOGGLE_PIN: "Pwr", pins.VOLUME_ENCODER_BUTTON_PIN: "Mute"}


class Physical:
    def __init__(self, requests, opener):
        self.requests = requests
        self.opener = opener
        self.recovery = Recovery()
        self.reader = self.task = None
        self.owners = {}
        # None until a fresh normalized press. False keeps Shift but consumes Run.
        self.pending_run = None
        self.clear_selection()
        self.config = False
        self.interlocked = False
        self.handshakes = 0
        self.pending_handshake = self.inhibited = False
        self.output = requests.feedback

    def start(self):
        self.task = asyncio.create_task(self.listen())

    def attach(self, reader, wake):
        self.reader = reader
        self.wake = wake
        reader.position = self.position
        reader.recovery = self.recovery

    def open_request(self):
        try:
            return self.opener()
        except (RuntimeError, OSError, ImportError) as error:
            raise gpio.SourceError(f"open {type(error).__name__}") from error

    async def listen(self):
        try:
            while True:
                try:
                    await gpio.listen(self.emit, self.initial, self.open_request, attach=self.attach,
                                      room_ids=self.requests.active.candidate.config.rooms)
                except (gpio.SourceError, OSError) as error:
                    self.reader = None
                    self.loss()
                    # Only SourceError carries our own bounded descriptions.
                    cause = (str(error) if isinstance(error, gpio.SourceError)
                             else f"request {type(error).__name__} errno={error.errno}")
                    if self.requests.deadline is not None or asyncio.current_task().cancelling():
                        raise asyncio.CancelledError
                    await asyncio.sleep(self.recovery.retry(gpio.clock(), cause))
        except Exception:
            self.requests._fatal()
            raise
        finally:
            self.reader = None
            self.loss()

    def clear_selection(self):
        self.snapshot = False
        self.unassigned = False
        self.room = None

    def initial(self, levels):
        self.pending_run = None
        # Raw levels never establish a target.
        self.clear_selection()

    def position(self, number):
        try:
            self.select(number)
            if self.pending_handshake:
                self.pending_handshake = False
                if self.config and number == 3 and self.requests.poweroff:
                    self.requests.poweroff.request()
                elif self.requests.poweroff is None:
                    self.output.handshake()
        except (OSError, ImportError, gpio.SourceError) as error:
            raise RuntimeError("Application selection failed") from error

    def select(self, number):
        self.pending_run = None
        self.clear_selection()
        r = self.requests
        if not r.accepting:
            return
        self.inhibited = False
        if number is not None:
            key = f"room-{number}"
            if key in r.active.candidate.config.rooms:
                r.control(Controls.select, key)
                self.room = key
                return
        self.unassigned = number is not None
        self.output.position("Unassigned" if number else "No room")

    def release(self, pin):
        # Room selection may have changed during the hold. Only the
        # controls that took the press can stop the original action.
        owner = self.owners.pop(pin, None)
        if owner:
            controls, action = owner
            controls.release(action)

    def pause(self):
        self.pending_run = None
        self.clear_selection()
        for pin in tuple(self.owners):
            self.release(pin)

    def rearm(self):
        self.pause()
        if not self.inhibited:
            self.output.message("Checking room")
        if self.reader:
            self.reader.rearm(self.requests.active.candidate.config.rooms)
            self.wake()

    def loss(self):
        self.pending_handshake = False
        if not self.inhibited and self.requests.deadline is None:
            self.output.message("Inputs paused")
            self.inhibited = True
        self.config = False
        self.output.mode = "RUN"
        self.interlocked = True
        if self.requests.desired != "run":
            self.requests._mode("run")
        self.pause()

    def emit(self, kind, pin, value):
        # A callback failure must never be mistaken for a broken request.
        try:
            self.handle(kind, pin, value)
        except (OSError, ImportError, gpio.SourceError) as error:
            raise RuntimeError("Application input callback failed") from error

    def handle(self, kind, pin, value):
        r = self.requests
        if kind in ("cancel", "interlock", "quarantine", "config", "run"):
            self.pending_run = None

        if kind == "loss":
            self.loss()
        elif kind == "interlock":
            self.interlocked = True
        elif kind == "release" and pin == pins.ACTION_ENCODER_BUTTON_PIN:
            run = self.pending_run
            self.pending_run = None
            if run:
                self.admit(kind, pin, value)
        elif kind in ("release", "cancel"):
            if self.pending_run is not None:
                self.pending_run = False
            self.release(pin)
        elif kind in ("config", "run"):
            self.pending_handshake = False
            self.config = kind == "config"
            r._mode(kind)
            self.output.mode = kind.upper()
            self.output.message(self.output.mode)
        elif kind == "handshake":
            self.handshakes += 1
            # Selectors emits this inside advance, before verified position.
            self.pending_handshake = True
        elif kind in ("quarantine", "rejoined"):
            name = {CUSTOM: "Custom", VOLUME: "Volume"}.get(value)
            if not name:
                name = GESTURES.get(pin) or PUSHES.get(pin) or "Action press"
            self.output.message(name + (" paused" if kind == "quarantine" else " ready"))
        elif kind in ("press", "volume", "scroll"):
            self.admit(kind, pin, value)

    def admit(self, kind, pin, value):
        r = self.requests
        if not r.accepting or self.config or r.actual != "run" or r.desired != "run":
            return
        if kind == "scroll" and self.unassigned:
            self.scroll(value)
        elif self.room:
            try:
                self.command(kind, pin, value)
            except AdmissionClosed:
                self.output.message("Unavailable", r.active.dispatcher.room.name)
            except OverflowError:
                # Dispatcher already recorded rejection. Never retry movement.
                pass

    def command(self, kind, pin, value):
        r = self.requests
        if kind == "press" and pin == pins.ACTION_ENCODER_BUTTON_PIN:
            self.pending_run = not self.snapshot
            return
        if self.pending_run is not None:
            self.pending_run = False
            if kind == "press" and pin in SHIFT_TARGETS:
                # Shift corrects the next predicted toggle locally. Consume Run
                # even if correction is unavailable so release stays silent.
                direction = r.control(Controls.correct_toggle, PUSHES[pin])
                label = SHIFT_TARGETS[pin]
                text = (f"{label} unavailable" if direction is None
                        else f"Next {label}: {'ON' if direction else 'OFF'}")
                self.output.message(text, r.active.dispatcher.room.name)
                return

        if kind == "volume":
            r.control(Controls.volume, value)
        elif kind == "scroll":
            self.scroll(value)
        elif pin in GESTURES:
            # press latches before attempting admission, even on overflow.
            action = GESTURES[pin]
            self.owners[pin] = (r.active.controls, action)
            r.control(Controls.press, action)
        elif kind == "release":
            dispatcher = r.active.dispatcher
            selected = dispatcher.scroll()
            if not self.interlocked and not (selected and selected.id in dispatcher.room.actions):
                r.control(Controls.run_selected)
            else:
                self.output.message("Scroll first" if self.interlocked else "Invalid action",
                                    dispatcher.room.name)
        else:
            r.control(Controls.activate, PUSHES[pin])

    def scroll(self, step):
        """Insert one local slot between last and first, leaving recipe memory intact."""
        r = self.requests
        dispatcher = r.active.dispatcher
        actions = dispatcher.room.custom_actions if self.room else ()
        if actions:
            current = dispatcher.scroll()
            boundary = actions[-1 if step > 0 else 0]
            if self.snapshot or current is not boundary:
                # Reversing out returns to the same boundary recipe.
                delta = 0 if self.snapshot and current is not boundary else step
                self.snapshot = False
                r.control(Controls.scroll, delta)
                self.interlocked = False
                return

        self.snapshot = not self.snapshot
        if self.snapshot:
            self.output.snapshot()
        else:
            self.output.message("No customs", dispatcher.room.name if self.room else "Unassigned")
