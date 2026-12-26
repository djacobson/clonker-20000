"""Exercise the real CLI against an ephemeral loopback peer only."""

import asyncio
import json
import sys
import unittest

HOST = "127.0.0.1"


class Roku(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.connections = 0
        self.requests = []
        self.mode = "keep"
        self.server = await asyncio.start_server(self.peer, HOST, 0)
        self.addCleanup(self.server.close)
        self.port = self.server.sockets[0].getsockname()[1]

    async def peer(self, reader, writer):
        self.connections += 1
        try:
            while True:
                head = await reader.readuntil(b"\r\n\r\n")
                line = head.splitlines()[0]
                self.requests.append(line)
                name = line.split()[1].split(b"/")[-1]
                body = b"<%s><private>secret</private></%s>" % (name, name)
                if self.mode == "wrong":
                    body = b"<other/>"
                if self.mode == "stall":
                    await reader.read()
                    return
                status = b"403 Forbidden" if self.mode == "deny" else b"200 OK"
                close = self.mode == "close" or b"connection: close" in head.lower()
                writer.write(b"HTTP/1.1 " + status + b"\r\n")
                if close:
                    writer.write(b"Connection: close\r\n")
                writer.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
                await writer.drain()
                if self.mode == "silent":
                    await asyncio.sleep(.08)
                if close or self.mode == "silent":
                    return
        except asyncio.IncompleteReadError:
            pass
        finally:
            writer.close()
            await writer.wait_closed()

    async def cli(self, *args, code=0, host=HOST, port=None):
        process = await asyncio.create_subprocess_exec(
            sys.executable, "-B", "-m", "engineering.probes.roku_028",
            "--host", host, "--port", str(self.port if port is None else port), *args,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), 60 if "extended" in args else 12)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        self.assertEqual(process.returncode, code, (stdout, stderr))
        self.assertNotIn(b"secret", stdout + stderr)
        reports = [json.loads(line) for line in stdout.splitlines()]
        for report in reports:
            self.assertEqual(report["after"]["other_tasks"], 0)
            self.assertEqual(report["before"]["fds"], report["after"]["fds"])
            self.assertFalse(report["recovery_required"])
            self.assertEqual(report["retirements"], report["generations"])
            self.assertEqual(report["ok"], code == 0)
            for row in report["exchanges"]:
                if row["retirement"]:
                    self.assertEqual(row["cleanup"], "closed")
        return reports

    async def test_bounds(self):
        await self.cli("check", host="localhost", code=2)
        await self.cli("check", port=0, code=2)
        await self.cli("check", port=65536, code=2)
        for args in (("burst", "--count", "31"), ("one-shot", "--count", "0"),
                     ("spaced", "--gap-ms", "2001"), ("check", "/keypress/Home")):
            await self.cli(*args, code=2)
        self.assertEqual(self.connections, 0)

    async def test_check(self):
        report, = await self.cli("check")
        self.assertEqual(self.requests, [f"GET /query/{name} HTTP/1.1".encode()
                                         for name in ("device-info", "active-app", "apps")])
        self.assertEqual(report["connections"], 3)
        for row in report["exchanges"]:
            self.assertEqual(row["headers"]["content-length"], [str(row["body_bytes"])])

    async def test_patterns(self):
        for stage, fresh in (("one-shot", 10), ("burst", 1), ("spaced", 1)):
            before = self.connections
            report, = await self.cli(stage)
            self.assertEqual(report["success_ms"]["n"], 10)
            self.assertEqual(report["connections"], self.connections - before)
            self.assertEqual(report["connections"], fresh)
            self.assertEqual(report["reuses"], 10 - fresh)
        self.assertEqual(self.requests, [b"GET /query/device-info HTTP/1.1"] * 30)

    async def test_idle(self):
        reports = await self.cli("idle")
        self.assertEqual([r["connections"] for r in reports], [1, 1, 1, 2, 2])
        self.assertEqual(self.connections, 7)
        for report in reports[-2:]:
            self.assertEqual(report["exchanges"][0]["retirement"], "idle")

    async def test_peer(self):
        for self.mode, reason in (("close", "peer"), ("silent", "stale")):
            report, = await self.cli("spaced", "--count", "2")
            self.assertEqual(report["connections"], 2)
            self.assertEqual(report["exchanges"][0]["retirement"], reason)

    async def test_stop(self):
        for index, self.mode in enumerate(("wrong", "deny", "stall"), 1):
            report, = await self.cli("burst", code=1)
            self.assertEqual(report["failures"], 1)
            self.assertEqual(len(self.requests), index)
        self.assertEqual(report["exchanges"][0]["failure"], "ReadTimeout")

    async def test_refusal(self):
        self.server.close()
        report, = await self.cli("burst", code=1)
        self.assertEqual(report["generations"], 1)
        self.assertEqual(report["connections"], 0)

    async def test_extended(self):
        reports = await self.cli("extended")
        self.assertEqual([r["requested_gap_ms"] for r in reports], [2000, 5000, 10000, 30000])
        self.assertEqual(self.connections, 4)
        self.assertEqual([r["reuses"] for r in reports], [1] * 4)
