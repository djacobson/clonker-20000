"""Fixed POST trials on a recording IPv4 loopback peer only."""

import asyncio
import unittest
from unittest.mock import patch

from clonker.net.http import Limits, Session
from engineering.probes.roku_030 import TAPS, trial


class Qualification(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.paths = []
        self.heads = []
        self.arrived = asyncio.Event()
        self.mode = ""
        self.server = await asyncio.start_server(self.peer, "127.0.0.1", 0)
        self.endpoint = self.server.sockets[0].getsockname()
        self.addAsyncCleanup(self.server.wait_closed)
        self.addCleanup(self.server.close)

    async def peer(self, reader, writer):
        try:
            while True:
                head = await reader.readuntil(b"\r\n\r\n")
                self.heads.append(head)
                path = head.split()[1].decode()
                self.paths.append(path)
                self.arrived.set()
                if self.mode == "delay":
                    await asyncio.sleep(.12)
                if self.mode == path:
                    await reader.read()
                    return
                status = b"403 Forbidden" if self.mode == "deny" else b"200 OK"
                writer.write(b"HTTP/1.1 " + status + b"\r\nContent-Length: 0\r\n\r\n")
                await writer.drain()
                if self.mode == "fin":
                    await asyncio.sleep(.08)
                    return
        except asyncio.IncompleteReadError:
            pass
        finally:
            writer.close()
            await writer.wait_closed()

    async def execute(self, stage, ok=True):
        owner = Session(self.endpoint, persistent=stage != "fresh",
                        limits=Limits(read=.2, idle=35 if stage == "stale" else 1))
        report = {}
        await trial(stage, owner, report)
        self.assertEqual(report["ok"], ok, report)
        for head in self.heads:
            self.assertTrue(head.startswith(b"POST /"))
            self.assertIn(b"\r\ncontent-length: 0\r\n", head.lower())
        return report

    async def test_taps(self):
        for stage, key in TAPS.items():
            await self.execute(stage)
            self.assertEqual(self.paths.pop(), "/keypress/" + key)

    async def test_pairs(self):
        for stage, reason in (("fresh", "one-shot"), ("burst", ""),
                              ("short", ""), ("idle", "idle"), ("stale", "stale")):
            if stage == "stale":
                self.mode = "fin"
            result = await self.execute(stage)
            self.assertEqual(self.paths[-2:], ["/keypress/Right", "/keypress/Left"])
            self.assertEqual(result["exchanges"][0]["retirement"], reason)
            self.assertEqual(result["reuses"], int(not reason))

    async def test_navigation(self):
        for stage in ("navigation", "promote"):
            rows = (await self.execute(stage))["exchanges"]
            self.assertGreaterEqual(rows[-1]["started"] - rows[-2]["returned"], .299)
        self.assertEqual(self.paths, ["/keydown/Right", "/keyup/Right", "/keypress/Right",
                                      "/keydown/Right", "/keyup/Right"])
        self.assertGreaterEqual(rows[1]["started"] - rows[0]["started"], .249)

    async def test_brake_after_slow_ack(self):
        self.mode = "delay"
        down, up = (await self.execute("brake"))["exchanges"]
        self.assertGreaterEqual(up["started"] - down["returned"], .099)

    async def test_extensions(self):
        report = await self.execute("extend")
        self.assertEqual(len(self.paths), 2)
        first, last = report["demand"]
        self.assertGreater(last["release"], first["release"])
        self.assertAlmostEqual(report["exchanges"][-1]["due"] - last["serviced"], .1)

    async def test_reverse(self):
        rows = (await self.execute("reverse"))["exchanges"]
        self.assertEqual(self.paths, ["/keydown/VolumeDown", "/keyup/VolumeDown",
                                      "/keydown/VolumeUp", "/keyup/VolumeUp"])
        self.assertGreaterEqual(rows[2]["started"], rows[1]["returned"])

    async def test_missing_down_ack(self):
        self.mode = "/keydown/Right"
        result = await self.execute("navigation", False)
        self.assertTrue(result["exchanges"][0]["possible_send"])
        self.assertEqual(self.paths, [self.mode, "/keyup/Right"])
        self.assertFalse(result["holds"][0]["unresolved"])

    async def test_missing_release_ack(self):
        self.mode = "/keyup/VolumeDown"
        result = await self.execute("reverse", False)
        self.assertEqual(self.paths, ["/keydown/VolumeDown", self.mode])
        self.assertTrue(result["holds"][0]["unresolved"])

    async def test_status(self):
        self.mode = "deny"
        await self.execute("promote", False)
        self.assertEqual(self.paths, ["/keypress/Right"])

    async def test_cancel_down(self):
        self.mode = "/keydown/VolumeDown"
        task = asyncio.create_task(self.execute("reverse", False))
        await asyncio.wait_for(self.arrived.wait(), 1)
        task.cancel()
        result = await task
        self.assertEqual(self.paths, [self.mode, "/keyup/VolumeDown"])
        self.assertIn("CancelledError", result["errors"])

    async def test_fence(self):
        self.mode = "/keydown/Right"
        finish = Session._finish

        async def failed(owner, writer):
            await finish(owner, writer)
            raise OSError()

        with patch.object(Session, "_finish", failed):
            result = await self.execute("navigation", False)
        self.assertTrue(result["recovery_required"])
        self.assertTrue(result["holds"][0]["fenced"])
        self.assertEqual(self.paths, [self.mode])

    async def test_bounded_unsent(self):
        self.mode = "/keydown/Right"
        # Refuse all subsequent connections once down has arrived.
        task = asyncio.create_task(self.execute("navigation", False))
        await asyncio.wait_for(self.arrived.wait(), 1)
        self.server.close()
        result = await task
        self.assertEqual(result["holds"][0]["attempts"], 3)
        self.assertTrue(result["holds"][0]["unresolved"])
        self.assertEqual(self.paths, [self.mode])

    async def test_cancel_release(self):
        self.mode = "/keyup/VolumeDown"
        task = asyncio.create_task(self.execute("reverse", False))
        async with asyncio.timeout(2):
            while self.mode not in self.paths:
                await self.arrived.wait()
                self.arrived.clear()
        task.cancel()
        result = await task
        self.assertTrue(result["holds"][0]["unresolved"])
        self.assertEqual(self.paths, ["/keydown/VolumeDown", self.mode])

    async def test_confirmation(self):
        from engineering.probes.roku_030 import main
        with (patch("sys.argv", ["probe", "--host", "127.0.0.1", "reverse"]),
              patch("sys.stdin") as terminal, patch("select.select") as ready,
              patch("builtins.print"), patch("asyncio.run") as run):
            terminal.isatty.return_value = True
            ready.return_value = ([], [], [])
            self.assertEqual(main(), 2)
            ready.return_value = ([terminal], [], [])
            terminal.readline.return_value = "RUN-BRAKE\n"
            self.assertEqual(main(), 2)
            run.assert_not_called()
