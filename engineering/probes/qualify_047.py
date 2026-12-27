"""Disposable Linux storage faults, process interruption and loopback saves."""

import argparse
import asyncio
from contextlib import contextmanager
from functools import partial
import errno
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from clonker import config_json, main
from clonker.controls import Controls
from clonker.system import storage
from engineering.probes import qualify_046 as lifecycle
from engineering.probes.qualify_033 import LG, MIXED, recipe
from engineering.probes.qualify_036 import Loopback, MUTE

PHASES = ("write", "flush", "file sync", "close", "verify", "replace", "directory sync")


@contextmanager
def instrument(check):
    """Report real operations in order, including the implicit context close."""
    create, sync, rename = tempfile.NamedTemporaryFile, os.fsync, os.replace
    validate = main._candidate
    target = "backup"

    class Temporary:
        def __init__(self, **kwargs):
            self.file = create(**kwargs)
            self.name = self.file.name
            if stat.S_IMODE(os.stat(self.name).st_mode) != 0o600:
                raise AssertionError("Temporary permissions")
            self.fileno = self.file.fileno

        def __enter__(self):
            return self

        def write(self, data):
            check(target, "write")
            return self.file.write(data)

        def flush(self):
            check(target, "flush")
            self.file.flush()

        def __exit__(self, *args):
            self.file.close()
            check(target, "close")

    def fsync(fd):
        nonlocal target
        directory = stat.S_ISDIR(os.fstat(fd).st_mode)
        check(target, "directory sync" if directory else "file sync")
        sync(fd)
        if directory:
            target = "primary"

    def replace(*args):
        check(target, "replace")
        rename(*args)

    def install(path, data, unused):
        def verify(raw):
            check(target, "verify")
            validate(raw)
        storage.replace_bytes(path, data, verify)

    with patch.object(tempfile, "NamedTemporaryFile", Temporary), \
            patch.object(os, "fsync", fsync), patch.object(os, "replace", replace), \
            patch.object(main, "replace_bytes", install):
        yield


def documents():
    data = recipe(MIXED)
    old = config_json.to_json(data).encode()
    data["rooms"]["room-1"]["name"] = "Changed"
    return old, config_json.to_json(data).encode()


