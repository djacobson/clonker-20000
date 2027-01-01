"""Exercise the real CONFIG site with disposable documents and local peers."""

import asyncio
import json
from pathlib import Path
import signal
import socket
import tempfile
import sys
from unittest.mock import patch

import aiohttp

from clonker import admin_web as web, main
from clonker.controls import Controls
from engineering.probes import qualify_036, qualify_046, qualify_047
from engineering.probes.qualify_046 import until

HOST = "127.0.0.1"
LAN = web.settings(HOST, "127.0.0.0/8", "remote.local")


class SiteFixture(qualify_036.Loopback):
    write = qualify_046.Lifecycle.write
    launch = qualify_046.Lifecycle.launch
    mode = qualify_046.Lifecycle.mode
    finish = qualify_046.Lifecycle.finish
    block = qualify_047.Saves.block
    unblock = qualify_047.Saves.unblock

    async def asyncSetUp(self):
        await super().asyncSetUp()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "private.json"
        self.r = main.Requests()
        self.sites = []
        with socket.socket() as sock:
            sock.bind((HOST, 0))
            self.number = sock.getsockname()[1]
        self.host = f"{HOST}:{self.number}"
        self.url = "http://" + self.host
        self.client = await self.enterAsyncContext(aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=8)))

    def listener(self):
        site = web.Visit(self.r, LAN, self.number)
        self.sites.append(site)
        return site

    async def start(self):
        self.r = main.Requests(main.CONFIG)
        self.graph = await self.launch()
        await until(lambda: self.r.admin)
        self.form = dict(self.data, revision=self.graph.candidate.revision)

    async def call(self, path="/api/config", code=200, *, post=False, headers=None, **kw):
        if post and headers is None:
            headers = {"Origin": self.url}
        async with self.client.request("POST" if post else "GET", self.url + path,
                                       headers=headers, **kw) as response:
            self.assertEqual(response.status, code, await response.text())
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(response.headers["X-Frame-Options"], "DENY")
            self.assertNotIn("Access-Control-Allow-Origin", response.headers)
            return await response.json() if response.content_type == "application/json" else await response.text()

    async def send(self, code=200):
        return await self.call(code=code, post=True, json=self.form)

    async def raw(self, data):
        reader, writer = await asyncio.open_connection(HOST, self.number)
        self.addCleanup(writer.close)
        writer.write(data)
        await writer.drain()
        return reader, writer

    def partial(self):
        return (f"POST /api/config HTTP/1.1\r\nHost: {self.host}\r\nOrigin: {self.url}\r\n"
                "Content-Type: application/json\r\nContent-Length: 100\r\n\r\n{").encode()


