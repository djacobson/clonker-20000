"""Offline capture with production dispatch, private temp files and mocked CONFIG requests."""

import asyncio
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import AsyncMock, patch
import weakref

from aiohttp.test_utils import make_mocked_request

from clonker import admin_web, device_config, main
from clonker.net import http
from clonker.system import diagnostics as d, diagnostic_catalog as events, reports
from engineering.probes import test_action_history, test_fingerprints
from engineering.probes.qualify_033 import MIXED, recipe


class Reports(unittest.IsolatedAsyncioTestCase):
    execute = test_action_history.History.execute
    drain = test_action_history.History.drain

    async def asyncSetUp(self):
        await test_action_history.History.asyncSetUp(self)
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.r = main.Requests(main.CONFIG)
        self.r.boot_id = "synthetic-boot"
        self.r.run_id = "synthetic-run"
        self.r.actual = main.CONFIG
        self.r._publish(self.graph)
        self.enterContext(patch.object(main, "_current", weakref.ref(self.r)))
        self.box = self.r.reports = reports.Captures(home / "private.json", lambda: self.r.identity)
        self.enterContext(patch.object(d, "incident_handler", self.box.trigger))
        self.enterContext(patch.object(reports, "FOLLOW", .05))
        self.site = self.r.site = admin_web.Visit(
            self.r, admin_web.settings("192.168.1.2", "192.168.1.0/24"))

    async def test_application_lifecycle(self):
        path = self.box.directory.parent / "private.json"
        path.write_bytes(self.graph.candidate.canonical)
        requests = main.Requests()
        with patch.object(main, "_boot_id", return_value="test-boot"):
            task = asyncio.create_task(main.run(path, requests))
            try:
                async with asyncio.timeout(3):
                    while not requests.accepting and not task.done():
                        await asyncio.sleep(.005)
                graph = requests.active
                data = await requests.reports.download("capture")
                self.assertIn(b"boot=test-boot", data)
                self.assertIs(requests.active, graph)
                self.assertTrue(requests.accepting)
                self.assertFalse(requests.reports.directory.exists())
            finally:
                requests.shutdown()
                self.assertEqual(await task, 0)
        self.assertIsNone(d.incident_handler)
        self.assertIsNone(requests.reports.latest)

    async def test_immediate_fatal_shutdown(self):
        path = self.box.directory.parent / "private.json"
        path.write_bytes(self.graph.candidate.canonical)
        requests = main.Requests()

        async def fail(owner, factory):
            raise RuntimeError("canary 192.0.2.19")

        with (patch.object(main, "_modes", fail), patch.object(reports, "FOLLOW", 60),
              patch.object(main, "_boot_id", return_value="test-boot")):
            async with asyncio.timeout(3):
                self.assertEqual(await main.run(path, requests), 1)
        self.assertEqual(requests.reports.state, "saved")
        data = reports.retrieve(requests.reports.directory, 1)
        self.assertIn(b"reason=APPLICATION_FAILED", data)
        self.assertNotIn(b"canary", data)
        self.assertNotIn(b"192.0.2.", data)
        self.assertIn(b"SHUTDOWN_REQUESTED", data)
        self.assertIn(b"RuntimeError", data)

    async def test_shutdown_does_not_bypass_rate_limit(self):
        self.box.attempt = reports.monotonic_ns()
        d.incident(events.PAIR_UNRESOLVED, 1)
        self.r._fatal()
        await self.box.finish(self.r.deadline)
        self.assertEqual(self.box.state, "rate-limited")
        self.assertFalse(self.box.directory.exists())

    async def test_expired_shutdown_budget(self):
        self.box.writer = asyncio.create_task(asyncio.sleep(1))
        try:
            async with asyncio.timeout(.1):
                await self.box.finish(asyncio.get_running_loop().time() - 1)
            self.assertFalse(self.box.writer.done())
        finally:
            self.box.writer.cancel()

    async def test_provider_coverage(self):
        router = main.DeviceRouter(device_config.prepare(recipe(MIXED)))
        self.addAsyncCleanup(router.close)
        self.c.run_selected()
        samples = self.box.snapshot("manual").samples
        for name in ("denon", "roku", "http"):
            owners = router.statistics(name)
            self.assertTrue(owners)
            samples[name] = (1, owners, None)
        samples["denon"][1][0]["readiness"] = dict(read=1, write=1, owner=2, timer=3)
        samples["lg"][1][0]["cleanup"] = dict(parent="retired", pointer="aborted")
        samples["http"][1][0]["cleanup_error"] = http._error(OSError(5, "canary"))
        self.assertEqual(set(samples), set(reports.PROVIDERS))
        output = "\n".join(reports._providers(samples))
        for field in ("action_id", "max_late_s", "timer", "releases", "errno=5", "aborted"):
            self.assertIn(field, output)
        for marker in ("omitted", "incomplete", "unavailable", "canary", "192.0.2.", "client_key"):
            self.assertNotIn(marker, output)
        await self.drain()

    async def test_unexpected_abandonment(self):
        with patch.object(self.router, "execute", side_effect=asyncio.CancelledError):
            self.c.run_selected()
            await self.drain()
        self.assertEqual(self.box.latest.reason, "TERMINAL")
        await self.box.writer

    async def test_displaced_terminal(self):
        d.incident(events.INTERRUPTED, 42, 2, "room", "device", "UNCERTAIN", "OSError", "execute")
        d.emit(events.TERMINAL, 42, "uncertain", 2, 2, "UNCERTAIN", 4, True, 1)
        for i in range(d.CAPACITY + 1):
            d.emit(events.TERMINAL, 100+i, "completed", 1, None, "ACCEPTED", 0, False, 0)
        await self.box.writer
        self.assertEqual(len(self.box.later), 128)
        for slot in ("latest", "1"):
            data = await self.box.download(slot)
            self.assertIn(b"gap before later events", data)
            self.assertEqual(data.count(b"TERMINAL End i=42 reason=uncertain accepted=2 "
                                        b"interrupted=2 outcome=UNCERTAIN unattempted=4 "
                                        b"cleanup_failed=True"), 1)

    async def test_late_terminal(self):
        d.incident(events.CLEANUP_FAILED, 42, 0, "OSError")
        d.incident(events.CLEANUP_FAILED, 43, 0, "OSError")
        d.emit(events.TERMINAL, 43, "completed", 1, None, "ACCEPTED", 0, False, 0)
        await self.box.writer
        missing = b"terminal not observed for i=42"
        self.assertIn(missing, await self.box.download("latest"))
        d.emit(events.TERMINAL, 42, "cleanup_failed", 1, None, "ACCEPTED", 0, True, 0)
        self.assertIn(b"End i=42 reason=cleanup_failed", await self.box.download("latest"))
        self.assertIn(missing, await self.box.download("1"))

    async def test_combined(self):
        self.fault = 1
        self.c.run_selected()
        manual = await self.box.download("capture")
        await self.drain()
        await self.box.writer
        for i in range(d.CAPACITY + 1):
            d.emit(events.MODE_REQUESTED, "run")
        auto = await self.box.download("latest")
        self.assertIn(b"INTERRUPTED", auto)
        self.assertIn(b"TERMINAL", auto)
        self.assertIn(b"uncertain", auto)
        self.assertIn(b"saved", auto)
        self.assertIn(b"pending", manual)
        self.assertEqual(self.box.manual.reason, "manual")
        self.assertEqual(self.box.latest.reason, "INTERRUPTED")
        for report in (auto, manual):
            for field in ("synthetic-boot", "synthetic-run", self.d.revision, "monotonic_ns",
                          "queue", "controls", "progress", "capacity", "overwrites", "rejected",
                          "console_errors", "process user_s", "storage_available_bytes",
                          "Threads:", "open_fds", "VmRSS", "20101 ACTION_REQUEST", *reports.PROVIDERS):
                self.assertIn(field.encode(), report)
            for secret in (b"canary", b"192.0.2.", b"ssap://", b"client_key"):
                self.assertNotIn(secret, report)
        self.assertIn(b"TERMINAL", await self.box.download("1"))
        self.assertNotIn(b"INTERRUPTED", await self.box.download("capture"))
        self.assertIn(b"INTERRUPTED", await self.box.download("latest"))

    rows = test_fingerprints.Evidence.rows

    async def test_native_send_before_cleanup(self):
        await test_fingerprints.Evidence.test_denon(self)
        await self.box.writer
        data = await self.box.download("latest")
        self.assertIn(b"reason=TCP_OPERATION_FAILED", data)
        self.assertIn(b"errno=104", data)
        self.assertIn(b"TCP_CLOSE_FAILED", data)
        self.assertIn(b"errno=5", data)
        self.assertIn(b"TCP_CONNECTED", data)
        self.assertNotIn(b"canary", data)

    async def test_limits(self):
        for i in range(d.CAPACITY):
            d.emit(events.ACTION_REQUEST, i, "direct", 1, "a"*128, "b"*128, "c"*128, "d"*128, None)
        d.emit(events.MODE_REQUESTED, "192.0.2.1")
        with patch.dict(d.providers._providers, roku=lambda: [{"owner": "x"*128}]*1000):
            data = await self.box.download("capture")
        self.assertLessEqual(len(data), reports.LIMIT)
        self.assertIn(b"oldest records omitted", data)
        self.assertIn(b"MODE_REQUESTED", data)
        self.assertNotIn(b"192.0.2.1", data)

    async def test_native_burst(self):
        d.incident(events.TCP_OPERATION_FAILED, 3, 0, 1, "send", "OSError", 22, 7., "uncertain")
        for i in range(60):
            d.incident(events.TCP_CLOSE_FAILED, i, "OSError", 9)
        await self.box.writer
        data = await self.box.download("latest")
        self.assertIn(b"reason=TCP_OPERATION_FAILED", data)
        self.assertIn(b"errno=22", data)
        self.assertIn(b"TCP_CLOSE_FAILED", data)
        self.assertIn(b"suppressed=60", data)
        self.box.last -= 61 * 10**9
        d.incident(events.TCP_CLOSE_FAILED, 2, "TimeoutError", None)
        await self.box.writer
        self.assertEqual(self.box.state, "rate-limited")
        self.assertEqual(self.box.suppressed, 0)
        self.assertIn(b"errno=22", await self.box.download("1"))

    async def test_ordinary(self):
        d.emit(events.TCP_CLOSE_FAILED, 0, "OSError", 22)
        self.c.run_selected()
        self.d.cancel()
        await self.drain()
        self.c.run_selected()
        await self.drain()
        self.assertIsNone(self.box.latest)
        self.assertFalse(self.box.directory.exists())

    async def test_failed_storage_and_provider(self):
        def broken():
            raise OSError("canary")

        with (patch.dict(d.providers._providers, runtime=broken,
                         denon=lambda: {"client_key": "canary", "failure": object()}),
              patch.object(reports, "retain", side_effect=OSError("canary"))):
            self.fault = 0
            self.c.run_selected()
            await self.drain()
            await self.box.writer
            data = await self.box.download("latest")
            self.assertIn(b"persistence=failed", data)
            self.assertIn(b"unavailable", data)
            self.assertIn(b"lg sampled_ns", data)
            self.assertNotIn(b"canary", data)
            self.assertEqual(self.ends[0].outcome, "UNCERTAIN")

    async def test_rotation(self):
        folder = self.box.directory
        for i in range(5):
            content = (reports.HEADER + "\n" + str(i)).encode()
            self.assertEqual(reports.retain(folder, content), "saved")
            self.assertEqual(reports.retain(folder, content), "rate-limited")
            os.utime(reports._files(folder)[0][1], (i, i))
        self.assertEqual(len(list(folder.iterdir())), 3)
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        with patch.object(os, "replace", side_effect=OSError):
            with self.assertRaises(OSError):
                reports.retain(folder, content)
        for rank in range(1, 4):
            self.assertTrue(reports.retrieve(folder, rank).endswith(str(5-rank).encode()))
        for path in folder.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        (folder / ".pending").write_bytes(b"interrupted")
        self.assertEqual(reports.retrieve(folder, 1), content)
        self.assertEqual(reports.retain(folder, content), "saved")
        self.assertFalse((folder / ".pending").exists())

    async def request(self, method, slot, status, *, origin="http://192.168.1.2:9090",
                      peer="192.168.1.5", body=False, host="192.168.1.2:9090"):
        headers = {"Host": host}
        if origin:
            headers["Origin"] = origin
        request = make_mocked_request(method, "/api/diagnostics/" + slot, headers=headers)
        request.transport.get_extra_info.side_effect = lambda name: (peer, 80)
        with (patch.object(admin_web.web.Response, "prepare", AsyncMock()),
              patch.object(admin_web.web.Response, "write_eof", AsyncMock()),
              patch.object(type(request), "body_exists", body)):
            response = await self.site.handle(request)
        self.assertEqual(response.status, status)
        await admin_web.protect(request, response)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        if status == 200:
            self.assertEqual(response.headers["Content-Disposition"],
                             f'attachment; filename="clonker-{slot}.txt"')
            self.assertEqual(response.content_type, "text/plain")
            self.assertEqual(response.charset, "utf-8")
            self.assertIn(reports.HEADER.encode(), response.body)

    async def test_routes(self):
        await self.request("GET", "capture", 405)
        await self.request("POST", "latest", 405)
        await self.request("POST", "capture", 403, origin=None)
        await self.request("POST", "capture", 403, origin="null")
        await self.request("POST", "capture", 403, origin="http://other")
        loopback = admin_web.Visit(self.r, admin_web.settings("127.0.0.1", "127.0.0.0/8"))
        with patch.object(self.r, "site", loopback), patch.object(self, "site", loopback):
            await self.request("POST", "capture", 200, peer="127.0.0.1",
                               host="127.0.0.1:9090", origin="http://127.0.0.1:9090")
        await self.request("GET", "latest", 403, origin="http://other")
        await self.request("GET", "latest", 403, peer="10.0.0.1")
        await self.request("GET", "1", 403, host="other")
        await self.request("POST", "capture", 400, body=True)
        await self.request("GET", "2?foo=1", 400)
        await self.request("GET", "4", 404)
        await self.request("GET", "latest", 404)
        await self.request("POST", "capture", 200)
        d.incident(events.TCP_CLOSE_FAILED, 1, "OSError", 22)
        await self.box.writer
        await self.request("GET", "latest", 200, origin=None)
        await self.request("GET", "1", 200)
        with patch.object(reports, "WRITE_INTERVAL", 0):
            for _ in range(2):
                reports.retain(self.box.directory, await self.box.download("1"))
        for slot in ("2", "3"):
            await self.request("GET", slot, 200)
        self.assertIs(self.r.active, self.graph)
        self.r.request_mode(main.RUN)
        await self.request("GET", "latest", 503)

    async def test_invalidation_and_render_error(self):
        async def invalidate(slot):
            self.r.request_mode(main.RUN)
            return b"discard"

        with patch.object(reports, "render", side_effect=RuntimeError("canary")):
            await self.request("POST", "capture", 503)
        with patch.object(self.box, "download", invalidate):
            await self.request("POST", "capture", 503)
        self.assertIsNone(self.r.deadline)
        self.assertIs(self.r.active, self.graph)

    async def test_slow_worker(self):
        gate = threading.Event()
        started = asyncio.Event()
        loop = asyncio.get_running_loop()
        original = reports.render

        def block(*args):
            loop.call_soon_threadsafe(started.set)
            gate.wait(3)
            return original(*args)

        with patch.object(reports, "render", block):
            task = asyncio.create_task(self.box.download("capture"))
            try:
                await asyncio.wait_for(started.wait(), 1)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                with self.assertRaises(BlockingIOError):
                    await self.box.download("capture")
                self.c.run_selected()
                await self.drain()
                self.assertEqual(self.ends[0].reason, "completed")
            finally:
                gate.set()
            await self.box.reader
        self.assertIs(self.r.active, self.graph)


class WorkerExit(unittest.TestCase):
    def test_stalled_diagnostics_do_not_hold_process(self):
        # A default executor job can outlive both the HTTP timeout and asyncio.run.
        program = """
import asyncio, threading
from clonker.system import reports, diagnostic_catalog as events

def block(*args):
    print("blocked", flush=True)
    threading.Event().wait()

async def run():
    box = reports.Captures("unused", lambda: ("boot", "run", None, 0))
    reports.retain = reports.retrieve = block
    box.trigger(events.LOOP_FAILED)
    box.closing.set()
    try:
        await asyncio.wait_for(box.download("1"), .1)
    except TimeoutError:
        pass
    await box.finish(asyncio.get_running_loop().time() + .05)
    assert not box.writer.done()
    print("leaving", flush=True)

asyncio.run(run())
print("exited", flush=True)
"""
        result = subprocess.run([sys.executable, "-c", program], timeout=3,
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.splitlines(), ["blocked", "blocked", "leaving", "exited"])
