# The Clonker 20000
# clonker/main.py
# Clonker Designed by David Jacobson

"""Compose one active execution graph on the Linux application loop.

Inputs notify Requests synchronously. Only the loop's mode owner starts
and retires administrative visits. Device cleanup remains with dispatch
and the router, independent of ordinary mode changes. A claimed save
outlives its requester. Only a durable primary and a clean retirement
permit publication of a prepared replacement.
"""

import argparse
import asyncio
import logging
import weakref
from functools import partial
from pathlib import Path
import signal
from typing import NamedTuple
from uuid import UUID, uuid4

from clonker import config_json, device_config
from clonker.actions import Dispatcher, next_invocation
from clonker.controls import Controls
from clonker.device_router import DeviceRouter
from clonker.feedback import Feedback
from clonker.system import diagnostic_catalog as events, diagnostics, reports
from clonker.system.storage import WriteFailure, read_validated, replace_bytes

# CLI usage errors use 2. Keep this in sync with RestartPreventExitStatus.
EXIT_INSPECT = 42
RUN, CONFIG = "run", "config"
# Provisional seconds pending measurements on the controller.
READ, START, CLEANUP, RETIRE, STOP = 10, 5, 5, 10, 30


class Identity(NamedTuple):
    """Correlation metadata for this run and the currently published graph."""

    boot_id: str
    run_id: str
    active_revision: str | None
    activation_sequence: int


def _boot_id():
    try:
        value = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
        boot = UUID(value)
        if not boot.int or str(boot) != value.lower():
            raise ValueError
        return str(boot)
    except (OSError, ValueError) as error:
        diagnostics.file_event(events.BOOT_UNAVAILABLE, type(error).__name__)
        return "unavailable"


class Candidate(NamedTuple):
    document: dict
    canonical: bytes
    revision: str
    config: device_config.Config


def _candidate(raw, *, saving=False):
    data = config_json.from_json(raw)
    try:
        canonical = config_json.to_json(data).encode("utf-8")
    except ValueError:
        diagnostics.file_event(events.EDITOR_LIMIT)
        if saving:
            # A schema-valid external document may contain edits the editor
            # cannot represent. Do not silently replace it from a fallback.
            raise RuntimeError("Incompatible disk document") from None
        raise
    return Candidate(data, canonical, config_json.revision(data), device_config.prepare(data))


class Graph(NamedTuple):
    candidate: Candidate
    router: DeviceRouter
    dispatcher: Dispatcher
    controls: Controls


class SaveResult(NamedTuple):
    """Revision identifies active content on success or durable inactive content."""

    status: str
    revision: str | None = None
    phase: str | None = None

    @property
    def saved(self):
        if self.status == "uncertain":
            return None
        return self.status in ("saved", "inactive")


def _check_disk(path, expected):
    disk = read_validated(path, config_json.MAX_CONFIG_BYTES,
                          lambda raw: _candidate(raw, saving=True), strict=True)
    return disk.canonical == expected


def _persist(path, previous, proposed):
    """Worker boundary. Return only outcome and credential-free phase."""
    try:
        matches = _check_disk(path, previous)
    except (OSError, RuntimeError):
        return "failed", "recheck"
    if not matches:
        return "conflict", "disk"
    for name, destination, contents in (
        ("backup", path.with_name(path.name + ".bak"), previous),
        ("primary", path, proposed),
    ):
        try:
            replace_bytes(destination, contents, _candidate)
        except WriteFailure as error:
            status = "failed" if error.replaced is False else "uncertain"
            return status, f"{name} {error.phase}"
    return "durable", None


