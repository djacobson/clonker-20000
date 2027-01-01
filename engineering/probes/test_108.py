"""Disposable appliance filesystem. No root, device, network or service access."""

import configparser
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from clonker import main
from deployment import appliance as admin


class Appliance(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(tmp)
        self.owner = os.getuid(), os.getgid()
        self.seed = self.root / "seed"
        self.files = {"settings/service.env": "test", "data/config.json": "fake key",
                      "data/config.json.bak": "older", "data/config.json.bak.old": "oldest",
                      "data/.clonker-incidents/slot": "incident"}
        for name, value in self.files.items():
            path = self.seed / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(value)

    def test_state(self):
        admin.copy_state(self.seed, self.root, self.owner)
        backup = self.root / "backup"
        backup.mkdir()
        admin.copy_state(self.root, backup, self.owner, backup=True)
        for name, value in self.files.items():
            path = backup / name
            self.assertEqual(path.read_text(), value)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
        (self.root / "data/config.json").write_text("new key")
        with self.assertRaises(SystemExit):
            admin.copy_state(backup, self.root, self.owner)
        self.assertEqual((self.root / "data/config.json").read_text(), "new key")

    def test_damaged_primary_can_be_archived(self):
        (self.seed / "data/config.json").unlink()
        admin.copy_state(self.seed, self.root, self.owner, backup=True)
        self.assertEqual((self.root / "data/config.json.bak").read_text(), "older")
        with self.assertRaises(SystemExit):
            admin.copy_state(self.seed, self.seed / "data", self.owner, backup=True)

    def test_link_rejected(self):
        (self.seed / "data/link").symlink_to("/etc/passwd")
        with self.assertRaises(SystemExit):
            admin.copy_state(self.seed, self.root, self.owner)
        self.assertFalse((self.root / "data").exists())

    def test_maintenance_gate(self):
        with patch.object(subprocess, "check_output") as show:
            for active, enabled in [("active", "disabled"), ("activating", "disabled"),
                                    ("inactive", "enabled")]:
                show.return_value = f"ActiveState={active}\nUnitFileState={enabled}"
                with self.assertRaises(SystemExit):
                    admin.stopped()
            show.return_value = "ActiveState=inactive\nUnitFileState=disabled"
            admin.stopped()
            show.side_effect = subprocess.CalledProcessError(
                4, "systemctl", output="LoadState=not-found\nActiveState=inactive")
            admin.stopped()

    def test_release_round_trip(self):
        admin.copy_state(self.seed, self.root, self.owner)
        self.enterContext(patch.object(admin, "ROOT", self.root))
        self.enterContext(patch.object(admin, "UNIT", self.root / "clonker.service"))
        repo = self.root / "source"
        shutil.copytree("deployment", repo / "deployment", ignore=shutil.ignore_patterns("__pycache__"))
        (repo / "clonker").mkdir()
        shutil.copy("requirements.txt", repo)

        def git(*args):
            return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

        git("init", "-q")
        real = subprocess.run
        calls = []

        def simulate(command, **options):
            if command[0] in ("git", "cmp"):
                return real(command, **options)
            calls.append(command)

        self.enterContext(patch.object(subprocess, "run", simulate))
        previous = os.umask(0o077)
        self.addCleanup(os.umask, previous)
        tools = self.root / "deployment"
        for version in ("one", "two"):
            (repo / "clonker/main.py").write_text(version)
            git("add", ".")
            git("-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
                "commit", "-qm", version)
            archive = self.root / (version + ".tar")
            git("archive", "-o", archive, "HEAD")
            admin.install(archive)
            revision = git("rev-parse", "HEAD")
            self.assertEqual((tools / "revision").read_text().strip(), revision)
            if version == "one":
                rollback = tools / (revision + ".tar")
        admin.install(rollback)
        self.assertEqual((self.root / "app/clonker/main.py").read_text(), "one")
        self.assertEqual((self.root / "app").stat().st_mode & 0o777, 0o755)
        self.assertEqual(admin.UNIT.stat().st_mode & 0o777, 0o644)
        self.assertEqual(tools.stat().st_mode & 0o777, 0o700)
        for name, value in self.files.items():
            self.assertEqual((self.root / name).read_text(), value)
        self.assertEqual([c for c in calls if c[0] == "systemctl"],
                         [["systemctl", "daemon-reload"]] * 3)
        self.assertIn("--only-binary=:all:", calls[1])
        self.assertEqual(calls[2][-1], "check")

    def test_unit(self):
        unit = configparser.ConfigParser(interpolation=None)
        unit.read("deployment/clonker.service")
        self.assertEqual(unit["Unit"]["After"], "network.target")
        self.assertEqual(unit["Unit"]["StartLimitIntervalSec"], "120s")
        self.assertEqual(unit["Unit"]["StartLimitBurst"], "3")
        self.assertEqual(unit["Install"]["WantedBy"], "multi-user.target")
        service = unit["Service"]
        for key, value in dict(Type="exec", User=admin.USER, Group=admin.USER,
                               SupplementaryGroups="gpio i2c", UMask="0077",
                               Restart="on-failure", RestartSec="5s", NoNewPrivileges="yes",
                               TimeoutStopSec=f"{main.STOP + 15}s").items():
            self.assertEqual(service[key], value)
        self.assertEqual(service["RestartPreventExitStatus"], str(main.EXIT_INSPECT))
        self.assertNotIn("SuccessExitStatus", service)
        self.assertNotIn("RestartForceExitStatus", service)
        self.assertEqual(service["ExecStart"],
                         "/opt/clonker/.venv/bin/python -B -s -m clonker.main --input physical "
                         "--config /opt/clonker/data/config.json --admin-address ${ADMIN_ADDRESS} "
                         "--admin-subnet ${ADMIN_SUBNET}")
