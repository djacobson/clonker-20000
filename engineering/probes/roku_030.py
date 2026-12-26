"""One attended, fixed Roku ECP trial. No arbitrary commands or automatic replay."""

import argparse
import asyncio
import json
import select
import signal
import sys
import time
from dataclasses import asdict

from clonker.net.http import Limits, Session
from engineering.probes.http_026 import summary
from engineering.probes.roku_028 import bounded, characteristics, unicast

TAPS = {"home": "Home", "right": "Right", "left": "Left",
        "mute": "VolumeMute", "unmute": "VolumeDown"}
PAIRS = {"fresh": 0, "burst": 0, "short": .250, "idle": 1.5, "stale": 5}
HOLDS = ("navigation", "promote", "brake", "extend", "reverse")
BRAKE = .100


async def trial(stage, owner, report):
    clock = asyncio.get_running_loop().time
    start, cpu = clock(), time.process_time()
    rows = []
    original_endpoint = owner.endpoint
    report.update(stage=stage, exchanges=[], holds=[], demand=[], errors=[], ok=False)

    async def post(action, key, due):
        if owner.recovery_required or owner.endpoint != original_endpoint:
            raise RuntimeError("retirement fence")
        path = f"/{action}/{key}"
        previous = owner.last
        row = dict(path=path, due=due, admitted=clock())
        try:
            response = await owner.request("POST", path.encode(), b"", discard=True)
            row.update(characteristics(response))
            if not 200 <= response.status < 300:
                raise ValueError("status")
        finally:
            if owner.last is not previous:
                rows.append((row, owner.last))
        return owner.last.started + owner.last.elapsed

    async def wait(due):
        await asyncio.sleep(max(0, due - clock()))

    async def hold(key, due, *, extensions=False, reversing=False):
        # The same owner and key survive cancellation and uncertain down.
        target = dict(key=key, captured=clock(), unresolved=True, attempts=0)
        report["holds"].append(target)
        release = None
        try:
            ack = await post("keydown", key, due)
            release = ack + (.300 if key == "Right" else BRAKE)
            if extensions:
                for offset in (.050, .100):
                    await wait(ack + offset)
                    now = clock()
                    if now >= release:
                        raise TimeoutError("expired demand")
                    release = min(now + BRAKE, ack + .250)
                    report["demand"].append(dict(key=key, due=ack + offset,
                                                 serviced=now, release=release))
            if reversing:
                release = ack + .050
            await wait(release)
        finally:
            # A compensating up is distinct from replaying down. Retry only
            # a proven pre-send failure, never an ambiguous transmission.
            release = min(release, clock()) if release else clock()
            for delay in (0, .5, 2):
                if owner.recovery_required or owner.endpoint != original_endpoint:
                    target["fenced"] = True
                    break
                if delay:
                    await asyncio.sleep(delay)
                target["attempts"] += 1
                previous = owner.last
                try:
                    await post("keyup", key, release)
                except (Exception, asyncio.CancelledError) as exc:
                    report["errors"].append("release " + type(exc).__name__)
                    if (owner.last is previous or owner.last.possible_send
                            or isinstance(exc, asyncio.CancelledError)):
                        break
                else:
                    target["unresolved"] = False
                    break
        if target["unresolved"] or report["errors"]:
            raise RuntimeError("release failure")
        return release

    try:
        if stage in TAPS:
            await post("keypress", TAPS[stage], start)
        elif stage in PAIRS:
            ack = await post("keypress", "Right", start)
            await wait(ack + PAIRS[stage])
            await post("keypress", "Left", ack + PAIRS[stage])
        elif stage in ("navigation", "promote"):
            due = start
            if stage == "promote":
                await post("keypress", "Right", start)
                due += .250
                await wait(due)
                if clock() >= due + .100:
                    raise TimeoutError("late promotion")
            await hold("Right", due)
        elif stage in ("brake", "extend", "reverse"):
            reverse = stage == "reverse"
            due = await hold("VolumeDown", start, extensions=stage == "extend",
                             reversing=reverse)
            if reverse:
                if clock() >= due + BRAKE:
                    raise TimeoutError("expired reversal")
                await hold("VolumeUp", due)
        else:
            raise ValueError("unknown stage")
    except (Exception, asyncio.CancelledError) as exc:
        report["errors"].append(type(exc).__name__)
    finally:
        try:
            await owner.aclose()
        except (Exception, asyncio.CancelledError) as exc:
            report["errors"].append("close " + type(exc).__name__)

        samples = []
        for row, op in rows:
            row.update(asdict(op), returned=op.started + op.elapsed,
                       late_ms=1000 * (op.started - row["due"]))
            report["exchanges"].append(row)
            if op.outcome == "complete" and 200 <= op.status < 300:
                samples.append(1000 * op.elapsed)
        report.update(wall_s=clock() - start, cpu_s=time.process_time() - cpu,
                      success_ms=summary(samples), generations=owner.generation,
                      reuses=sum(op.reused for _, op in rows),
                      recovery_required=owner.recovery_required)
        report["ok"] = not (report["errors"] or owner.recovery_required
                            or any(h["unresolved"] for h in report["holds"])
                            or any(op.overdue or op.cleanup_error for _, op in rows))


async def run(args):
    owner = Session((args.host, args.port), persistent=args.stage != "fresh",
                    limits=Limits(idle=35 if args.stage == "stale" else 1,
                                  total=.4, connect=.25, read=.25, write=.25))
    report = {}
    task = asyncio.create_task(trial(args.stage, owner, report))
    loop = asyncio.get_running_loop()

    def stop():
        if not task.cancelling():
            task.cancel()

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        loop.add_signal_handler(sig, stop)
    timer = loop.call_later(12, stop)
    try:
        await task
    finally:
        timer.cancel()
        print(json.dumps(report), flush=True)
    return int(not report["ok"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--host", type=unicast, required=True)
    parser.add_argument("--port", type=bounded(1, 65535), default=8060)
    parser.add_argument("stage", choices=(*TAPS, *PAIRS, *HOLDS))
    args = parser.parse_args()
    token = "RUN-" + args.stage.upper()
    if not sys.stdin.isatty():
        parser.error("attended terminal required")
    print(f"{args.host}:{args.port} attended, safe route, cap and recovery verified? "
          f"Type {token} within 30 s", flush=True)
    if not select.select([sys.stdin], [], [], 30)[0] or sys.stdin.readline() != token + "\n":
        return 2
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
