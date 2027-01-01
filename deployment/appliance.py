# The Clonker 20000
# deployment/appliance.py
# Clonker Designed by David Jacobson

"""Administrator operations. Only prepare and verify permit a running appliance.

Install only trusted git archives. Keep each archive for explicit rollback.
State moves independently and only into an absent destination.
"""

import argparse
import ctypes
import fcntl
import grp
import hashlib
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
        (admin / "previous").unlink(missing_ok=True)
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


RULE = Path("/etc/polkit-1/rules.d/49-clonker.rules")
LEGACY = "ba36572bf82b912f9c5b711000fb15a4905e651f"


def protected(path, mode=None, uid=0):
    info = path.lstat()
    require(not path.is_symlink() and info.st_uid == uid and
            not info.st_mode & 0o022 and
            (mode is None or info.st_mode & 0o7777 == mode),
            f"Inspect ownership and permissions of {path}")


def revision(value):
    require(re.fullmatch("[a-f0-9]{40}", value), "Specify the approved full commit")
    return value


def sync(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def sync_tree(tree):
    # Persist children before the directory entries that name them.
    for parent, _, files in os.walk(tree, topdown=False, onerror=raise_error):
        for name in files:
            sync(Path(parent) / name)
        sync(Path(parent))
    sync(tree.parent)


def publish(path, value):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as stream:
        stream.write(value + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(stream.name, path)
    sync(path.parent)


def manifest(tree):
    result = {}
    for path in [tree, *regular_tree(tree)]:
        protected(path, 0o755 if path.is_dir() else 0o644)
        result[path.relative_to(tree)] = (None if path.is_dir() else
                                          hashlib.sha256(path.read_bytes()).digest())
    return result


def exchange(first, second):
    # Both names always refer to whole trees. No two-rename fallback.
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    if rename(-100, os.fsencode(first), -100, os.fsencode(second), 2):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))


def service(offline, *, running=False):
    fields = ("LoadState", "ActiveState", "UnitFileState", "Result", "ExecMainStatus",
              "FragmentPath", "DropInPaths", "NeedDaemonReload", "MainPID", "NoNewPrivileges")
    output = subprocess.check_output(
        ["systemctl", "show", UNIT.name, "--all", "--property=" + ",".join(fields)], text=True)
    state = dict(line.split("=", 1) for line in output.splitlines())
    require(state["LoadState"] == "loaded" and state["FragmentPath"] == str(UNIT)
            and not state["DropInPaths"] and state["NeedDaemonReload"] == "no"
            and state["NoNewPrivileges"] == "yes", "Inspect effective unit")
    # Verification also gates the operator's explicit enable/start snippet.
    if running or (not offline and state["ActiveState"] == "active"):
        require(state["ActiveState"] == "active" and state["Result"] == "success"
                and int(state["MainPID"]) > 0, "Require a healthy running service")
    else:
        require(state["ActiveState"] == "inactive" and state["UnitFileState"] == "disabled"
                and state["Result"] == "success" and state["ExecMainStatus"] == "0"
                and state["MainPID"] == "0",
                "Require clean stop and disabled unit. Inspect failures first")
    return int(state["MainPID"])


# Reviewed transition from the installed single-action policy. Keep the
# archived tool and rule pinned, even when verifying the earlier release.
SINGLE_ACTION = "ec54ba1ac184f6e4c1f4669beb48c039a73f2cf4"
OLD_TOOL_SHA256 = "594b2f42d18190c3cae235f6f53dd17a2a94abb871974c78d5f3cc6bff8b1160"
OLD_RULE_SHA256 = "17835855bec09a7ce988b4010d0befd28f5f41673d3c9326946f4174a3d22e53"
RULE_SHA256 = "504188b8a8c1180501ff2170b8ceb622035c58d98d89808d17717613011da6dd"
ACTIONS = ("org.freedesktop.login1.power-off",
           "org.freedesktop.login1.power-off-multiple-sessions")


