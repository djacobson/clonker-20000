"""Owner-operated Denon qualification. Run from App Shell with python -m."""
import argparse
import asyncio
from ipaddress import IPv4Address
import re
import select
import subprocess
import sys
from time import monotonic, monotonic_ns

from clonker.devices.denon import Denon, route
from clonker.net.tcp_async import Readiness
from clonker.net.tcp_native import NativeSession

DISCRETE = ("MUON", "MUOFF", "MSQUICK1", "MSQUICK2", "MSQUICK3", "MSMOVIE")
POLICIES = ("session", "native", "discrete-timeout", "volume-timeout",
            "discrete-blocking", "volume-blocking")


class Uncertain(Exception):
    pass


def volume(line):
    """Absolute scale. Reserve 99 (minimum) and unknown encodings."""
    match = re.fullmatch(rb"MV([0-9]{2})(5?)", line)
    if match:
        value = int(match[1]) + (0.5 if match[2] else 0)
        if value <= 98:
            return value


def options(argv):
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("receiver", type=IPv4Address)
    p.add_argument("--stage", choices=("read", "pair", "burst", "switch", *DISCRETE),
                   default="read", help="default read, burst is three steps each way")
    p.add_argument("--second", type=IPv4Address, help="switch only")
    p.add_argument("--custom", action="store_true", help="route discrete action as custom")
    p.add_argument("--mode", choices=("POLL", "EVENT"),
                   help="asyncio readiness with session policy (default standalone)")
    p.add_argument("--policy", choices=POLICIES, default="session",
                   help="native write overrides use 50 ms or supervised blocking")
    p.add_argument("--volume-display", choices=("relative", "absolute", "both"),
                   default="both", help="volume presentation (default: %(default)s)")
    p.add_argument("--idle", type=float, default=60, help="read idle seconds (0.1–300)")
    p.add_argument("--window", type=float, default=2, help="report seconds (0.1–10)")
    a = p.parse_args(argv)
    if a.mode and a.policy != "session":
        p.error("asyncio requires session policy")
    if not (0.1 <= a.idle <= 300 and 0.1 <= a.window <= 10):
        p.error("duration outside bounds")
    if (a.stage == "switch") != bool(a.second) or a.second == a.receiver:
        p.error("switch requires a distinct --second, other stages forbid it")
    if a.custom and a.stage not in DISCRETE:
        p.error("--custom requires a discrete action")
    if a.policy.startswith("volume") and a.stage not in ("pair", "burst"):
        p.error("volume override requires pair or burst")
    return a


def adapter(policy):
    if policy == "session":
        return Denon(adaptive_pacing=True)
    overrides = {}
    if "-" in policy:
        category, mode = policy.split("-")
        overrides[category + "_mode"] = 0.05 if mode == "timeout" else "blocking"
    return Denon(NativeSession(), adaptive_pacing=True, **overrides)


