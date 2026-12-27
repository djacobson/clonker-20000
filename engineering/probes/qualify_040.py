"""Integrated operator stages and loopback regression. Read 040_RUNBOOK first."""

import argparse
import asyncio
from copy import deepcopy
from ipaddress import IPv4Address
import json
import os
from pathlib import Path
import select
import signal
import sys
import tempfile
from time import monotonic, process_time

from clonker import device_config
from clonker.actions import Dispatcher, Outcome
from clonker.controls import Controls
from clonker.device_router import DeviceRouter
from engineering.probes.qualify_033 import MIXED, recipe
from engineering.probes.qualify_036 import Loopback, MUTE
from engineering.probes.qualify_039 import KEYS

SUN, DEN, EMPTY = "room-2", "room-1", "room-3"
PATTERNS = {
    "single": (0, [-1]),
    "slow": (.35, [-1, -1, -1]),
    "fast": (.04, [-1] * 5),
    "reverse": (.05, [-1, -1, 1, -1]),
}
COMPARE = {f"{mode}-{name}": pattern for mode in ("native", "discrete")
           for name, pattern in PATTERNS.items()}
STAGES = ["denon", "idle", "play", "mute", "overlap", "mixed", "rooms",
          "fidget", "cancel", "shutdown", "sustain", *KEYS, *COMPARE]


def configuration(stage, hosts, port=8060):
    """Only the rooms stage enables the second pair. Discard starter recipes."""
    data = recipe(MIXED)
    rooms = data["rooms"]
    denon = rooms[DEN]["actions"]
    for room_id, prefix in ((SUN, "SUN"), (DEN, "DEN")):
        if room_id == DEN and stage != "rooms":
            rooms[DEN] = deepcopy(rooms[EMPTY])
            rooms[DEN]["name"] = "Unused"
            continue
        room = rooms[room_id]
        devices = room["devices"]
        devices["device-1"]["endpoint"] = ""
        devices["device-2"]["endpoint"] = hosts[prefix + "_AVR"] + ":8080"
        devices["device-3"]["endpoint"] = f"{hosts[prefix + '_ROKU']}:{port}"
        if stage not in COMPARE and stage not in ("mute", "overlap"):
            for name in ("volume-up", "volume-down", MUTE):
                room["actions"][name] = deepcopy(denon[name])
        first = dict(denon["volume-down"], wait_after_ms=600)
        second = dict(rooms[SUN]["actions"]["home"], wait_after_ms=0)
        room["custom_actions"] = [
            dict(id="custom-action-1", name="Down then Home", steps=[first, second]),
            dict(id="custom-action-2", name="Quiet", steps=[
                dict(target="device-2", command=denon[MUTE]["on_command"], wait_after_ms=0)])]
    return device_config.prepare(data)


def resources():
    fds = list(Path("/proc/self/fd").iterdir())
    sockets = 0
    for fd in fds:
        try:
            sockets += str(fd.readlink()).startswith("socket:")
        except FileNotFoundError:
            pass  # Directory handle already closed.
    rss = int(Path("/proc/self/statm").read_text().split()[1])
    return dict(cpu=process_time(), rss=rss * os.sysconf("SC_PAGE_SIZE"),
                descriptors=len(fds) - 1, sockets=sockets, tasks=len(asyncio.all_tasks()))


