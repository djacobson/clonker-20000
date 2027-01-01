"""Local Git releases and simulated power requests. No system bus or hardware."""

import asyncio
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from clonker.controls.physical import Physical
from clonker.controls.selectors import Selectors
from clonker.power import COMMAND, PowerOff
from deployment import appliance as admin


class Updates(unittest.TestCase):
    def setUp(self):
        root = self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.tools = root / "deployment"
        self.tools.mkdir(mode=0o700)
        self.repo = root / "repo"
        shutil.copytree("deployment", self.repo / "deployment",
                        ignore=shutil.ignore_patterns("__pycache__"))
        tool = self.tools / "appliance.py"
        shutil.copyfile(admin.__file__, tool)
        tool.chmod(0o700)
        unit = root / "clonker.service"
        shutil.copyfile("deployment/clonker.service", unit)
        unit.chmod(0o644)
        (self.repo / "clonker").mkdir()
        (self.repo / "clonker/power.py").write_text("test")
        (self.repo / "requirements.txt").write_text("fixture")
        self.git("init", "-q")
        self.old, archive = self.make("old")
        self.old_tar = self.tools / (self.old + ".tar")
        archive.rename(self.old_tar)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            admin.export(self.old_tar, Path(tmp))
            (Path(tmp) / "app").rename(root / "app")
        (self.tools / "revision").write_text(self.old)
        self.new, self.archive = self.make("new")
        self.private = {}
        for name in ("settings/service.env", "data/config.json", "data/config.json.bak",
                     "data/config.json.bak.old", "data/.clonker-incidents/slot", ".venv/bin/python"):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("private " + name)
            self.private[path] = path.stat().st_ino, path.read_bytes()
        check = admin.protected
        self.enterContext(patch.multiple(admin, ROOT=root, UNIT=unit,
                          protected=lambda p, mode=None: check(p, mode, os.getuid())))
        self.enterContext(patch.object(admin, "service", return_value=0))
        self.auth = self.enterContext(patch.object(admin, "authorization"))
        self.enterContext(patch.object(admin, "check_venv"))
        self.env = self.enterContext(patch.object(admin, "environment", return_value=b"same"))

    def git(self, *args):
        return subprocess.check_output(["git", "-C", self.repo, *args], text=True).strip()

    def make(self, name):
        (self.repo / "clonker/main.py").write_text(name)
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-qm", name)
        archive = self.root / (name + ".tar")
        self.git("archive", "-o", archive, "HEAD")
        return self.git("rev-parse", "HEAD"), archive

    def prepare(self):
        admin.lightweight("prepare", self.new, self.archive)

    def test_round_trip(self):
        self.prepare()
        admin.lightweight("verify", self.old)
        admin.lightweight("update", self.new)
        admin.lightweight("verify", self.new)
        self.assertEqual((self.root / "app/clonker/main.py").read_text(), "new")
        admin.lightweight("rollback", self.old)
        admin.lightweight("verify", self.old)
        for path, value in self.private.items():
            self.assertEqual(value, (path.stat().st_ino, path.read_bytes()))

    def test_policy_transition(self):
        tools = self.repo / "deployment"
        (tools / "appliance.py").write_bytes(b"prior tool")
        (tools / admin.RULE.name).write_bytes(b"prior rule")
        prior, archive = self.make("old")
        archive.rename(self.tools / (prior + ".tar"))
        (self.tools / "revision").write_text(prior)
        with self.assertRaises(SystemExit):
            self.prepare()
        with patch.multiple(admin, SINGLE_ACTION=prior,
                            OLD_TOOL_SHA256=hashlib.sha256(b"prior tool").hexdigest(),
                            OLD_RULE_SHA256=hashlib.sha256(b"prior rule").hexdigest()):
            with patch.object(admin, "OLD_RULE_SHA256", "wrong"), self.assertRaises(SystemExit):
                self.prepare()
            with patch.object(admin, "OLD_TOOL_SHA256", "wrong"), self.assertRaises(SystemExit):
                self.prepare()
            admin.lightweight("verify", prior)
            self.auth.assert_called_once()
            self.prepare()
            admin.lightweight("update", self.new)
            admin.lightweight("verify", self.new)

    def test_refusals(self):
        with self.assertRaises(SystemExit):
            admin.lightweight("prepare", self.new, self.old_tar)
        for name in ("requirements.txt", "deployment/clonker.service",
                     "deployment/appliance.py", "deployment/49-clonker.rules"):
            path = self.repo / name
            original = path.read_bytes()
            path.write_text("changed")
            with self.assertRaises(SystemExit):
                admin.lightweight("prepare", *self.make(path.name))
            path.write_bytes(original)
        self.auth.side_effect = SystemExit
        with self.assertRaises(SystemExit):
            self.prepare()
        self.auth.side_effect = None
        self.env.side_effect = [b"old", b"other"]
        with self.assertRaises(SystemExit):
            self.prepare()
        self.assertEqual((self.tools / "revision").read_text(), self.old)

    def test_integrity(self):
        self.prepare()
        (self.root / ".prepared/clonker/main.py").write_text("changed")
        with self.assertRaises(SystemExit):
            admin.lightweight("update", self.new)
        (self.root / "app/clonker/main.py").write_text("changed")
        with self.assertRaises(SystemExit):
            admin.lightweight("verify", self.old)

    def test_baseline_rollback(self):
        with patch.object(admin, "LEGACY", self.old):
            self.prepare()
            admin.lightweight("update", self.new)
            self.auth.reset_mock()
            admin.lightweight("rollback", self.old)
            self.auth.assert_not_called()

    def test_sync_order_and_reapplication(self):
        nested = self.repo / "clonker/sub/inner"
        nested.mkdir(parents=True)
        (nested / "file").write_text("deep")
        self.new, self.archive = self.make("nested")
        self.prepare()
        order = []
        real_sync = admin.sync
        real_exchange = admin.exchange

        def sync(path):
            real_sync(path)
            order.append(path)

        def exchange(*args):
            self.assertTrue((self.tools / "pending").exists())
            order.append("exchange")
            real_exchange(*args)

        with patch.object(admin, "sync", sync), patch.object(admin, "exchange", exchange):
            admin.lightweight("update", self.new)
        file = self.root / ".prepared/clonker/sub/inner/file"
        expected = [file, *file.parents[:5], self.tools, "exchange", self.root,
                    self.tools, self.tools, self.tools]
        self.assertEqual([item for item in order if item in expected], expected)
        admin.lightweight("rollback", self.old)
        admin.lightweight("update", self.new)
        admin.lightweight("verify", self.new)

    def test_sync_failure_before_transaction(self):
        self.prepare()
        sync = admin.sync

        def fail(path):
            if path == self.root / ".prepared/clonker":
                raise OSError
            sync(path)

        with patch.object(admin, "sync", fail), self.assertRaises(OSError):
            admin.lightweight("update", self.new)
        self.assertFalse((self.tools / "pending").exists())
        admin.lightweight("verify", self.old)

    def test_interrupted_revision_publication(self):
        self.prepare()
        publish = admin.publish

        def fail(path, value):
            publish(path, value)
            if path.name == "revision":
                raise OSError

        with patch.object(admin, "publish", fail), self.assertRaises(OSError):
            admin.lightweight("update", self.new)
        with patch.object(admin, "exchange") as exchange:
            admin.lightweight("recover", self.new)
            exchange.assert_not_called()
        admin.lightweight("verify", self.new)

    def test_interrupt_before_exchange(self):
        self.prepare()
        with patch.object(admin, "exchange", side_effect=OSError), self.assertRaises(OSError):
            admin.lightweight("update", self.new)
        admin.lightweight("recover", self.new)
        admin.lightweight("verify", self.new)

    def test_interrupt_after_exchange(self):
        self.prepare()
        exchange = admin.exchange

        def interrupt(*args):
            exchange(*args)
            raise OSError

        with patch.object(admin, "exchange", interrupt), self.assertRaises(OSError):
            admin.lightweight("update", self.new)
        with self.assertRaises(SystemExit):
            admin.lightweight("verify", self.old)
        admin.lightweight("recover", self.new)
        admin.lightweight("rollback", self.old)


