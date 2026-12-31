"""Owner-operated grouped GPIO qualification, engineering only."""

import asyncio
import json
import math
import os
import resource
import statistics
from datetime import datetime, timezone
from pathlib import Path
from time import process_time_ns

from clonker.controls.buttons import BUTTONS
from clonker.controls.gpio import acquire
from .gpio_lab import CONFIG, PAIRS, ROOMS, UP
from .gpio_lab.session import Terminal
from .rhythm import Reader, acquire_loop, clock, evidence

TASKS = [
    ("Volume", (5,), "Five clockwise clicks at normal adjustment speed."),
    ("Volume", (-5,), "Five counterclockwise clicks at normal adjustment speed."),
    ("Volume", (5,), "Five brisk clockwise clicks."),
    ("Volume", (-5,), "Five brisk counterclockwise clicks."),
    ("Volume", (3, -3), "Three brisk clockwise clicks then three brisk counterclockwise."),
    ("Volume", (5,), "Five normal clockwise clicks. Press and release Up once mid-motion."),
    ("Selectors", (), "Pause a second at each stop. Room 2, tap Up. Room 3, tap Up. "
                      "Return via 2 (pause) to 1. CONFIG, tap Up. RUN, tap Up."),
]
COUNTS = tuple(f"{n:+}" for n in range(-99, 100))

COUNT_OPTIONS = (*COUNTS, "RETRY", "SKIP")


def score(a):
    n = a["exercise"]
    stats = a["stats"]
    issues = [key for key in ("before_go", "line_gap", "timestamp", "overflow", "loss",
                              "diagonal", "trace_full", "scroll") if stats[key]]
    if not a["end"]["ready"] or any(a["end"]["travel"].values()):
        issues.append("unresolved state")
    if any(stats[f"BCM{pin}"] for pin in BUTTONS if n < 6 or pin != UP):
        issues.append("unexpected button activity")
    up = [("press", UP, "room-1"), ("release", UP, "room-1")]
    outputs = a["outputs"]
    if n == 7:
        rooms = [("room", ROOMS[i-1], i) for i in (2, 3, 2, 1)]
        if outputs != rooms + [("config", CONFIG, None), ("run", CONFIG, None)] + up:
            issues.append("selector sequence or recovery")
        muted = [row[2:] for row in a["trace"] if row[0] == "muted"]
        if muted != [(UP, i, config, i, True) for i, config in ((2, False), (3, False), (1, True))]:
            issues.append("inhibition unverified")
        if stats["volume"]:
            issues.append("unexpected rotation")
    else:
        if stats["veto"]:
            issues.append("selector veto")
        if not stats["volume"]:
            issues.append("NO TARGET PHASE ACTIVITY")
        physical = tuple(a["confirmed"])
        if physical != a["target"]:
            issues.append("invalid movement")
        expected = [1 if leg > 0 else -1 for leg in physical for _ in range(abs(leg))]
        steps = [v for k, _, v in outputs if k == "volume"]
        if steps != expected:
            issues.append("ordered Volume discrepancy")
        if [row for row in outputs if row[0] != "volume"] != (up if n == 6 else []):
            issues.append("incorrect button/selector activity")
        if n == 6 and (not outputs or outputs[0][0] != "volume" or outputs[-1][0] != "volume"):
            issues.append("Up overlap unverified")
    a["issues"] = issues
    return issues


async def ask(*tokens):
    terminal = Terminal()
    loop = asyncio.get_running_loop()
    result = loop.create_future()

    def receive():
        if result.done():
            return
        try:
            token = terminal.read(tokens)
            if token:
                result.set_result(token)
        except Exception as exc:
            result.set_exception(exc)

    options = "signed clicks (+0 or ±1…99) / RETRY / SKIP" if tokens == COUNT_OPTIONS else " / ".join(tokens)
    print("Type", options, "or STOP. No deadline.", flush=True)
    loop.add_reader(terminal.fd, receive)
    try:
        return await result
    finally:
        loop.remove_reader(terminal.fd)


