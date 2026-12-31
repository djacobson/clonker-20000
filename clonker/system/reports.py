# The Clonker 20000
# clonker/system/reports.py
# Clonker Designed by David Jacobson

"""Loop-owned diagnostic snapshots and private, bounded incident storage.

Only detached provider facts and immutable recorder entries cross to workers.
One automatic job and one CONFIG job can be outstanding across all visits.
"""

import asyncio
import json
import os
import re
import shutil
import stat
from concurrent.futures import Future
from contextlib import suppress
from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime, timezone
from itertools import islice
from pathlib import Path
from threading import Thread
from time import monotonic_ns, time_ns

from clonker.system import diagnostics as d

LIMIT = 1024 * 1024
SLOTS = 3
QUIET = 60
WRITE_INTERVAL = 300
FOLLOW = 1
EXIT_GRACE = .5
HEADER = "Clonker diagnostics v1"
PROVIDERS = ("application", "runtime", "denon", "http", "roku", "lg")

# Provider dictionaries are internal schemas. Never fall back to repr(object).
_KEYS = set("""
identity mode queue progress controls pending outstanding capacity peak_outstanding
oldest_age_seconds pressed gestures releasing room samples max_late_s owner
close_failures observed reversals direction admissions executions reports connected
fenced generation reconnects connections writes partial_writes short_sends max_send_s
readiness failure tcp_failure close_failure count last_s gap_s min_s max_s signals
callbacks stale registration_failed cleanup_failed read write timer timeout idle
reuses retained busy failure_budget operations phase status elapsed_s retirement
cleanup overdue cleanup_error starts extensions releases unknown volume button
release_pending last_failure active pointer ignored unsolicited maintenance_failures
last_use_s parent_activity_s pointer_activity_s transport_failure registration_failure
reader_failure unresolved parent invocation graph revision room_id action_id total
boot_id run_id active_revision activation_sequence source oled ready retries error
""".split())


_LABEL = re.compile(r"[a-zA-Z0-9_ =-]{0,128}")


def _safe(value, budget, depth=0):
    budget[0] -= 1
    if budget[0] < 0 or depth > 7:
        raise ValueError
    if value is None or type(value) in (bool, float):
        return value
    if type(value) is int and value.bit_length() <= 64:
        return value
    if type(value) is str and _LABEL.fullmatch(value):
        return value
    if is_dataclass(value):
        value = {f.name: getattr(value, f.name) for f in fields(value)}
    if isinstance(value, tuple) and hasattr(value, "_fields"):
        value = value._asdict()
    if type(value) is dict and len(value) <= 128:
        result = {}
        for key, item in value.items():
            if key in _KEYS:
                result[key] = _safe(item, budget, depth + 1)
            else:
                result["incomplete"] = "unknown fields omitted"
        return result
    if type(value) in (tuple, list) and len(value) <= 128:
        return [_safe(v, budget, depth + 1) for v in value]
    return "[omitted]"


def _providers(samples):
    for name in PROVIDERS:
        stamp, value, error = samples.get(name, (None, None, True))
        text = "unavailable"
        if not error and value is not None:
            try:
                text = json.dumps(_safe(value, [4096]), allow_nan=False, indent=2)
                if len(text) > 32768:
                    text = text[:32768] + " [incomplete]"
            except Exception:
                text = "incomplete"
        yield f"{name} sampled_ns={stamp} {text}"


def _resources(directory):
    yield f"Linux sampled later monotonic_ns={monotonic_ns()}"
    try:
        with open("/proc/uptime") as stream:
            yield f"boot_uptime_s={float(stream.read(128).split()[0])}"
    except (OSError, ValueError, IndexError):
        yield "boot_uptime_s unavailable"
    try:
        with open("/proc/self/status") as stream:
            for line in stream.read(16384).splitlines():
                if line.startswith(("VmRSS:", "VmHWM:", "VmSize:", "Threads:")):
                    yield line
        with open("/proc/meminfo") as stream:
            for line in stream.read(1024).splitlines():
                if line.startswith(("MemTotal:", "MemAvailable:")):
                    yield line
    except OSError:
        yield "memory/threads incomplete"
    try:
        cpu = os.times()
        yield f"process user_s={cpu.user} system_s={cpu.system}"
    except OSError:
        yield "process CPU unavailable"
    try:
        with os.scandir("/proc/self/fd") as entries:
            count = sum(1 for _ in islice(entries, 4097))
            yield f"open_fds~={count if count <= 4096 else '>4096'}"
    except OSError:
        yield "open_fds unavailable"
    try:
        yield f"storage_available_bytes={shutil.disk_usage(directory).free}"
    except OSError:
        yield "storage unavailable"


