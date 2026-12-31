"""Interactive physical qualification. Run only per 100_WAKES.md."""

import argparse
import asyncio
from contextlib import AsyncExitStack, contextmanager
import os
from pathlib import Path
import signal
import socket
import sys
from time import monotonic
from unittest.mock import patch

from clonker import display, main
from clonker.device_router import DeviceRouter
from clonker.controls import gpio
from clonker.controls.encoders import CUSTOM
from .qualify_046 import until
from .qualify_049 import RemoteFixture
from .timing_100 import Timing, Window

GUIDE = Path(__file__).parents[1] / "investigations/100_WAKES.md"
STAGES = GUIDE.read_text().split("<!-- cards -->")[1].strip().split("\n---\n")
COMMON = """
No stage deadline. Repeat any gesture. Enter one token per line.
help repeats this card, log shows new events, mark starts a fresh sample,
report prints statistics, next confirms your observations and advances one
card only. quit ends early. Final card uses finish. Ctrl-C stops."""
TOKENS = ({"idle", "mixed", "slow", "normal"}, {"remote", "save"},
          {"stop", "cleanup", "normal"}, {"local", "wide", "clear"})


def isolated():
    host = os.environ.get("HOST_NET")
    if (os.geteuid() == 0 or not host or os.readlink("/proc/self/ns/net") == host
            or socket.if_nameindex() != [(1, "lo")]):
        raise RuntimeError("Require unprivileged private loopback namespace")


class Bench(RemoteFixture):
    """Use the loopback fixture without unittest's debug event loop."""

    fault = peer = "normal"
    cursor = 0

    def addCleanup(self, fn, *args, **kw):
        self.stack.callback(fn, *args, **kw)

    def addAsyncCleanup(self, fn, *args, **kw):
        self.stack.push_async_callback(fn, *args, **kw)

    async def prepare(self, stack):
        self.stack = stack
        self.timing = Timing()
        await self.asyncSetUp()
        del self.data["rooms"]["room-2"]
        self.room["devices"]["device-1"]["endpoint"] = ""
        actions = self.room["custom_actions"]
        del actions[3:]
        actions[2]["name"] = "Picture Cycle"
        for action in actions:
            steps = action["steps"]
            steps[0]["wait_after_ms"] = 1500
            steps.insert(1, dict(steps[0], wait_after_ms=250))
        for room in self.data["rooms"].values():
            for device in room["devices"].values():
                if device["endpoint"] not in ("", f"127.0.0.1:{self.port}",
                                              f"127.0.0.1:{self.tcp_port}"):
                    raise RuntimeError("Unexpected endpoint")
        self.r = main.Requests(physical=True, opener=self.open_gpio)
        self.input = self.r.physical
        self.timing.inputs(stack, self.input)
        self.snapshot = gpio.snapshot
        stack.enter_context(patch.object(gpio, "snapshot", self.sample))
        cleanup = DeviceRouter.cleanup

        async def retire(router, op, result):
            await cleanup(router, op, result)
            if self.peer == "cleanup" and op.step == 2:
                raise OSError("qualification after real cleanup")

        stack.enter_context(patch.object(DeviceRouter, "cleanup", retire))

    @contextmanager
    def open_gpio(self):
        if self.fault == "wide":
            raise gpio.SourceError("qualification reopen")
        with gpio.acquire() as request:
            read = request.read_edge_events

            def observe(**kw):
                return self.timing.read(read(**kw))

            with patch.object(type(request), "read_edge_events", staticmethod(observe)):
                yield request

    def sample(self, request):
        if self.fault == "wide":
            raise gpio.SourceError("qualification snapshot")
        levels = self.snapshot(request)
        if self.fault == "local":
            # Two matching disagreements, then dirty only the isolated guard.
            probe = self.input.recovery.probes.get(CUSTOM)
            pin = CUSTOM[0]
            if probe:
                levels[pin] = not self.input.reader.predicted[pin]
            else:
                levels[pin] = not levels[pin]
        return levels

    async def denon(self, reader, writer):
        while True:
            self.timing.record("Denon", await reader.readuntil(b"\r"))

    async def web(self, reader, writer):
        while True:
            head = await reader.readuntil(b"\r\n\r\n")
            self.timing.record("Roku", *head.split()[:2])
            if self.peer == "slow":
                await asyncio.sleep(.18)
            if self.peer == "stop":
                self.hits += 1
                if self.hits >= 2:
                    return
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nOK")
            await writer.drain()

    async def token(self, word):
        p = self.input
        if word in ("idle", "mixed", "mark"):
            self.timing.window = Window(word)
            self.timing.record("sample", word)
        elif word in ("remote", "save"):
            if not self.r.admin:
                print("Wait for physical CONFIG")
                return
            self.form = dict(self.data, revision=self.r.active.candidate.revision)
            if word == "remote":
                print(await self.action())
                text = await self.call("/api/diagnostics/capture", post=True)
                self.assertTrue(text.strip())
                print("Diagnostic characters", len(text))
            else:
                previous = self.r.active
                self.room["name"] = "Study" if self.room["name"] == "Den" else "Den"
                print(await self.send())
                self.assertIsNot(previous, self.r.active)
        elif word in ("local", "wide", "clear"):
            if word == "clear" and self.fault == "normal":
                print("No injection active")
                return
            if word != "clear" and (self.fault != "normal" or p.room != "room-1"
                                     or p.config or p.recovery.probes or not p.reader):
                print("Restore healthy RUN 1 first")
                return
            self.timing.record("injection", word)
            self.fault = "normal" if word == "clear" else word
            if p.reader:
                p.wake()
            if word == "local":
                await until(lambda: CUSTOM in p.recovery.probes)
                self.assertEqual(set(p.recovery.probes), {CUSTOM})
                self.assertFalse(p.inhibited)
            elif word == "wide":
                await until(lambda: p.inhibited and not p.reader)
            else:
                async with asyncio.timeout(12):
                    while p.inhibited or not p.reader or p.recovery.probes or not p.room:
                        await asyncio.sleep(.05)
                self.assertTrue(p.interlocked)
        elif word == "report":
            self.timing.window.report()
        elif word == "log":
            end = len(self.timing.history)
            for event in self.timing.history[self.cursor:end]:
                print(*event)
            self.cursor = end
        else:
            self.hits = 0
            self.peer = word
        print("mode", self.r.actual, "admin", bool(self.r.admin), "room", p.room,
              "paused", p.inhibited,
              "quarantine", list(p.recovery.probes), "interlock", p.interlocked,
              "injection", self.fault, "peer", self.peer, self.r.feedback.status())

    async def cards(self, lines):
        for index, card in enumerate(STAGES):
            advance = "finish" if index == len(STAGES) - 1 else "next"
            self.timing.window = Window(f"card {index+1}")
            print(card, COMMON, "Card tokens:", *sorted(TOKENS[index]))
            while True:
                print(f"[{index+1}] > ", end="", flush=True)
                word = await lines.get()
                if word == "quit":
                    return False
                if word == advance:
                    if self.fault != "normal" or self.peer != "normal":
                        print("Remove injection first")
                        continue
                    self.timing.window.report()
                    break
                if word in TOKENS[index] | {"mark", "report", "log"}:
                    await self.token(word)
                else:
                    print(card, COMMON, "Card tokens:", *sorted(TOKENS[index]))
        return True

    async def monitor(self):
        while True:
            due = monotonic() + .02
            await asyncio.sleep(.02)
            self.timing.window.add("loop", max(0, monotonic() - due))
            if self.panel.error or self.panel.retries:
                print("OLED failed", self.r.feedback.status(), flush=True)
            self.panel.check()
            if self.task.done() or self.r.deadline is not None:
                raise RuntimeError("Application stopped")


