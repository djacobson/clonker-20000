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
from dataclasses import dataclass, field
from enum import Enum, auto
from math import isfinite

from clonker.device_config import Command, CustomAction, Room, Toggle
from clonker.dumb_queue import DumbQueue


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
    ticket: object = field(default_factory=object)
    index: int = 0
    cancelled: bool = False
    cleaning: bool = False
    stop_after: bool = False
    promotion: bool = False


class Dispatcher:
    """One immutable configuration lifetime. Feedback receives (operation, result)."""

    def __init__(self, config, executor, *, capacity=128, feedback=None):
        self._loop = asyncio.get_running_loop()
        self._config = config
        self._executor = executor
        self._gestures = None
        self._feedback = feedback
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

    def submit(self, action_id, *, room_id=None, delay=0):
        """Return a ticket or None for a no-op. Explicit room leaves selection alone."""
        room = self.room if room_id is None else self._config.rooms.get(room_id)
        if room is None or not isfinite(delay) or delay < 0:
            raise ValueError("Invalid room or delay")
        action = room.actions.get(action_id)
        if action is None:
            action = next((a for a in room.custom_actions if a.id == action_id), None)
            if action is None:
                raise ValueError("Unknown action")
            if not action.configured:
                raise ValueError("Unconfigured Custom Action")
        if not action.configured:
            return None
        if isinstance(action, Toggle) and not self._queue.outstanding:
            if not self._branch(room, action_id, action)[0].configured:
                return None
        work = _Work(room, action_id, action, self._loop.time() + delay)
        return self._admit(work)

    def button_target(self, controls, command):
        """Bind the normalized input source on first native gesture."""
        resolve = getattr(self._executor, "button_target", None)
        target = resolve(command) if resolve else None
        if target is not None:
            if self._gestures is not None and self._gestures is not controls:
                raise RuntimeError("Use one gesture source per dispatcher")
            self._gestures = controls
        return target

    def promote(self, room, action_id):
        """Admit a native down against the original immutable room."""
        return self._admit(_Work(room, action_id, room.actions[action_id],
                                 self._loop.time(), promotion=True))

    def _admit(self, work):
        if self._closed:
            raise RuntimeError("Dispatcher closed")
        if self._excluded and self._affected(work):
            raise RuntimeError("Destination temporarily unavailable")
        self._queue.admit(work)
        self._idle.clear()
        self.wake()
        return work.ticket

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
            self._retire(item)
        tasks = []
        for item, (task, op, _) in self._active.items():
            work = item.payload
            if matches(op.command):
                tasks.append(task)
                if not work.cleaning and not work.cancelled:
                    task.cancel()
                work.cancelled = True
            elif self._affected(work):
                # Finish an independent current operation, suppress its continuation.
                work.stop_after = True
        if not self._queue.outstanding:
            self._idle.set()
        self.wake()
        return tasks

    def release_exclusion(self):
        self._excluded = None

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
                self._retire(item)
                continue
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
            self._queue.requeue(item)
        else:
            self._retire(item, completed)
        if not self._queue.outstanding:
            self._idle.set()
        else:
            self.wake()

    def _retire(self, item, completed=False):
        self._queue.retire(item)
        if self._gestures:
            self._gestures.retired(item.payload.ticket, completed)

    def cancel(self, matches=None):
        """Cancel all or match the current step by ticket, destination or policy."""
        if matches is None:
            if self._gestures:
                self._gestures.cancel_gestures()
            self._queue.clear_pending()
            # Established holds can outlive every queue item.
            cancel_holds = getattr(self._executor, "cancel_holds", None)
            if cancel_holds is not None:
                cancel_holds()
        else:
            def chosen(item):
                return matches(self._operation(item))

            while (item := self._queue.take(chosen)) is not None:
                self._retire(item)
        for item, (task, op, _) in self._active.items():
            work = item.payload
            if not work.cancelled and (matches is None or matches(op)):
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