@dataclass(frozen=True)
class Snapshot:
    reason: str
    wall: int
    stamp: int
    uptime: float
    identity: tuple
    history: tuple
    counters: tuple
    samples: dict


def _event(record):
    definition = d.CATALOG[record.number]
    # Producers supply only catalog aliases, numeric facts and fixed labels.
    # Reject unexpected strings at export too (addresses, URLs, controls).
    if any(type(arg) is str and not _LABEL.fullmatch(arg) for arg in record.args):
        record = record._replace(args=tuple(_safe(arg, [1]) for arg in record.args))
    return (f"{record.sequence} {record.time_ns} {record.number} {definition.symbol} "
            + d.render(record).replace("\n", " ").replace("\r", " "))


def render(snapshot, directory, suppressed=0, state="manual", later=(), invocation=None, terminal=None):
    utc = datetime.fromtimestamp(snapshot.wall / 1e9, timezone.utc)
    boot, run, revision, activation = snapshot.identity
    capacity, overwrites, rejected, dropped, errors = snapshot.counters
    lines = [HEADER, f"reason={snapshot.reason} utc={utc.isoformat()} monotonic_ns={snapshot.stamp}",
             f"boot={boot} run={run} run_uptime_s={snapshot.uptime:.3f} revision={revision} activation={activation}",
             f"capacity={capacity} occupancy={len(snapshot.history)} overwrites={overwrites} rejected={rejected}",
             f"console_dropped={dropped} console_errors={errors} suppressed={suppressed} persistence={state}",
             "Capture samples (progress = ticket, zero-based step, phase, due_s, outcome)",
             *_providers(snapshot.samples), *_resources(directory)]
    followup = []
    if later:
        if snapshot.history and later[0].sequence != snapshot.history[-1].sequence + 1:
            followup.append("[incomplete: gap before later events]")
        followup.append("Later events across all owners (match invocation, owner or generation)")
        followup.extend(map(_event, later))
    if invocation is not None:
        if terminal is None:
            followup.append(f"[incomplete: terminal not observed for i={invocation} at report cutoff]")
        elif terminal not in later and terminal != snapshot.history[-1]:
            followup.extend(("Separate incident terminal (outside general window)", _event(terminal)))
    lines.append("Flight Recorder through capture | sequence monotonic_ns ID symbol details")
    head = ("\n".join(lines) + "\n").encode()
    end = b"".join((line + "\n").encode() for line in followup)
    remaining = LIMIT - len(head) - len(end) - 80
    tail = []
    for record in reversed(snapshot.history):
        line = (_event(record) + "\n").encode()
        if len(line) > remaining:
            head += b"[incomplete: oldest records omitted]\n"
            break
        tail.append(line)
        remaining -= len(line)
    return head + b"".join(reversed(tail)) + end


def _files(directory):
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError
    files = []
    for index in range(SLOTS):
        path = directory / f"incident-{index}.txt"
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise PermissionError
        files.append((info.st_mtime_ns, path))
    return sorted(files, reverse=True)


def _sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def retain(directory, data):
    if len(data) > LIMIT:
        raise ValueError
    try:
        directory.mkdir(mode=0o700)
    except FileExistsError:
        pass
    else:
        _sync_directory(directory.parent)
    files = _files(directory)
    if files and time_ns() - files[0][0] < WRITE_INTERVAL * 10**9:
        return "rate-limited"
    used = {path for _, path in files}
    for index in range(SLOTS):
        target = directory / f"incident-{index}.txt"
        if target not in used:
            break
    else:
        target = files[-1][1]  # Replace the oldest without moving the others.
    temp = directory / ".pending"
    temp.unlink(missing_ok=True)
    try:
        with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
            if stream.write(data) != len(data):
                raise OSError
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, target)
        _sync_directory(directory)
        return "saved"
    finally:
        temp.unlink(missing_ok=True)