# polkit 126 needs a trusted PIDFD to supply system_unit and no_new_privileges.
# Only the child may replace fd 3 (the administrator can hold a lock there).
# busctl accepts descriptors starting at 3 via systemd's LISTEN_FDS protocol.
PIDFD_CHECK = """
import os, sys
fd = int(sys.argv[1])
if fd != 3:
    os.dup2(fd, 3)
os.set_inheritable(3, True)
os.environ.update(LISTEN_PID=str(os.getpid()), LISTEN_FDS="1")
os.execv("/usr/bin/busctl", [
    "busctl", "--system", "--timeout=8s", "call",
    "org.freedesktop.PolicyKit1", "/org/freedesktop/PolicyKit1/Authority",
    "org.freedesktop.PolicyKit1.Authority", "CheckAuthorization",
    "(sa{sv})sa{ss}us", "unix-process", "2", "pidfd", "h", "3", "uid", "i",
    sys.argv[2], sys.argv[3], "0", "0", ""])
"""


def check_poweroff(pid):
    uid = pwd.getpwnam(USER).pw_uid
    fd = os.pidfd_open(pid)
    try:
        require(Path(f"/proc/{pid}").stat().st_uid == uid, "Check service identity")
        for action in ACTIONS:
            result = subprocess.check_output(
                ["/usr/bin/python3", "-I", "-c", PIDFD_CHECK, str(fd), str(uid), action],
                pass_fds=(fd,), text=True)
            require(result.strip() == "(bba{ss}) true false 0",
                    f"Authorization unconfirmed for {action}")
        require(service(False, running=True) == pid, "Service changed during authorization")
    finally:
        os.close(fd)


def authorization(pid, admin, recovering):
    protected(RULE, 0o644)
    require(hashlib.sha256(RULE.read_bytes()).hexdigest() == RULE_SHA256, "Install approved poweroff rule separately")
    protected(Path("/usr/bin/busctl"))
    subprocess.run(["systemctl", "is-active", "--quiet", "systemd-logind.service"], check=True)
    interface = subprocess.check_output(
        ["/usr/bin/busctl", "--system", "introspect", "org.freedesktop.login1",
         "/org/freedesktop/login1", "org.freedesktop.login1.Manager"], text=True)
    require(re.search(r"(?m)^\.PowerOff\s+method\s+b\s", interface), "Check logind PowerOff")
    proof = admin / "authorization"
    stamp = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    policy = RULE_SHA256 + " " + str(RULE.stat().st_ctime_ns)
    stamp += " " + policy
    if pid:
        proof.unlink(missing_ok=True)
        check_poweroff(pid)
        publish(proof, stamp)
    # After power loss only finish a previously authorized, journaled exchange.
    evidence = proof.read_text().strip() if proof.is_file() else ""
    require(evidence == stamp or (recovering and evidence.endswith(" " + policy)),
            "Verify poweroff authorization with running service before stopping")


# Execute release imports and private configuration checks only as the service user.
CHECK = """
import os, sys
from pathlib import Path
from pip._vendor.packaging.requirements import Requirement
from importlib.metadata import version
assert sys.version_info[:2] == (3, 13) and sys.prefix == "/opt/clonker/.venv"
for line in Path("requirements.txt").read_text().splitlines():
    if line and not line.startswith("#"):
        req = Requirement(line)
        if not req.marker or req.marker.evaluate():
            assert version(req.name) in req.specifier
sys.path.insert(0, os.getcwd())
from clonker.main import _candidate
from clonker.admin_web import settings
settings(sys.argv[1], sys.argv[2])
print(_candidate(Path("/opt/clonker/data/config.json").read_bytes()).revision)
"""