class Requests:
    """Loop-local notifications and admission. One instance per run."""

    def __init__(self, mode=RUN, *, physical=False, opener=None):
        self.loop_samples = 0
        self.max_late_s = 0.0
        self.run_id = str(uuid4())
        self.boot_id = "unavailable"
        self.activation_sequence = 0
        self.desired = RUN
        self.actual = None
        self.wake = asyncio.Event()
        self.deadline = None
        self.active = None
        self.accepting = False
        self.generation = 0
        self.site = None
        self.startup = None
        self.invalidated = False
        self.pending_cleanup = None
        self.saving = self.writer = None
        self.writer_revision = None
        self.reports = None
        self.conflict = self.retiring = self.inspection_required = False
        self.feedback = Feedback() if physical else None
        self.poweroff = None
        self.physical = None
        if physical:
            from clonker.controls.physical import Physical, gpio
            if mode != RUN:
                raise ValueError("Physical mode follows the CONFIG switch")
            self.physical = Physical(self, opener or gpio.acquire)
        self._mode(mode)

    @property
    def identity(self):
        revision = self.active.candidate.revision if self.active is not None else None
        return Identity(self.boot_id, self.run_id, revision, self.activation_sequence)

    def _log_identity(self, event):
        diagnostics.emit(events.IDENTITY, event, *self.identity)

    @property
    def admin(self):
        """Only the current, fully started visit may admit requests."""
        if self.accepting and self.actual == CONFIG and not self.invalidated:
            return self.site

    def request_mode(self, mode):
        # Keep signal handlers installed even when the switch has authority.
        if not self.physical:
            self._mode(mode)

    def _mode(self, mode):
        if self.deadline is not None:
            return
        if mode not in (RUN, CONFIG):
            raise ValueError("Expected run or config")
        self.generation += 1
        if mode == RUN:
            self.invalidated = True
        self.desired = mode
        diagnostics.emit(events.MODE_REQUESTED, mode)
        self.wake.set()

    def shutdown(self):
        if self.deadline is None:
            self.deadline = asyncio.get_running_loop().time() + STOP
            self.accepting = False
            self.invalidated = True
            self.wake.set()
            if self.physical:
                self.physical.pause()
                if self.physical.task:
                    self.physical.task.cancel()
            diagnostics.incident_handler = None
            diagnostics.emit(events.SHUTDOWN_REQUESTED)
            if self.reports:
                self.reports.closing.set()

    async def save(self, visit, revision, raw):
        """Submit immutable v5 JSON bytes, with editor revision supplied separately."""
        if (visit is None or self.site is not visit or self.actual != CONFIG
                or self.invalidated or self.conflict):
            return SaveResult("conflict")
        if getattr(visit, "pair", None) or (self.saving is not None and not self.saving.done()):
            return SaveResult("busy")
        if not isinstance(revision, str) or revision != self.active.candidate.revision:
            return SaveResult("revision")
        if not isinstance(raw, bytes) or len(raw) > config_json.MAX_CONFIG_BYTES:
            return SaveResult("invalid")
        self.saving = asyncio.create_task(self._save(raw))
        return await asyncio.shield(self.saving)

    async def _write(self, previous, candidate, deadline):
        if self.deadline is not None:
            return "failed", "stopping"
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            return "failed", "file budget"
        # Keep a separate handle even if the save reports uncertainty.
        self.writer_revision = candidate.revision
        self.writer = asyncio.create_task(diagnostics.file_task(
            _persist, self.path, previous, candidate.canonical))
        done, _ = await asyncio.wait([self.writer], timeout=remaining)
        if not done:
            return "uncertain", "writer timeout"
        writer, self.writer = self.writer, None
        return writer.result()

    async def _save(self, raw):
        old = self.active
        previous = old.candidate.canonical
        try:
            candidate = _candidate(raw)
        except (ValueError, TypeError, RecursionError):
            return SaveResult("invalid")
        deadline = asyncio.get_running_loop().time() + READ
        try:
            async with asyncio.timeout_at(deadline):
                matches = await diagnostics.file_task(_check_disk, self.path, previous)
        except (OSError, RuntimeError):
            return SaveResult("failed", phase="read")
        if not matches:
            self.conflict = True
            return SaveResult("conflict", phase="disk")
        if candidate.canonical == previous:
            return SaveResult("unchanged", candidate.revision)
        if self.deadline is not None:
            return SaveResult("failed", phase="stopping")
        try:
            replacement = await _build(self, candidate)
        except Exception as error:
            diagnostics.incident(events.PREPARE_FAILED, type(error).__name__)
            return SaveResult("failed", phase="prepare")

        self.accepting = False
        if self.physical:
            self.physical.pause()
        outcome, phase = "uncertain", "writer"
        try:
            outcome, phase = await self._write(previous, candidate, deadline)
            if outcome == "durable":
                phase = "retirement"
                if self.deadline is None:
                    self.retiring = True
                    await _retire(self, old.dispatcher, old.router)
                    if self.deadline is None:
                        phase = "publication"
                        self._publish(replacement)
                        if self.physical:
                            self.physical.rearm()
                        return SaveResult("saved", candidate.revision)
                outcome, phase = "inactive", "stopping"
            elif outcome == "conflict":
                self.conflict = True
        except (Exception, asyncio.CancelledError) as error:
            diagnostics.incident(events.SAVE_FAILED, phase, type(error).__name__)
            outcome = "inactive" if outcome == "durable" else "uncertain"

        revision = candidate.revision if outcome == "inactive" else None
        report = diagnostics.incident if outcome in ("failed", "uncertain") else diagnostics.emit
        report(events.SAVE_STATUS, outcome, phase, revision)
        if outcome in ("inactive", "uncertain"):
            self._fatal()
        await _discard(self, replacement.dispatcher, replacement.router)
        if self.deadline is None:
            self.accepting = True
            if self.physical:
                self.physical.rearm()
        return SaveResult(outcome, revision, phase)

    def _publish(self, graph):
        self.active = graph
        self.activation_sequence += 1
        if self.feedback:
            self.feedback.graph = self.activation_sequence
            self.feedback.message("Checking room")
        self.retiring = False
        self.accepting = True
        self._log_identity("published")

    def _fatal(self):
        self.inspection_required = True
        self.shutdown()
        diagnostics.emit(events.INSPECT)

    def control(self, method, *args):
        """Pass a trusted Controls method and its normalized input."""
        # After global cancellation, release only clears the local edge latch.
        if not self.accepting and not (self.active and method is Controls.release):
            diagnostics.emit(events.CONTROL_CLOSED, next_invocation(), self.activation_sequence)
            raise RuntimeError("Command admission closed")
        return method(self.active.controls, *args)