class Trial(DeviceRouter):
    """Observe router boundaries, including independent maintenance HTTP."""

    def __init__(self, stage, config, tcp_port=23):
        super().__init__(config, denon_port=tcp_port, roku_discrete=stage.startswith("discrete"))
        self.destinations = {
            self._routes[id(room.actions["home"])].session: room.name
            for room in config.rooms.values() if room.actions["home"].configured
        }
        self.stage = stage
        self.events = []
        self.failed = False
        self.down_result = asyncio.Event()
        self.up_result = asyncio.Event()
        self.shutdown_errors = {}
        self.d = Dispatcher(config, self, feedback=self.result)
        self.wake = self.d.wake
        self.c = Controls(self.d, self.feedback)
        self.log("start", **resources())
        self.c.select(SUN)

    def log(self, event, **fields):
        self.events.append(dict(t=monotonic(), event=event, **fields))

    def feedback(self, phase, room, subject, ticket):
        self.log(phase, room=room.name, action=getattr(subject, "name", subject),
                 queue=self.d.status())

    def result(self, op, result):
        self.log("result", action=op.action_id, step=op.step, room=op.room.name,
                 outcome=result.outcome.name, direction=op.direction,
                 error=type(result.error).__name__ if result.error else None)
        if op.promotion:
            self.down_result.set()
        if result.outcome != Outcome.ACCEPTED:
            self.failed = True

    async def execute(self, operation):
        route = self._routes[id(operation.command)]
        self.log("execute", room=operation.room.name, action=operation.action_id,
                 admitted=operation.admitted_at, promotion=operation.promotion,
                 step=operation.step, native=route.native, queue=self.d.status())
        result = await super().execute(operation)
        if route.receiver:
            stream = route.receiver.adapter.session
            self.log("tcp", room=operation.room.name, command=route.native,
                     connect=stream.connect.started if stream.connect else None,
                     written=stream.write.ended if stream.write else None)
        return result

    async def _request(self, session, method, target):
        owner = self._roku[session.endpoint]
        previous = session.last
        result = await super()._request(session, method, target)
        attempt = session.last
        if target.startswith(b"/keyup/"):
            self.up_result.set()
        if attempt is not previous:
            self.log("http", path=target.decode(), started=attempt.started,
                     destination=self.destinations[session],
                     generation=attempt.generation, reused=attempt.reused,
                     raw=attempt.outcome, phase=attempt.phase, trace=attempt.trace,
                     error=attempt.error, retirement=attempt.retirement,
                     possible_send=attempt.possible_send, received=attempt.received,
                     validated=attempt.validated_at, deadline=attempt.deadline,
                     cleanup=attempt.cleanup, cleanup_error=attempt.cleanup_error,
                     status=attempt.status, outcome=result.outcome.name,
                     release=owner.last_release if target.startswith(b"/keyup/") else None)
        if result.outcome != Outcome.ACCEPTED:
            self.failed = True
        return result

    def failures(self):
        errors = dict(self.shutdown_errors)
        if self.d.last_cleanup_error:
            op, error = self.d.last_cleanup_error
            errors["cleanup"] = dict(room=op.room.name, action=op.action_id,
                                     step=op.step, error=type(error).__name__)
        for owner in self._roku.values():
            if owner.unknown:
                room = self.destinations[owner.session]
                errors.setdefault("abandoned", {})[room] = sorted(owner.unknown)
        if self.failed or self.d.last_failure:
            errors["command_or_http"] = True
        return errors

    def check(self):
        if self.d.last_cleanup_error:
            raise RuntimeError("Dispatcher cleanup failed") from self.d.last_cleanup_error[1]
        if self.failed or self.d.last_failure:
            raise RuntimeError("Stopped on failed or uncertain work")

    def input(self, fn, *args):
        self.check()
        self.log("input", control=fn.__name__, args=args)
        return fn(*args)

    def release(self, action):
        # An input failure must never veto the matching normalized edge.
        self.log("input", control="release", args=(action,))
        self.c.release(action)

    async def drain(self):
        await self.d.join()
        self.check()

    async def run(self):
        try:
            async with asyncio.timeout(75 if self.stage == "sustain" else 12):
                await self.sequence()
                if self.stage != "shutdown":
                    await self.drain()
                    # Queue completion alone cannot establish release completion.
                    while any(o.button or o.volume for o in self._roku.values()):
                        await asyncio.sleep(.05)
                    self.check()
                    self.log("drained", queue=self.d.status())
        except BaseException:
            # Includes interruption between a press and its scheduled release.
            for action in tuple(self.c._pressed):
                self.release(action)
            raise
        finally:
            try:
                await self.shutdown("dispatcher", self.d.close)
            finally:
                try:
                    # The shutdown trial deliberately lets close cancel a held key.
                    for action in tuple(self.c._pressed):
                        self.release(action)
                finally:
                    await self.close_router()
        self.check()
        if self.stage in ("cancel", "shutdown"):
            end = self.events[-1]
            if (end["debt"] or end["fenced"] or end["cleanup"] != "closed"
                    or end["queue"]["outstanding"] or end["queue"]["pending"]):
                raise RuntimeError("Incomplete shutdown")
            tail = (["/keypress/Home"] if self.stage == "cancel" else
                    ["/keypress/Left", "/keydown/Left", "/keyup/Left"])
            self.require_paths(0, ["/keypress/Right", "/keypress/Right",
                                   "/keydown/Right", "/keyup/Right", *tail])

    async def close_router(self):
        try:
            await self.shutdown("router", self.close)
        finally:
            self.log("closed", queue=self.d.status(), **resources())
            if self.stage in ("cancel", "shutdown"):
                self.record_cleanup()

    def record_cleanup(self):
        session, = self.destinations
        owner = self._roku[session.endpoint]
        op = session.last_retirement
        self.events[-1].update(debt=bool(owner.button or owner.volume or owner.unknown),
                               fenced=session.recovery_required,
                               cleanup=op.cleanup if op else None,
                               cleanup_error=op.cleanup_error if op else None)

    async def shutdown(self, component, close):
        try:
            await close()
        except BaseException as error:
            self.shutdown_errors[component] = type(error).__name__
            raise

    def check_fidget(self):
        self.check()
        if (self.d.status()["peak_outstanding"] or self.c._gestures or self.c._releasing
                or any(o.starts or o.button or o.volume or o._timer or o._worker
                       for o in self._roku.values())
                or any(e["event"] in ("admitted", "execute", "http", "tcp", "result")
                       for e in self.events)):
            raise RuntimeError("Unexpected Fidget work")

    def require_paths(self, start, expected):
        self.check()
        rows = [e for e in self.events[start:] if e["event"] == "http"]
        if ([e["path"] for e in rows] != expected
                or any(e["destination"] != self.d.room.name or e["raw"] != "complete"
                       or e["outcome"] != "ACCEPTED" for e in rows)):
            raise RuntimeError("Unexpected HTTP sequence or target")

    async def establish(self, key):
        action = "nav-" + key.lower()
        start = len(self.events)
        self.down_result.clear()
        self.input(self.c.press, action)
        await self.drain()
        await self.down_result.wait()
        await self.drain()
        self.require_paths(start, ["/keypress/" + key, "/keydown/" + key])
        gesture = self.c._gestures[action]
        owner = gesture.target
        if (gesture.down is None or not owner.owns_button(gesture.down)
                or owner.button.key != key or owner.button.releasing):
            raise RuntimeError("Missing established hold")
        self.log("owned", key=key, destination=self.destinations[owner.session],
                 due=gesture.due, queue=self.d.status())

    async def cancel_right(self):
        action = "nav-right"
        ticket = self.input(self.c.press, action)
        gesture = self.c._gestures[action]
        await self.drain()
        armed = (gesture.tap is ticket and self.c._gestures.get(action) is gesture
                 and gesture.timer is not None and not gesture.timer.cancelled()
                 and gesture.down is None)
        if armed:
            self.require_paths(0, ["/keypress/Right"])
        self.log("tap_retired", due=gesture.due, armed=armed, queue=self.d.status())
        if not armed or asyncio.get_running_loop().time() >= gesture.due:
            # run() supplies the release edge and closes both owners on failure.
            self.shutdown_errors["coverage"] = "missed pre-promotion window"
            raise RuntimeError("Missed pre-promotion window")
        self.log("cancel", key="Right")
        self.d.cancel()
        self.release(action)
        await self.drain()
        if not gesture.timer.cancelled():
            raise RuntimeError("Promotion timer survived cancellation")

        await self.establish("Right")
        self.log("cancel", key="Right")
        self.d.cancel()
        self.release(action)
        await self.drain()
        await self.up_result.wait()
        self.check()
        if gesture.target.button or gesture.target.unknown or gesture.target.session.recovery_required:
            raise RuntimeError("Right release unresolved")
        self.require_paths(0, ["/keypress/Right", "/keypress/Right",
                               "/keydown/Right", "/keyup/Right"])
        self.log("released_hold", key="Right", queue=self.d.status())

    async def sequence(self):
        stage, c, send = self.stage, self.c, self.input
        if stage in COMPARE:
            interval, steps = COMPARE[stage]
            for i, step in enumerate(steps):
                if i:
                    await asyncio.sleep(interval)
                send(c.volume, step)
        elif stage in KEYS:
            for duration in (.12, .55):
                send(c.press, stage)
                try:
                    await asyncio.sleep(duration)
                finally:
                    self.release(stage)
                await self.drain()
                await asyncio.sleep(.4)
        elif stage in ("play", "mute"):
            send(c.activate, "play-pause" if stage == "play" else MUTE)
        elif stage == "denon":
            for action in (MUTE, "volume-down", MUTE, MUTE):
                send(c.activate, action)
                await self.drain()
                await asyncio.sleep(.4)
            for step in (-1, -1, 1, -1):
                send(c.volume, step)
        elif stage == "idle":
            for _ in range(2):
                send(c.volume, -1)
                await self.drain()
            await asyncio.sleep(2)
            receiver, = self._receivers.values()
            await receiver._stop_reader()
            stream = receiver.adapter.session
            self.log("local retirement", connected=stream.connected)
            receiver.adapter._retire("cancelled")
            send(c.volume, -1)
        elif stage == "mixed":
            send(c.run_selected)
            await asyncio.sleep(.15)
            c.scroll(1)
            send(c.activate, "nav-right")
        elif stage == "rooms":
            send(c.press, "nav-right")
            await asyncio.sleep(.45)
            send(c.volume, -1)
            c.select(DEN)
            c.scroll(1)
            send(c.volume, -1)
            send(c.activate, "home")
            self.release("nav-right")
        elif stage == "overlap":
            send(c.press, "nav-right")
            await asyncio.sleep(.35)
            send(c.volume, -1)
            await asyncio.sleep(.15)
            self.release("nav-right")
        elif stage == "fidget":
            room = c.select(EMPTY)
            for action in room.actions:
                if send(c.activate, action) is not None:
                    raise RuntimeError("Unexpected configured action")
            for delta in (1, -1):
                send(c.scroll, delta)
                send(c.run_selected)
                for action in KEYS:
                    send(c.press, action)
                    self.check_fidget()
                    self.release(action)
            await asyncio.sleep(0)
            self.check_fidget()
            if c._pressed:
                raise RuntimeError("Unreleased Fidget input")
        elif stage in ("cancel", "shutdown"):
            await self.cancel_right()
            if stage == "cancel":
                send(c.activate, "home")
            else:
                await self.establish("Left")
        elif stage == "sustain":
            c.scroll(1)
            for i in range(60):
                send(c.run_selected)
                send(c.activate, "nav-right" if i % 2 == 0 else "nav-left")
                await self.drain()
                if i % 10 == 0:
                    self.log("sample", **resources())
                await asyncio.sleep(.75)


