# The Clonker 20000
# clonker/system/diagnostics.py
# Clonker Designed by David Jacobson

"""Process diagnostics owned by the application loop, independent of graphs.

Emit only allowlisted facts, never payloads, credentials or raw exceptions.
Only immutable events cross to the optional console thread. No persistence.
"""

import asyncio
import logging
import os
from collections import deque
from queue import Full, Queue
from threading import Thread, local
from time import monotonic_ns
from typing import NamedTuple

from clonker.system.diagnostic_catalog import CATALOG, DISPATCH, TERMINAL, Definition

CAPACITY = 4096
MAX_FIELDS = 8
MAX_TEXT_BYTES = 128


class Record(NamedTuple):
    sequence: int
    time_ns: int
    number: int
    args: tuple


def _bounded(value):
    if type(value) is str:
        return len(value) <= MAX_TEXT_BYTES and len(value.encode()) <= MAX_TEXT_BYTES
    if type(value) is int:
        return value.bit_length() <= 64
    return value is None or type(value) in (float, bool)


class FlightRecorder:
    """Passive rolling history. Reject whole invalid events, never truncate IDs."""

    def __init__(self, capacity=CAPACITY):
        if capacity < 1:
            raise ValueError("Expected positive capacity")
        self.pinned_invocation = self.terminal = None
        self._records = deque(maxlen=capacity)
        self.sequence = self.overwrites = self.rejected = 0

    def append(self, definition: Definition, args: tuple):
        try:
            if (type(definition) is not Definition
                    or CATALOG.get(definition.number) is not definition
                    or type(args) is not tuple
                    or len(args) != len(definition.fields) or len(args) > MAX_FIELDS
                    or not all(map(_bounded, args))):
                self.rejected += 1
                return None
            record = Record(self.sequence + 1, monotonic_ns(), definition.number, args)
            full = len(self._records) == self._records.maxlen
            self._records.append(record)
            if (definition is TERMINAL and self.pinned_invocation is not None
                    and args[0] == self.pinned_invocation and self.terminal is None):
                self.terminal = record
            self.sequence = record.sequence
            self.overwrites += full
            return record
        except Exception:
            self.rejected += 1
            return None

    @property
    def capacity(self):
        return self._records.maxlen

    def snapshot(self):
        return tuple(self._records)


def render(record):
    definition = CATALOG.get(record.number)
    if definition is None:
        return f"Unknown event {record.number}"
    try:
        text = definition.template % record.args
        if definition is DISPATCH:
            now = record.time_ns / 1e9
            admitted, due = record.args[2:4]
            text += f" age_ms={(now - admitted)*1000:.3f} late_ms={(now - due)*1000:.3f}"
        return text
    except Exception:
        return f"Cannot render {definition.symbol} ({record.number})"


class Console:
    """Single loop producer. Drop newest on saturation, drain briefly on exit."""

    def __init__(self, level=logging.INFO, capacity=256, stream=None):
        if capacity < 1:
            raise ValueError("Expected positive capacity")
        self.level = level
        self.dropped = self.errors = 0
        self._queue = Queue(capacity)
        self._closing = False
        self._stream = stream
        self._thread = Thread(target=self._run, name="diagnostic-console", daemon=True)
        self._thread.start()

    def offer(self, record):
        if CATALOG[record.number].level >= self.level:
            try:
                self._queue.put_nowait(record)
            except Full:
                self.dropped += 1

    def _run(self):
        while not self._closing or not self._queue.empty():
            record = self._queue.get()
            if record is None:
                return
            try:
                definition = CATALOG[record.number]
                level = logging.getLevelName(definition.level)
                line = (f"{level}:clonker.diagnostics:{record.time_ns} ns "
                        f"#{record.number} {definition.symbol} {render(record)}\n")
                if self._stream is None:
                    # A stalled write must hold neither a logging handler lock
                    # nor Python's buffered stderr lock at interpreter exit.
                    data = line.encode()
                    if os.write(2, data) != len(data):
                        self.errors += 1
                else:
                    self._stream.write(line)
                    self._stream.flush()
            except Exception:
                self.errors += 1

    def close(self):
        self._closing = True
        try:
            self._queue.put_nowait(None)
        except Full:
            pass  # Already awake, will see the closing flag after drain.
        self._thread.join(timeout=.25)


recorder = FlightRecorder()
console = None


def emit(definition, *args):
    try:
        record = recorder.append(definition, args)
    except Exception:
        return
    if record is not None and console is not None:
        try:
            console.offer(record)
        except Exception:
            console.dropped += 1
    return record


incident_handler = None


def incident(definition, *args):
    """Components explicitly select significant events. Standalone use is RAM only."""
    record = emit(definition, *args)
    if incident_handler is not None:
        try:
            incident_handler(definition, record)
        except Exception:
            pass  # Never replace the component's own result.


_worker = local()


async def file_task(function, *args):
    """Keep rare file-worker warnings on the single recorder writer."""
    loop = asyncio.get_running_loop()

    def run():
        _worker.loop = loop
        try:
            return function(*args)
        finally:
            del _worker.loop

    return await asyncio.to_thread(run)


def file_event(definition, *args):
    loop = getattr(_worker, "loop", None)
    if loop is None:
        emit(definition, *args)
    else:
        try:
            loop.call_soon_threadsafe(emit, definition, *args)
        except Exception:
            pass  # A late warning must never fail a file operation.


class Providers:
    """Register short, safe snapshot functions. Sample explicitly on the loop."""

    def __init__(self):
        self._providers = {}

    def register(self, name, snapshot):
        if not name or name in self._providers or not callable(snapshot):
            raise ValueError("Expected unique provider name and callable")
        self._providers[name] = snapshot

    def sample(self):
        for name, snapshot in tuple(self._providers.items()):
            timestamp = monotonic_ns()
            try:
                value = snapshot()
            except (Exception, asyncio.CancelledError) as error:
                yield name, timestamp, None, type(error).__name__
            else:
                yield name, timestamp, value, None


providers = Providers()