_current = None


def _statistics():
    requests = _current() if _current else None
    graph = requests.active if requests else None
    if graph:
        return dict(identity=requests.identity, mode=requests.actual,
                    queue=graph.dispatcher.status(), progress=graph.dispatcher.progress(),
                    controls=graph.controls.status(),
                    oled=requests.feedback.status() if requests.feedback else None)


def _component(name):
    requests = _current() if _current else None
    if requests and requests.active:
        return requests.active.router.statistics(name)


def _runtime():
    requests = _current() if _current else None
    if requests:
        return dict(samples=requests.loop_samples, max_late_s=requests.max_late_s)


def _tick(loop, requests, due):
    now = loop.time()
    requests.loop_samples += 1
    requests.max_late_s = max(requests.max_late_s, now - due)
    requests.tick = loop.call_at(now + 1, _tick, loop, requests, now + 1)


diagnostics.providers.register("application", _statistics)
diagnostics.providers.register("runtime", _runtime)
for _name in ("denon", "http", "roku", "lg"):
    diagnostics.providers.register(_name, lambda name=_name: _component(name))


async def _cleanup(site, startup=None):
    if startup is not None:
        startup.cancel()
        await asyncio.gather(startup, return_exceptions=True)
    await site.close()


async def _leave(requests):
    # Transfer ownership before yielding. Cancellation must neither repeat
    # close nor give a slow cleanup a fresh budget.
    requests.actual = None
    task = asyncio.create_task(_cleanup(requests.site, requests.startup))
    requests.site = requests.startup = None
    requests.pending_cleanup = task
    deadline = asyncio.get_running_loop().time() + CLEANUP
    try:
        await _observe(requests, task, deadline)
    finally:
        if task.done():
            requests.pending_cleanup = None
        else:
            diagnostics.incident(events.ADMIN_OVERDUE)
            requests.shutdown()


