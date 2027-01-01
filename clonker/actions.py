# The Clonker 20000
# clonker/actions.py
# Clonker Designed by David Jacobson

"""Schedule prepared actions on one running asyncio loop.

Admission is synchronous. The executor supplies synchronous policy and
readiness checks, async execute(operation) returning Result at acceptance
or failure, and async cleanup(operation, result) for safe retirement.
Signal wake() when external eligibility changes. Checks must be pure.
Only the executor interprets commands or owns equipment resources.
Before cleanup returns or raises, fence unresolved ownership and releases
through ready(). Queue retirement alone cannot establish readiness.
"""

import asyncio
from dataclasses import dataclass
from enum import Enum, auto
from itertools import count
from math import isfinite
from typing import NamedTuple

from clonker.device_config import Command, CustomAction, Room, Toggle
from clonker.dumb_queue import DumbQueue
from clonker.system import diagnostic_catalog as events
from clonker.system.diagnostics import emit, incident


_invocations = count(1)


def next_invocation():
    return next(_invocations)


@dataclass(frozen=True, eq=False, slots=True)
class Ticket:
    """Opaque identity for scheduling. Only scalar aliases enter diagnostics."""

    invocation: int
    graph: int
    revision: str | None
    room_id: str
    action_id: str
    total: int
    source: str = "direct"


class Terminal(NamedTuple):
    """One retirement per admission. A nonblocking observer can drive later UI."""

    ticket: Ticket
    reason: str
    accepted: int
    interrupted: int | None
    outcome: str | None
    unattempted: int
    cleanup_failed: bool


class Outcome(Enum):
    ACCEPTED = auto()
    FAILED = auto()
    UNCERTAIN = auto()
    CANCELLED = auto()


@dataclass(frozen=True)
class Result:
    outcome: Outcome
    error: Exception | None = None


@dataclass(frozen=True)
class Policy:
    """Equal non-None groups conflict. Identify volume commands before dispatch."""

    group: object = None
    volume_adjustment: bool = False


@dataclass(frozen=True)
class Operation:
    ticket: object
    room: Room
    action_id: str
    command: Command
    admitted_at: float
    step: int | None
    direction: bool | None = None
    promotion: bool = False


@dataclass
class _Work:
    room: Room
    action_id: str
    action: Command | Toggle | CustomAction
    due: float
    ticket: Ticket
    outcome: Outcome | None = None
    cleanup_failed: bool = False
    stop_reason: str | None = None
    index: int = 0
    cancelled: bool = False
    cleaning: bool = False
    stop_after: bool = False
    promotion: bool = False


class AdmissionClosed(RuntimeError):
    """Dispatcher closed or a destination excluded for handoff."""