class Shutdown(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.requests = SimpleNamespace(deadline=None, feedback=Mock(), accepting=False)
        self.power = self.requests.poweroff = PowerOff(self.requests)
        self.launch = self.enterContext(patch("asyncio.create_subprocess_exec", new_callable=AsyncMock))
        self.enterContext(patch("asyncio.sleep", new_callable=AsyncMock))

    def client(self, status):
        stream = asyncio.StreamReader()
        stream.feed_eof()
        return Mock(stderr=stream, returncode=status, wait=AsyncMock(return_value=status))

    async def test_sequence_and_clean_exit(self):
        physical = Physical(self.requests, None)
        from clonker.controls.selectors import CONFIG, ROOMS
        selector = Selectors({CONFIG: False, **{p: p == ROOMS[0] for p in ROOMS}},
                             physical.handle, 0, {})
        for config in (False, True, True):
            selector.config = physical.config = config
            for i, room in enumerate((2, 3, 2, 3, 2, 3)):
                selector.select(room, i * 1_000_000_000)
                physical.position(room)
            if not config:
                self.assertIsNone(self.power.task)
        self.launch.return_value = self.client(0)
        async def accepted():
            self.requests.deadline = 42
            return 0

        self.launch.return_value.wait.side_effect = accepted
        await self.power.task
        self.assertEqual(self.launch.await_args.args, COMMAND)
        self.assertEqual(self.launch.await_count, 1)
        self.requests.feedback.message.assert_called_once_with("REQUESTING OFF")

    async def test_stop_before_launch(self):
        self.power.request()
        self.power.cancel()
        await self.power.join()
        self.power.request()
        self.launch.assert_not_called()

    async def test_stop_during_request(self):
        started = asyncio.Event()

        async def wait():
            if process.returncode is None:
                started.set()
                await asyncio.Event().wait()
            return process.returncode

        process = self.client(None)
        process.wait.side_effect = wait
        process.kill.side_effect = lambda: setattr(process, "returncode", -9)
        self.launch.return_value = process
        self.power.request()
        await asyncio.wait_for(started.wait(), 2)
        self.requests.deadline = 42
        self.power.cancel()
        await self.power.join()
        self.power.request()
        self.assertEqual(self.launch.await_count, 1)
        process.kill.assert_called_once()
        self.assertEqual(process.wait.await_count, 2)
        self.requests.feedback.message.assert_called_once_with("REQUESTING OFF")

    async def test_shutdown_racing_error(self):
        async def fail(*args, **kwargs):
            self.requests.deadline = 42
            raise OSError

        self.launch.side_effect = fail
        self.power.request()
        await self.power.join()
        self.requests.feedback.message.assert_called_once_with("REQUESTING OFF")

    async def test_accepted_without_stop(self):
        self.launch.return_value = self.client(0)
        await self.failed_request("OFF UNCONFIRMED")

    async def test_denied(self):
        self.launch.return_value = self.client(1)
        await self.failed_request()

    async def test_bounded_error(self):
        stream = asyncio.StreamReader()
        stream.feed_data(b"Access denied\n\x1b" + b"x" * 9000 + b"end-marker")
        stream.feed_eof()
        self.launch.return_value = SimpleNamespace(
            stderr=stream, returncode=1, wait=AsyncMock(return_value=1))
        line = await self.failed_request()
        self.assertIn("busctl exit=1", line)
        self.assertIn("Access denied", line)
        self.assertNotIn("end-marker", line)
        self.assertNotIn("\n", line)
        self.assertNotIn("\x1b", line)
        self.assertLess(len(line), 340)
        self.assertTrue(stream.at_eof())

    async def test_missing_command(self):
        self.launch.side_effect = FileNotFoundError
        await self.failed_request()

    async def test_timeout(self):
        self.launch.side_effect = TimeoutError
        await self.failed_request("OFF UNCONFIRMED")

    async def failed_request(self, message="SHUTDOWN FAILED"):
        self.power.request()
        with self.assertLogs(level="ERROR") as logs:
            await self.power.task
        self.requests.feedback.message.assert_called_with(message)
        self.assertIsNone(self.requests.deadline)
        self.power.request()
        self.assertEqual(self.launch.await_count, 1)
        return logs.output[0]


class Prerequisites(unittest.TestCase):
    def test_service_gate(self):
        state = dict(ActiveState="inactive", LoadState="loaded", UnitFileState="disabled",
                     Result="success", ExecMainStatus="0", NoNewPrivileges="yes",
                     FragmentPath=str(admin.UNIT), DropInPaths="", NeedDaemonReload="no",
                     MainPID="0")
        with patch.object(subprocess, "check_output") as show:
            show.return_value = "\n".join(f"{k}={v}" for k, v in state.items())
            self.assertEqual(admin.service(True), 0)
            with self.assertRaises(SystemExit):
                admin.service(False, running=True)
            for name, value in (("ActiveState", "failed"), ("Result", "exit-code"),
                                ("ExecMainStatus", "42"), ("NoNewPrivileges", "no"),
                                ("DropInPaths", "/tmp/local"), ("UnitFileState", "enabled"),
                                ("NeedDaemonReload", "yes")):
                fields = {**state, name: value}
                show.return_value = "\n".join(f"{k}={v}" for k, v in fields.items())
                with self.assertRaises(SystemExit):
                    admin.service(True)
                with self.assertRaises(SystemExit):
                    admin.service(False)

    def test_pidfd_refusals(self):
        self.enterContext(patch.object(admin.pwd, "getpwnam",
                                      return_value=SimpleNamespace(pw_uid=os.getuid())))
        self.enterContext(patch.object(admin, "service", return_value=os.getpid() + 1))
        with patch.object(subprocess, "check_output") as output:
            for reply in ("", "(bba{ss}) false false 0", "(bba{ss}) true true 0",
                          "(bba{ss}) true false 0"):
                output.return_value = reply
                with self.assertRaises(SystemExit):
                    admin.check_poweroff(os.getpid())
            with patch.object(os, "pidfd_open", side_effect=OSError), self.assertRaises(OSError):
                admin.check_poweroff(os.getpid())

    def test_authorization(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        rule = Path("deployment", admin.RULE.name)
        installed = root / rule.name
        shutil.copyfile(rule, installed)
        self.enterContext(patch.multiple(admin, RULE=installed, protected=Mock()))
        self.enterContext(patch.object(admin.pwd, "getpwnam",
                                      return_value=SimpleNamespace(pw_uid=os.getuid())))
        output = self.enterContext(patch.object(subprocess, "check_output"))
        self.enterContext(patch.object(subprocess, "run"))
        self.enterContext(patch.object(admin, "service", return_value=os.getpid()))
        interface = ".PowerOff method b - -"
        output.return_value = interface
        with self.assertRaises(SystemExit):
            admin.authorization(0, root, False)
        allowed = "(bba{ss}) true false 0"
        output.side_effect = [interface, allowed, allowed, interface]
        admin.authorization(os.getpid(), root, False)
        self.assertEqual([c.args[0][-1] for c in output.call_args_list[-2:]],
                         ["org.freedesktop.login1.power-off",
                          "org.freedesktop.login1.power-off-multiple-sessions"])
        _, _, _, code, fd, uid, action = output.call_args.args[0]
        self.assertIn("CheckAuthorization", code)
        self.assertEqual(output.call_args.kwargs["pass_fds"], (int(fd),))
        self.assertEqual(uid, str(os.getuid()))
        admin.authorization(0, root, False)
        output.side_effect = [interface, allowed, "(bba{ss}) false true 0"]
        with self.assertRaises(SystemExit):
            admin.authorization(os.getpid(), root, False)
        self.assertFalse((root / "authorization").exists())
        output.side_effect = [interface, "(bba{ss}) false false 0"]
        with self.assertRaises(SystemExit):
            admin.authorization(os.getpid(), root, False)
        self.assertFalse((root / "authorization").exists())
        installed.write_text("changed")
        with self.assertRaises(SystemExit):
            admin.authorization(0, root, True)


class Process(unittest.TestCase):
    def test_sigterm_during_announcement_and_fresh_start(self):
        from clonker import main
        import signal
        import sys

        self.enterContext(patch("logging.basicConfig"))
        self.enterContext(patch.object(sys, "argv", ["clonker", "--input", "physical",
                               "--config", "/opt/clonker/data/config.json", "--no-event-console"]))
        launch = self.enterContext(patch("asyncio.create_subprocess_exec", new_callable=AsyncMock))

        async def retire(config, requests, factory):
            self.assertIsNone(requests.poweroff.task)
            requests.poweroff.request()
            requests.wake.clear()
            os.kill(os.getpid(), signal.SIGTERM)
            await asyncio.wait_for(requests.wake.wait(), 2)
            self.assertIsNotNone(requests.deadline)
            return 0

        with patch.object(main, "_run", retire):
            self.assertEqual(main.main(), 0)
            self.assertEqual(main.main(), 0)
        launch.assert_not_called()