async def _enter(requests, factory):
    generation = requests.generation
    requests.invalidated = False
    try:
        requests.site = factory()
        requests.startup = asyncio.create_task(requests.site.start())
        done, _ = await asyncio.wait([requests.startup], timeout=START)
        if not done:
            raise TimeoutError
        if requests.startup.cancelled():
            raise RuntimeError("Listener cancelled startup")
        requests.startup.result()
        requests.startup = None
    except Exception as error:
        diagnostics.incident(events.ADMIN_START_FAILED, type(error).__name__)
        if requests.generation == generation and not requests.physical:
            requests.desired = RUN
        if requests.site is not None:
            await _leave(requests)
        return
    # Even a momentary RUN request invalidates this particular visit.
    if requests.invalidated:
        await _leave(requests)


async def _modes(requests, factory):
    """A factory supplies a distinct asynchronous start/close pair per visit."""
    while True:
        await requests.wake.wait()
        requests.wake.clear()
        if requests.deadline is not None:
            break
        if requests.site is not None and requests.invalidated:
            await _leave(requests)
            await _settle(requests)
            if requests.deadline is not None:
                break
        if requests.desired == CONFIG and factory is not None and requests.site is None:
            requests.actual = None
            await _enter(requests, factory)
            if requests.deadline is not None:
                break
            if requests.site is None and requests.desired == CONFIG and requests.invalidated:
                continue
        if requests.actual != requests.desired:
            if requests.physical and requests.desired == RUN and requests.physical.reader:
                requests.physical.rearm()
            requests.actual = requests.desired
            diagnostics.emit(events.MODE_ACTIVE, requests.actual,
                             "available" if requests.admin is not None else "unavailable")


async def _observe(requests, task, deadline):
    """Fence on observer cancellation, then finish observing to the same deadline."""
    loop = asyncio.get_running_loop()
    interrupted = False
    while True:
        try:
            done, _ = await asyncio.wait([task], timeout=max(0, deadline - loop.time()))
            break
        except asyncio.CancelledError:
            requests.shutdown()
            interrupted = True
    if not done:
        raise TimeoutError
    task.result()
    if interrupted:
        raise asyncio.CancelledError


async def _close(dispatcher, router):
    if dispatcher is not None:
        await dispatcher.close()
    if router is not None:
        try:
            await router.close()
        except BaseExceptionGroup as error:
            # Router gathers all owner failures, including cancelled tasks.
            raise RuntimeError("Router cleanup incomplete") from error


async def _retire(requests, dispatcher, router):
    task = asyncio.create_task(_close(dispatcher, router))
    deadline = asyncio.get_running_loop().time() + RETIRE
    if requests.deadline is not None:
        deadline = min(deadline, requests.deadline)
    try:
        await _observe(requests, task, deadline)
    except TimeoutError:
        if not task.done():
            diagnostics.incident(events.RETIRE_OVERDUE)
            requests.shutdown()
            await _observe(requests, task, requests.deadline)
        raise


async def _discard(requests, dispatcher, router):
    try:
        await _retire(requests, dispatcher, router)
    except (Exception, asyncio.CancelledError) as error:
        diagnostics.incident(events.IDLE_FAILED, type(error).__name__)
        requests._fatal()


async def _build(requests, candidate):
    router = dispatcher = None
    try:
        router = DeviceRouter(candidate.config, lg_control=True)
        output = requests.feedback
        number = requests.activation_sequence + 1
        terminal = partial(output.terminal, candidate.config.rooms) if output else None
        dispatcher = Dispatcher(candidate.config, router, graph=number, revision=candidate.revision,
                                feedback=output.step if output else None, terminal=terminal)
        router.wake = dispatcher.wake
        controls = Controls(dispatcher, partial(output.local, number) if output else None)
        if requests.active is not None:
            # Success does not yield between selection capture and the save gate.
            old = requests.active.dispatcher
            for key, room in requests.active.candidate.config.rooms.items():
                if room is old.room and key in candidate.config.rooms:
                    dispatcher.select(key)
                    break
        return Graph(candidate, router, dispatcher, controls)
    except Exception:
        await _discard(requests, dispatcher, router)
        raise