class Trial:
    def __init__(self, args):
        self.a = args
        self.d = adapter(args.policy)
        self.s = self.d.session
        self.ready = Readiness(self.s, args.mode) if args.mode else None
        self.origin = self.last = monotonic()
        self.gap = 0
        self.connections = []
        self.allowed = None
        self.changed = False
        self.expect_fresh = True

    def format_volume(self, value):
        mode = self.a.volume_display
        if mode == "absolute":
            return f"{value:.1f}"
        relative = f"{value - 80:+.1f} dB".replace("-", "−")
        if mode == "both":
            return f"{relative} ({value:.1f} absolute)"
        return relative

    def log(self, message):
        print(f"+{monotonic()-self.origin:8.3f} {message}", flush=True)

    async def scheduled_turn(self, until, idle, prompt):
        # A new connect needs an immediate adapter turn. Once connected,
        # eligibility (even if already due) must wake us without socket traffic.
        op = self.d.pending
        if until and self.s.endpoint is not None:
            if op and self.s.connected and op.write is None:
                until = min(until, op.eligible)
            loop = asyncio.get_running_loop()
            if prompt:
                loop.add_reader(sys.stdin, self.ready.wake)
            try:
                await self.ready.wait(until, idle=idle)
            finally:
                if prompt:
                    loop.remove_reader(sys.stdin)
        return self.d.service(0)

    def turn(self, until=0, *, idle=False, prompt=False):
        # Bound deliberate poll sleeps so service gaps remain interpretable.
        now = monotonic()
        self.gap = max(self.gap, now - self.last)
        self.last = now
        if self.ready:
            lines = self.runner.run(self.scheduled_turn(until, idle, prompt))
        else:
            lines = self.d.service(min(until, now + .02))
        values = []
        for line in lines:
            v = volume(line)
            detail = "" if v is None else f" {self.format_volume(v)}"
            self.log(f"rx {line!r}{detail}")
            if v is not None:
                values.append(v)
        if self.allowed is not None:
            for v in values:
                if v not in self.allowed:
                    raise Uncertain(f"unexpected volume {self.format_volume(v)}")
                # During a burst reports may skip steps but cannot reverse.
                self.allowed = self.allowed[self.allowed.index(v):]
        if self.a.stage in ("read", "switch", "pair", "burst") and any(
                x.startswith(b"MV") and not x.startswith(b"MVMAX ")
                and volume(x) is None for x in lines):
            raise Uncertain("unknown volume report")
        return values

    def observe(self, seconds, query=None):
        end = (query.write.ended if query else monotonic()) + seconds
        candidate = None
        while monotonic() < end:
            values = self.turn(end, idle=query is None)
            if query and values and self.s.last_receive <= end:
                if candidate is not None or len(values) != 1:
                    raise Uncertain("multiple volume reports in query window")
                candidate = values[0]
                delay = self.s.last_receive - query.write.ended
                self.log(f"candidate after {delay*1000:.3f}ms (uncorrelated)")
        if query and candidate is None:
            raise Uncertain("no numeric MV candidate before deadline")
        return candidate

    def confirm(self, prompt, token):
        if not sys.stdin.isatty():
            raise Uncertain("interactive terminal required")
        self.log(f"{prompt} | type {token} within 30s")
        end = monotonic() + 30
        while monotonic() < end:
            if self.s.connected:
                self.turn(end, idle=True, prompt=True)
            if select.select([sys.stdin], [], [], 0 if self.s.connected else .1)[0]:
                if sys.stdin.readline().strip() == token and monotonic() < end:
                    self.log(f"owner confirmed {token}")
                    return
                break
        raise Uncertain("approval absent or observation disputed")

    def select(self, address, port=23):
        if self.d.pending or self.s.pending:
            raise RuntimeError("pending work at switch")
        self.d.select(str(address), tcp_port=port)
        if self.s.endpoint is not None:
            raise RuntimeError("stream retained across selection")
        self.expect_fresh = True
        self.log(f"selected {address} detached")

    def send(self, name, stamp=None):
        if name != "MV?":
            if self.a.stage not in ("pair", "burst", name):
                raise RuntimeError("action outside selected stage")
            self.changed = True
        fresh = self.s.endpoint is None
        if fresh != self.expect_fresh:
            raise RuntimeError("unexpected connection lifecycle")
        self.expect_fresh = False
        if fresh:
            self.last = monotonic()
        start = monotonic()
        op = self.d.start(name, start + 3, observed_ns=stamp)
        eligible = f"{op.eligible-self.origin:.6f}" if op.eligible else "free"
        self.log(f"{name} input_ns={stamp} eligible={eligible}")
        try:
            while self.d.pending:
                self.turn(op.deadline)
        finally:
            if self.d.pending:
                self.d.cancel()
            w = op.write
            stats = "no write"
            if w:
                stats = (f"{w.outcome} {w.accepted}/{w.requested}B calls={w.calls} "
                         f"max_send={w.longest_send*1000:.3f}ms")
                if w.ended:
                    stats += (f" end=+{w.ended-self.origin:.6f} "
                              f"latency={(w.ended-start)*1000:.3f}ms")
            self.log(f"{name} {op.outcome} write={stats}")
        c = self.s.connect
        if (op.outcome != "complete" or not self.s.connected
                or self.s.endpoint != self.d.endpoint or c.outcome != "complete"):
            raise RuntimeError("incomplete transport")
        if fresh:
            if any(c is old for old in self.connections):
                raise RuntimeError("stale connect record")
            self.connections.append(c)
            self.log(f"connect #{len(self.connections)} {(c.ended-c.started)*1000:.3f}ms")
        elif c is not self.connections[-1]:
            raise RuntimeError("unexpected reconnect")
        else:
            self.log(f"reused #{len(self.connections)}")
        return op

    def query(self):
        # Session reads before sending. Exclude lines from the write turn.
        op = self.send("MV?")
        return self.observe(self.a.window, op)

    def steps(self):
        count = 3 if self.a.stage == "burst" else 1
        baseline = self.query()
        display = self.format_volume
        self.log(f"baseline {display(baseline)}")
        if not 5 <= baseline <= 60:
            raise Uncertain(f"{display(baseline)} outside probe guard "
                            f"({display(5)} to {display(60)})")
        self.allowed = [baseline]
        level = baseline
        for name, delta in (("MVDOWN", -.5), ("MVUP", .5)):
            self.confirm(f"Panel {display(level)} verified, approve {count} x {name}? "
                         f"Expected {display(level + count * delta)}", name)
            self.turn()
            first = monotonic_ns() - (count - 1) * 20_000_000
            for i in range(count):
                level += delta
                self.send(name, first + i * 20_000_000)
                # The adapter reads first on joint readiness. Only reports
                # from subsequent turns can reflect this additional step.
                self.allowed.append(level)
            self.observe(self.a.window)
            self.allowed = [level]
            if self.query() != level:
                raise Uncertain(f"step mismatch, expected {display(level)}")
        self.confirm(f"Panel restored to {display(baseline)}?", "RESTORED")

    def run(self):
        if self.ready:
            # Share the synchronous safety workflow. One loop per trial,
            # no background owner or concurrent adapter mutation.
            with asyncio.Runner() as self.runner:
                self.log(f"asyncio {self.ready.mode}")
                self.stages()
                self.log(f"wakes {dict(self.ready.counts)}")
        else:
            self.stages()

    def stages(self):
        a = self.a
        override = " (50ms)" if a.policy.endswith("timeout") else ""
        self.log(f"{a.stage} {a.receiver} {type(self.s).__name__} {a.policy}{override} "
                 "setup/rx=nonblocking")
        try:
            if a.policy.endswith("blocking"):
                self.confirm("May hang until watchdog kills process", "BLOCK")
            self.select(a.receiver)
            if a.stage == "read":
                self.query()
                self.query()
                self.log(f"idle {a.idle:g}s")
                self.observe(a.idle)
                self.query()
            elif a.stage == "switch":
                self.query()
                for target in (a.second, a.receiver):
                    self.select(target)
                    self.query()
            elif a.stage in ("pair", "burst"):
                extra = " Pair passed here." if a.stage == "burst" else ""
                self.confirm("Quiet source, safe away from limits, exclusive control."
                             + extra, a.stage)
                self.steps()
            else:
                kind = "custom" if a.custom else "fundamental"
                name = route(kind, "GET", "/goform/formiPhoneAppDirect.xml?" + a.stage)
                if name != a.stage:
                    raise RuntimeError("route mismatch")
                self.confirm(f"{kind} {name} once. Safe source, mode and recalled volume?",
                             name)
                self.send(name)
                self.observe(a.window)
                self.confirm("Expected effect independently observed?", "VERIFIED")
        finally:
            try:
                self.d.close()
            except OSError:
                self.log("retirement failed")
                raise
            if self.s.endpoint or self.s.pending or self.d.pending:
                raise RuntimeError("retirement incomplete")
            self.log(f"retired | max turn gap {self.gap*1000:.3f}ms")