class Integrated(Loopback):
    def trial(self, stage):
        hosts = {f"{room}_{device}": host for room, host in
                 (("SUN", "127.0.0.1"), ("DEN", "127.0.0.2"))
                 for device in ("AVR", "ROKU")}
        return Trial(stage, configuration(stage, hosts, self.port), self.tcp_port)

    def paths(self):
        return [head.split()[1].decode() for _, head in self.requests]

    async def test_denon(self):
        trial = self.trial("denon")
        await trial.run()
        self.assertEqual([self.commands.get_nowait()[1] for _ in range(8)],
                         [x + b"\r" for x in b"MUON MVDOWN MUON MUOFF MVDOWN MVDOWN MVUP MVDOWN".split()])
        self.assertEqual(len({e["connect"] for e in trial.events if e["event"] == "tcp"}), 1)

    async def test_idle(self):
        trial = self.trial("idle")
        await trial.run()
        self.assertEqual(len({e["connect"] for e in trial.events if e["event"] == "tcp"}), 2)

    async def test_patterns(self):
        for stage, (_, steps) in COMPARE.items():
            self.requests.clear()
            trial = self.trial(stage)
            await trial.run()
            paths = self.paths()
            self.assertEqual(paths, [e["path"] for e in trial.events if e["event"] == "http"])
            if stage.startswith("discrete"):
                self.assertEqual(paths, ["/keypress/Volume" + ("Up" if s > 0 else "Down")
                                         for s in steps])
            else:
                self.assertEqual(paths[1::2], [p.replace("keydown", "keyup") for p in paths[::2]])
                self.assertEqual(len(paths), 2 * dict(single=1, slow=3, fast=1, reverse=3)[stage[7:]])

    async def test_rooms(self):
        await self.listen(self.denon, "127.0.0.2", self.tcp_port)
        await self.listen(self.web, "127.0.0.2", self.port)
        trial = self.trial("rooms")
        await trial.run()
        self.assert_releases(trial, ["nav-right"])
        hosts = {self.commands.get_nowait()[0].get_extra_info("sockname")[0] for _ in range(2)}
        self.assertEqual(hosts, {"127.0.0.1", "127.0.0.2"})
        for writer, head in self.requests:
            expected = "127.0.0.2" if b"Home" in head else "127.0.0.1"
            self.assertEqual(writer.get_extra_info("sockname")[0], expected)
        self.assertCountEqual(self.paths(), ["/keypress/Right", "/keydown/Right",
                                            "/keyup/Right", "/keypress/Home"])

    async def test_mixed_and_fidget(self):
        quiet = self.trial("fidget")
        await quiet.run()
        with tempfile.TemporaryFile(mode="w+") as output:
            write_report(quiet, output, True)
            output.seek(0)
            self.assertEqual(json.load(output)["summary"]["peak_outstanding"], 0)
        self.assertFalse(self.clients)
        trial = self.trial("mixed")
        await trial.run()
        self.assertEqual(self.commands.get_nowait()[1], b"MVDOWN\r")
        self.assertEqual(self.paths(), ["/keypress/Right", "/keypress/Home"])
        first, _, last = [e["t"] for e in trial.events if e["event"] == "execute"]
        self.assertGreaterEqual(last - first, .6)

    async def test_gestures(self):
        for stage, key in KEYS.items():
            self.requests.clear()
            trial = self.trial(stage)
            await trial.run()
            self.assert_releases(trial, [stage, stage])
            up, = [e for e in trial.events if e.get("release")]
            edge = next(e for e in reversed(trial.events) if e.get("control") == "release")
            self.assertLessEqual(edge["t"], up["release"][2])
            self.assertLessEqual(up["release"][2], up["started"])
            self.assertLessEqual(up["started"], up["t"])
            self.assertEqual(self.paths(), [f"/{verb}/{key}" for verb in
                                            ("keypress", "keypress", "keydown", "keyup")])

    async def test_cancel_shutdown_overlap(self):
        for stage in ("cancel", "shutdown", "overlap"):
            self.requests.clear()
            trial = self.trial(stage)
            await trial.run()
            expected = ["nav-right"] * (1 if stage == "overlap" else 2)
            if stage == "shutdown":
                expected.append("nav-left")
            self.assert_releases(trial, expected)
            paths = self.paths()
            self.assertEqual(paths.count("/keydown/Right"), 1)
            self.assertEqual(paths.count("/keyup/Right"), 1)
            self.assertIn(dict(cancel="/keypress/Home", shutdown="/keyup/Left",
                               overlap="/keyup/VolumeDown")[stage], paths)

    def assert_releases(self, trial, expected):
        edges = [e for e in trial.events if e.get("control") == "release"]
        feedback = [e for e in trial.events if e["event"] == "released"]
        self.assertEqual([e["args"][0] for e in edges], expected)
        self.assertEqual([e["action"] for e in feedback], expected)
        for edge, observed in zip(edges, feedback, strict=True):
            self.assertLessEqual(edge["t"], observed["t"])

    async def test_fidget_edges(self):
        trial = self.trial("fidget")
        await trial.run()
        self.assert_releases(trial, list(KEYS) * 2)
        self.assertEqual(sum(e["event"] == "selection" for e in trial.events), 2)
        self.assertFalse(trial.c._pressed)
        self.assertFalse(trial.failures())
        self.assertFalse(self.clients)
        trial.check_fidget()

    async def test_uncertain_release(self):
        self.drop_first = True
        trial = self.trial("overlap")
        with self.assertRaisesRegex(RuntimeError, "uncertain"):
            await trial.run()
        self.assert_releases(trial, ["nav-right"])
        self.assertEqual(self.paths(), ["/keypress/Right"])

    async def test_accepted_cleanup_failure(self):
        trial = self.trial("overlap")
        cleanup = trial.cleanup

        async def fail_promotion(op, result):
            await cleanup(op, result)
            if op.promotion:
                raise OSError("injected after cleanup")

        trial.cleanup = fail_promotion
        with self.assertRaisesRegex(RuntimeError, "cleanup failed"):
            await trial.run()
        self.assert_releases(trial, ["nav-right"])
        self.assertEqual(self.paths(), ["/keypress/Right", "/keydown/Right", "/keyup/Right"])
        with tempfile.TemporaryFile(mode="w+") as output:
            summary = write_report(trial, output, True)
            output.seek(0)
            events = json.load(output)["events"]
        self.assertFalse(summary["completed"])
        self.assertEqual(summary["failures"]["cleanup"]["error"], "OSError")
        self.assertEqual([e["outcome"] for e in events if e["event"] == "result"],
                         ["ACCEPTED", "ACCEPTED"])
        self.assertEqual(events[-1]["event"], "closed")

    async def test_final_drain_cleanup_failure(self):
        trial = self.trial("play")
        cleanup = trial.cleanup

        async def fail_cleanup(op, result):
            await cleanup(op, result)
            raise OSError("injected after final acceptance")

        trial.cleanup = fail_cleanup
        with self.assertRaisesRegex(RuntimeError, "cleanup failed"):
            await trial.run()
        self.assertIsNone(trial.d.last_failure)
        self.assertEqual(trial.failures()["cleanup"]["action"], "play-pause")
        self.assertEqual(trial.events[-1]["event"], "closed")

    async def test_abandoned_release(self):
        from unittest.mock import patch

        self.reject_release = True
        trial = self.trial("nav-up")
        with patch.object(asyncio.get_running_loop(), "call_exception_handler") as report:
            with self.assertRaises(ExceptionGroup):
                await trial.run()
            self.assertIn("unknown", report.call_args.args[0]["message"])
        self.assertEqual(self.paths().count("/keyup/Up"), 3)
        with tempfile.TemporaryFile(mode="w+") as output:
            summary = write_report(trial, output, False)
        self.assertFalse(summary["completed"])
        self.assertEqual(summary["failures"]["router"], "ExceptionGroup")
        self.assertEqual(summary["failures"]["abandoned"], {"Sunroom": ["Up"]})

    async def test_local_failure(self):
        self.drop_first = True
        trial = self.trial("mixed")
        try:
            trial.c.activate("home")
            trial.c.volume(-1)
            await trial.d.join()
            self.assertTrue(trial.failed)
            self.assertEqual(self.commands.get_nowait()[1], b"MVDOWN\r")
            trial.c.activate("nav-left")
            await trial.d.join()
            self.assertEqual(self.paths(), ["/keypress/Home", "/keypress/Left"])
            self.assertEqual(trial.events[-1]["outcome"], "ACCEPTED")
        finally:
            await trial.d.close()
            await trial.close()

    async def web(self, reader, writer):
        if getattr(self, "reject_release", False):
            while True:
                head = await reader.readuntil(b"\r\n\r\n")
                self.requests.append((writer, head))
                code = b"503 Busy" if b"/keyup/" in head else b"200 OK"
                writer.write(b"HTTP/1.1 " + code + b"\r\nContent-Length: 0\r\n\r\n")
                await writer.drain()
        if getattr(self, "drop_first", False) and not self.requests:
            self.requests.append((writer, await reader.readuntil(b"\r\n\r\n")))
            return
        await super().web(reader, writer)

    async def test_sustain(self):
        trial = self.trial("sustain")
        await trial.run()
        self.assertEqual(len(self.requests), 60)
        self.assertEqual(self.commands.qsize(), 60)
        self.assertEqual({self.commands.get_nowait()[1] for _ in range(60)}, {b"MUON\r"})
        self.assertEqual(trial.d.status()["outstanding"], 0)

    async def test_taps(self):
        for stage in ("mute", "play"):
            await self.trial(stage).run()
        self.assertEqual(self.paths(), ["/keypress/VolumeMute", "/keypress/Play"])


