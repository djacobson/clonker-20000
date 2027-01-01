# The Clonker 20000
# engineering/deploy.py
# Clonker Designed by David Jacobson

"""Owner-side Termius driver for a reviewed, lightweight appliance update.

Run as the login user. Only the installed engine handles application files,
private data and transaction recovery. Never attempt startup in error cleanup.
"""

import argparse
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

ADMIN = "/opt/clonker/deployment"
UNIT = "clonker.service"
GIT = ("git", "--no-replace-objects", "-C", str(Path.home() / "clonker-20000/app"))
SUDO = ("sudo", "-n")
ENGINE = (*SUDO, "/usr/bin/python3", "-I", ADMIN + "/appliance.py")
ENGINE_ERRORS = {
    "Check pending transaction. Use recover only if pending",
    "Dependency change requires full installation", "Installed content mismatch",
    "Administrative files changed. Review prerequisites separately",
    "Service change requires review", "Configuration revision mismatch",
    "Check Python, pinned packages, LAN settings and primary config",
    "Require clean stop and disabled unit. Inspect failures first",
}
FIELDS = ("ActiveState", "SubState", "UnitFileState", "Result", "ExecMainStatus",
          "MainPID", "InvocationID", "NRestarts", "ExecMainCode")


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def run(*args):
    # Neither raw journal lines nor subprocess diagnostics belong in the report.
    result = subprocess.run(args, capture_output=True, text=True, errors="replace")
    if result.returncode:
        detail = result.stderr.strip()
        if args[:len(ENGINE)] == ENGINE and detail in ENGINE_ERRORS:
            raise RuntimeError(detail)
        command = args[2] if args[:2] == SUDO else args[0]
        raise RuntimeError(f"{command} exited {result.returncode}")
    return result.stdout.strip()


def revision(value):
    require(re.fullmatch("[0-9a-f]{40}", value), "Expected a full lowercase commit ID")
    return value


def recorded():
    return revision(run(*SUDO, "cat", ADMIN + "/revision"))


def state():
    lines = run("systemctl", "show", UNIT, "--all", "--property=" + ",".join(FIELDS))
    return dict(line.split("=", 1) for line in lines.splitlines())


def running(s):
    require((s["ActiveState"], s["SubState"], s["UnitFileState"], s["Result"]) ==
            ("active", "running", "enabled", "success") and int(s["MainPID"]) > 0
            and re.fullmatch("[0-9a-f]{32}", s["InvocationID"]),
            "Expected enabled healthy service. Inspect unit and journal")
    return s["InvocationID"]


def evidence(invocation, phase):
    # Type=exec alone cannot establish that the application published a graph.
    log = run(*SUDO, "journalctl", "-b", "--no-pager", "-o", "cat",
              "_SYSTEMD_INVOCATION_ID=" + invocation, "--grep=#(20007|20011) ")
    require("#20011 INSPECT" not in log, "INSPECT. Preserve evidence and follow inspection procedure")
    matches = re.findall(r"#20007 IDENTITY Application " + phase +
                         r" .*?active_revision=([0-9a-f]{8}) activation_sequence=(\d+)", log)
    require(matches, "Missing application " + phase + " evidence. Inspect journal")
    return matches[-1]


def report_state():
    try:
        print("Revision record", recorded(), "(inconclusive if pending)")
        print("Pending", run(*SUDO, "find", ADMIN, "-maxdepth", "1", "-name", "pending",
                             "-printf", "YES") or "no")
    except (RuntimeError, OSError):
        print("Deployment records uncertain. Check pending before revision.")
    try:
        print("Service", *[f"{k}={v}" for k, v in state().items() if k in FIELDS])
    except (RuntimeError, OSError, ValueError):
        print("Service unknown. Inspect systemctl show clonker.service.")


def proposal(explicit):
    # A separate ref avoids races with development fetches and FETCH_HEAD.
    ref = "refs/clonker/deploy-main"
    source = explicit or "+refs/heads/main:" + ref
    run(*GIT, "fetch", "--no-tags", "--no-write-fetch-head", "--refmap=", "origin", source)
    target = revision(run(*GIT, "rev-parse", "--verify", (explicit or ref) + "^{commit}"))
    require(explicit is None or target == explicit, "Commit mismatch")
    subject = run(*GIT, "show", "-s", "--format=%s", target)
    # Remote commit text must not control the terminal or mimic another prompt.
    summary = "".join(c if c.isprintable() else " " for c in subject)
    return target, summary[:120]


