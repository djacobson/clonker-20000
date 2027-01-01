"""Exercise the owner driver without sudo, live equipment or systemd."""

from contextlib import nullcontext, redirect_stdout
from io import StringIO
import subprocess
import unittest
from unittest.mock import patch

from engineering import deploy as d

OLD, NEW = "1" * 40, "2" * 40


class Deployment(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.answer = self.enterContext(patch("builtins.input", return_value="yes"))
        self.remote = NEW
        self.ancestor_status = 1
        self.offline = self.started = False
        self.fail = None
        self.stop_status = "0"
        self.journal = ""
        self.restarts = "0"
        self.output = StringIO()
        self.enterContext(patch.object(d.os, "geteuid", return_value=1000))
        self.enterContext(patch.object(d, "open_lock", return_value=nullcontext(4)))
        self.lock = self.enterContext(patch.object(d.fcntl, "flock"))
        self.enterContext(patch.object(d.time, "sleep"))
        self.enterContext(patch.object(d.subprocess, "run", self.command))

    def command(self, args, **kwargs):
        args = tuple(args)
        self.calls.append(args)
        output = ""
        if self.fail and self.fail in args:
            return subprocess.CompletedProcess(args, 1, "", "private key material")
        if "rev-parse" in args:
            output = self.remote
        elif "merge-base" in args:
            return subprocess.CompletedProcess(args, self.ancestor_status, "", "")
        elif "--format=%s" in args:
            output = "Reviewed subject"
        elif "cat" in args and "journalctl" not in args:
            output = OLD
        elif "disable" in args:
            self.offline = True
        elif "start" in args:
            self.started = True
            self.offline = False
        elif "show" in args:
            fields = (["inactive", "dead", "disabled", "success", self.stop_status, "0", "", "0", "1"]
                      if self.offline else ["active", "running", "enabled", "success", "0",
                                            "123", ("b" if self.started else "a") * 32,
                                            self.restarts, "0"])
            output = "\n".join(f"{k}={v}" for k, v in zip(d.FIELDS, fields))
        elif "journalctl" in args:
            phase = "shutdown" if self.offline else "published"
            output = (f"#20007 IDENTITY Application {phase} boot_id=x run_id=y "
                      "active_revision=287adc27 activation_sequence=1\n" + self.journal)
        return subprocess.CompletedProcess(args, 0, output, "")

    def attempt(self, target=NEW, expected=1):
        with redirect_stdout(self.output):
            self.assertEqual(d.deploy(target), expected)
        self.assertNotIn("private key material", self.output.getvalue())
        return [word for args in self.calls for word in args if word in
                ("verify", "prepare", "disable", "update", "enable", "start", "recover", "install")]

    def test_sequence(self):
        self.assertEqual(self.attempt(expected=0),
                         ["verify", "prepare", "disable", "update", "verify", "enable", "start", "verify"])
        self.assertIn((*d.ENGINE, "update", NEW), self.calls)
        self.assertIn("SUCCESS", self.output.getvalue())

    def test_no_branch(self):
        self.attempt("main")
        self.assertFalse(self.calls)

    def test_overlap(self):
        self.lock.side_effect = BlockingIOError
        self.attempt()
        self.assertFalse(self.calls)

    def test_pending_gate(self):
        self.fail = "verify"
        self.assertEqual(self.attempt(), ["verify"])

    def test_incompatible(self):
        self.fail = "prepare"
        self.assertEqual(self.attempt(), ["verify", "prepare"])

    def test_inspect(self):
        self.journal = "#20011 INSPECT private key material"
        self.assertEqual(self.attempt(), ["verify", "prepare"])

    def test_protective_stop(self):
        self.stop_status = "42"
        self.assertEqual(self.attempt()[-1], "disable")

    def test_interrupted_update(self):
        self.fail = "update"
        self.assertEqual(self.attempt()[-1], "update")
        self.assertIn("FAILED at update", self.output.getvalue())

    def test_restart(self):
        self.restarts = "1"
        self.assertEqual(self.attempt().count("start"), 1)
        self.assertIn("FAILED at startup health", self.output.getvalue())

    def test_pinned_main(self):
        def approve(prompt):
            for item in (OLD, NEW, "Reviewed subject"):
                self.assertIn(item, self.output.getvalue())
            self.remote = "3" * 40
            return "Y"

        self.answer.side_effect = approve
        self.attempt(None, expected=0)
        self.answer.assert_called_once()
        fetch, = [args for args in self.calls if "fetch" in args]
        self.assertEqual(fetch[-1], "+refs/heads/main:refs/clonker/deploy-main")
        archive, = [args for args in self.calls if "archive" in args]
        self.assertIn(NEW, archive)
        self.assertIn((*d.ENGINE, "update", NEW), self.calls)
        self.assertEqual(sum("rev-parse" in args for args in self.calls), 1)

    def test_default_no(self):
        for answer in ("", "no", "maybe", EOFError(), KeyboardInterrupt()):
            with self.subTest(answer=answer):
                self.calls.clear()
                self.answer.side_effect = [answer]
                self.assertEqual(self.attempt(None, expected=0), ["verify"])
                self.assertFalse(any("archive" in args for args in self.calls))

    def test_current(self):
        self.remote = OLD
        self.assertEqual(self.attempt(None, expected=0), ["verify"])
        self.assertIn("Already current", self.output.getvalue())
        self.answer.assert_not_called()

    def test_older_main(self):
        self.ancestor_status = 0
        self.assertEqual(self.attempt(None), ["verify"])
        self.answer.assert_not_called()

    def test_failed_fetch_never_uses_stale_ref(self):
        self.fail = "fetch"
        self.assertEqual(self.attempt(None), [])
        self.answer.assert_not_called()

    def test_explicit_sha(self):
        self.answer.return_value = "no"
        self.assertEqual(self.attempt(NEW, expected=0), ["verify"])
        self.assertEqual(self.calls[0][-1], NEW)
        self.answer.assert_called_once()
