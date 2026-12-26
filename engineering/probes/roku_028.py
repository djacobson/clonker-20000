"""One non-interactive, read-only Roku qualification stage on Linux."""

import argparse
import asyncio
import json
import time
from ipaddress import IPv4Address
from xml.etree import ElementTree

from clonker.net.http import Limits, RetirementError, Session
from engineering.probes.http_026 import snapshot, summary

INFO = b"/query/device-info"
ROOTS = {INFO: "device-info", b"/query/active-app": "active-app", b"/query/apps": "apps"}


def unicast(value):
    address = IPv4Address(value)
    if address.is_multicast or address.is_reserved or address.is_unspecified:
        raise ValueError("expected unicast IPv4")
    return str(address)


def bounded(low, high):
    def parse(value):
        number = int(value)
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(f"expected {low} through {high}")
        return number
    return parse


def options():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--host", required=True, type=unicast)
    parser.add_argument("--port", default=8060, type=bounded(1, 65535))
    stages = parser.add_subparsers(dest="stage", required=True)
    for stage in ("check", "one-shot", "burst", "spaced", "idle", "extended"):
        command = stages.add_parser(stage, allow_abbrev=False)
        if stage in ("one-shot", "burst", "spaced"):
            command.add_argument("--count", type=bounded(1, 30), default=10)
        if stage == "spaced":
            command.add_argument("--gap-ms", type=bounded(50, 2000), default=250)
    return parser.parse_args()


def validate(path, response):
    if not 200 <= response.status < 300:
        return "status"
    try:
        root = ElementTree.fromstring(response.body)
    except (ElementTree.ParseError, LookupError, ValueError):
        return "invalid XML"
    if root.tag.rsplit("}", 1)[-1] != ROOTS[path] or (path == INFO and not len(root)):
        return "unexpected XML root or empty device-info"
    return ""


def characteristics(response):
    fields = {}
    size = 0
    for key, value in response.headers:
        size += len(key) + len(value) + 4
        if key.lower() in (b"connection", b"content-length", b"transfer-encoding"):
            fields.setdefault(key.lower().decode(), []).append(value.decode("latin1"))
    return dict(http_version_by_contract="HTTP/1.1", headers=fields,
                normalized_field_bytes=size)


async def measure(args, paths, gap_ms, limits):
    session = Session((args.host, args.port), limits=limits,
                      persistent=args.stage not in ("check", "one-shot"))
    loop = asyncio.get_running_loop()
    before = snapshot()
    delays = []
    rows = []
    operations = []
    close_error = ""

    def tick(due):
        nonlocal timer
        now = loop.time()
        delays.append(max(0, now - due) * 1000)
        timer = loop.call_at(now + .01, tick, now + .01)

    start, cpu = loop.time(), time.process_time()
    timer = loop.call_at(start + .01, tick, start + .01)
    try:
        for path in paths:
            if path not in ROOTS:
                raise ValueError("unsupported ECP path")
            if rows and gap_ms:
                await asyncio.sleep(gap_ms / 1000)
            if session.recovery_required:
                break
            row = dict(path=path.decode())
            try:
                response = await session.request("GET", path)
            except Exception as exc:
                row["failure"] = type(exc).__name__
            else:
                row.update(characteristics(response))
                row["failure"] = validate(path, response)
            op = session.last
            if operations:
                previous = operations[-1]
                row["gap_ms"] = 1000 * (op.started - previous.started - previous.elapsed)
            operations.append(op)
            rows.append(row)
            if row["failure"] or op.overdue:
                break
    finally:
        try:
            await session.aclose()
        except RetirementError as exc:
            close_error = type(exc).__name__
        finally:
            timer.cancel()

    wall, cpu = loop.time() - start, time.process_time() - cpu
    after = snapshot()
    # Idle expiry, stale detection and shutdown can update earlier operations.
    for row, op in zip(rows, operations):
        row.update(generation=op.generation, reused=op.reused, status=op.status,
                   body_bytes=op.received, latency_ms=1000 * op.elapsed,
                   outcome=op.outcome, possible_send=op.possible_send,
                   phase=op.phase, trace=op.trace, error=op.error,
                   retirement=op.retirement, cleanup=op.cleanup,
                   overdue=op.overdue, cleanup_error=op.cleanup_error,
                   cleanup_ms=1000 * op.cleanup_elapsed)
    successes = [r["latency_ms"] for r in rows if not r["failure"]]
    ok = (len(successes) == len(paths) and not close_error and not session.recovery_required
          and not after["other_tasks"] and after["fds"] == before["fds"]
          and all(not op.overdue for op in operations))
    return dict(stage=args.stage, requested_gap_ms=gap_ms, idle_s=limits.idle,
                planned=len(paths), successes=len(successes), failures=len(rows)-len(successes),
                generations=session.generation, connections=sum(
                    not op.reused and op.possible_send for op in operations),
                reuses=sum(op.reused for op in operations),
                retirements=sum(bool(op.retirement) for op in operations),
                success_ms=summary(successes), wall_s=wall, cpu_s=cpu, cpu_pct=100*cpu/wall,
                before=before, after=after, lag_ms=summary(delays), exchanges=rows,
                close_error=close_error, recovery_required=session.recovery_required, ok=ok)


async def run(args):
    limits = Limits()
    if args.stage == "check":
        paths, gaps = list(ROOTS), [0]
    elif args.stage in ("idle", "extended"):
        paths = [INFO, INFO]
        gaps = [250, 500, 750, 1500, 2000]
        if args.stage == "extended":
            limits = Limits(idle=35)
            gaps = [2000, 5000, 10000, 30000]
    else:
        paths, gaps = [INFO] * args.count, [getattr(args, "gap_ms", 0)]
    for gap in gaps:
        report = await measure(args, paths, gap, limits)
        print(json.dumps(report), flush=True)
        if not report["ok"]:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run(options())))