async def run(interval, transfer="stock"):
    from smbus2 import SMBus

    loop = asyncio.get_running_loop()
    lines = asyncio.Queue()
    bench = Bench()
    async with AsyncExitStack() as stack:
        await bench.prepare(stack)
        if interval != 100:
            stack.enter_context(patch.object(display, "REFRESH", interval / 1000))
        elif display.REFRESH != .100:
            raise RuntimeError("Baseline governor changed")
        bench.timing.screen(stack, SMBus)
        if transfer != "stock":
            from luma.oled.device import sh1106
            from .oled_102 import packed

            def output(device, image):
                packed(device, image, combined=transfer == "combined")

            stack.enter_context(patch.object(sh1106, "display", output))
        print("OLED transfer", transfer)
        await bench.launch()
        bench.panel = bench.r.feedback.display
        await until(lambda: bench.panel.ready and bench.input.room == "room-1")
        if bench.input.config:
            raise RuntimeError("Start in RUN")
        print("Loopback only", bench.port, bench.tcp_port, bench.url, interval, "ms")

        def receive():
            line = sys.stdin.readline()
            lines.put_nowait((line.strip() or "help") if line else "quit")

        loop.add_reader(sys.stdin, receive)
        stack.callback(loop.remove_reader, sys.stdin)
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, lines.put_nowait, "quit")
            stack.callback(loop.remove_signal_handler, sig)
        cards = asyncio.create_task(bench.cards(lines))
        monitor = asyncio.create_task(bench.monitor())
        done, pending = await asyncio.wait((cards, monitor), return_when=asyncio.FIRST_COMPLETED)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        if monitor in done:
            monitor.result()
        complete = cards.result()
        start = monotonic()
        bench.r.shutdown()
        code = await bench.task
        print("Shutdown seconds", monotonic() - start, "status", code)
        bench.panel.check()
        if code or bench.input.reader or bench.panel._thread.is_alive():
            raise RuntimeError("Shutdown failed")
    print("Cards acknowledged" if complete else "Stopped early", "— review evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ms", type=int, choices=(100, 80), default=100)
    parser.add_argument("--transfer", choices=("stock", "packed", "combined"), default="stock")
    args = parser.parse_args()
    isolated()
    if not sys.stdin.isatty() or input("Preflight complete? Enter USB-ISOLATED: ") != "USB-ISOLATED":
        sys.exit("Cancelled")
    asyncio.run(run(args.ms, args.transfer))
