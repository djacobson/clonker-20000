"""No hardware. Exercise the bench with real timers and pipe notifications."""

import asyncio
from contextlib import AsyncExitStack, redirect_stdout
from io import StringIO
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import patch

from clonker.controls import gpio
from clonker.controls.encoders import CUSTOM, VOLUME
from clonker.controls.selectors import CONFIG, ROOMS
from clonker.display import oled
from . import operate_100 as probe
from .qualify_046 import until
from .test_controls import Request
from .timing_100 import distribution


class Safety(TestCase):
    def test_root(self):
        with patch.object(probe.os, "geteuid", return_value=0):
            self.assertRaises(RuntimeError, probe.isolated)

    def test_namespace(self):
        with patch.dict(probe.os.environ, HOST_NET="host"), patch.object(
                probe.os, "geteuid", return_value=1000), patch.object(
                probe.os, "readlink", side_effect=["host", "private", "private"]), patch.object(
                probe.socket, "if_nameindex", side_effect=[[(1, "lo"), (2, "eth0")], [(1, "lo")]]):
            self.assertRaises(RuntimeError, probe.isolated)
            self.assertRaises(RuntimeError, probe.isolated)
            probe.isolated()

    def test_stats(self):
        self.assertEqual(distribution(list(range(1, 101))), (100, 50.5, 95, 99, 100))
        self.assertEqual(len(probe.STAGES), len(probe.TOKENS))


class Pipe(Request):
    def __enter__(self):
        super().__enter__()
        self.levels[ROOMS[0]] = True
        return self


class Panel:
    def write_i2c_block_data(self):
        pass

    def i2c_rdwr(self):
        pass

    def display(self, image):
        self.i2c_rdwr()
        self.write_i2c_block_data()

    def hide(self):
        pass

    show = hide


class Integration(IsolatedAsyncioTestCase):
    async def test_cards(self):
        bench = probe.Bench()
        bench.timing = probe.Timing()
        lines = asyncio.Queue()
        for word in ("finish", "wide", "help", "next", "next", "next", "next", "quit"):
            lines.put_nowait(word)
        with redirect_stdout(StringIO()) as output:
            self.assertFalse(await bench.cards(lines))
        self.assertEqual(bench.fault, "normal")
        self.assertIn(probe.STAGES[-1], output.getvalue())
        self.assertTrue(lines.empty())

    async def test_session(self):
        bench = probe.Bench()
        pipe = Pipe()
        async with AsyncExitStack() as stack:
            stack.enter_context(patch.object(gpio, "acquire", return_value=pipe))
            stack.enter_context(patch.object(oled, "open_panel", return_value=(Panel(), lambda: None)))
            await bench.prepare(stack)
            bench.timing.screen(stack, Panel)
            graph = await bench.launch()
            p = bench.input
            await until(lambda: p.room)

            async def edge(pin):
                pipe.send(1, p.reader.lines[pin]+1, pin, not pipe.levels[pin], gpio.clock())
                await asyncio.sleep(.01)

            await bench.token("local")
            for pin in VOLUME[::-1] * 2:
                await edge(pin)
            await until(lambda: bench.timing.window.counts["admitted.volume-up"])
            self.assertIn(CUSTOM, p.recovery.probes)
            await bench.token("clear")
            await bench.token("wide")
            await bench.token("clear")
            self.assertTrue(p.interlocked)
            for pin in CUSTOM[::-1] * 2:
                await edge(pin)
            self.assertFalse(p.interlocked)
            for fault, title in (("stop", "Stopped:"), ("cleanup", "Cleanup!")):
                await bench.token(fault)
                await edge(27)
                await asyncio.sleep(.05)
                await edge(27)
                await until(lambda: any(e[1] == "output" and e[2] and e[2].text.startswith(title)
                                        for e in bench.timing.history))
                await bench.token("normal")
            await edge(CONFIG)
            await until(lambda: bench.r.admin)
            await bench.token("remote")
            await graph.dispatcher.join()
            await edge(17)
            await asyncio.sleep(.06)
            await bench.token("save")
            self.assertIsNot(graph, bench.r.active)
            await edge(CONFIG)
            await until(lambda: bench.r.actual == "run")
            await asyncio.sleep(.15)
            await edge(17)
            await asyncio.sleep(.05)
            self.assertFalse(bench.timing.window.counts["admitted.nav-up"])
            await edge(17)
            await until(lambda: bench.timing.window.counts["admitted.nav-up"])
            await edge(17)
            await until(lambda: bench.timing.window.samples["post-last-write"])
            for key in ("volume.edge-decode", "volume.decode-admit", "scroll.decode-post",
                        "render", "SMBus", "governor remaining", "conversion+overhead"):
                self.assertTrue(bench.timing.window.samples[key], key)
            self.assertEqual(await bench.finish(), 0)
        self.assertTrue(pipe.closed)
        self.assertFalse(bench.path.exists())