def retrieve(directory, rank):
    files = _files(directory)
    if not 1 <= rank <= len(files):
        raise FileNotFoundError
    with os.fdopen(os.open(files[rank - 1][1], os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT or not data.startswith((HEADER + "\n").encode()):
        raise ValueError
    return data


def _worker(function, *args):
    """Only for the two admitted jobs. asyncio.run joins default executor threads."""
    result = Future()

    def run():
        if not result.set_running_or_notify_cancel():
            return
        try:
            result.set_result(function(*args))
        except Exception as error:
            result.set_exception(error)

    Thread(target=run, name="diagnostic-report", daemon=True).start()
    return asyncio.wrap_future(result)


def _archive(directory, snapshot, suppressed, later, invocation, terminal):
    data = render(snapshot, directory.parent, suppressed, "archive snapshot", later, invocation, terminal)
    return retain(directory, data)


class Captures:
    def __init__(self, path, identity):
        self.directory = Path(path).parent / ".clonker-incidents"
        self.identity = identity
        self.started = monotonic_ns()
        self.manual = self.latest = None
        self.writer = self.reader = None
        self.closing = asyncio.Event()
        self.last = self.attempt = None
        self.suppressed = 0
        self.state = "pending"
        self.later = ()

    def snapshot(self, reason):
        stamp = monotonic_ns()
        wall = time_ns()
        ring, console = d.recorder, d.console
        counts = (ring.capacity, ring.overwrites, ring.rejected,
                  console.dropped if console else "off", console.errors if console else "off")
        return Snapshot(reason, wall, stamp, (stamp - self.started) / 1e9,
                        self.identity(), ring.snapshot(), counts,
                        {n: (t, v, e) for n, t, v, e in d.providers.sample() if n in PROVIDERS})

    def trigger(self, definition, record=None):
        now = monotonic_ns()
        previous = self.last
        self.last = now
        busy = self.writer and not self.writer.done()
        if self.latest and (now - previous < QUIET * 10**9 or busy):
            self.suppressed += 1
            return
        self.latest = self.snapshot(definition.symbol)
        # Only validated, invocation-bearing events can select a terminal.
        self.invocation = (record.args[0] if record and definition.fields[:1] == ("invocation",)
                           else None)
        d.recorder.pinned_invocation = self.invocation
        d.recorder.terminal = record if definition is d.TERMINAL else None
        self.suppressed = 0
        self.later = ()
        self.state = "pending"
        self.writer = asyncio.create_task(self._preserve())

    def _followup(self):
        last = self.latest.history[-1].sequence if self.latest.history else 0
        return tuple(r for r in d.recorder.snapshot()[-128:] if r.sequence > last)

    async def _preserve(self):
        try:
            with suppress(TimeoutError):
                async with asyncio.timeout(FOLLOW):
                    await self.closing.wait()
            self.later = self._followup()
            now = monotonic_ns()
            if self.attempt is not None and now - self.attempt < WRITE_INTERVAL * 10**9:
                self.state = "rate-limited"
                return
            self.attempt = now
            self.state = await _worker(_archive, self.directory, self.latest,
                                       self.suppressed, self.later, self.invocation, d.recorder.terminal)
        except Exception:
            self.state = "failed"

    async def finish(self, deadline):
        """Spend only leftover shutdown time, never cancel or retry a disk write."""
        if self.writer and not self.writer.done():
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining > 0:
                with suppress(asyncio.CancelledError):
                    await asyncio.wait({self.writer}, timeout=min(EXIT_GRACE, remaining))

    async def download(self, slot):
        if self.reader and not self.reader.done():
            raise BlockingIOError
        if slot == "capture":
            self.manual = self.snapshot("manual")
            job = render, self.manual, self.directory.parent
        elif slot == "latest" and self.latest:
            followup = self._followup() if self.state == "pending" else self.later
            job = (render, self.latest, self.directory.parent, self.suppressed,
                   self.state, followup, self.invocation, d.recorder.terminal)
        else:
            job = retrieve, self.directory, 1 if slot == "latest" else int(slot)
        self.reader = _worker(*job)
        # A disconnected client must not free admission while its worker runs.
        self.reader.add_done_callback(lambda t: None if t.cancelled() else t.exception())
        return await asyncio.shield(self.reader)
