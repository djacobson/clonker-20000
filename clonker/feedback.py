# The Clonker 20000
# clonker/feedback.py
# Clonker Designed by David Jacobson

"""Loop-local physical feedback. The display worker alone owns pixels and time.

One foreground ticket, no history. Observers retain their own configuration
for late failures. Output is optional even when importing the driver fails.
"""

from functools import wraps

from clonker.actions import Outcome
from clonker.system import diagnostic_catalog as events, diagnostics


def optional(method):
    """Never escalate an output failure to the application's fatal handler."""
    @wraps(method)
    def publish(self, *args):
        if self.display is not None and self.failure is None:
            try:
                method(self, *args)
            except Exception as error:
                self.failed(error)
    return publish


class Feedback:
    def __init__(self):
        self.mode = "RUN"
        self.display = self.failure = self.owner = self.graph = None

    def failed(self, error):
        if self.failure is not None:
            return
        self.failure = type(error).__name__
        diagnostics.emit(events.OLED_FAILED, self.failure)

    async def start(self):
        try:
            from clonker.display import Display, oled
            self.display = await Display(oled.open_panel, failure=self.failed).__aenter__()
        except Exception as error:
            self.failed(error)

    async def stop(self):
        display, self.display = self.display, None
        self.owner = self.graph = None
        if display:
            try:
                await display.__aexit__(None, None, None)
            except Exception as error:
                self.failed(error)

    def status(self):
        d = self.display
        error = self.failure or (type(d.error).__name__ if d and d.error else None)
        return dict(ready=bool(d and d.ready and not error), error=error,
                    retries=d.retries if d else 0)

    @optional
    def message(self, text, room=""):
        self.owner = None
        self.display.show(text, room)

    @optional
    def snapshot(self):
        self.owner = None
        self.display.snapshot()

    @optional
    def position(self, name):
        self.owner = None
        self.display.room(name, self.mode, transitional=True)

    @optional
    def handshake(self):
        self.owner = None
        self.display.handshake()

    @optional
    def local(self, graph, phase, room, subject, ticket):
        if graph != self.graph or phase in ("movement", "released", "deferred"):
            return
        if ticket and ticket.source == "promotion":
            return
        self.owner = ticket
        if phase == "room":
            if self.mode == "RUN":
                self.display.room("RUN", room.name)
            else:
                self.display.room("CONFIG", "")
        elif phase == "selection":
            self.display.show(subject.name if subject else "No actions", room.name)
        elif phase == "admitted":
            self.display.show(label(room, ticket), room.name, inverted=True)
        else:
            text = {"full": "Queue full", "blocked": "Busy", "noop": "No action"}
            self.display.show(text.get(phase, "Rejected"), room.name)

    @optional
    def step(self, op, result):
        t = op.ticket
        if t is not self.owner:
            return
        if result.outcome is not Outcome.ACCEPTED:
            text = result.outcome.name
        elif op.step is not None:
            text = f"{op.step + 1}/{t.total} accepted"
        elif op.direction is not None:
            text = t.action_id.removesuffix("-toggle") + (" on" if op.direction else " off")
            text += " accepted"
        else:
            # Remove inversion at acceptance, without an extra Done per detent.
            text = label(op.room, t)
        self.display.show(text, op.room.name)

    @optional
    def terminal(self, rooms, report):
        t = report.ticket
        if t.source in ("remote", "direct"):
            return
        focused = t is self.owner
        if focused:
            self.owner = None
        room = rooms[t.room_id]
        custom = t.action_id not in room.actions
        complete = (report.reason == "completed" and report.accepted == t.total
                    and not report.cleanup_failed)
        if complete:
            if focused and custom:
                self.display.show("Done: " + label(room, t), room.name)
        elif custom or report.cleanup_failed:
            if focused:
                # Never uncover this invocation's old admission or progress.
                self.display.room(room.name, self.mode)
            title = "Cleanup! " if report.cleanup_failed else "Stopped: "
            self.display.alert(title + label(room, t), room.name, summary(report))
        elif focused:
            self.display.show(report.reason + ": " + label(room, t), room.name)


def label(room, ticket):
    name = ticket.action_id
    if name in room.actions:
        return name.replace("-", " ")
    return next(a.name for a in room.custom_actions if a.id == name)


def summary(report):
    """Compact prefix, interrupted index and skipped tail. Keep cleanup visible."""
    count = f"{report.accepted}/{report.ticket.total} OK"
    if report.interrupted is not None:
        mark = {"UNCERTAIN": "?", "FAILED": "!", "CANCELLED": "X"}[report.outcome]
        count += f" {report.interrupted + 1}{mark}"
    elif not report.cleanup_failed:
        count += " closed" if report.reason == "closed" else " halt"
    if report.unattempted:
        count += f" {report.unattempted} skip"
    return count
