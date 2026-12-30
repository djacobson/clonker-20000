"""Application simulation, Linux subprocess signals and loopback device owners."""

import asyncio
import json
from functools import partial
from pathlib import Path
import signal
import sys
import tempfile
from unittest.mock import AsyncMock, patch

from engineering.probes.catalog_capture import capture
from clonker import config_json, main
from clonker.controls import Controls
from clonker.main import CONFIG, RUN
from engineering.probes.qualify_036 import Loopback, MUTE


class Listener:
    def __init__(self):
        self.start = AsyncMock()
        self.close = AsyncMock()


async def until(check):
    async with asyncio.timeout(3):
        while not check():
            await asyncio.sleep(.001)


class Lifecycle(Loopback):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "private.json"
        self.r = main.Requests()
        self.sites = []
        # Redirect the fixed Denon service port to the ephemeral TCP peer.
        self.router = main.DeviceRouter
        self.enterContext(patch.object(main, "DeviceRouter",
                                       partial(self.router, denon_port=self.tcp_port)))

    def write(self, suffix=""):
        path = Path(str(self.path) + suffix)
        path.write_text(config_json.to_json(self.data))

    def listener(self):
        site = Listener()
        self.sites.append(site)
        return site

    async def launch(self, factory=None):
        self.write()
        self.task = asyncio.create_task(main.run(self.path, self.r, factory or self.listener))
        self.addAsyncCleanup(self.finish)
        await until(lambda: self.r.accepting or self.task.done())
        self.assertTrue(self.r.accepting)
        return self.r.active

    async def finish(self):
        self.r.shutdown()
        return await asyncio.wait_for(asyncio.shield(self.task), 3)

    async def mode(self, mode):
        self.r.request_mode(mode)
        self.r.request_mode(mode)
        await until(lambda: self.r.actual == mode)

    async def test_application_provider(self):
        def sample():
            return next(value for name, _, value, error in main.diagnostics.providers.sample()
                        if name == "application" and error is None)

        graph = await self.launch()
        ticket = graph.dispatcher.submit("home", delay=60)
        stats = sample()
        self.assertEqual(stats["identity"], self.r.identity)
        self.assertEqual(stats["queue"]["pending"], 1)
        self.assertEqual(stats["controls"]["room"], ticket.room_id)
        self.assertEqual(stats["progress"][0][:3], (ticket, 0, "pending"))
        self.assertEqual(await self.finish(), 0)
        self.assertIsNone(sample())

    async def test_cycles(self):
        before = asyncio.all_tasks()
        graph = await self.launch()
        self.assertEqual(self.r.actual, RUN)
        self.assertIs(graph.dispatcher._executor, graph.router)
        self.assertIs(graph.router._config, graph.candidate.config)
        self.assertEqual(graph.router.wake, graph.dispatcher.wake)
        self.assertIs(graph.controls._dispatcher, graph.dispatcher)
        self.path.unlink()
        descriptors = len(list(Path("/proc/self/fd").iterdir()))
        for i in range(50):
            await self.mode(CONFIG)
            self.assertIs(self.r.admin, self.sites[i])
            await self.mode(RUN)
            self.assertIsNone(self.r.admin)
            self.assertIs(graph, self.r.active)
        self.assertEqual(len(self.sites), 50)
        for site in self.sites:
            site.start.assert_awaited_once()
            site.close.assert_awaited_once()
        self.assertFalse(self.clients)
        self.assertEqual(descriptors, len(list(Path("/proc/self/fd").iterdir())))
        self.assertEqual(await self.finish(), 0)
        self.assertEqual(before, asyncio.all_tasks())

    async def test_recovery(self):
        self.path.write_text("bad-canary")
        for suffix in (".bak.old", ".bak"):
            self.write(suffix)
            r = main.Requests(CONFIG)
            task = asyncio.create_task(main.run(self.path, r))
            await until(lambda: r.actual == CONFIG)
            candidate = r.active.candidate
            self.assertIsNone(r.admin)
            self.assertEqual(candidate.document, config_json.validate_config(self.data))
            self.assertEqual(candidate.canonical, Path(str(self.path) + suffix).read_bytes())
            self.assertEqual(candidate.revision, config_json.revision(self.data))
            self.assertEqual(self.path.read_text(), "bad-canary")
            r.shutdown()
            self.assertEqual(await task, 0)
            Path(str(self.path) + suffix).write_text("bad-canary")

    async def test_exhaustion(self):
        self.path.write_text('{"client_key":"secret-canary"}')
        with capture() as logs:
            self.assertEqual(await main.run(self.path, self.r, self.listener), 1)
        self.assertNotIn("secret-canary", str(logs.output))
        self.assertIn("Restore", str(logs.output))
        self.assertFalse(self.r.accepting)
        self.assertFalse(self.sites)

    async def test_canonical_overflow(self):
        step = dict(self.actions["home"], wait_after_ms=0)
        step["command"]["path"] = "/" + "é" * 500
        self.room["custom_actions"] = [
            dict(id=f"recipe-{i}", name="Large", steps=[step] * 16) for i in range(6)]
        raw = json.dumps(self.data, ensure_ascii=False).encode()
        config_json.from_json(raw)
        self.path.write_bytes(raw)
        with capture() as logs:
            self.assertEqual(await main.run(self.path, self.r), 1)
        self.assertIn("editor limits", str(logs.output))
        self.assertEqual(self.path.read_bytes(), raw)

    async def test_stop_before_publication(self):
        self.write()

        def stop(*args):
            self.r.shutdown()
            return Controls(*args)

        with patch.object(main, "Controls", side_effect=stop):
            self.assertEqual(await main.run(self.path, self.r, self.listener), 0)
        self.assertFalse(self.r.accepting)
        self.assertIsNone(self.r.actual)
        self.assertFalse(self.sites)

    async def test_partial(self):
        self.write()
        with patch.object(main, "Controls", side_effect=ValueError("secret-canary")), \
                patch.object(main.Dispatcher, "close") as dispatch, \
                patch.object(self.router, "close") as close, capture() as logs:
            self.assertEqual(await main.run(self.path, self.r), 1)
        dispatch.assert_awaited_once()
        close.assert_awaited_once()
        self.assertNotIn("secret-canary", str(logs.output))
        self.assertIsNone(self.r.active)

    async def test_reverse_twice_during_start(self):
        site = self.listener()
        gate = asyncio.Event()
        site.start.side_effect = gate.wait
        await self.launch(lambda: site if not site.close.await_count else self.listener())
        self.r.request_mode(CONFIG)
        await until(lambda: site.start.await_count)
        self.assertIsNone(self.r.admin)
        self.r.request_mode(RUN)
        self.r.request_mode(CONFIG)
        gate.set()
        await until(lambda: self.r.actual == CONFIG)
        site.close.assert_awaited_once()
        self.assertIsNot(self.r.admin, site)

    async def test_reverse_and_reenter(self):
        site = self.listener()
        bind, drain = asyncio.Event(), asyncio.Event()
        site.start.side_effect = bind.wait
        site.close.side_effect = drain.wait
        await self.launch(lambda: site if not site.close.await_count else self.listener())
        self.r.request_mode(CONFIG)
        await until(lambda: site.start.await_count)
        self.r.request_mode(RUN)
        bind.set()
        await until(lambda: site.close.await_count)
        self.assertIsNone(self.r.admin)
        self.r.request_mode(CONFIG)
        drain.set()
        await until(lambda: self.r.actual == CONFIG)
        current = self.r.admin
        self.assertIsNot(current, site)
        self.r.request_mode(RUN)
        self.assertIsNone(self.r.admin)
        self.r.request_mode(CONFIG)
        await until(lambda: self.r.admin is not None)
        current.close.assert_awaited_once()
        self.assertIsNot(current, self.r.admin)

    async def test_start_failure_then_cleanup_failure(self):
        first = self.listener()
        first.start.side_effect = OSError("secret-canary")
        self.r.request_mode(CONFIG)
        with capture() as logs:
            await self.launch(lambda: first if not first.close.await_count else self.listener())
            await until(lambda: self.r.actual == RUN)
            first.close.assert_awaited_once()
            self.r.control(Controls.select, "room-3")
            await self.mode(CONFIG)
            self.r.admin.close.side_effect = RuntimeError("secret-canary")
            self.r.request_mode(RUN)
            self.assertEqual(await self.task, 1)
        self.assertNotIn("secret-canary", str(logs.output))
        self.assertFalse(self.r.accepting)
        self.assertIsNone(self.r.admin)

    async def failed_start(self, modes, *, during_close=False):
        first = self.listener()
        fail, drain = asyncio.Event(), asyncio.Event()

        async def start():
            await fail.wait()
            raise OSError

        first.start.side_effect = start
        first.close.side_effect = drain.wait
        await self.launch(lambda: first if not first.close.await_count else self.listener())
        with capture():
            self.r.request_mode(CONFIG)
            await until(lambda: first.start.await_count)
            if during_close:
                fail.set()
                await until(lambda: first.close.await_count)
            for mode in modes:
                self.r.request_mode(mode)
            fail.set()
            await until(lambda: first.close.await_count)
            self.assertEqual(len(self.sites), 1)
            self.assertIsNone(self.r.admin)
            drain.set()
            await until(lambda: self.r.actual is not None)
        first.close.assert_awaited_once()
        self.assertTrue(self.r.accepting)
        self.assertEqual(self.r.actual, modes[-1] if modes else RUN)
        if self.r.actual == CONFIG:
            self.assertEqual(len(self.sites), 2)
            self.assertIs(self.r.admin, self.sites[1])
            self.r.admin.start.assert_awaited_once()
        else:
            self.assertEqual(len(self.sites), 1)

    async def test_failed_start_reversal(self):
        await self.failed_start([RUN, CONFIG])

    async def test_failed_start_fresh_config(self):
        await self.failed_start([CONFIG])

    async def test_failed_start_last_run(self):
        await self.failed_start([CONFIG, RUN])

    async def test_failed_start_request_during_cleanup(self):
        await self.failed_start([CONFIG], during_close=True)

    async def test_failed_start_no_retry(self):
        await self.failed_start([])

    async def cancel_owner(self, phase):
        before = asyncio.all_tasks()
        site = self.listener()
        drain, settled = asyncio.Event(), asyncio.Event()

        async def start():
            try:
                if phase == "starting":
                    await asyncio.Event().wait()
            finally:
                settled.set()

        async def close():
            self.assertTrue(settled.is_set())
            await drain.wait()

        site.start.side_effect = start
        site.close.side_effect = close
        graph = await self.launch(lambda: site)
        self.r.request_mode(CONFIG)
        await until(lambda: site.start.await_count)
        if phase != "starting":
            await until(lambda: self.r.admin is site)
        if phase == "closing":
            self.r.request_mode(RUN)
            await until(lambda: site.close.await_count)
        with capture(), patch.object(graph.dispatcher, "close",
                                             wraps=graph.dispatcher.close) as dispatch:
            self.task.cancel()
            await until(lambda: not self.r.accepting and site.close.await_count)
            self.assertIsNone(self.r.admin)
            self.r.request_mode(CONFIG)
            dispatch.assert_not_called()
            self.assertFalse(self.task.done())
            drain.set()
            self.assertEqual(await asyncio.wait_for(self.task, 2), 1)
            dispatch.assert_awaited_once()
        site.start.assert_awaited_once()
        site.close.assert_awaited_once()
        self.assertEqual(before, asyncio.all_tasks())

    async def test_cancel_starting(self):
        await self.cancel_owner("starting")

    async def test_cancel_active(self):
        await self.cancel_owner("active")

    async def test_cancel_closing(self):
        await self.cancel_owner("closing")

    async def test_mode_owner_failure(self):
        await self.launch()
        await self.mode(CONFIG)
        site = self.r.admin
        with capture(), patch.object(self.r.wake, "clear", side_effect=RuntimeError):
            self.r.request_mode(CONFIG)
            self.assertEqual(await asyncio.wait_for(self.task, 2), 1)
        site.close.assert_awaited_once()
        self.assertIsNone(self.r.admin)
        self.assertFalse(self.r.accepting)

    async def late_release(self, during_dispatch):
        graph = await self.launch()
        self.r.control(Controls.select, "room-2")
        self.r.control(Controls.press, "nav-up")
        await until(lambda: len(self.requests) == 2)
        await graph.dispatcher.join()
        self.r.control(Controls.select, "room-3")
        # Dispatcher.close calls join after synchronous global cancellation.
        owner, method = ((graph.dispatcher, "join") if during_dispatch
                         else (graph.router, "close"))
        original = getattr(owner, method)
        resume = asyncio.Event()

        async def pause():
            await resume.wait()
            await original()

        with patch.object(owner, method, side_effect=pause) as barrier:
            self.r.shutdown()
            await until(lambda: barrier.await_count)
            self.assertIn("nav-up", graph.controls._pressed)
            self.assertFalse(graph.controls._gestures)
            self.r.control(Controls.release, "nav-up")
            self.assertNotIn("nav-up", graph.controls._pressed)
            with self.assertRaises(RuntimeError):
                self.r.control(Controls.press, "nav-up")
            resume.set()
            self.assertEqual(await self.finish(), 0)
        self.assertEqual([h.split()[1] for _, h in self.requests],
                         [b"/keypress/Up", b"/keydown/Up", b"/keyup/Up"])
        self.assertIs(self.requests[1][0], self.requests[2][0])
        with self.assertRaises(RuntimeError):
            self.r.control(Controls.release, "nav-up")

    async def test_release_during_dispatch_join(self):
        await self.late_release(True)

    async def test_release_during_router_close(self):
        await self.late_release(False)

    async def test_timeout(self):
        site = self.listener()
        site.start.side_effect = asyncio.Event().wait
        with patch.object(main, "START", .02), capture():
            await self.launch(lambda: site)
            self.r.request_mode(CONFIG)
            await until(lambda: site.close.await_count)
            await until(lambda: self.r.desired == RUN)
        self.assertTrue(self.r.accepting)

    async def test_shutdown_during_start(self):
        site = self.listener()
        gate = asyncio.Event()
        site.start.side_effect = gate.wait
        await self.launch(lambda: site)
        self.r.request_mode(CONFIG)
        await until(lambda: site.start.await_count)
        self.r.shutdown()
        self.r.request_mode(CONFIG)
        gate.set()
        self.assertEqual(await self.finish(), 0)
        site.close.assert_awaited_once()
        self.assertIsNone(self.r.admin)

    async def test_overdue_cleanup(self):
        await self.launch()
        await self.mode(CONFIG)
        site = self.r.admin
        drain = asyncio.Event()
        site.close.side_effect = drain.wait
        with patch.object(main, "CLEANUP", .02), capture():
            self.r.request_mode(RUN)
            await until(lambda: site.close.await_count)
            self.r.shutdown()
            await until(lambda: self.r.active is None)
            self.assertIsNotNone(self.r.pending_cleanup)
            drain.set()
            self.assertEqual(await self.finish(), 1)
        site.close.assert_awaited_once()

    async def test_cancel_overdue_cleanup(self):
        await self.launch()
        await self.mode(CONFIG)
        site = self.r.admin
        drain = asyncio.Event()
        site.close.side_effect = drain.wait
        with patch.object(main, "CLEANUP", .02), capture():
            self.r.request_mode(RUN)
            await until(lambda: self.r.active is None)
            cleanup = self.r.pending_cleanup
            self.task.cancel()
            await asyncio.sleep(0)
            self.assertFalse(self.task.done())
            self.assertFalse(cleanup.done())
            drain.set()
            self.assertEqual(await self.finish(), 1)
            self.assertTrue(cleanup.done())
        site.close.assert_awaited_once()

    async def test_retirement_fence(self):
        graph = await self.launch()
        release = asyncio.Event()
        with patch.object(graph.dispatcher, "close", side_effect=release.wait) as dispatch, \
                patch.object(graph.router, "close", wraps=graph.router.close) as close, \
                patch.object(main, "RETIRE", .01), capture():
            self.r.shutdown()
            await until(lambda: dispatch.await_count)
            await asyncio.sleep(.03)
            close.assert_not_called()
            release.set()
            self.assertEqual(await self.finish(), 1)
            dispatch.assert_awaited_once()
            close.assert_awaited_once()

    async def test_failed_dispatch_drain(self):
        graph = await self.launch()
        with patch.object(graph.dispatcher, "close", side_effect=RuntimeError), \
                patch.object(graph.router, "close") as close, capture():
            self.assertEqual(await self.finish(), 1)
            close.assert_not_called()
        await graph.dispatcher.close()
        await graph.router.close()

    async def test_prediction_and_reuse(self):
        graph = await self.launch()
        self.r.control(Controls.activate, MUTE)
        await graph.dispatcher.join()
        peer = await self.wire(b"MUON")
        self.r.control(Controls.activate, "home")
        await graph.dispatcher.join()
        await self.mode(CONFIG)
        self.r.control(Controls.activate, MUTE)
        self.r.control(Controls.activate, "home")
        await graph.dispatcher.join()
        self.assertIs(await self.wire(b"MUOFF"), peer)
        self.assertIs(self.requests[0][0], self.requests[1][0])

    async def test_recipe(self):
        self.steps[0]["wait_after_ms"] = 300
        graph = await self.launch()
        self.r.control(Controls.run_selected)
        await until(lambda: self.requests)
        room = self.r.control(Controls.select, "room-2")
        await self.mode(CONFIG)
        await self.mode(RUN)
        self.assertIs(graph.dispatcher.room, room)
        await self.wire(b"MSQUICK1")
        await graph.dispatcher.join()

    async def test_blocked_writer(self):
        self.actions["home"]["command"]["path"] = "/block"
        graph = await self.launch()
        self.r.control(Controls.activate, "home")
        await asyncio.wait_for(self.blocked.wait(), 2)
        await self.mode(CONFIG)
        await self.mode(RUN)
        self.assertEqual(graph.dispatcher.status()["outstanding"], 1)
        self.assertEqual(await self.finish(), 0)
        self.assertEqual(graph.dispatcher.status()["outstanding"], 0)
        self.assertEqual(len(self.requests), 1)

    async def test_release_during_drain(self):
        await self.launch()
        self.r.control(Controls.select, "room-2")
        self.r.control(Controls.press, "nav-up")
        await until(lambda: len(self.requests) == 2)
        await self.mode(CONFIG)
        self.r.control(Controls.select, "room-3")
        drain = asyncio.Event()
        site = self.r.admin
        site.close.side_effect = drain.wait
        self.r.shutdown()
        await until(lambda: site.close.await_count)
        self.r.control(Controls.release, "nav-up")
        await until(lambda: len(self.requests) == 3)
        self.assertIn(b"/keyup/Up ", self.requests[-1][1])
        self.assertIs(self.requests[-1][0], self.requests[-2][0])
        drain.set()
        self.assertEqual(await self.finish(), 0)

    async def test_stop_wait_and_hold(self):
        self.steps[0]["wait_after_ms"] = 60000
        await self.launch()
        self.r.control(Controls.run_selected)
        await until(lambda: self.requests)
        self.r.control(Controls.select, "room-2")
        self.r.control(Controls.press, "nav-up")
        await until(lambda: any(b"/keydown/Up " in h for _, h in self.requests))
        self.r.control(Controls.select, "room-3")
        await self.mode(CONFIG)
        self.r.shutdown()
        with self.assertRaises(RuntimeError):
            self.r.control(Controls.activate, "home")
        self.assertEqual(await self.finish(), 0)
        self.assertTrue(self.commands.empty())
        self.assertIn(b"/keyup/Up ", self.requests[-1][1])
        self.assertIs(self.requests[-1][0], self.requests[-2][0])

    async def test_signals(self):
        self.write()
        for args, initial, stop in [((), RUN, signal.SIGTERM),
                                    (("--mode", CONFIG), CONFIG, signal.SIGINT)]:
            child = await asyncio.create_subprocess_exec(
                sys.executable, "-B", "-m", "clonker.main", "--config", str(self.path),
                *args, stderr=asyncio.subprocess.PIPE)
            try:
                async with asyncio.timeout(5):
                    for sig, mode in [(None, initial), (signal.SIGUSR2, RUN),
                                      (signal.SIGUSR1, CONFIG), (signal.SIGUSR2, RUN)]:
                        if sig is not None:
                            if mode == initial:
                                continue
                            child.send_signal(sig)
                        await child.stderr.readuntil(f"Actual mode={mode} admin=unavailable".encode())
                        initial = mode
                    child.send_signal(stop)
                    self.assertEqual(await child.wait(), 0)
                    self.assertEqual((await child.stderr.read()).count(b"Shutdown requested"), 1)
            finally:
                if child.returncode is None:
                    child.kill()
                    await child.wait()