class Dispatcher:
    """One immutable configuration lifetime. Feedback receives (operation, result)."""

    def __init__(self, config, executor, *, capacity=128, feedback=None, terminal=None,
                 graph=0, revision=None):
        self._loop = asyncio.get_running_loop()
        self._config = config
        self._executor = executor
        self._volume_observer = getattr(executor, "observe_volume", None)
        self._gestures = None
        self._feedback = feedback
        self._terminal = terminal
        self.graph = graph
        self.revision = revision
        self._queue = DumbQueue(capacity)
        self._active = {}
        self._excluded = None
        self._history = {}
        self._scheduled = None
        self._timer = None
        self._closed = False
        self._idle = asyncio.Event()
        self._idle.set()
        self.last_failure = None
        self.last_cleanup_error = None
        self.room = next(iter(config.rooms.values()))
        self._index = 0

    def status(self):
        return self._queue.status()

    def select(self, room_id):
        """Select locally. Return the room for immediate display."""
        room = self._config.rooms.get(room_id)
        if room is None:
            raise ValueError("Unknown room")
        if room is not self.room:
            self.room = room
            self._index = 0
        return room

    def scroll(self, delta=0):
        """Wrap locally. Zero reads the current selection without dispatch."""
        actions = self.room.custom_actions
        if actions:
            self._index = (self._index + delta) % len(actions)
            return actions[self._index]

    def room_id(self, room):
        return next(key for key, value in self._config.rooms.items() if value is room)

    def progress(self):
        """On-demand progress, including recipes waiting between steps."""
        result = []
        for item in self._queue.items():
            work = item.payload
            phase = "pending" if item not in self._active else "active"
            if work.cleaning:
                phase = "cleanup"
            result.append((work.ticket, work.index, phase, work.due,
                           work.outcome.name if work.outcome else None))
        return tuple(result)

    def _decision(self, invocation, decision, total=0):
        emit(events.ADMISSION, invocation, decision, self._queue.outstanding, total)

    def skipped(self, action_id, reason):
        """Controls declined locally, before queue admission."""
        invocation = next_invocation()
        emit(events.ACTION_REQUEST, invocation, "controls", self.graph, self.revision,
             self.room_id(self.room), action_id, None, None)
        self._decision(invocation, reason)

    def submit(self, action_id, *, room_id=None, delay=0, source="direct"):
        """Return a ticket or None for a no-op. Explicit room leaves selection alone."""
        room = self.room if room_id is None else self._config.rooms.get(room_id)
        invocation = next_invocation()
        if source not in ("controls", "selected", "remote"):
            source = "direct"
        action = room.actions.get(action_id) if room else None
        if room and action is None:
            action = next((a for a in room.custom_actions if a.id == action_id), None)
        # Never copy unknown HTTP parameters into the recorder.
        emit(events.ACTION_REQUEST, invocation, source, self.graph, self.revision,
             self.room_id(room) if room else None, action_id if action else None,
             type(action).__name__ if action else None, None)
        if room is None or not isfinite(delay) or delay < 0:
            self._decision(invocation, "invalid")
            raise ValueError("Invalid room or delay")
        if action is None:
            self._decision(invocation, "unknown")
            raise ValueError("Unknown action")
        if isinstance(action, CustomAction) and not action.configured:
            self._decision(invocation, "incomplete")
            raise ValueError("Unconfigured Custom Action")
        if not action.configured or (
                isinstance(action, Toggle) and not self._queue.outstanding
                and not self._branch(room, action_id, action)[0].configured):
            self._decision(invocation, "noop")
            return None
        if self._volume_observer and action_id in ("volume-up", "volume-down"):
            self._observe_volume(action, None)
        return self._admit(room, action_id, action, self._loop.time() + delay, invocation, source)

    def _observe_volume(self, action, admitted):
        try:
            self._volume_observer(action, admitted)
        except Exception:
            pass  # A statistics failure must never change admission.

    def button_target(self, controls, command):
        """Bind the normalized input source on first native gesture."""
        resolve = getattr(self._executor, "button_target", None)
        target = resolve(command) if resolve else None
        if target is not None:
            if self._gestures is not None and self._gestures is not controls:
                raise RuntimeError("Use one gesture source per dispatcher")
            self._gestures = controls
        return target

    def promote(self, room, action_id, tap=None):
        """Admit a native down against the original immutable room."""
        invocation = next_invocation()
        action = room.actions[action_id]
        emit(events.ACTION_REQUEST, invocation, "promotion", self.graph, self.revision,
             self.room_id(room), action_id, type(action).__name__, getattr(tap, "invocation", None))
        return self._admit(room, action_id, action, self._loop.time(), invocation, "promotion")

    def _admit(self, room, action_id, action, due, invocation, source):
        total = len(action.steps) if isinstance(action, CustomAction) else 1
        ticket = Ticket(invocation, self.graph, self.revision, self.room_id(room),
                        action_id, total, source)
        # Capture the immutable room and action together. Looking up the ID
        # again after a room change could redirect a queued recipe.
        work = _Work(room, action_id, action, due, ticket, promotion=source == "promotion")
        if self._closed:
            self._decision(invocation, "closed", total)
            raise AdmissionClosed("Dispatcher closed")
        if self._excluded and self._affected(work):
            self._decision(invocation, "excluded", total)
            raise AdmissionClosed("Destination temporarily unavailable")
        try:
            item = self._queue.admit(work)
        except OverflowError:
            self._decision(invocation, "full", total)
            raise
        if self._volume_observer and action_id in ("volume-up", "volume-down"):
            self._observe_volume(action, item.admitted_at)
        self._decision(invocation, "queued", total)
        self._idle.clear()
        self.wake()
        return ticket

    def _affected(self, work):
        action = work.action
        if isinstance(action, CustomAction):
            return any(self._excluded(step) for step in action.steps[work.index:])
        if isinstance(action, Toggle):
            return self._excluded(action.on_command) or self._excluded(action.off_command)
        return self._excluded(action)

    def exclude(self, matches):
        """One CONFIG handoff. Fence synchronously and return target tasks to join."""
        if self._closed or self._excluded:
            raise RuntimeError("Dispatcher unavailable")
        self._excluded = matches
        while (item := self._queue.take(lambda entry: self._affected(entry.payload))) is not None:
            self._remove(item, "excluded")
        tasks = []
        for item, (task, op, _) in self._active.items():
            work = item.payload
            if matches(op.command):
                tasks.append(task)
                self._stop(work, "excluded")
                if not work.cleaning and not work.cancelled:
                    task.cancel()
                work.cancelled = True
            elif self._affected(work):
                # Finish an independent current operation, suppress its continuation.
                self._stop(work, "stop_after")
                work.stop_after = True
        if not self._queue.outstanding:
            self._idle.set()
        self.wake()
        return tasks

    def release_exclusion(self):
        self._excluded = None

    def correct_toggle(self, name):
        """Flip local prediction immediately, independent of outstanding work."""
        room = self.room
        toggle = room.actions.get(name)
        if not isinstance(toggle, Toggle) or not toggle.configured:
            emit(events.LOCAL_CORRECTION, self.room_id(room), name, "unavailable", None, None)
            return None

        _, previous = self._branch(room, name, toggle)
        direction = not previous
        self._history[id(room), toggle.on_command.device.id, name] = direction
        emit(events.LOCAL_CORRECTION, self.room_id(room), name, "applied", previous, direction)
        return direction

    def _branch(self, room, name, toggle):
        # v5 gives both branches one target. Preparation shares the Device.
        direction = self._history.get((id(room), toggle.on_command.device.id, name), True)
        return (toggle.on_command if direction else toggle.off_command), direction

    def _operation(self, item):
        work = item.payload
        command = work.action
        direction = step = None
        if isinstance(command, Toggle):
            command, direction = self._branch(work.room, work.action_id, command)
        elif isinstance(command, CustomAction):
            step = work.index
            command = command.steps[step]
        return Operation(work.ticket, work.room, work.action_id, command,
                         item.admitted_at, step, direction, work.promotion)

    @staticmethod
    def _ordering_keys(op, policy):
        keys = set()
        if policy.group is not None:
            keys.add(("group", policy.group))
        target = (id(op.room), op.command.device.id)
        if op.direction is not None:
            keys.add((*target, op.action_id))
        if policy.volume_adjustment:
            keys.add((*target, "mute-toggle"))
        return keys

    def wake(self):
        """Coalesce admissions, completions and ownership notifications."""
        if self._scheduled is None and not self._closed:
            self._scheduled = self._loop.call_soon(self._dispatch)

    def _dispatch(self):
        self._scheduled = None
        if self._timer:
            self._timer.cancel()
            self._timer = None
        now = self._loop.time()
        deadline = None
        blocked = set()
        for _, _, keys in self._active.values():
            blocked.update(keys)

        def eligible(item):
            nonlocal deadline, selected
            due = item.payload.due
            if due > now:
                deadline = due if deadline is None else min(deadline, due)
                return False

            op = self._operation(item)
            keys = set()
            try:
                policy = self._executor.policy(op) if op.command.configured else Policy()
                keys = self._ordering_keys(op, policy)
                # Earlier due work fences conflicts even while externally busy.
                conflict = not keys.isdisjoint(blocked)
                blocked.update(keys)
                if conflict:
                    return False
                if op.command.configured and not self._executor.ready(op):
                    return False
            except Exception as error:
                selected = op, keys, False, error
                return True
            selected = op, keys, policy.volume_adjustment, None
            return True

        selected = None
        while (item := self._queue.take(eligible)) is not None:
            op, keys, volume, error = selected
            if not op.command.configured:
                self._retire(item, reason="noop")
                continue
            emit(events.DISPATCH, op.ticket.invocation, item.payload.index, item.admitted_at,
                 item.payload.due, self._queue.outstanding, op.command.device.id,
                 op.command.device.type, op.direction)
            task = self._loop.create_task(self._run(item, op, volume, error))
            self._active[item] = task, op, keys
            task.add_done_callback(lambda done, item=item: self._finish(item, done))

        if deadline is not None:
            self._timer = self._loop.call_at(deadline, self.wake)
        if not self._queue.outstanding:
            self._idle.set()

    async def _run(self, item, op, volume, check_error):
        work = item.payload
        try:
            if check_error is not None:
                raise check_error
            result = await self._executor.execute(op)
            if not isinstance(result, Result):
                raise TypeError("Executor must return Result")
        except asyncio.CancelledError:
            result = Result(Outcome.CANCELLED)
        except Exception as error:
            result = Result(Outcome.FAILED, error)

        # Cancellation can still stop the recipe, but must now spare cleanup.
        work.cleaning = True
        accepted = result.outcome is Outcome.ACCEPTED
        if accepted:
            work.due = self._loop.time() + op.command.wait_after_ms / 1000
            target = (id(op.room), op.command.device.id)
            if op.direction is not None:
                self._history[*target, op.action_id] = not op.direction
            if volume:
                self._history[*target, "mute-toggle"] = True
        elif result.outcome is not Outcome.CANCELLED:
            self.last_failure = op, result

        work.outcome = result.outcome
        cause = type(result.error).__name__ if result.error is not None else None
        common = (op.ticket.invocation, work.index, op.ticket.room_id,
                  op.command.device.id, result.outcome.name, cause)
        if accepted:
            wait = op.command.wait_after_ms if work.index + 1 < op.ticket.total else None
            emit(events.OPERATION, *common, wait)
        else:
            report = emit if result.outcome is Outcome.CANCELLED else incident
            report(events.INTERRUPTED, *common, "check" if check_error is not None else "execute")

        if self._feedback:
            try:
                self._feedback(op, result)
            except Exception as error:
                self._loop.call_exception_handler(
                    dict(message="Dispatcher feedback failed", exception=error))

        if check_error is not None:  # Pure checks never acquire resources.
            return False
        try:
            await self._executor.cleanup(op, result)
        except Exception as error:
            work.cleanup_failed = True
            incident(events.CLEANUP_FAILED, op.ticket.invocation, work.index, type(error).__name__)
            self.last_cleanup_error = op, error
            return False
        return accepted

    def _finish(self, item, task):
        # A task cancelled before first entry never acquired an adapter.
        del self._active[item]
        work = item.payload
        completed = (not task.cancelled() and task.result()
                     and not work.cancelled and not work.stop_after)
        if (completed and isinstance(work.action, CustomAction)
                and work.index + 1 < len(work.action.steps)):
            work.index += 1
            work.cleaning = False
            work.outcome = None
            self._queue.requeue(item)
            emit(events.CONTINUE, work.ticket.invocation, work.index, work.due)
        else:
            if task.cancelled() and work.cleaning:
                work.cleanup_failed = True
                incident(events.CLEANUP_FAILED, work.ticket.invocation, work.index, "CancelledError")
            self._retire(item, completed)
        if not self._queue.outstanding:
            self._idle.set()
        else:
            self.wake()

    @staticmethod
    def _stop(work, reason, phase=None):
        work.stop_reason = reason
        emit(events.STOP, work.ticket.invocation, reason,
             phase or ("cleanup" if work.cleaning else "active"))

    def _remove(self, item, reason):
        self._stop(item.payload, reason, "pending")
        self._retire(item)

    def _report(self, work, reason=None):
        ticket = work.ticket
        # Index advances only on requeue. A final acceptance still counts
        # when cancellation or failed cleanup suppresses continuation.
        accepted = work.index + (work.outcome is Outcome.ACCEPTED)
        interrupted = work.index if work.outcome not in (None, Outcome.ACCEPTED) else None
        outcome = work.outcome.name if work.outcome else None
        if interrupted is not None:
            reason = outcome.lower()
        elif work.cleanup_failed:
            reason = "cleanup_failed"
        elif reason is None:
            reason = work.stop_reason or ("completed" if accepted == ticket.total else "cancelled")
        # An interrupted step may already have reached the device. Only
        # the untouched suffix belongs in the unattempted count.
        remaining = ticket.total - accepted - (interrupted is not None)
        abandoned = (reason == "cancelled" and not work.stop_reason and not self._closed
                     and isinstance(work.action, CustomAction) and accepted < ticket.total)
        report = incident if abandoned else emit
        report(events.TERMINAL, ticket.invocation, reason, accepted, interrupted, outcome,
             remaining, work.cleanup_failed, self._queue.outstanding)
        if self._terminal:
            try:
                self._terminal(Terminal(ticket, reason, accepted, interrupted, outcome,
                                        remaining, work.cleanup_failed))
            except Exception as error:
                emit(events.TERMINAL_OBSERVER_FAILED, ticket.invocation, type(error).__name__)

    def _retire(self, item, completed=False, reason=None):
        self._queue.retire(item)
        self._report(item.payload, reason)
        if self._gestures:
            self._gestures.retired(item.payload.ticket, completed)

    def cancel(self, matches=None):
        """Cancel all or match the current step by ticket, destination or policy."""
        reason = "closed" if self._closed else "cancelled"
        if matches is None:
            if self._gestures:
                self._gestures.cancel_gestures()
            for item in self._queue.drain_pending():
                self._stop(item.payload, reason, "pending")
                self._report(item.payload)
            # Established holds can outlive every queue item.
            cancel_holds = getattr(self._executor, "cancel_holds", None)
            if cancel_holds is not None:
                cancel_holds()
        else:
            def chosen(item):
                return matches(self._operation(item))

            while (item := self._queue.take(chosen)) is not None:
                self._remove(item, reason)
        for item, (task, op, _) in self._active.items():
            work = item.payload
            if not work.cancelled and (matches is None or matches(op)):
                self._stop(work, reason)
                work.cancelled = True
                if not work.cleaning:
                    task.cancel()
        if not self._queue.outstanding:
            self._idle.set()
        self.wake()

    async def join(self):
        """Wait for all outstanding work, including cancellation cleanup."""
        await self._idle.wait()

    async def close(self):
        self._closed = True
        for handle in (self._timer, self._scheduled):
            if handle:
                handle.cancel()
        self.cancel()
        await self.join()
