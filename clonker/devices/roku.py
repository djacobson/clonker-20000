# The Clonker 20000
# clonker/devices/roku.py
# Clonker Designed by David Jacobson

"""Manage ECP holds and all HTTP access at one fixed Roku endpoint.

The dispatcher orders ordinary work. A timer and a separate release task
keep compensation alive through cancellation. All aliases enter execute.
Only complete 2xx replies acknowledge keys. They cannot prove physical state.
"""

import asyncio
from dataclasses import dataclass

from clonker.net import evidence
from clonker.system import diagnostic_catalog as catalog
from clonker.system.diagnostics import emit, incident

from clonker.actions import Outcome, Result
from clonker.net.http import Limits, RetirementError, Session

VOLUME = {"VolumeUp", "VolumeDown"}
BUTTONS = {"Up", "Down", "Left", "Right", "Rev", "Fwd"}
BUTTON_ACTIONS = {"nav-up", "nav-down", "nav-left", "nav-right", "skip-back", "skip-forward"}
TAPS = {"home": "Home", "back": "Back", "select": "Select",
        "play-pause": "Play", "mute-toggle": "VolumeMute"}
RETRIES = (.5, 2.)
IDLE_NS = 100_000_000
_DIRECT_BUTTON = object()  # Preserve idempotent adapter-level button calls.


def volume_adjustment(method, path):
    """Literal volume steps still affect room-local mute prediction."""
    return method == "POST" and path in ("/keypress/VolumeUp", "/keypress/VolumeDown")


def recognize(action, method, path):
    """Native Fundamental identity, independent of literal HTTP routing."""
    if method != "POST" or not path.startswith("/keypress/"):
        return None
    key = path.removeprefix("/keypress/")
    if (action in ("volume-up", "volume-down") and key in VOLUME
            or action in BUTTON_ACTIONS and key in BUTTONS
            or TAPS.get(action) == key):
        return key


# Managed volume defaults to fixed 100 ms idle braking.
# Two experiments are off by default. Adaptive varies the extension interval.
# Discrete sends individual keypresses instead of managing a volume hold.
@dataclass
class Adaptive:
    previous: int | None = None
    interval: int | None = None
    idle: int = IDLE_NS
    minimum: int = IDLE_NS
    maximum: int = IDLE_NS
    samples: int = 0

    def observe(self, timestamp):
        previous, self.previous = self.previous, timestamp
        if timestamp is None or previous is None or timestamp <= previous:
            return IDLE_NS
        self.interval = delta = timestamp - previous
        idle = delta * 3 // 2
        if delta < 80_000_000:
            idle -= (80_000_000 - delta) ** 2 // 100_000_000
        self.idle = max(60_000_000, min(200_000_000, idle))
        self.minimum = min(self.minimum, self.idle)
        self.maximum = max(self.maximum, self.idle)
        self.samples += 1
        return self.idle


@dataclass
class Hold:
    key: str
    started: float
    due: float
    attempts: int = 0
    releasing: bool = False
    ticket: object = None

    def release(self, now):
        if not self.releasing:
            self.releasing = True
            self.due = min(now, self.due)