def check_venv():
    venv = ROOT / ".venv"
    python = venv / "bin/python"
    protected(venv, 0o755)
    for base, dirs, files in os.walk(venv, onerror=raise_error):
        for name in dirs + files:
            path = Path(base) / name
            if path.is_symlink():
                require(path.lstat().st_uid == 0 and (path.resolve() == Path("/usr/bin/python3").resolve()
                        or path.resolve().is_relative_to(venv)), "Unexpected venv link")
            else:
                protected(path)
    require(python.samefile("/usr/bin/python3"), "Interpreter changed")
    return python


def environment(app, python):
    account = pwd.getpwnam(USER)
    protected(ROOT / "data", 0o700, account.pw_uid)
    protected(ROOT / "data/config.json", 0o600, account.pw_uid)
    protected(ROOT / "settings", 0o700)
    settings = ROOT / "settings/service.env"
    protected(settings, 0o600)
    match = re.fullmatch(r"ADMIN_ADDRESS=([0-9.]+)\nADMIN_SUBNET=([0-9./]+)\n?", settings.read_text())
    require(match, "Check private service settings")
    options = dict(cwd=app, user=account.pw_uid, group=account.pw_gid, extra_groups=[],
                   env={"PATH": "/usr/bin:/bin", "PIP_CONFIG_FILE": "/dev/null"},
                   stderr=subprocess.DEVNULL)
    if app == ROOT / "app":
        subprocess.run([python, "-IB", "-m", "pip", "--isolated", "check"], check=True, **options)
    check = subprocess.run([python, "-IB", "-c", CHECK, *match.groups()],
                           stdout=subprocess.PIPE, **options)
    require(check.returncode == 0, "Check Python, pinned packages, LAN settings and primary config")
    return check.stdout


def release(admin, commit, directory):
    saved = admin / (revision(commit) + ".tar")
    protected(saved)
    directory.mkdir()
    require(export(saved, directory) == commit, "Archive revision mismatch")
    tools = directory / "deployment"
    protected(UNIT, 0o644)
    require((tools / UNIT.name).read_bytes() == UNIT.read_bytes(), "Service change requires review")
    if commit != LEGACY:
        require({p.name for p in tools.iterdir()} == {UNIT.name, "appliance.py", RULE.name}
                and (directory / "app/clonker/power.py").is_file(),
                "Administrative requirements changed. Review full installation")
        tool = (tools / "appliance.py").read_bytes()
        rule_hash = hashlib.sha256((tools / RULE.name).read_bytes()).hexdigest()
        if commit == SINGLE_ACTION:
            require(hashlib.sha256(tool).hexdigest() == OLD_TOOL_SHA256
                    and rule_hash == OLD_RULE_SHA256, "Unexpected prior administrative files")
        else:
            require(tool == (admin / "appliance.py").read_bytes() and rule_hash == RULE_SHA256,
                    "Administrative files changed. Review prerequisites separately")
    return manifest(directory / "app")