class Administration(SiteFixture):
    async def test_cycles(self):
        graph = await self.launch()
        identity = self.r.identity
        with self.assertRaises(ConnectionRefusedError):
            await self.raw(b"")
        tasks = asyncio.all_tasks()
        descriptors = len(list(Path("/proc/self/fd").iterdir()))
        for i in range(50):
            await self.mode(main.CONFIG)
            self.assertIs(self.r.admin, self.sites[i])
            await self.call()
            await self.mode(main.RUN)
            self.assertIs(graph, self.r.active)
            self.assertEqual(identity, self.r.identity)
        await until(lambda: len(list(Path("/proc/self/fd").iterdir())) == descriptors)
        self.assertEqual(tasks, asyncio.all_tasks())
        self.assertEqual(len(set(self.sites)), 50)

    async def test_bind_failure(self):
        await self.launch()
        with socket.socket() as sock:
            sock.bind((HOST, self.number))
            sock.listen()
            self.r.request_mode(main.CONFIG)
            await until(lambda: self.sites and self.r.actual == main.RUN)
            self.assertFalse(self.sites[0].runner.sites)
        await self.mode(main.CONFIG)

    async def test_reversal(self):
        await self.launch()
        start, close = web.Visit.start, web.Visit.close

        async def reverse(site):
            await start(site)
            if site is not self.sites[0]:
                return
            self.assertIsNone(self.r.admin)
            self.r.request_mode(main.RUN)

        async def reenter(site):
            self.r.request_mode(main.CONFIG)
            await close(site)

        with patch.object(web.Visit, "start", reverse), patch.object(web.Visit, "close", reenter):
            self.r.request_mode(main.CONFIG)
            await until(lambda: self.r.admin)

        self.assertEqual(len(self.sites), 2)
        self.assertFalse(self.sites[0].runner.sites)

    async def test_cleanup_failure(self):
        await self.start()
        site = self.r.admin
        close = site.close

        async def fail():
            await close()
            raise OSError

        site.close = fail
        self.r.request_mode(main.RUN)
        self.r.request_mode(main.CONFIG)
        self.assertIsNone(self.r.admin)
        self.assertEqual(await self.task, 1)
        self.assertEqual(len(self.sites), 1)

    async def test_editor(self):
        await self.start()
        page = await self.call("/")
        for item in ("Browse Recipes", "Add Custom Action", "Move up", "Use Client Key",
                     "pair-output", "beforeunload", "262144", "Export JSON", "Client key"):
            self.assertIn(item, page)
        for item in ("CONFIG_RETRY", "/api/clock", "await new Promise"):
            self.assertNotIn(item, page)
        self.assertIn("updateCustomActions", await self.call("/remote.html"))
        with patch.object(web, "writable", return_value=False):
            self.assertFalse((await self.call())["filesystem_writable"])
        result = await self.call()
        self.assertTrue(result["filesystem_writable"])
        self.assertTrue(result["device_types"]["lg-webos"]["pairing"])
        result["rooms"].clear()
        self.assertEqual((await self.call())["rooms"], self.data["rooms"])
        await self.call("/api/pair/begin", 400, post=True, json={"type":"lg-webos","endpoint":HOST})
        for op in ("take", "status", "cancel"):
            await self.call("/api/pair/" + op, 409, post=True, json={"session":"1"})
        await self.call("/api/action?room=a&action=b", 400, post=True)
        self.assertFalse(self.requests)

    async def test_immediate_refresh(self):
        await self.start()
        previous = self.form.copy()
        for i in range(10):
            self.assertEqual((await self.send())["status"], "unchanged")
            self.assertEqual(self.r.identity.activation_sequence, i+1)
            self.room["name"] = f"Room 漢 {i}"
            result = await self.send()
            self.assertEqual(result["status"], "saved")
            current = await self.call()
            self.assertEqual(current["revision"], result["revision"])
            self.assertEqual(current["rooms"], self.data["rooms"])
            self.form["revision"] = result["revision"]
        self.form = previous
        self.assertEqual((await self.send(409))["status"], "revision")

    async def test_outcomes(self):
        await self.start()
        for status, code in dict(invalid=400, revision=409, conflict=409, busy=503,
                                 failed=500, uncertain=503, inactive=503).items():
            with patch.object(self.r, "save", return_value=main.SaveResult(status)):
                result = await self.send(code)
                self.assertEqual(result["status"], status)
                self.assertFalse(result["active"])
                self.assertIs(result["saved"], None if status == "uncertain" else status == "inactive")

    async def test_policy(self):
        await self.start()
        for address, cidr in (("0.0.0.0", "0.0.0.0/0"), ("::1", "::1/128"), (HOST, "10.0.0.0/8")):
            self.assertRaises(ValueError, web.settings, address, cidr)
        for path in ("/missing", "/%2e%2e/private.json", "/api/clock", "/api/flight-recorder"):
            await self.call(path, 404)
        await self.call(headers={"Host": "bad.test"}, code=403)
        for origin in ({}, {"Origin":"null"}, {"Origin":"http://bad.test"}):
            await self.call(post=True, headers=origin, code=403, json=self.form)
        name = f"remote.local:{self.number}"
        await self.call(post=True, headers={"Host":name,"Origin":"http://"+name}, json=self.form)
        with patch.object(self.r.admin, "network", web.IPv4Network("10.0.0.0/8")):
            await self.call(code=403, headers={"X-Forwarded-For":"10.0.0.1"})

    async def test_bodies(self):
        await self.start()
        await self.call(code=415, post=True, json=self.form,
                        headers={"Origin":self.url,"Content-Encoding":"gzip"})
        await self.call(code=400, post=True, json=dict(self.form, extra=True))
        self.form["version"] = 6
        self.assertEqual((await self.send(400))["status"], "invalid")
        headers = {"Origin":self.url,"Content-Type":"application/json"}
        for data in (b'{"version":1,"version":2}', b'\xff'):
            await self.call(code=400, post=True, data=data, headers=headers)
        for path, size in (("/api/config",web.ENVELOPE), ("/api/pair/take",512)):
            for chunked in (True, None):
                await self.call(path, 413, post=True, data=b"x"*(size+1),
                                headers=headers, chunked=chunked)
        await self.call("/api/action", 413, post=True, data=b"x")

    async def test_headers(self):
        await self.start()
        with self.assertNoLogs(level="WARNING"):
            for raw in (b"GET /"+b"x"*8300+b" HTTP/1.1", b"GET / HTTP/1.1\r\nX: "+b"x"*8300,
                        b"GET / HTTP/1.1"+b"\r\nX: y"*70):
                reader, _ = await self.raw(raw+b"\r\nHost: "+self.host.encode()+b"\r\n\r\n")
                self.assertIn((await reader.readline()).split()[1], (b"400",b"414",b"431"))
            await self.call(code=400, post=True, json={"client_key": "PRIVATE_CANARY"})
            reader, _ = await self.raw(b"GET / HTTP/1.1\r\nPRIVATE_CANARY\r\n\r\n")
            self.assertIn(b"400", await reader.readline())

    async def test_limits_and_execution(self):
        await self.start()
        streams = [await self.raw(self.partial()) for _ in range(8)]
        await until(lambda: self.r.admin.handlers == 8)
        await self.call(code=503)
        self.r.control(Controls.activate, "home")
        await asyncio.wait_for(self.graph.dispatcher.join(), 2)
        self.assertTrue(self.requests)
        self.assertIn(b"408", await asyncio.wait_for(streams[0][0].readline(), 6))

    async def test_slow_and_idle_exit(self):
        await self.start()
        request = f"GET / HTTP/1.1\r\nHost: {self.host}\r\n\r\n".encode()
        slow, _ = await self.raw(b"GET / HTTP/1.1\r\nHo")
        idle, _ = await self.raw(request)
        await idle.readuntil(b"\r\n\r\n")
        await idle.readexactly(len(self.r.admin.pages["/"]))
        await self.raw(request*32)
        await self.raw(self.partial())
        await until(lambda: self.r.admin.handlers > 0)
        await self.mode(main.RUN)
        for reader in (slow, idle):
            self.assertEqual(await asyncio.wait_for(reader.read(1), 2), b"")
        self.assertIsNone(self.r.saving)
        with self.assertRaises(ConnectionRefusedError):
            await self.raw(request)

    async def test_exit_during_body(self):
        await self.start()
        self.room["name"] = "Must not persist"
        body = json.dumps(self.form).encode()
        prefix = self.partial().replace(b"Length: 100", f"Length: {len(body)}".encode())
        _, writer = await self.raw(prefix)
        await until(lambda: self.r.admin.handlers == 1)
        self.r.request_mode(main.RUN)
        writer.write(body[1:])
        await until(lambda: self.r.actual == main.RUN)
        self.assertIsNone(self.r.saving)
        self.assertIs(self.graph, self.r.active)

    async def test_activation_barrier(self):
        await self.start()
        self.room["name"] = "Delayed"
        entered, release = asyncio.Event(), asyncio.Event()
        retire = main._retire

        async def delayed(*args):
            entered.set()
            await release.wait()
            await retire(*args)

        with patch.object(main, "_retire", delayed):
            request = asyncio.create_task(self.send())
            try:
                await asyncio.wait_for(entered.wait(), 2)
                self.assertFalse(request.done())
                await self.call(code=503)
                self.assertIs(self.graph, self.r.active)
            finally:
                release.set()
            self.assertEqual((await request)["status"], "saved")
        self.assertEqual((await self.call())["rooms"], self.form["rooms"])

    async def test_busy(self):
        await self.start()
        entered, release = self.block("_check_disk")
        request = asyncio.create_task(self.send())
        await until(entered.is_set)
        self.assertEqual((await self.send(503))["status"], "busy")
        self.assertIn("in progress", (await self.call(code=503))["error"])
        self.assertFalse(request.done())
        release.set()
        self.assertEqual((await request)["status"], "unchanged")

    async def claimed(self):
        await self.start()
        self.room["name"] = "Changed"
        entered, release = self.block()
        request = asyncio.create_task(self.send())
        await until(entered.is_set)
        await self.call(code=503)
        request.cancel()
        await asyncio.gather(request, return_exceptions=True)
        return release

    async def test_disconnect_reentry(self):
        release = await self.claimed()
        self.r.request_mode(main.RUN)
        self.r.request_mode(main.CONFIG)
        await until(lambda: not self.sites[0].runner.sites)
        self.assertIsNone(self.r.admin)
        release.set()
        await until(lambda: self.r.admin)
        self.assertEqual((await self.call())["rooms"], self.data["rooms"])
        self.assertEqual(self.r.identity.activation_sequence, 2)

    async def test_shutdown_writer(self):
        release = await self.claimed()
        self.r.shutdown()
        release.set()
        self.assertEqual((await self.r.saving).status, "inactive")
        self.assertEqual(await self.task, main.EXIT_INSPECT)
        self.assertFalse(self.r.accepting)
        self.assertEqual(self.r.activation_sequence, 1)

    async def test_signals(self):
        self.write()
        for stop in (signal.SIGTERM, signal.SIGINT):
            child = await asyncio.create_subprocess_exec(
                sys.executable, "-B", "-m", "clonker.main", "--config", str(self.path),
                "--admin-address", HOST, "--admin-subnet", "127.0.0.0/8",
                stderr=asyncio.subprocess.PIPE)
            try:
                async with asyncio.timeout(8):
                    await child.stderr.readuntil(b"Actual mode=run")
                    for i in range(2):
                        child.send_signal(signal.SIGUSR1)
                        await child.stderr.readuntil(b"Actual mode=config admin=available")
                        async with self.client.get("http://127.0.0.1:9090/") as response:
                            self.assertEqual(response.status, 200)
                            await response.read()
                        if not i:
                            child.send_signal(signal.SIGUSR2)
                            await child.stderr.readuntil(b"Actual mode=run")
                    child.send_signal(stop)
                    self.assertEqual(await child.wait(), 0)
            finally:
                if child.returncode is None:
                    child.kill()
                    await child.wait()