class Storage(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "config"
        self.backup = self.path.with_suffix(".bak")
        self.old, self.new = documents()
        self.path.write_bytes(self.old)
        self.orphan = self.path.with_name("tmp-unrelated")
        self.orphan.write_bytes(b"leave alone")

    def test_order_and_permissions(self):
        events = []
        with instrument(lambda *event: events.append(event)):
            self.assertEqual(main._persist(self.path, self.old, self.new), ("durable", None))
        self.assertEqual(events, [(t, p) for t in ("backup", "primary") for p in PHASES])
        for path, raw in ((self.backup, self.old), (self.path, self.new)):
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_faults(self):
        self.backup.write_bytes(self.old)
        for target in ("backup", "primary"):
            for phase in PHASES:
                with self.subTest(target=target, phase=phase):
                    self.path.write_bytes(b"corrupt")
                    def fault(t, p):
                        if (t, p) == (target, phase):
                            raise OSError(errno.EROFS if p == "replace" else errno.ENOSPC,
                                          "secret-canary")
                    with instrument(fault):
                        result = main._persist(self.path, self.old, self.new)
                    expected = "uncertain" if phase == "directory sync" else "failed"
                    self.assertEqual(result, (expected, f"{target} {phase}"))
                    installed = target == "primary" and phase == "directory sync"
                    self.assertEqual(self.path.read_bytes(), self.new if installed else b"corrupt")
                    self.assertEqual(self.backup.read_bytes(), self.old)
                    self.assertEqual(set(self.path.parent.iterdir()),
                                     {self.path, self.backup, self.orphan})
                    self.assertEqual(self.orphan.read_bytes(), b"leave alone")

    def test_interruption(self):
        for target in ("backup", "primary"):
            for phase in (*PHASES, "durable"):
                if target == "backup" and phase == "durable":
                    continue
                with self.subTest(target=target, phase=phase):
                    self.path.write_bytes(b"bad")
                    self.backup.write_bytes(self.old)
                    child = subprocess.run([sys.executable, "-B", "-m", __name__,
                                            str(self.path), target, phase], timeout=5)
                    self.assertEqual(child.returncode, -signal.SIGKILL)
                    recovered = storage.read_validated(self.path, config_json.MAX_CONFIG_BYTES,
                                                       main._candidate)
                    installed = target == "primary" and phase in ("directory sync", "durable")
                    self.assertEqual(recovered.canonical, self.new if installed else self.old)
                    self.assertEqual(self.backup.read_bytes(), self.old)


if __name__ == "__main__":
    path, target, phase = sys.argv[1:]

    def interrupt(t, p):
        if (t, p) == (target, phase):
            os.kill(os.getpid(), signal.SIGKILL)

    with instrument(interrupt):
        main._persist(Path(path), *documents())
        interrupt("primary", "durable")


class Saves(Loopback):
    write = lifecycle.Lifecycle.write
    launch = lifecycle.Lifecycle.launch
    mode = lifecycle.Lifecycle.mode
    finish = lifecycle.Lifecycle.finish
    listener = lifecycle.Lifecycle.listener

    async def asyncSetUp(self):
        await super().asyncSetUp()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "private.json"
        self.sites = []
        self.r = main.Requests(main.CONFIG)
        self.router = main.DeviceRouter
        self.enterContext(patch.object(main, "DeviceRouter",
                                       partial(self.router, denon_port=self.tcp_port)))

    async def start_config(self):
        self.old = await self.launch()
        await lifecycle.until(lambda: self.r.admin)
        self.visit = self.r.admin
        self.previous = self.old.candidate.canonical
        self.rev = self.old.candidate.revision
        self.room["name"] = "Changed"
        self.new = config_json.to_json(self.data).encode()

    def submit(self):
        return self.r.save(self.visit, self.rev, self.new)

    def block(self, name="_persist"):
        entered = threading.Event()
        release = threading.Event()
        original = getattr(main, name)

        def paused(*args):
            entered.set()
            if not release.wait(5):
                raise TimeoutError
            return original(*args)

        self.enterContext(patch.object(main, name, paused))
        self.addAsyncCleanup(self.unblock, release)
        return entered, release

    async def unblock(self, event):
        event.set()

    async def test_rejections_and_equality(self):
        await self.start_config()
        self.r.control(Controls.activate, MUTE)
        await self.old.dispatcher.join()
        peer = await self.wire(b"MUON")
        with patch.object(main, "_build") as build, patch.object(main, "_persist") as persist:
            for revision in (None, "", 1234, "stale", "ffffffff"):
                self.assertEqual((await self.r.save(self.visit, revision, self.new)).status,
                                 "revision")
            step = dict(self.actions["home"], wait_after_ms=0)
            step["command"]["path"] = "/" + "é" * 500
            self.room["custom_actions"] = [
                dict(id=f"recipe-{i}", name="Large", steps=[step] * 16) for i in range(6)]
            compact = json.dumps(self.data, ensure_ascii=False).encode()
            config_json.from_json(compact)
            for raw in (b"{}", b"bad", compact, self.new + b" " * config_json.MAX_CONFIG_BYTES,
                        json.dumps(dict(self.data, extra=True)).encode()):
                self.assertEqual((await self.r.save(self.visit, self.rev, raw)).status, "invalid")
            result = await self.r.save(self.visit, self.rev, b"  " + self.previous)
            self.assertEqual(result, main.SaveResult("unchanged", self.rev))
            self.assertFalse(result.saved)
            self.assertIs(self.r.active, self.old)
            Path(str(self.path) + ".bak").write_bytes(self.previous)
            self.path.write_bytes(compact)
            self.assertEqual((await self.submit()).status, "failed")
            self.assertEqual(self.path.read_bytes(), compact)
            build.assert_not_called()
            persist.assert_not_called()
        self.r.control(Controls.activate, MUTE)
        await self.old.dispatcher.join()
        self.assertIs(await self.wire(b"MUOFF"), peer)

    async def test_recovered_unchanged_and_changed(self):
        for suffix in (".bak.old", ".bak"):
            self.write(suffix)
            self.path.write_bytes(b"bad")
            r = main.Requests(main.CONFIG)
            task = asyncio.create_task(main.run(self.path, r, self.listener))
            try:
                await lifecycle.until(lambda: r.admin)
                old = r.active.candidate
                result = await r.save(r.admin, old.revision, old.canonical)
                self.assertEqual(result.status, "unchanged")
                self.assertEqual(self.path.read_bytes(), b"bad")
                self.room["name"] += "x"
                result = await r.save(r.admin, old.revision, config_json.to_json(self.data).encode())
                self.assertTrue(result.saved)
                self.assertEqual(Path(str(self.path) + ".bak").read_bytes(), old.canonical)
                if suffix == ".bak.old":
                    self.assertEqual(Path(str(self.path) + suffix).read_bytes(), old.canonical)
            finally:
                r.shutdown()
                await task

    async def test_disk(self):
        await self.start_config()
        self.path.unlink()
        self.assertEqual((await self.submit()).status, "failed")
        Path(str(self.path) + ".bak").write_bytes(self.previous)
        with patch.object(Path, "open", side_effect=PermissionError("secret-canary")):
            self.assertEqual((await self.submit()).status, "failed")
        self.path.write_bytes(self.new)
        self.assertEqual((await self.r.save(self.visit, self.rev, self.previous)).status, "conflict")
        self.assertTrue(self.r.accepting)
        self.assertIs(self.r.active, self.old)

    async def test_recheck(self):
        await self.start_config()
        with patch.object(main, "_check_disk", side_effect=[True, False]):
            self.assertEqual((await self.submit()).status, "conflict")
        self.assertEqual(self.path.read_bytes(), self.previous)
        self.assertTrue(self.r.accepting)

    async def test_failed_write_preserves_session(self):
        await self.start_config()
        self.r.control(Controls.activate, MUTE)
        await self.old.dispatcher.join()
        peer = await self.wire(b"MUON")
        with patch.object(os, "replace", side_effect=OSError(errno.EROFS, "secret-canary")), \
                self.assertLogs() as logs:
            result = await self.submit()
        self.assertNotIn("secret-canary", str(logs.output))
        self.assertEqual(result.status, "failed")
        self.assertFalse(result.saved)
        self.assertIs(self.old, self.r.active)
        self.r.control(Controls.activate, MUTE)
        await self.old.dispatcher.join()
        self.assertIs(await self.wire(b"MUOFF"), peer)

    async def test_activation(self):
        await self.start_config()
        self.r.control(Controls.activate, MUTE)
        await self.old.dispatcher.join()
        self.assertTrue(self.old.dispatcher._history)
        self.r.control(Controls.scroll, 1)
        self.assertEqual(self.old.dispatcher._index, 1)
        with patch.object(config_json, "revision", return_value=self.rev):
            result = await self.submit()
        self.assertEqual(result.status, "saved")
        self.assertTrue(self.old.dispatcher._closed)
        self.assertFalse(self.r.active.dispatcher._history)
        self.assertEqual(self.r.active.dispatcher._index, 0)
        self.assertEqual(self.path.read_bytes(), self.new)
        self.r.control(Controls.select, "room-3")
        del self.data["rooms"]["room-3"]
        self.new = config_json.to_json(self.data).encode()
        self.assertEqual((await self.submit()).status, "saved")
        self.assertIs(self.r.active.dispatcher.room, self.r.active.candidate.config.rooms["room-1"])

    async def test_hold_and_recipe(self):
        self.steps[0]["wait_after_ms"] = 60000
        await self.start_config()
        self.r.control(Controls.run_selected)
        await lifecycle.until(lambda: self.requests)
        self.r.control(Controls.select, "room-2")
        self.r.control(Controls.press, "nav-up")
        await lifecycle.until(lambda: any(b"/keydown/Up " in h for _, h in self.requests))
        self.r.control(Controls.select, "room-3")
        self.assertEqual((await self.submit()).status, "saved")
        self.assertTrue(self.commands.empty())
        self.assertIn(b"/keyup/Up ", self.requests[-1][1])
        self.assertIs(self.requests[-1][0], self.requests[-2][0])
        self.assertIs(self.r.active.dispatcher.room, self.r.active.candidate.config.rooms["room-3"])

    async def test_busy_disconnect_and_mode(self):
        self.actions["home"]["command"]["path"] = "/block"
        await self.start_config()
        self.r.control(Controls.activate, "home")
        await asyncio.wait_for(self.blocked.wait(), 2)
        entered, release = self.block()
        requester = asyncio.create_task(self.submit())
        await lifecycle.until(entered.is_set)
        self.assertFalse(self.r.accepting)
        self.assertEqual((await self.submit()).status, "busy")
        requester.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await requester
        self.release.set()
        await asyncio.wait_for(self.old.dispatcher.join(), 2)
        self.r.request_mode(main.RUN)
        self.assertEqual((await self.submit()).status, "conflict")
        self.r.request_mode(main.CONFIG)
        await lifecycle.until(lambda: self.visit.close.await_count)
        self.assertIsNone(self.r.admin)
        self.assertFalse(self.r.saving.done())
        release.set()
        await lifecycle.until(lambda: self.r.admin)
        self.assertIsNot(self.r.admin, self.visit)
        self.assertEqual((await self.submit()).status, "conflict")
        self.assertTrue(self.r.accepting)
        self.assertEqual(self.r.active.candidate.canonical, self.new)

    async def test_disconnect_before_gate(self):
        await self.start_config()
        entered, release = self.block("_check_disk")
        requester = asyncio.create_task(self.submit())
        await lifecycle.until(entered.is_set)
        requester.cancel()
        self.assertTrue(self.r.accepting)
        release.set()
        self.assertEqual((await self.r.saving).status, "saved")
        self.assertTrue(requester.cancelled())

    async def test_partial_preparation(self):
        await self.start_config()

        def fail(*args):
            self.assertTrue(self.r.accepting)
            raise RuntimeError("secret-canary")

        with patch.object(main, "Controls", fail), patch.object(self.router, "close") as close, \
                self.assertLogs() as logs:
            self.assertEqual((await self.submit()).phase, "prepare")
            close.assert_awaited_once()
        self.assertNotIn("secret-canary", str(logs.output))
        self.assertIs(self.old, self.r.active)
        self.assertEqual(self.path.read_bytes(), self.previous)

    async def test_stop_preparation(self):
        await self.start_config()
        entered, release = self.block("_check_disk")
        task = asyncio.create_task(self.submit())
        await lifecycle.until(entered.is_set)
        self.r.shutdown()
        release.set()
        self.assertFalse((await task).saved)
        self.assertEqual(self.path.read_bytes(), self.previous)

    async def test_stop_writer(self):
        await self.start_config()
        entered, release = self.block()
        task = asyncio.create_task(self.submit())
        await lifecycle.until(entered.is_set)
        with patch.object(self.r, "_publish") as publish:
            self.r.shutdown()
            self.r.shutdown()
            release.set()
            self.assertEqual((await task).status, "inactive")
            self.assertEqual(await self.finish(), 1)
            publish.assert_not_called()
        self.assertEqual(self.path.read_bytes(), self.new)

    async def test_stop_at_publication(self):
        await self.start_config()
        close = self.old.router.close

        async def stop():
            await close()
            self.r.shutdown()

        with patch.object(self.old.router, "close", side_effect=stop) as retire:
            self.assertEqual((await self.submit()).status, "inactive")
            self.assertEqual(await self.finish(), 1)
            retire.assert_awaited_once()
        self.assertFalse(self.r.accepting)

    async def test_failed_retirement(self):
        await self.start_config()
        with patch.object(self.old.router, "close", side_effect=RuntimeError) as retire:
            result = await self.submit()
            self.assertEqual(result.status, "inactive")
            self.assertEqual(result.revision, config_json.revision(self.data))
            self.assertEqual(await self.finish(), 1)
            retire.assert_awaited_once()
        await self.old.router.close()

    async def test_failed_activation(self):
        await self.start_config()
        with patch.object(self.r, "_publish", side_effect=RuntimeError):
            result = await self.submit()
        self.assertTrue(result.saved)
        self.assertEqual(result.status, "inactive")
        self.assertFalse(self.r.accepting)
        self.assertEqual(await self.finish(), 1)

    async def test_uncertain_rename(self):
        await self.start_config()
        with patch.object(os, "replace", side_effect=OSError(errno.EIO, "I/O")):
            result = await self.submit()
        self.assertIsNone(result.saved)
        self.assertFalse(self.r.accepting)
        self.assertEqual(await self.finish(), 1)

    async def test_timeout(self):
        await self.start_config()
        entered, release = self.block()
        with patch.object(main, "READ", .2):
            result = await self.submit()
        self.assertTrue(entered.is_set())
        self.assertEqual(result.status, "uncertain")
        self.assertFalse(self.r.writer.done())
        self.assertFalse(self.r.accepting)
        release.set()
        self.assertEqual(await self.finish(), 1)
        self.assertEqual(self.r.writer.result()[0], "durable")
        self.assertEqual(self.path.read_bytes(), self.new)

    async def test_primary_sync_and_retirement_barriers(self):
        await self.start_config()
        sync = threading.Event()
        resume = threading.Event()
        retiring = asyncio.Event()
        finish = asyncio.Event()
        close = self.old.router.close

        def pause(target, phase):
            if (target, phase) == ("primary", "directory sync"):
                sync.set()
                if not resume.wait(5):
                    raise TimeoutError

        async def drain():
            retiring.set()
            await finish.wait()
            await close()

        with instrument(pause), patch.object(self.old.router, "close", side_effect=drain):
            task = asyncio.create_task(self.submit())
            try:
                await lifecycle.until(sync.is_set)
                self.assertFalse(task.done())
                self.assertFalse(self.old.dispatcher._closed)
                self.assertIsNone(self.r.admin)
                self.assertFalse(self.clients)
                resume.set()
                await asyncio.wait_for(retiring.wait(), 2)
                self.assertTrue(self.old.dispatcher._closed)
                self.assertIs(self.r.active, self.old)
                self.assertFalse(task.done())
                with self.assertRaises(RuntimeError):
                    self.r.control(Controls.activate, "home")
            finally:
                resume.set()
                finish.set()
            self.assertEqual((await task).status, "saved")
            self.assertIsNot(self.r.active, self.old)

    async def test_run_after_save(self):
        await self.start_config()
        entered, release = self.block()
        task = asyncio.create_task(self.submit())
        await lifecycle.until(entered.is_set)
        self.r.request_mode(main.RUN)
        await lifecycle.until(lambda: self.visit.close.await_count)
        self.assertIsNone(self.r.actual)
        release.set()
        self.assertEqual((await task).status, "saved")
        await lifecycle.until(lambda: self.r.actual == main.RUN)
        self.assertTrue(self.r.accepting)
        self.assertIsNone(self.r.admin)
        self.assertEqual((await self.submit()).status, "conflict")

    async def test_mode_owner_cancelled_during_save(self):
        await self.start_config()
        entered, release = self.block()
        requester = asyncio.create_task(self.submit())
        await lifecycle.until(entered.is_set)
        self.r.request_mode(main.RUN)
        await lifecycle.until(lambda: self.r.pending_cleanup is None and self.visit.close.await_count)
        self.task.cancel()
        await lifecycle.until(lambda: self.r.deadline is not None)
        release.set()
        self.assertEqual((await requester).status, "inactive")
        self.assertEqual(await self.finish(), 1)
        self.visit.close.assert_awaited_once()

    async def stop_signal(self, sig):
        # Exercise the production signal registration with a synthetic visit.
        self.write()
        entered, release = self.block()
        settings = argparse.Namespace(mode=main.CONFIG, config=self.path)
        run = main.run
        with patch.object(main, "Requests", return_value=self.r), \
                patch.object(main, "run", partial(run, factory=self.listener)):
            service = asyncio.create_task(main._serve(settings))
            try:
                await lifecycle.until(lambda: self.r.admin)
                self.room["name"] = "Signal"
                raw = config_json.to_json(self.data).encode()
                requester = asyncio.create_task(self.r.save(
                    self.r.admin, self.r.active.candidate.revision, raw))
                await lifecycle.until(entered.is_set)
                os.kill(os.getpid(), sig)
                await lifecycle.until(lambda: self.r.deadline is not None)
                release.set()
                self.assertEqual((await requester).status, "inactive")
                self.assertEqual(await service, 1)
                self.assertEqual(self.path.read_bytes(), raw)
                self.assertFalse(self.r.accepting)
            finally:
                release.set()
                self.r.shutdown()
                await service

    async def test_sigterm(self):
        await self.stop_signal(signal.SIGTERM)

    async def test_sigint(self):
        await self.stop_signal(signal.SIGINT)

    async def test_primary_sync_failure_with_credentials(self):
        await self.start_config()
        data = recipe(LG)
        for room in data["rooms"].values():
            for device in room["devices"].values():
                if "client_key" in device:
                    device["client_key"] = "secret-canary"
                if device["endpoint"]:
                    device["endpoint"] = "127.0.0.1"
        self.new = config_json.to_json(data).encode()
        self.assertIn(b"secret-canary", self.new)

        def fail(target, phase):
            if (target, phase) == ("primary", "directory sync"):
                raise OSError(errno.EIO, "secret-canary")

        with instrument(fail), self.assertLogs() as logs:
            self.assertEqual((await self.submit()).status, "uncertain")
            self.assertEqual(await self.finish(), 1)
        self.assertNotIn("secret-canary", str(logs.output))
        self.assertEqual(self.path.read_bytes(), self.new)
        self.assertEqual(Path(str(self.path) + ".bak").read_bytes(), self.previous)
        self.assertFalse(self.clients)

    async def test_release_during_write(self):
        await self.start_config()
        self.r.control(Controls.select, "room-2")
        self.r.control(Controls.press, "nav-up")
        await lifecycle.until(lambda: len(self.requests) == 2)
        self.r.control(Controls.select, "room-3")
        entered, release = self.block()
        task = asyncio.create_task(self.submit())
        await lifecycle.until(entered.is_set)
        self.r.control(Controls.release, "nav-up")
        await lifecycle.until(lambda: len(self.requests) == 3)
        self.assertIs(self.requests[-1][0], self.requests[-2][0])
        self.assertIn(b"/keyup/Up ", self.requests[-1][1])
        release.set()
        self.assertEqual((await task).status, "saved")
        self.assertEqual(len(self.requests), 3)