def confirm():
    try:
        return input("Deploy this commit? [y/N] ").strip().lower() in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        return False


def deploy(explicit=None):
    stage = "approval"
    old = "unknown"
    try:
        if explicit is not None:
            revision(explicit)
        require(os.geteuid() != 0, "Run as the login user")
        stage = "lock"
        # Stable, root-owned directory shared by all operators across app exchanges.
        with open_lock() as lock, tempfile.TemporaryDirectory() as work:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            stage = "fetch proposal"
            print("Fetching", explicit or "origin/main")
            target, summary = proposal(explicit)
            stage = "sudo authentication"
            subprocess.run(["sudo", "-v"], check=True)
            stage = "live verification"
            old = recorded()
            print("Installed", old)
            print("Proposed ", target)
            print("Commit   ", summary)
            initial = running(state())
            run(*ENGINE, "verify", old)
            if old == target:
                print("Already current. Verified installed revision. Service uninterrupted.")
                return 0
            if explicit is None:
                stage = "main history check"
                check = subprocess.run([*GIT, "merge-base", "--is-ancestor", target, old],
                                       capture_output=True)
                require(check.returncode == 1,
                        "Main is older than installed or history unavailable. Check merge status.")
            if not confirm():
                print("Cancelled. No deployment. Service uninterrupted.")
                return 0
            stage = "archive approved commit"
            archive = work + "/app.tar"
            run(*GIT, "archive", "--format=tar", "-o", archive, target,
                "clonker", "requirements.txt", "deployment")
            stage = "prepare while running"
            print("Checking compatibility and staging")
            run(*ENGINE, "prepare", target, "--archive", archive)
            run(*SUDO, "-v")
            config = evidence(initial, "published")
            require(running(state()) == initial, "Service changed during preparation")

            stage = "disable and clean stop"
            print("Stopping and checking retirement")
            run(*SUDO, "systemctl", "disable", "--now", UNIT)
            stopped = state()
            require([stopped[k] for k in FIELDS[:6]] ==
                    ["inactive", "dead", "disabled", "success", "0", "0"]
                    and stopped["ExecMainCode"] in ("0", "1"),  # Unloaded or CLD_EXITED.
                    "Unclean stop. Inspect before restart")
            require(evidence(initial, "shutdown") == config, "Configuration changed during stop")

            stage = "update"
            print("Updating and verifying offline")
            run(*ENGINE, "update", target)
            stage = "offline verification"
            run(*ENGINE, "verify", target)
            stage = "enable and start"
            print("Restoring service")
            run(*SUDO, "systemctl", "enable", UNIT)
            run(*SUDO, "systemctl", "start", UNIT)
            stage = "startup health"
            current = running(state())
            require(current != initial, "Expected fresh service invocation")
            time.sleep(6)
            run(*ENGINE, "verify", target)
            require(evidence(current, "published") == (config[0], "1"),
                    "Unexpected household activation")
            final = state()
            require(running(final) == current and final["NRestarts"] == "0",
                    "Service restarted or changed during verification")
            print(f"SUCCESS {old} -> {target}\nVerified enabled active/running success "
                  f"PID {final['MainPID']} restarts 0 | household {config[0]} activation 1")
            return 0
    except (Exception, KeyboardInterrupt) as error:
        reason = str(error) if isinstance(error, RuntimeError) else type(error).__name__
        print(f"FAILED at {stage} — {reason}")
        if stage == "lock":
            print("Check existing deployment session. No changes by this attempt.")
        elif stage in ("approval", "fetch proposal", "sudo authentication",
                       "main history check", "archive approved commit"):
            print("No application replacement or service interruption. Check Git and sudo access.")
        else:
            print("Before", old, "target", target)
            report_state()
            print("Inspect journal and pending transaction per docs/APPLIANCE.md. "
                  "No automatic retry or recovery. Do not start or reboot on uncertainty.")
        return 1


@contextmanager
def open_lock():
    fd = os.open("/opt/clonker/.venv", os.O_DIRECTORY)
    try:
        yield fd
    finally:
        os.close(fd)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha", help="Propose a specific full commit instead of remote main")
    raise SystemExit(deploy(parser.parse_args().sha))