async def _settle(requests):
    if requests.saving is not None:
        # Visit cleanup has its own budget. The save owns its phase deadlines.
        if requests.deadline is None:
            await asyncio.shield(requests.saving)
        else:
            await _observe(requests, requests.saving, requests.deadline)


async def run(path, requests, factory=None):
    """Return a process status after a single startup and retirement."""
    try:
        status = await _run(path, requests, factory)
    finally:
        if requests.feedback:
            await requests.feedback.stop()
    return EXIT_INSPECT if requests.inspection_required else status


async def _run(path, requests, factory):
    global _current
    _current = weakref.ref(requests)
    loop = asyncio.get_running_loop()
    due = loop.time() + 1
    requests.tick = loop.call_at(due, _tick, loop, requests, due)
    requests.path = Path(path)
    requests.reports = reports.Captures(requests.path, lambda: _current().identity)
    if requests.deadline is None:
        diagnostics.incident_handler = requests.reports.trigger
    status = 0
    phase = "Configuration unavailable. Restore a reviewed private v5 file"
    try:
        requests.boot_id = await diagnostics.file_task(_boot_id)
        requests._log_identity("startup")
        async with asyncio.timeout(READ):
            candidate = await diagnostics.file_task(
                read_validated, path, config_json.MAX_CONFIG_BYTES, _candidate)
        phase = "Graph construction failed"
        if requests.deadline is None:
            if requests.feedback:
                await requests.feedback.start()
            graph = await _build(requests, candidate)
            if requests.deadline is not None:
                await _discard(requests, graph.dispatcher, graph.router)
            else:
                requests._publish(graph)
                if requests.physical:
                    requests.physical.start()
                phase = "Administrative lifecycle failed"
                await _modes(requests, factory)
    except (Exception, asyncio.CancelledError) as error:
        report = (diagnostics.incident if requests.active and isinstance(error, Exception)
                  else diagnostics.emit)
        report(events.APPLICATION_FAILED, phase, type(error).__name__)
        status = 1
    finally:
        requests.tick.cancel()
        requests.shutdown()
        if requests.physical and requests.physical.task:
            task = requests.physical.task
            try:
                await _observe(requests, task, requests.deadline)
            except asyncio.CancelledError:
                if not task.cancelled():
                    status = 1
            except Exception as error:
                diagnostics.emit(events.APPLICATION_FAILED, "Physical input", type(error).__name__)
                status = 1
        if requests.site is not None:
            try:
                await _leave(requests)
            except (Exception, asyncio.CancelledError) as error:
                diagnostics.emit(events.ADMIN_CLEANUP_FAILED, type(error).__name__)
                status = 1
        try:
            await _settle(requests)
        except (Exception, asyncio.CancelledError) as error:
            diagnostics.emit(events.SETTLEMENT_FAILED, type(error).__name__)
            status = 1
        try:
            # A missed settlement deadline does not transfer graph ownership.
            # A file worker alone has no graph references.
            if requests.saving is not None and not requests.saving.done():
                diagnostics.emit(events.SAVE_OVERDUE)
                status = 1
            elif requests.active is not None and not requests.retiring:
                await _retire(requests, requests.active.dispatcher, requests.active.router)
        except (Exception, asyncio.CancelledError) as error:
            diagnostics.emit(events.RETIRE_FAILED, type(error).__name__)
            status = 1
        requests._log_identity("shutdown")
        requests.active = None
        if requests.pending_cleanup is not None:
            try:
                await _observe(requests, requests.pending_cleanup, requests.deadline)
            except (Exception, asyncio.CancelledError) as error:
                diagnostics.emit(events.ADMIN_UNVERIFIED, type(error).__name__)
        writer = requests.writer
        if writer is not None:
            try:
                await _observe(requests, writer, requests.deadline)
                outcome, phase = writer.result()
                diagnostics.emit(events.LATE_WRITE, outcome, phase, requests.writer_revision)
            except (Exception, asyncio.CancelledError) as error:
                diagnostics.emit(events.WRITER_UNRESOLVED, type(error).__name__)
        await requests.reports.finish(requests.deadline)
    return status