def lightweight(operation, approved, archive=None):
    admin = ROOT / "deployment"
    protected(admin, 0o700)
    protected(admin / "appliance.py", 0o700)
    require(Path(__file__).read_bytes() == (admin / "appliance.py").read_bytes(),
            "Install reviewed maintenance tool separately")
    pid = service(operation in ("update", "rollback", "recover"), running=operation == "prepare")
    record = admin / "revision"
    previous = admin / "previous"
    pending = admin / "pending"
    app = ROOT / "app"
    staged = ROOT / ".prepared"
    target = revision(approved)
    recovering = operation == "recover"
    require(pending.exists() == recovering, "Check pending transaction. Use recover only if pending")
    protected(record)
    current = revision(record.read_text().strip())
    if recovering:
        old, new = pending.read_text().split()
        require(new == target and current in (old, new), "Check interrupted transaction")
    else:
        old = current
    if operation == "verify":
        require(current == target, "Unexpected installed revision")
    elif operation == "rollback":
        require(previous.read_text().strip() == target, "Not the previous release")
    if archive:
        require(operation == "prepare", "Only prepare imports a release")
        saved = admin / (target + ".tar")
        with tempfile.TemporaryDirectory(dir=admin) as tmp:
            copy = Path(tmp) / "release.tar"
            shutil.copyfile(archive, copy)
            require(export(copy, Path(tmp)) == target, "Archive does not match approval")
            if saved.exists():
                subprocess.run(["cmp", copy, saved], check=True)
            else:
                sync(copy)
                copy.rename(saved)
                sync(admin)

    with tempfile.TemporaryDirectory(dir=admin) as tmp:
        work = Path(tmp)
        before = release(admin, old, work / "old")
        destination = work / ("old" if old == target else "new")
        after = before if old == target else release(admin, target, destination)
        actual = manifest(app)
        # Power can fail after the exchange but before the revision update.
        # Trust the installed manifest here or recovery could swap back.
        switched = recovering and actual == after
        require(switched or (actual == before and current == old), "Installed content mismatch")
        require(before[Path("requirements.txt")] == after[Path("requirements.txt")],
                "Dependency change requires full installation")
        if target != LEGACY:
            authorization(pid, admin, recovering)
        python = check_venv()
        active_config = environment(app, python)
        if operation == "verify":
            print("Verified", target)
            return
        require(old != target, "Already installed")
        if operation == "prepare" or (operation == "rollback" and not staged.exists()):
            if staged.exists():
                protected(staged, 0o755)
                shutil.rmtree(staged)
            (work / "new/app").rename(staged)
            sync(destination)  # Source parent of the cross-directory rename.
        require(manifest(staged) == (before if switched else after), "Check staged application")
        # Rollback swaps application trees only. Both releases must read
        # the same private primary configuration without restoring a backup.
        require(active_config == environment(staged, python), "Configuration revision mismatch")
        # A previous prepare could have been interrupted during fsync.
        sync_tree(staged)
        if operation == "prepare":
            print("Prepared", target)
            return
        service(True)
        if recovering:
            # A failed fsync may have left a visible but undurable record.
            sync(admin)
        else:
            publish(pending, old + " " + target)
        if not switched:
            exchange(app, staged)
        sync(ROOT)  # Also cover recovery after exchange but before this barrier.
        require(manifest(app) == after and manifest(staged) == before, "Inspect exchange")
        publish(previous, old)
        publish(record, target)
        pending.unlink()
        sync(admin)
        print("Verified", target, "disabled and stopped")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    light = ("prepare", "update", "verify", "rollback", "recover")
    parser.add_argument("operation", choices=("install", "backup", "restore", *light))
    parser.add_argument("--archive", type=Path, help="Local trusted git tar for prepare")
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    require(os.geteuid() == 0, "Run as root")
    os.umask(0o077)
    if args.archive and args.operation != "prepare":
        parser.error("--archive is for prepare only")
    if args.operation not in light:
        stopped()
    account = pwd.getpwnam(USER)
    require(account.pw_uid != 0 and account.pw_gid == grp.getgrnam(USER).gr_gid
            and account.pw_shell == "/usr/sbin/nologin"
            and set(os.getgrouplist(USER, account.pw_gid)) == {account.pw_gid},
            "Check dedicated account and groups")
    if not ROOT.exists() and args.operation not in light:
        ROOT.mkdir()
        ROOT.chmod(0o755)
    require(not ROOT.is_symlink() and ROOT.stat().st_uid == 0 and
            ROOT.stat().st_mode & 0o777 == 0o755, "Check appliance root")
    lock = os.open(ROOT, os.O_DIRECTORY)
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if args.operation in light:
        lightweight(args.operation, str(args.path), args.archive)
    elif args.operation == "install":
        require(not (ROOT / "deployment/pending").exists(), "Resolve interrupted exchange first")
        install(args.path)
    elif args.operation == "backup":
        args.path.mkdir(mode=0o700)
        copy_state(ROOT, args.path, (0, 0), backup=True)
    else:
        copy_state(args.path, ROOT, (account.pw_uid, account.pw_gid))


if __name__ == "__main__":
    main()