class Roku:
    def __init__(self, endpoint, request, wake, *, adaptive=False, discrete=False):
        # Allow 1.5 seconds to connect so Linux has time for its first normal
        # SYN retransmission within the two-second HTTP exchange deadline.
        self.session = Session(endpoint, persistent=True, limits=Limits(connect=1.5),
                               on_retired=self._changed)
        self._request = request
        self._wake = wake
        self._loop = asyncio.get_running_loop()
        self._now = self._loop.time
        self._lock = asyncio.Lock()
        self._timer = self._worker = None
        self._closing = False
        self.adaptive = Adaptive() if adaptive else None
        self.discrete = discrete
        self.volume = self.button = None
        self.starts = self.extensions = self.reversals = self.attempts = 0
        self.last_release = self.last_failure = None
        self.unknown = set()

    def statistics(self):
        return dict(owner=self.session.owner_id, starts=self.starts, extensions=self.extensions,
                    reversals=self.reversals, releases=self.attempts, unknown=len(self.unknown),
                    volume=self.volume is not None, button=self.button is not None,
                    release_pending=bool(self._worker),
                    last_failure=self.last_failure[1].outcome.name if self.last_failure else None)

    def _next(self):
        if not self.volume:
            return self.button
        if self.button and self.button.due < self.volume.due:
            return self.button
        return self.volume

    def ready(self, key):
        hold = self._next()
        if self._lock.locked() or hold and hold.due <= self._now():
            return False
        return not (key in VOLUME and self.volume and self.volume.releasing)

    def _arm(self):
        if self._timer:
            self._timer.cancel()
            self._timer = None
        hold = self._next()
        if hold and not (self._closing or self._worker or self.session.recovery_required):
            self._timer = self._loop.call_at(hold.due, self._start)

    def _changed(self):
        self._arm()
        self._wake()

    def _start(self):
        if self._worker is None:
            self._worker = self._loop.create_task(self._maintain())
        return self._worker

    async def _maintain(self):
        try:
            async with self._lock:
                while (hold := self._next()) and hold.due <= self._now():
                    if self.session.recovery_required:
                        break
                    await self._release(hold)
        finally:
            self._worker = None
            self._changed()

    async def _release(self, hold):
        hold.releasing = True
        hold.attempts += 1
        self.attempts += 1
        self.last_release = (hold.key, hold.attempts, hold.due, self._now() - hold.due)
        result = await self._request(self.session, "POST", b"/keyup/" + hold.key.encode())
        report = incident if result.outcome in (Outcome.FAILED, Outcome.UNCERTAIN) else emit
        report(catalog.ROKU_RELEASE, getattr(self.session, "owner_id", None),
             hold.attempts, self.last_release[-1], result.outcome.name)
        if result.outcome is not Outcome.ACCEPTED:
            self.last_failure = (self.last_release, result)
            # Keyup is compensating cleanup, unlike a user keypress.
            # Retry with bounded delays. An unresolved release leaves
            # equipment state unknown.
            if hold.attempts <= len(RETRIES):
                hold.due = self._now() + RETRIES[hold.attempts - 1]
                return
            self.unknown.add(hold.key)
            self._loop.call_exception_handler(dict(
                message=f"Roku release abandoned, equipment state unknown: {hold.key}",
                exception=result.error))
        self._forget(hold)

    def _forget(self, hold):
        if hold is self.volume:
            self.volume = None
            if self.adaptive:
                self.adaptive.previous = None
        else:
            self.button = None

    async def execute(self, method, target, key, observed=None):
        """Serialize literals, taps and volume, rechecking timers at handover."""
        if self.adaptive and observed is None:
            observed = int(self._now() * 1e9)
        return await self._execute(method, target, key, observed, None)

    async def _execute(self, method, target, key, observed, button_ticket):
        try:
            while True:
                async with self._lock:
                    if self._closing:
                        raise RuntimeError("Roku closed")
                    if self.session.recovery_required:
                        await self.session.aclose()
                    now = self._now()
                    first = self._next()
                    if not first or first.due > now:
                        if button_ticket is not None:
                            return await self._button_down(key, button_ticket)
                        if key not in VOLUME or self.discrete:
                            return await self._request(self.session, method, target)
                        if not self.volume:
                            return await self._down(key, observed)
                        if self._extend(key, now, observed):
                            # Acceptance is local. No new HTTP exchange or
                            # remote acknowledgment occurs.
                            return Result(Outcome.ACCEPTED)
                # Cancellation of a waiting command must spare the old up.
                await asyncio.shield(self._start())
                # A reversal still owns its unsent detent during paced recovery.
                if key in VOLUME and self.volume and self.volume.releasing:
                    await asyncio.sleep(max(0, self.volume.due - self._now()))
        finally:
            self._changed()

    def _extend(self, key, now, observed):
        hold = self.volume
        if hold.releasing:
            raise RuntimeError("Roku release pending")
        if hold.key != key:
            self.reversals += 1
            hold.release(now)
            return False
        # Same-direction detents extend the native hold without
        # another request. Cap the release deadline at two seconds
        # from keydown acknowledgment.
        idle = self.adaptive.observe(observed) if self.adaptive else IDLE_NS
        hold.due = min(hold.started + 2, now + idle / 1e9)
        self.extensions += 1
        return True

    async def _button_down(self, key, ticket):
        if not self.button:
            return await self._down(key, ticket=ticket)
        if (self.button.ticket is not ticket or self.button.key != key
                or self.button.releasing):
            raise RuntimeError("Roku button busy")
        return Result(Outcome.ACCEPTED)

    async def _down(self, key, observed=None, ticket=None):
        # Do not compound an unresolved remote hold by starting
        # another managed keydown.
        if self.unknown:
            raise RuntimeError(f"Roku equipment state unknown: {sorted(self.unknown)}")
        now = self._now()
        hold = Hold(key, now, now + 30, ticket=ticket)
        if key in VOLUME:
            self.volume = hold
            if self.adaptive:
                self.adaptive.previous = observed
        else:
            self.button = hold
        self.starts += 1
        previous = self.session.last
        result = await self._request(self.session, "POST", b"/keydown/" + key.encode())
        if result.outcome is not Outcome.ACCEPTED:
            attempt = self.session.last
            # Missing acknowledgment does not rule out delivery.
            # If this keydown may have been sent, retain the hold
            # and schedule a compensating keyup.
            if attempt is previous or not attempt.possible_send:
                self._forget(hold)
            else:
                hold.release(self._now())
        elif hold is self.volume and not hold.releasing:
            # Start volume braking after acknowledgment so HTTP
            # latency does not consume the intended hold time.
            hold.started = self._now()
            hold.due = hold.started + IDLE_NS / 1e9
        return result

    async def button_down(self, key, ticket=_DIRECT_BUTTON):
        if key not in BUTTONS:
            raise ValueError("Unsupported Roku button")
        return await self._execute("POST", None, key, None, ticket)

    def owns_button(self, ticket):
        return self.button is not None and self.button.ticket is ticket

    def release_button(self, ticket):
        """Mark only this down due, including during its HTTP exchange."""
        if not self.owns_button(ticket):
            return False
        self.button.release(self._now())
        self._arm()
        return True

    async def button_up(self, key):
        hold = self.button
        if not hold:
            return key not in self.unknown
        if hold.key != key:
            raise ValueError("Mismatched Roku button")
        hold.release(self._now())
        await asyncio.shield(self._start())
        return self.button is not hold and key not in self.unknown

    def cancel_holds(self):
        """Request prompt compensation without interrupting a worker or retry wait."""
        now = self._now()
        for hold in (self.volume, self.button):
            if hold:
                hold.release(now)
        self._arm()

    async def close(self):
        """After dispatch drains, finish paced compensation before HTTP close."""
        self._closing = True
        self.cancel_holds()
        if self._worker:
            await asyncio.shield(self._worker)
        while hold := self._next():
            if self.session.recovery_required:
                try:
                    await self.session.aclose()
                except RetirementError as error:
                    raise RetirementError(
                        f"Roku fenced, equipment state unknown: {self.volume}, {self.button}") from error
            await asyncio.sleep(max(0, hold.due - self._now()))
            await self._maintain()
        await self.session.aclose()
        if self.unknown:
            raise RuntimeError(f"Roku equipment state unknown: {sorted(self.unknown)}")