async def guide(r, report, prompt=ask):
    outside = report["outside"]
    checked = 0
    aligning = False

    async def check_outside():
        nonlocal checked
        await r.boundary("route", outside)
        count = r.outside_activity()
        if count != checked:
            print("WARNING: unexpected activity outside GO. Run requires review.",
                  count - checked, "new activity or loss records. Keep controls still.", flush=True)
            checked = count

    for n, (name, goal, task) in enumerate(TASKS, 1):
        while True:
            label = f"{n}/{len(TASKS)} {name}. {task}"
            print(label, flush=True)
            choice = await prompt("READY", "SKIP")
            if aligning:
                await check_outside()
                aligning = False
            if choice == "SKIP":
                report["skipped"].append(n)
                break
            if len(report["attempts"]) >= 32:
                raise RuntimeError("attempt limit reached")
            a = evidence()
            a.update(exercise=n, target=goal, checked_activity=checked)
            report["attempts"].append(a)
            state = await r.boundary("arm", a)
            if not state["ready"]:
                a.update(decision="unstable", refused=state)
                await check_outside()
                print("Cannot arm.", state, "Restore Room 1, RUN and release buttons.")
                choice = "RETRY"
            else:
                cpu = process_time_ns()
                a["go_ns"] = clock()
                print("GO", label, "Pause one second at rest before DONE.", flush=True)
                await prompt("DONE")
                await r.boundary("finish")
                a["cpu_seconds"] = (process_time_ns()-cpu)/1e9
                choice = None
                a["confirmed"] = []
                for index in range(len(goal)):
                    print("Independent signed Volume clicks for leg", index + 1,
                          "of", len(goal), "or RETRY if unsure, SKIP if invalid.")
                    token = await prompt(*COUNT_OPTIONS)
                    if token not in COUNTS:
                        choice = token
                        a["issues"] = ["uncertain" if token == "RETRY" else "invalid"]
                        break
                    a["confirmed"].append(int(token))
                if choice is None:
                    issues = score(a)
                    print("Initial", a["initial"], "Final", a["end"])
                    print("Physical", a["confirmed"], "Ordered outputs", a["outputs"][:32],
                          "Activity", dict(a["stats"]), issues or "exact")
                    if not goal:
                        print("ACCEPT attests you performed the specified exercise correctly.")
                    print("ACCEPT records any failures. Keep controls still.")
                    choice = await prompt("ACCEPT", "RETRY", "SKIP")
                a["decision"] = choice
                await check_outside()
            if choice == "SKIP":
                report["skipped"].append(n)
            if choice != "RETRY":
                break
            a["realignment"] = evidence()
            await r.boundary("route", a["realignment"])
            aligning = True
            print("Realignment allowed now until READY or SKIP. Rest knobs at natural stops.")
    await check_outside()


async def session(report, opener=acquire, run=guide):
    print("Confirm production and monitor stopped, direct USB wall power, battery board "
          "disconnected, Room 1, RUN, buttons released and knobs at natural stops.")
    print("Keep controls still outside GO unless explicitly invited to realign.")
    await ask("READY")
    request = opener()
    try:
        reader = Reader(request, report["outside"])
        tasks = [asyncio.create_task(acquire_loop(reader)),
                 asyncio.create_task(run(reader, report))]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
            report["status"] = "complete"
        finally:
            report["last"] = reader.state()
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        try:
            request.release()
            report["released"] = True
        except Exception as exc:
            report["release_error"] = repr(exc)
            raise


def main(directory=None, run=session):
    directory = directory or Path.home() / "clonker-20000/runtime"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    path = directory / f"rhythm-{stamp}.json"
    report = dict(assignment=92, status="partial", attempts=[], skipped=[], outside=evidence(), released=False)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as out:
        try:
            asyncio.run(run(report))
        except (KeyboardInterrupt, Exception) as error:
            report["status"] = f"partial {error!r}"
        report["peak_rss_KiB"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        for a in report["attempts"]:
            times = sorted(a["latency_ns"])
            if times:
                a["median_p95_max_ns"] = [statistics.median(times),
                                          times[math.ceil(.95*len(times))-1], times[-1]]
        report["result"] = "review"
        outside = report["outside"]["stats"]
        if (not any(outside[k] for k in ("edges", "line_gap", "timestamp", "loss", "overflow", "trace_full"))
                and report["status"] == "complete" and not report["skipped"]
                and report["last"]["ready"] and not any(report["last"]["travel"].values())
                and all(a.get("decision") == "ACCEPT" and not a["issues"]
                        for a in report["attempts"]) and len(report["attempts"]) == len(TASKS)):
            report["result"] = "clean confirmed run"
        json.dump(report, out, indent=2)
    print(report["status"], report["result"], "Saved", path.absolute())
    return int(report["status"] != "complete")


if __name__ == "__main__":
    raise SystemExit(main())
