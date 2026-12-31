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
from .gpio_lab import PAIRS, UP
from .gpio_lab.session import Terminal
from .rhythm import MS, Reader, acquire_loop, clock, evidence

MARK = ("Align an existing knob landmark with a fixed reference. Watch it leave and "
        "return exactly once at comfortable fast speed. Independently verify clicks.")
TASKS = [
    ("All controls", 0, "DO NOT TOUCH ANY CONTROLS for at least three seconds."),
    ("Volume", 2, "Turn two slow clockwise clicks."),
    ("Volume", -2, "Turn two slow counterclockwise clicks."),
    ("Volume", 0, "Ease clockwise within ONE click and return to the original stop. "
                  "Do not cross even one click. Multiple clicks out and back do not count."),
    ("Volume", 24, "One clockwise revolution. " + MARK),
    ("Volume", -24, "One counterclockwise revolution. Press and release Up once "
                     "mid-turn while continuing to rotate. " + MARK),
    ("Custom Action", 1, "Turn one slow clockwise click without pushing."),
    ("Custom Action", -1, "Turn one slow counterclockwise click without pushing."),
]
COUNTS = tuple(f"{n:+}" for n in range(-99, 100))


def score(a):
    n = a["exercise"]
    expected = a.get("confirmed", a["target"])
    stats = a["stats"]
    issues = []
    for key in ("line_gap", "timestamp", "overflow", "loss", "diagonal", "selector"):
        if stats[key]:
            issues.append(key)
    if not a["end"]["ready"] or any(a["end"]["travel"].values()):
        issues.append("unresolved state")
    if any(stats[f"BCM{pin}"] for pin in BUTTONS if n != 6 or pin != UP):
        issues.append("unexpected button activity")
    if n == 1 and (stats["edges"] or a["seconds"] < 3):
        issues.append("activity or too short")
    target = "scroll" if n >= 7 else "volume"
    if n != 1 and not stats[target]:
        issues.append("NO TARGET PHASE ACTIVITY")
    if n == 4 and (stats[target] < 2 or a["initial"]["phases"] != a["end"].get("phases")):
        issues.append("departure and return unverified")
    if n != 1 and stats["volume" if target == "scroll" else "scroll"]:
        issues.append("other knob moved")
    for key in PAIRS:
        steps = [v for k, _, v in a["outputs"] if k == key]
        goal = expected if key == target else 0
        same = sum(v * goal > 0 for v in steps)
        opposite = sum(v * goal < 0 for v in steps)
        a[key] = dict(positive=steps.count(1), negative=steps.count(-1),
                      missed=max(0, abs(goal)-same), opposite=opposite,
                      excess=max(0, same-abs(goal)) if goal else len(steps))
        if opposite or same != abs(goal) or (not goal and steps):
            issues.append(key + " incorrect count")
    buttons = [(k, p) for k, p, _ in a["outputs"] if k not in PAIRS]
    if buttons != ([("press", UP), ("release", UP)] if n == 6 else []):
        issues.append("incorrect button/selector activity")
    if n == 6:
        kinds = [k for k, _, _ in a["outputs"]]
        if not kinds or kinds[0] != "volume" or kinds[-1] != "volume":
            issues.append("Up overlap unverified")
    if expected != a["target"] and (n not in (5, 6) or expected*a["target"] <= 0):
        issues.append("wrong movement")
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

    print("Type", ("signed clicks (+0 or ±1…99)" if tokens == COUNTS else " / ".join(tokens)),
          "or STOP. No deadline.", flush=True)
    loop.add_reader(terminal.fd, receive)
    try:
        return await result
    finally:
        loop.remove_reader(terminal.fd)


async def settle(r):
    await asyncio.sleep(.1)
    for _ in range(10):
        r.turn()
        if r.decoder and clock() - r.changed >= 100*MS:
            return r.state()
        await asyncio.sleep(.05)
    return r.state() | {"ready": False, "reason": "not quiet"}


async def guide(r, report, prompt=ask):
    outside = r.data
    for n, (name, goal, task) in enumerate(TASKS, 1):
        while True:
            print("Set knobs at natural stops before READY. Keep other controls still.")
            label = f"{n}/8 {name} {goal:+} detents (nominal for revolutions). {task}"
            print(label, flush=True)
            choice = await prompt("READY", "SKIP")
            if choice == "SKIP":
                report["skipped"].append(n)
                break
            state = await settle(r)
            if not state["ready"]:
                print("Cannot arm.", state, "Restore Room 1, RUN, release buttons and rest knobs.")
                continue
            a = evidence()
            a.update(exercise=n, target=goal, before_seed=state)
            if len(report["attempts"]) >= 32:
                raise RuntimeError("attempt limit reached")
            report["attempts"].append(a)
            r.data = a
            r.seed(r.decoder.levels, clock())
            a["initial"] = await settle(r)
            if (not a["initial"]["ready"] or a["stats"]["edges"]
                    or any(a["initial"]["travel"].values())):
                print("Unstable start. Realign knobs at natural stops and retry.")
                r.data = outside
                a["decision"] = "unstable"
                continue
            start, cpu = clock(), process_time_ns()
            a["go_ns"] = start
            print("GO", label, "Pause one second at rest before DONE.", flush=True)
            await prompt("DONE")
            a["end"] = await settle(r)
            a["seconds"] = (clock()-start)/1e9
            a["cpu_seconds"] = (process_time_ns()-cpu)/1e9
            r.data = outside
            score(a)
            print("Initial", a["initial"], "Final", a["end"])
            print("Up", [k for k, p, _ in a["outputs"] if p == UP] or "none")
            print("Volume", a["volume"], "Custom Action", a["scroll"],
                  "Activity", dict(a["stats"]), "Buttons/other",
                  [x for x in a["outputs"] if x[0] not in PAIRS], a["issues"], flush=True)
            print("Confirm independently witnessed movement only. If uncertain use RETRY or SKIP.")
            choice = await prompt("CONFIRM", "RETRY", "SKIP")
            if choice == "CONFIRM":
                a["confirmed"] = int(await prompt(*COUNTS)) if goal else 0
                issues = score(a)
                print("Confirmed comparison", a["volume"], a["scroll"], issues or "exact")
                print("ACCEPT records this result including any failures.")
                choice = await prompt("ACCEPT", "RETRY", "SKIP")
            a["decision"] = choice
            if choice == "SKIP":
                report["skipped"].append(n)
            if choice != "RETRY":
                break
            print("Attempt saved. Realign at natural stops now. READY reseeds both knobs.")


async def session(report, opener=acquire, run=guide):
    print("Confirm production and monitor stopped, direct USB wall power, battery board "
          "disconnected, Room 1, RUN, buttons released and knobs at natural stops.")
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
    report = dict(status="partial", attempts=[], skipped=[], outside=evidence(), released=False)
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
        if (not any(outside[k] for k in ("line_gap", "timestamp", "loss", "overflow"))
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