async def live(stage, config, output):
    trial = Trial(stage, config)
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()

    def abort():
        if not task.cancelling() and not trial.d._closed:
            task.cancel()

    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        loop.add_signal_handler(sig, abort)
    complete = False
    try:
        await trial.run()
        if stage in ("cancel", "shutdown"):
            for name in ("descriptors", "sockets", "tasks"):
                if trial.events[0][name] != trial.events[-1][name]:
                    trial.shutdown_errors["resources"] = name
                    raise RuntimeError("Resource count changed")
        complete = True
    finally:
        print(write_report(trial, output, complete), "Evidence", output.name)


def write_report(trial, output, complete):
    events = trial.events
    elapsed = monotonic() - events[0]["t"]
    failures = trial.failures()
    summary = dict(stage=trial.stage, completed=complete and not failures,
                   failures=failures, seconds=round(elapsed, 4),
                   cpu_percent=round(100 * (process_time() - events[0]["cpu"]) / elapsed, 2),
                   http_attempts=sum(e["event"] == "http" for e in events),
                   tcp_results=sum(e["event"] == "tcp" for e in events),
                   oldest_sample_ms=round(1000 * max(
                       e.get("queue", {}).get("oldest_age_seconds") or 0 for e in events), 2),
                   **trial.d.status())
    json.dump(dict(summary=summary, events=events), output, indent=2)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=STAGES)
    stage = parser.parse_args().stage
    rooms = ("SUN", "DEN") if stage == "rooms" else ("SUN",)
    hosts = {}
    for room in rooms:
        for device in ("AVR", "ROKU"):
            name = room + "_" + device
            address = IPv4Address(os.environ.get(name, ""))
            if (not address.is_private or address.is_loopback or address.is_reserved
                    or address.is_link_local or address.is_unspecified or str(address) in hosts.values()):
                parser.error(f"Expected distinct private LAN IPv4 for {name}")
            hosts[name] = str(address)
    config = configuration(stage, hosts)
    token = "RUN-" + stage.upper()
    print(stage, hosts, "AVR TCP 23, Roku 8060")
    print("Verify room, safe ceiling, independent stop and runbook. Enter", token,
          "within 30 seconds:", flush=True)
    if (not sys.stdin.isatty() or not select.select([sys.stdin], [], [], 30)[0]
            or sys.stdin.readline() != token + "\n"):
        raise SystemExit("No authorization")
    os.umask(0o077)
    path = Path.home() / f"040-{stage}-{os.getpid()}.json"
    with path.open("x") as output:
        asyncio.run(live(stage, config, output))


if __name__ == "__main__":
    main()
