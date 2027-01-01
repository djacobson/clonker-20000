# The Clonker 20000
# clonker/controls/__init__.py
# Clonker Designed by David Jacobson

"""Synchronous normalized controls on the Dispatcher's event loop.

Sources supply stable room IDs, discrete movement and single activations.
Press and release are normalized edges. Controls schedules promotion.
Selection, tickets and predictions belong to Dispatcher. Separate
feedback(operation, result) reports command outcomes, never verified equipment state.
"""

import asyncio
from dataclasses import dataclass

from clonker.device_config import Room
from clonker.system import diagnostic_catalog as events, diagnostics


@dataclass
class _Gesture:
    room: Room
    target: object
    tap: object
    due: float
    timer: asyncio.Handle | None = None
    deferred: bool = False
    down: object = None


class Controls:
    """Optional short observer receives (phase, room, subject, ticket).

    For room and selection, subject is the selected CustomAction or None.
    Other phases carry an action ID or None for an empty recipe press.
    Only admission carries a ticket. Observe without driving further
    input from the callback.
    """

    def __init__(self, dispatcher, feedback=None):
        self._dispatcher = dispatcher
        self._feedback = feedback
        self._pressed = set()
        self._gestures = {}
        self._releasing = {}

    def status(self):
        return dict(pressed=len(self._pressed), gestures=len(self._gestures),
                    releasing=len(self._releasing),
                    room=self._dispatcher.room_id(self._dispatcher.room))

    def _show(self, phase, subject, ticket=None, room=None, *, gesture=None):
        # Admission and rejection already belong to Dispatcher.
        if phase in ("room", "selection", "released", "movement", "deferred"):
            captured = gesture.room if gesture else room or self._dispatcher.room
            parent = gesture.tap.invocation if gesture else None
            diagnostics.emit(events.CONTROL_INPUT, phase, self._dispatcher.room_id(captured),
                             getattr(subject, "id", subject), parent)
        if self._feedback is not None:
            try:
                self._feedback(phase, room or self._dispatcher.room, subject, ticket)
            except Exception as error:
                asyncio.get_running_loop().call_exception_handler(
                    dict(message="Control feedback failed", exception=error))

    def select(self, room_id):
        room = self._dispatcher.select(room_id)
        self._show("room", self._dispatcher.scroll())
        return room

    def scroll(self, delta):
        if type(delta) is not int:
            raise ValueError("Expected signed detent count")
        selected = self._dispatcher.scroll(delta)
        self._show("selection", selected)
        return selected

    def volume(self, step):
        """One event per detent preserves admission time and overload boundaries."""
        if type(step) is not int or step not in (-1, 1):
            raise ValueError("Expected one volume detent (+1 or -1)")
        return self.activate("volume-up" if step > 0 else "volume-down")

    def correct_toggle(self, action_id):
        """Return the new next direction, or None for an unavailable toggle."""
        return self._dispatcher.correct_toggle(action_id)

    def activate(self, action_id):
        """Single Fundamental activation. Propagate queue rejection to the source."""
        if action_id not in self._dispatcher.room.actions:
            self._dispatcher.skipped(None, "unknown")
            raise ValueError("Unknown Fundamental Action")
        if action_id in ("volume-up", "volume-down"):
            self._show("movement", action_id)
        return self._submit(action_id)

    def press(self, action_id):
        """Attempt the tap now. Ignore repeated edges until physical release."""
        room = self._dispatcher.room
        if action_id not in room.actions:
            self._dispatcher.skipped(None, "unknown")
            raise ValueError("Unknown Fundamental Action")
        if action_id in self._pressed:
            return None
        self._pressed.add(action_id)
        previous = self._releasing.get(action_id)
        if previous and previous.target.owns_button(previous.down):
            self._dispatcher.skipped(action_id, "blocked")
            self._show("blocked", action_id)
            return None

        self._releasing.pop(action_id, None)
        due = asyncio.get_running_loop().time() + .250
        ticket = self.activate(action_id)
        if ticket is not None:
            target = self._dispatcher.button_target(self, room.actions[action_id])
            if target is not None:
                self._gestures[action_id] = _Gesture(room, target, ticket, due)
        return ticket

    def release(self, action_id):
        """End local demand. An observed release never generates a tap."""
        if action_id not in self._pressed:
            return
        self._pressed.remove(action_id)
        gesture = self._gestures.pop(action_id, None)
        if gesture:
            self._stop(action_id, gesture)
        self._show("released", action_id, gesture=gesture)

    def _stop(self, name, gesture):
        if gesture.timer:
            gesture.timer.cancel()
        if gesture.down is not None:
            if gesture.target.release_button(gesture.down):
                self._releasing[name] = gesture
            else:
                # No down record yet. Cancel queued or waiting dispatch.
                self._dispatcher.cancel(lambda op: op.ticket is gesture.down)

    def cancel_gestures(self):
        """Dispatcher cancels all queued work and signals every owner."""
        for name, gesture in self._gestures.items():
            if gesture.timer:
                gesture.timer.cancel()
            if gesture.down and gesture.target.owns_button(gesture.down):
                self._releasing[name] = gesture
        self._gestures.clear()
        # Keep edge latches until actual release.

    def retired(self, ticket, completed):
        """Dispatcher retirement supplies tap evidence and capacity wakeups."""
        if not self._gestures:
            return
        loop = asyncio.get_running_loop()
        for name, gesture in tuple(self._gestures.items()):
            if ticket is gesture.tap:
                if completed:
                    gesture.timer = loop.call_at(gesture.due, self._eligible, name, gesture)
                else:
                    del self._gestures[name]
            elif ticket is gesture.down and not completed:
                del self._gestures[name]
                if gesture.target.release_button(ticket):
                    self._releasing[name] = gesture
            elif gesture.deferred:
                self._eligible(name, gesture)

    def _eligible(self, name, gesture):
        if self._gestures.get(name) is not gesture:
            return
        # Let releases in this turn run first, including after a late wake.
        gesture.deferred = False
        gesture.timer = asyncio.get_running_loop().call_soon(self._promote, name, gesture)

    def _promote(self, name, gesture):
        if self._gestures.get(name) is not gesture:
            return
        loop = asyncio.get_running_loop()
        if loop.time() < gesture.due:
            gesture.timer = loop.call_at(gesture.due, self._eligible, name, gesture)
            return
        gesture.timer = None
        try:
            gesture.down = self._dispatcher.promote(gesture.room, name, gesture.tap)
        except OverflowError:
            gesture.deferred = True
            self._show("deferred", name, room=gesture.room, gesture=gesture)
        else:
            self._show("admitted", name, gesture.down, gesture.room)

    def run_selected(self):
        selected = self._dispatcher.scroll()
        if selected is None or not selected.configured:
            self._dispatcher.skipped(selected.id if selected else None, "noop")
            self._show("noop", selected.id if selected else None)
            return None
        return self._submit(selected.id, "selected")

    def _submit(self, action_id, source="controls"):
        try:
            ticket = self._dispatcher.submit(action_id, source=source)
        except OverflowError:
            self._show("full", action_id)
            raise
        self._show("noop" if ticket is None else "admitted", action_id, ticket)
        return ticket
