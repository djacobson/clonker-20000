# The Clonker 20000
# clonker/controls/__init__.py
# Clonker Designed by David Jacobson

"""Synchronous normalized controls on the Dispatcher's event loop.

Sources supply stable room IDs, discrete movement and single activations.
No electrical edges, hold promotion or release support. Selection, tickets
and predictions belong to Dispatcher. Its separate feedback(operation,
result) reports command outcomes, never verified equipment state.
"""

import asyncio


class Controls:
    """Optional short observer receives (phase, room, subject, ticket).

    Subject is the selected CustomAction (possibly None) for selection,
    otherwise the action ID. Only admission carries a ticket. Observe
    without driving further input from the callback.
    """

    def __init__(self, dispatcher, feedback=None):
        self._dispatcher = dispatcher
        self._feedback = feedback

    def _show(self, phase, subject, ticket=None):
        if self._feedback is not None:
            try:
                self._feedback(phase, self._dispatcher.room, subject, ticket)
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

    def activate(self, action_id):
        """Single Fundamental activation. Propagate queue rejection to the source."""
        if action_id not in self._dispatcher.room.actions:
            raise ValueError("Unknown Fundamental Action")
        if action_id in ("volume-up", "volume-down"):
            self._show("movement", action_id)
        return self._submit(action_id)

    def run_selected(self):
        selected = self._dispatcher.scroll()
        if selected is None or not selected.configured:
            self._show("noop", selected.id if selected else None)
            return None
        return self._submit(selected.id)

    def _submit(self, action_id):
        try:
            ticket = self._dispatcher.submit(action_id)
        except OverflowError:
            self._show("full", action_id)
            raise
        self._show("noop" if ticket is None else "admitted", action_id, ticket)
        return ticket