def execute(args):
    trial = Trial(args)
    try:
        trial.run()
    except (Uncertain, KeyboardInterrupt, OSError, EOFError, RuntimeError) as error:
        result = "INCONCLUSIVE" if isinstance(error, (Uncertain, KeyboardInterrupt)) else "FAIL"
        print(result, type(error).__name__, error, *getattr(error, "__notes__", ()))
        if trial.changed:
            print("Equipment state uncertain. Inspect manually. No replay.")
        return 1
    print("PASS", "owner verified" if trial.changed else "transport and MV observations only")
    return 0


if __name__ == "__main__":
    args = options(sys.argv[1:])
    if args.policy.endswith("blocking"):
        # A separate interpreter owns the socket. No in-process timer can
        # guarantee cancellation of a blocked native call.
        worker = ("from engineering.probes.denon_015 import execute, options, sys\n"
                  "sys.exit(execute(options(sys.argv[1:])))")
        try:
            status = subprocess.run([sys.executable, "-Bu", "-c", worker, *sys.argv[1:]],
                                    timeout=240).returncode
        except (KeyboardInterrupt, subprocess.TimeoutExpired):
            sys.exit("INCONCLUSIVE watchdog/interruption, inspect equipment manually")
        sys.exit(status)
    sys.exit(execute(args))
