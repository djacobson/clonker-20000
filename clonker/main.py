# The Clonker 20000
# clonker/main.py
# Clonker Designed by David Jacobson

"""Compose one fixed execution graph on the Linux application loop.

Inputs notify Requests synchronously. Only the loop's mode owner starts
and retires administrative visits. Device cleanup remains with dispatch
and the router, independent of ordinary mode changes.
"""

import argparse
import asyncio
import logging
from pathlib import Path
import signal
from typing import NamedTuple

from clonker import config_json, device_config
from clonker.actions import Dispatcher
from clonker.controls import Controls
from clonker.device_router import DeviceRouter
from clonker.system.storage import read_validated

RUN, CONFIG = "run", "config"
# Provisional seconds pending measurements on the controller.
READ, START, CLEANUP, RETIRE, STOP = 10, 5, 5, 10, 30
_log = logging.getLogger(__name__)


class Candidate(NamedTuple):
    document: dict
    canonical: bytes
    revision: str
    config: device_config.Config


def _candidate(raw):
    data = config_json.from_json(raw)
    try:
        canonical = config_json.to_json(data).encode("utf-8")
    except ValueError:
        _log.error("Cannot represent configuration within editor limits")
        raise
    return Candidate(data, canonical, config_json.revision(data), device_config.prepare(data))


class Graph(NamedTuple):
    candidate: Candidate
    router: DeviceRouter
    dispatcher: Dispatcher
    controls: Controls


class Requests:
    """Loop-local notifications and admission. One instance per run."""

    def __init__(self, mode=RUN):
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
        self.request_mode(mode)

    @property
    def admin(self):
        """Only the current, fully started visit may admit requests."""
        return self.site if self.actual == CONFIG and not self.invalidated else None

    def request_mode(self, mode):
        if self.deadline is not None:
            return
        if mode not in (RUN, CONFIG):
            raise ValueError("Expected run or config")
        self.generation += 1
        if mode == RUN:
            self.invalidated = True
        self.desired = mode
        _log.info("Requested mode=%s", mode)
        self.wake.set()

    def shutdown(self):
        if self.deadline is None:
            self.deadline = asyncio.get_running_loop().time() + STOP
            self.accepting = False
            self.invalidated = True
            self.wake.set()
            _log.info("Shutdown requested")

    def control(self, method, *args):
        """Pass a trusted Controls method and its normalized input."""
        # After global cancellation, release only clears the local edge latch.
        if not self.accepting and not (self.active and method is Controls.release):
            raise RuntimeError("Command admission closed")
        return method(self.active.controls, *args)


def _feedback(phase, room, subject, ticket):
    _log.debug("Control phase=%s", phase)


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
            requests.shutdown()
            _log.error("Administrative cleanup overdue, closure uncertain")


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
        _log.error("Administrative startup failed (%s)", type(error).__name__)
        if requests.generation == generation:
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
            if requests.deadline is not None:
                break
        if requests.desired == CONFIG and factory is not None and requests.site is None:
            requests.actual = None
            await _enter(requests, factory)
            if requests.deadline is not None:
                break
            if requests.site is None and requests.desired == CONFIG:
                continue
        if requests.actual != requests.desired:
            requests.actual = requests.desired
            _log.info("Actual mode=%s admin=%s", requests.actual,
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
        await router.close()


async def _retire(requests, dispatcher, router):
    task = asyncio.create_task(_close(dispatcher, router))
    deadline = min(requests.deadline, asyncio.get_running_loop().time() + RETIRE)
    try:
        await _observe(requests, task, deadline)
    except TimeoutError:
        if not task.done():
            _log.error("Retirement overdue, continuing protected cleanup")
            await _observe(requests, task, requests.deadline)
        raise


async def run(path, requests, factory=None):
    """Return a process status after a single startup and retirement."""
    router = dispatcher = None
    status = 0
    phase = "Configuration unavailable. Restore a reviewed private v5 file"
    try:
        async with asyncio.timeout(READ):
            candidate = await asyncio.to_thread(
                read_validated, path, config_json.MAX_CONFIG_BYTES, _candidate)
        phase = "Graph construction failed"
        if requests.deadline is None:
            router = DeviceRouter(candidate.config)
            dispatcher = Dispatcher(candidate.config, router)
            router.wake = dispatcher.wake
            controls = Controls(dispatcher, _feedback)
            requests.active = Graph(candidate, router, dispatcher, controls)
            if requests.deadline is None:
                requests.accepting = True
                phase = "Administrative lifecycle failed"
                await _modes(requests, factory)
    except (Exception, asyncio.CancelledError) as error:
        _log.error("%s (%s)", phase, type(error).__name__)
        status = 1
    finally:
        requests.shutdown()
        if requests.site is not None:
            try:
                await _leave(requests)
            except (Exception, asyncio.CancelledError) as error:
                _log.error("Administrative cleanup failed (%s)", type(error).__name__)
                status = 1
        try:
            await _retire(requests, dispatcher, router)
        except (Exception, asyncio.CancelledError) as error:
            _log.error("Retirement failed (%s). Inspect equipment before restart",
                       type(error).__name__)
            status = 1
        requests.active = None
        if requests.pending_cleanup is not None:
            try:
                await _observe(requests, requests.pending_cleanup, requests.deadline)
            except (Exception, asyncio.CancelledError) as error:
                _log.error("Administrative closure unverified (%s)", type(error).__name__)
    return status


async def _serve(settings):
    loop = asyncio.get_running_loop()
    requests = Requests(settings.mode)
    failed = False

    def fatal(loop, context):
        # Context and exception text can include arbitrary command data.
        nonlocal failed
        failed = True
        _log.error("Unhandled loop failure (%s)", type(context.get("exception")).__name__)
        requests.shutdown()

    loop.set_exception_handler(fatal)
    loop.add_signal_handler(signal.SIGTERM, requests.shutdown)
    loop.add_signal_handler(signal.SIGINT, requests.shutdown)
    loop.add_signal_handler(signal.SIGUSR1, requests.request_mode, CONFIG)
    loop.add_signal_handler(signal.SIGUSR2, requests.request_mode, RUN)
    status = await run(settings.config, requests)
    return 1 if failed else status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="absolute private v5 path")
    parser.add_argument("--mode", choices=(RUN, CONFIG), default=RUN)
    parser.add_argument("--log-level", choices=("INFO", "DEBUG"), default="INFO")
    settings = parser.parse_args()
    if not settings.config.is_absolute() or not settings.config.name:
        parser.error("--config requires an absolute file path")
    logging.basicConfig(level=logging.INFO)
    _log.setLevel(settings.log_level)
    return asyncio.run(_serve(settings))


if __name__ == "__main__":
    raise SystemExit(main())