async def _serve(path, requests, lan=None):
    loop = asyncio.get_running_loop()
    failed = False

    def fatal(loop, context):
        # Context and exception text can include arbitrary command data.
        nonlocal failed
        failed = True
        diagnostics.incident(events.LOOP_FAILED, type(context.get("exception")).__name__)
        requests.shutdown()

    def terminate():
        if requests.poweroff:
            requests.poweroff.terminated = True
        requests.shutdown()

    loop.set_exception_handler(fatal)
    loop.add_signal_handler(signal.SIGTERM, terminate)
    loop.add_signal_handler(signal.SIGINT, requests.shutdown)
    loop.add_signal_handler(signal.SIGUSR1, requests.request_mode, CONFIG)
    loop.add_signal_handler(signal.SIGUSR2, requests.request_mode, RUN)

    if lan:
        from clonker.admin_web import Visit
        status = await run(path, requests, lambda: Visit(requests, lan))
    else:
        status = await run(path, requests)
    return status or int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="absolute private v5 path")
    parser.add_argument("--input", choices=("simulated", "physical"), default="simulated")
    parser.add_argument("--mode", choices=(RUN, CONFIG), help="Simulated startup mode (default run)")
    parser.add_argument("--log-level", choices=("INFO", "DEBUG"), default="INFO")
    parser.add_argument("--no-event-console", action="store_true",
                        help="Keep catalog events in RAM only. Other logging is unchanged.")
    parser.add_argument("--admin-address", help="private IPv4 address for CONFIG")
    parser.add_argument("--admin-subnet", help="trusted IPv4 CIDR")
    parser.add_argument("--admin-hostname", help="additional allowed DNS name")
    settings = parser.parse_args()
    if settings.input == "physical" and settings.mode is not None:
        parser.error("--mode conflicts with --input physical")
    lan = None
    if settings.admin_address or settings.admin_subnet or settings.admin_hostname:
        from clonker.admin_web import settings as lan_settings
        if not settings.admin_address or not settings.admin_subnet:
            parser.error("Specify both --admin-address and --admin-subnet")
        try:
            lan = lan_settings(settings.admin_address, settings.admin_subnet,
                               settings.admin_hostname)
        except ValueError as error:
            parser.error(str(error))
    if not settings.config.is_absolute() or not settings.config.name:
        parser.error("--config requires an absolute file path")
    logging.basicConfig(level=logging.INFO)
    if not settings.no_event_console:
        try:
            diagnostics.console = diagnostics.Console(logging.getLevelNamesMapping()[settings.log_level])
        except Exception as error:
            diagnostics.emit(events.CONSOLE_UNAVAILABLE, type(error).__name__)
    requests = None
    try:
        try:
            requests = Requests(settings.mode or RUN, physical=settings.input == "physical")
            if requests.physical and settings.config == Path("/opt/clonker/data/config.json"):
                from clonker.power import PowerOff
                requests.poweroff = PowerOff(settings.config, requests)
                if requests.poweroff.blocked():
                    return EXIT_INSPECT
            status = asyncio.run(_serve(settings.config, requests, lan))
        finally:
            console, diagnostics.console = diagnostics.console, None
            if console is not None:
                console.close()
    except BaseException as error:
        # Even a cleanup cancellation or SystemExit must not re-enable restart.
        if requests is None or not (requests.inspection_required or
                                    (requests.poweroff and requests.poweroff.armed)):
            raise
        logging.error("Protective shutdown cleanup failed: %s", type(error).__name__)
        return EXIT_INSPECT
    # Runner shutdown can settle a pending save after run() has returned.
    if requests.inspection_required:
        return EXIT_INSPECT
    if requests.poweroff:
        try:
            requests.poweroff.finish(status)
            if requests.poweroff.blocked():
                return EXIT_INSPECT
        except OSError:
            logging.error("INSPECT poweroff interlock cleanup")
            return EXIT_INSPECT
    return status


if __name__ == "__main__":
    raise SystemExit(main())
