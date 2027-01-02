# The Clonker 20000
# clonker/display/__init__.py
# Clonker Designed by David Jacobson

"""Local feedback only. One single-use Display per async context.

Publish immutable frames without waiting for output. The worker holds the
condition only for state changes, never while rendering or accessing the bus.
"""

import asyncio
from datetime import datetime
from os.path import exists
from threading import Condition, Thread
from time import monotonic

from .oled import Panel
from .render import Frame

REFRESH = .100  # Minimum seconds between update starts, including render time.
IDLE = 15
NOTICE = 4
ROOM_GRACE = .100


class State:
    """Latest ordinary request plus one protected notice and room fallback."""

    def __init__(self):
        self.room = self.message = self.notice = None
        self.expires = self.blank = self.dismiss = 0

    def post(self, frame, now, duration=None, important=False):
        if now >= self.blank:
            self.message = None  # A notice cannot revive an idle command.
        self.blank = now + IDLE
        if important:
            self.notice = frame
            self.dismiss = None  # Start the hold only after successful output.
        else:
            self.message = frame
            self.expires = now + duration if duration is not None else float("inf")

    def presented(self, frame, now):
        # Identity matters when the same notice is republished mid-transfer.
        if frame is self.notice and self.dismiss is None:
            self.dismiss = now + NOTICE

    def current(self, now):
        if self.notice and (self.dismiss is None or now < self.dismiss):
            return self.notice, self.dismiss
        if now >= self.blank:
            return None, None
        if self.message and now < self.expires:
            return self.message, min(self.expires, self.blank)
        return self.room, self.blank


class Display:
    """Optional output. Inspect error and retries, or opt into strict qualification."""

    def __init__(self, opener, *, strict=False, failure=None):
        self._failure = failure
        self._strict = strict
        self._open = opener
        self._state = State()
        self._room_due = 0
        self._changed = Condition()
        self._thread = Thread(target=self._run, name="OLED")
        self._stop = False
        self.ready = False
        self.error = None
        self.retries = 0

    async def __aenter__(self):
        self._loop = asyncio.get_running_loop()
        self._thread.start()
        return self

    async def __aexit__(self, kind, value, traceback):
        with self._changed:
            self._stop = True
            self._changed.notify()
        await asyncio.to_thread(self._thread.join)
        if self._strict and kind is None:
            self.check()

    def check(self):
        """Qualification fails even if a retry recovered the screen."""
        if self.error:
            raise self.error
        if self.retries:
            raise RuntimeError("Transfer required retry")

    def room(self, name, heading="Room", *, transitional=False):
        self._post(Frame(name[:64], heading[:64]), room=True, transitional=transitional)

    def show(self, text, heading="", *, duration=None, inverted=False):
        """Use the originating room as heading. Expiry before idle is opt-in."""
        self._post(Frame(text[:64], heading[:64], inverted=inverted), duration)

    def snapshot(self):
        # systemd-timesyncd marks the first successful sync of this boot.
        try:
            if exists("/run/systemd/timesync/synchronized"):
                now = datetime.now()
                self._post(Frame(f"{now.hour % 12 or 12}:{now.minute:02}",
                                 meridiem="PM" if now.hour >= 12 else "AM"))
                return
        except (OSError, OverflowError, ValueError):
            pass
        self.show("Time unavailable")

    def alert(self, text, room="", detail=""):
        self._post(Frame(text[:64], room[:64], detail[:64]), important=True)

    def handshake(self):
        self.show("DAVID SENT ME")

    def _post(self, frame, duration=None, *, room=False, important=False, transitional=False):
        with self._changed:
            if self._stop or self.error is not None:
                return
            if room:
                self._state.room = frame
            now = monotonic()
            if not important:
                # Leave the panel alone during travel. Repeated invalid samples
                # cannot postpone the first warning indefinitely.
                if not transitional:
                    self._room_due = 0
                elif not self._room_due:
                    self._room_due = now + ROOM_GRACE
            self._state.post(frame, now, duration, important)
            self._changed.notify()

    def _run(self):
        try:
            device, release = self._open()
            panel = Panel(device)
            self.ready = True
            try:
                self._refresh(panel)
            finally:
                try:
                    panel.update(None)
                finally:
                    release()
        except Exception as error:
            with self._changed:
                self.error = error
            if self._failure:
                self._loop.call_soon_threadsafe(self._failure, error)
        finally:
            self.ready = False

    def _refresh(self, panel):
        ready = 0
        previous = object()  # Even the initial blank needs a power decision.
        retry = False
        while True:
            with self._changed:
                if self._stop:
                    return
                now = monotonic()
                if (now < self._room_due and self._state.dismiss is not None
                        and now >= self._state.dismiss):
                    self._changed.wait(self._room_due - now)
                    continue
                if self._room_due and now >= self._room_due:
                    self._room_due = 0
                frame, deadline = self._state.current(now)
                if now < ready:
                    self._changed.wait(ready - now)
                    continue
                # A fresh publication has its own identity even for equal text.
                # Changes underneath an active alert need no render yet.
                if frame is previous and not retry:
                    self._changed.wait(None if deadline is None else deadline - now)
                    continue

            ready = now + REFRESH
            try:
                panel.update(frame)
            except OSError:
                panel.invalidate()
                if retry:
                    raise
                self.retries += 1
                retry = True
                continue

            retry = False
            previous = frame
            with self._changed:
                self._state.presented(frame, monotonic())
