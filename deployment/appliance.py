# The Clonker 20000
# deployment/appliance.py
# Clonker Designed by David Jacobson

"""Offline administrator operations on a stopped, disabled appliance.

Install only trusted git archives. Keep each archive for explicit rollback.
State moves independently and only into an absent destination.
"""

import argparse
import grp
import os
from pathlib import Path
import pwd
import re
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path("/opt/clonker")
UNIT = Path("/etc/systemd/system/clonker.service")
USER = "clonker-svc"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def stopped():
    command = ["systemctl", "show", UNIT.name, "-p", "LoadState",
               "-p", "ActiveState", "-p", "UnitFileState"]
    try:
        state = subprocess.check_output(command, text=True)
    except subprocess.CalledProcessError as error:
        # Some systemctl versions report a missing unit with LSB status 4.
        if error.returncode != 4 or "LoadState=not-found" not in error.output.splitlines():
            raise
        state = error.output
    fields = dict(line.split("=", 1) for line in state.splitlines())
    require(fields["ActiveState"] in ("inactive", "failed") and
            fields.get("UnitFileState", "") in ("", "disabled"),
            "Stop and disable clonker.service first")


def regular_tree(directory):
    require(directory.is_dir() and not directory.is_symlink(), "Expected directory")
    for parent, dirs, files in os.walk(directory, onerror=raise_error):
        for name in dirs + files:
            item = Path(parent) / name
            require(not item.is_symlink() and (item.is_file() or item.is_dir()),
                    "Links and special files are not supported")
            yield item


def raise_error(error):
    raise error


def copy_state(source, target, owner, *, backup=False):
    data = source / "data"
    settings = source / "settings"
    require(not any(os.path.lexists(target / name) for name in ("data", "settings")),
            "Refusing to replace existing private state")
    require(not any(target.resolve().is_relative_to(tree.resolve())
                    for tree in (data, settings)), "Snapshot inside private state")
    list(regular_tree(data))
    list(regular_tree(settings))
    if not backup:
        require((data / "config.json").is_file() and
                (settings / "service.env").is_file(), "Incomplete snapshot")
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        stage = Path(tmp)
        for name in ("settings", "data"):
            tree = stage / name
            shutil.copytree(source / name, tree, symlinks=True)
            for item in [tree, *regular_tree(tree)]:
                item.chmod(0o700 if item.is_dir() else 0o600)
                if name == "data":
                    os.chown(item, *owner)
        for name in ("settings", "data"):
            (stage / name).rename(target / name)


def export(archive, stage):
    with archive.open("rb") as stream:
        commit = subprocess.check_output(["git", "get-tar-commit-id"], stdin=stream,
                                         text=True).strip()
    require(re.fullmatch("[a-f0-9]{40}", commit), "Need a git commit archive")
    with tarfile.open(archive, "r:") as source:
        require(all(m.isfile() or m.isdir() for m in source), "Unexpected archive entry")
        source.extractall(stage, filter="data")
    app = stage / "app"
    app.mkdir()
    for name in ("clonker", "requirements.txt"):
        (stage / name).rename(app / name)
    for item in [app, *regular_tree(app)]:
        item.chmod(0o755 if item.is_dir() else 0o644)
    return commit


def install(archive):
    admin = ROOT / "deployment"
    require(not UNIT.is_symlink(), "Inspect existing unit link")
    admin.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=admin) as tmp:
        stage = Path(tmp)
        release = stage / "release.tar"
        shutil.copyfile(archive, release)
        commit = export(release, stage)
        saved = admin / (commit + ".tar")
        if not saved.exists():
            release.rename(saved)
        else:
            subprocess.run(["cmp", release, saved], check=True)

        # A partial rebuild must never advertise a successful revision.
        record = admin / "revision"
        record.unlink(missing_ok=True)
        venv = ROOT / ".venv"
        python = venv / "bin/python"
        os.umask(0o022)
        try:
            subprocess.run(["/usr/bin/python3", "-I", "-m", "venv", "--clear", venv], check=True)
            pip = [python, "-I", "-m", "pip"]
            subprocess.run([*pip, "install", "--only-binary=:all:", "-r",
                            stage / "app/requirements.txt"], check=True)
            subprocess.run([*pip, "check"], check=True)
        finally:
            os.umask(0o077)

        app = ROOT / "app"
        if app.exists():
            app.rename(stage / "old")
        (stage / "app").rename(app)
        tools = stage / "deployment"
        for name, dest, mode in (("appliance.py", admin / "appliance.py", 0o700),
                                 (UNIT.name, UNIT, 0o644)):
            shutil.copyfile(tools / name, dest)
            dest.chmod(mode)
        subprocess.run(["systemctl", "daemon-reload"], check=True)
        record.write_text(commit + "\n")
        print("Installed", commit, "disabled and stopped")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("install", "backup", "restore"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    require(os.geteuid() == 0, "Run as root")
    os.umask(0o077)
    stopped()
    account = pwd.getpwnam(USER)
    require(account.pw_uid != 0 and account.pw_gid == grp.getgrnam(USER).gr_gid
            and account.pw_shell == "/usr/sbin/nologin"
            and set(os.getgrouplist(USER, account.pw_gid)) == {account.pw_gid},
            "Check dedicated account and groups")
    if not ROOT.exists():
        ROOT.mkdir()
        ROOT.chmod(0o755)
    require(not ROOT.is_symlink() and ROOT.stat().st_uid == 0 and
            ROOT.stat().st_mode & 0o777 == 0o755, "Check appliance root")
    if args.operation == "install":
        install(args.path)
    elif args.operation == "backup":
        args.path.mkdir(mode=0o700)
        copy_state(ROOT, args.path, (0, 0), backup=True)
    else:
        copy_state(args.path, ROOT, (account.pw_uid, account.pw_gid))


if __name__ == "__main__":
    main()
