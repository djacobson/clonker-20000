"""Ordinary HTTP qualification. Synthetic requests to ephemeral loopback only."""

import asyncio
import os
import socket
import unittest
from unittest.mock import patch

import httpcore

from clonker.net.http import Limits, RetirementError, Session
from engineering.probes.http_019 import HOST, OK, REPLIES

HEAD = b"HTTP/1.1 200 OK\r\n"
CHUNK = HEAD + b"Transfer-Encoding: chunked\r\n\r\n"
DATA = HEAD + b"Content-Length: 2\r\n\r\nhi"
CASES = {
    **REPLIES, "data": DATA,
    "chunk": CHUNK + b"2\r\nhi\r\n0\r\nX-Test: yes\r\n\r\n",
    "eof": HEAD + b"\r\nhi",
    "close": OK[:-2] + b"Connection: close\r\n\r\n",
    "missing": b"HTTP/1.1 304 Same\r\nContent-Length: 123456\r\n\r\n",
    "empty": b"HTTP/1.1 204 Empty\r\n\r\n",
    "redirect": b"HTTP/1.1 307 Move\r\nLocation: /again\r\nContent-Length: 0\r\n\r\n",
    "broken": b"oops\r\n\r\n",
    "negative": HEAD + b"Content-Length: -2\r\n\r\n",
    "short": DATA[:-1],
    "unfinished": CHUNK + b"2\r\nhi\r\n",
    "badchunk": CHUNK + b"x\r\n",
    "coding": CHUNK.replace(b"chunked", b"gzip"),
    "compressed": OK[:-2] + b"Content-Encoding: gzip\r\n\r\n",
    "upgrade": b"HTTP/1.1 101 Switching Protocols\r\n\r\n",
    "huge": HEAD + b"Content-Length: 65537\r\n\r\n",
    "fields": HEAD + b"X: " + b"a"*8192 + b"\r\n\r\n",
    "large": CHUNK + b"10001\r\n" + b"a"*65537 + b"\r\n0\r\n\r\n",
    "drip": HEAD + b"Content-Length: 100\r\n\r\n",
    "interim": b"HTTP/1.1 103 Early Hints\r\n\r\n",
    "loss": b"",
}


async def until(predicate):
    async with asyncio.timeout(2):
        while not predicate():
            await asyncio.sleep(.001)


class Qualification(unittest.IsolatedAsyncioTestCase):
    async def test_refusal(self):
        with socket.socket() as unused:
            unused.bind((HOST, 0))
            s = Session(unused.getsockname())
            with self.assertRaises(httpcore.ConnectError):
                await s.request("POST", b"/test")
            self.assertEqual(s.failure[-1], "unsent")
            self.assertEqual(s.last.cleanup, "closed")

    async def asyncSetUp(self):
        self.arrivals = []
        self.handlers = set()
        self.owners = []
        self.serial = 0
        self.server = await asyncio.start_server(self.peer, HOST, 0)
        self.endpoint = self.server.sockets[0].getsockname()

    def owner(self, persistent=True, **limits):
        s = Session(self.endpoint, persistent=persistent, limits=Limits(**limits))
        self.owners.append(s)
        return s

    async def asyncTearDown(self):
        for s in self.owners:
            if not s.recovery_required:
                await s.aclose()
        self.server.close()
        await until(lambda: not self.handlers)
        await self.server.wait_closed()
        self.assertEqual(asyncio.all_tasks(), {asyncio.current_task()})

    async def peer(self, reader, writer):
        self.serial += 1
        serial = self.serial
        self.handlers.add(asyncio.current_task())
        try:
            while True:
                head = await reader.readuntil(b"\r\n\r\n")
                verb, path = head.split()[:2]
                key = path[1:].decode()
                length = next((int(line.split(b":")[1]) for line in head.splitlines()
                               if line.lower().startswith(b"content-length:")), 0)
                if key == "upload":
                    prefix = await reader.readexactly(4096)
                    self.arrivals.append((serial, verb, key, prefix))
                    await asyncio.sleep(.35)
                    return
                body = await reader.readexactly(length)
                self.arrivals.append((serial, verb, key, body))
                writer.write(CASES.get(key, OK))
                await writer.drain()
                if key in ("short", "eof", "unfinished", "loss", "fin"):
                    return
                if key in ("drip", "interim"):
                    while True:
                        await asyncio.sleep(.01)
                        writer.write(b"x" if key == "drip" else CASES[key])
                        await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()
            self.handlers.remove(asyncio.current_task())

    async def test_framing(self):
        for persistent in (False, True):
            s = self.owner(persistent)
            for path, status, data in [
                (b"/info", 200, b""), (b"/chunk", 200, b"hi"), (b"/data", 200, b"hi"),
                (b"/empty", 204, b""), (b"/missing", 304, b""), (b"/redirect", 307, b""),
                (b"/eof", 200, b"hi"),
            ]:
                reply = await s.request("GET", path)
                self.assertEqual((reply.status, reply.body), (status, data))
            self.assertEqual(s.generation, 1 if persistent else 7)
            reply = await s.request("POST", b"/data", b"abc", discard=True)
            self.assertIsNone(reply.body)
            self.assertEqual(s.last.received, 2)
            self.assertFalse(s.last.reused)
            self.assertEqual(self.arrivals[-1][1:], (b"POST", "data", b"abc"))
        self.assertEqual(len(self.arrivals), 16)

    async def test_reject(self):
        s = self.owner(request_head=100)
        for method, path, body in [("GET", b"/", b"x"), ("PUT", b"/", b""),
                                   ("POST", b"/", b"x"*16385), ("GET", b"/\r", b""),
                                   ("GET", b"/"+b"x"*90, b"")]:
            with self.assertRaises(ValueError):
                await s.request(method, path, body)
        with self.assertRaises(ValueError):
            Session(("localhost", 80))
        self.assertEqual(self.serial, 0)

    async def test_integrity_recovery(self):
        expected = []
        for persistent in (False, True):
            s = self.owner(persistent)
            for key in ("broken conflict both negative short unfinished badchunk coding "
                        "compressed upgrade huge fields large loss").split():
                with self.subTest(key=key, persistent=persistent):
                    with self.assertRaises(httpcore.RemoteProtocolError):
                        await s.request("POST", b"/"+key.encode(), discard=True)
                    bad = s.last
                    self.assertTrue(bad.possible_send)
                    self.assertEqual(bad.cleanup, "closed")
                    await s.request("GET", b"/check")
                    self.assertGreater(s.generation, bad.generation)
                    self.assertIs(s.last_failure, bad)
                    expected.extend([key, "check"])
        self.assertEqual([r[2] for r in self.arrivals], expected)

    async def test_limits(self):
        s = self.owner(response_body=2)
        self.assertEqual((await s.request("GET", b"/chunk")).body, b"hi")
        for path in (b"/data", b"/chunk", b"/eof"):
            s = self.owner(response_body=1)
            with self.assertRaises(httpcore.RemoteProtocolError):
                await s.request("GET", path, discard=True)
            self.assertEqual(s.last.event, 9101)
            self.assertEqual(s.last.received, 0 if path == b"/data" else 2)
            self.assertIs(s.last_retirement, s.last)
            self.assertEqual(s.last.cleanup, "closed")

    async def test_expiry(self):
        s = self.owner(idle=.08)
        for path in (b"/close", b"/fin", b"/ok"):
            await s.request("GET", path)
            self.assertFalse(s.last.reused)
            if path == b"/fin":
                await until(lambda: not self.handlers)
                await asyncio.sleep(.01)
        await until(lambda: s.last.cleanup == "closed")
        self.assertEqual(s.last.retirement, "idle")
        await s.request("GET", b"/check")
        self.assertEqual(self.serial, 4)

    async def test_timeouts(self):
        for path in (b"/drip", b"/interim"):
            s = self.owner(total=.12, read=.4)
            with self.assertRaises(TimeoutError):
                await s.request("GET", path)
            self.assertGreaterEqual(s.last.elapsed, .12)
            self.assertEqual(s.last.cleanup, "closed")
        with self.assertRaises(httpcore.ReadTimeout):
            await self.owner(read=.05).request("GET", b"/headers")

    async def test_cancellation(self):
        s = self.owner()
        for path in (b"/headers", b"/body"):
            task = asyncio.create_task(s.request("GET", path))
            await until(lambda: s.last and s.last.outcome == "pending" and
                        (s.last.received if path == b"/body" else self.arrivals))
            with self.assertRaises(RuntimeError):
                await s.request("GET", b"/overlap")
            await self.owner(False).request("GET", b"/independent")
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual((s.last.cleanup, s.last.outcome), ("closed", "cancelled"))
            await s.request("GET", b"/check")
            self.assertFalse(s.last.reused)
        self.assertEqual([r[2] for r in self.arrivals],
                         ["headers", "independent", "check", "body", "independent", "check"])

    async def test_connect_timeout(self):
        with socket.socket() as listener, socket.socket() as filler:
            listener.bind((HOST, 0))
            listener.listen(0)
            filler.setblocking(False)
            await asyncio.get_running_loop().sock_connect(filler, listener.getsockname())
            s = Session(listener.getsockname(), limits=Limits(connect=.05))
            with self.assertRaises(httpcore.ConnectTimeout):
                await s.request("GET", b"/")
            self.assertFalse(s.last.possible_send)
            self.assertEqual(s.last.cleanup, "closed")

    async def test_upload(self):
        payload = bytes(16 << 20)
        s = self.owner(write=.1, request_body=len(payload))
        with self.assertRaises(httpcore.WriteTimeout):
            await s.request("POST", b"/upload", payload)
        self.assertTrue(s.last.send_failed)
        task = asyncio.create_task(s.request("POST", b"/upload", payload))
        await until(lambda: len(self.arrivals) == 2)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertTrue(s.last.possible_send)
        await s.request("GET", b"/check")
        self.assertEqual([r[2] for r in self.arrivals], ["upload", "upload", "check"])

    async def test_release_writer_stall(self):
        s = self.owner(cleanup=.03)
        entered, release = asyncio.Event(), asyncio.Event()
        handle = httpcore.AsyncHTTPConnection.handle_async_request

        async def inject(conn, request):
            trace = request.extensions["trace"]

            async def pause(name, info):
                await trace(name, info)
                if name.endswith("response_closed.started"):
                    entered.set()
                    try:
                        await release.wait()
                    except asyncio.CancelledError:
                        await release.wait()
                        raise

            request.extensions["trace"] = pause
            return await handle(conn, request)

        with patch.object(httpcore.AsyncHTTPConnection, "handle_async_request", inject):
            task = asyncio.create_task(s.request("GET", b"/ok"))
            await asyncio.wait_for(entered.wait(), 1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertTrue(s.last.overdue)
            self.assertEqual(s.last.event, 9102)
            with self.assertRaises(RetirementError):
                await s.request("GET", b"/blocked")
            release.set()
            await s.aclose()
        await s.request("GET", b"/check")
        self.assertEqual([r[0] for r in self.arrivals], [1, 2])

    async def test_retirement(self):
        s = self.owner(cleanup=.03)
        gate = asyncio.Event()
        close = httpcore.AsyncHTTPConnection.aclose

        async def stalled(conn):
            await gate.wait()
            await close(conn)

        with patch.object(httpcore.AsyncHTTPConnection, "aclose", stalled):
            task = asyncio.create_task(s.request("GET", b"/body"))
            await until(lambda: s.last and s.last.received)
            task.cancel()
            await until(lambda: s.recovery_required)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            with self.assertRaises(RetirementError):
                await s.aclose()
            self.assertTrue(s.last.overdue)
            self.assertEqual(s.last.event, 9102)
            with self.assertRaises(RetirementError):
                await s.request("GET", b"/blocked")
            gate.set()
            await s.aclose()
        await s.request("GET", b"/check")
        self.assertEqual([r[0] for r in self.arrivals], [1, 2])

    async def test_failed_close(self):
        s = self.owner()
        await s.request("GET", b"/ok")
        close = httpcore.AsyncHTTPConnection.aclose

        async def failed(conn):
            await close(conn)
            raise OSError("injected")

        with patch.object(httpcore.AsyncHTTPConnection, "aclose", failed):
            with self.assertRaises(RetirementError):
                await s.aclose()
        with self.assertRaises(RetirementError):
            await s.request("GET", b"/blocked")
        self.assertIn("OSError", s.last.cleanup_error)

    async def test_surplus(self):
        for persistent in (False, True):
            s = self.owner(persistent)
            await s.request("GET", b"/pair")
            check = await s.request("GET", b"/check")
            self.assertIn(check.status, (200, 403) if persistent else (200,))
            print("surplus", persistent, check.status)
            await s.aclose()
        self.assertEqual(len(self.arrivals), 4)

    async def test_junk(self):
        s = self.owner()
        await s.request("GET", b"/junk")
        try:
            reply = await s.request("GET", b"/check")
        except httpcore.RemoteProtocolError:
            self.assertEqual(s.last.cleanup, "closed")
        else:
            self.assertFalse(s.last.reused)
            self.assertEqual(reply.status, 200)
        await s.request("GET", b"/fresh")
        self.assertEqual(self.arrivals[-1][2], "fresh")

    async def test_cycles(self):
        s = self.owner()
        def count():
            return len(os.listdir("/proc/self/fd"))

        baseline = count()
        samples = []
        for _ in range(20):
            for _ in range(5):
                await s.request("GET", b"/ok")
                samples.append(s.last.elapsed)
            with self.assertRaises(httpcore.RemoteProtocolError):
                await s.request("GET", b"/loss")
        await until(lambda: not self.handlers)
        self.assertEqual(len(self.arrivals), 120)
        self.assertEqual(self.serial, 20)
        self.assertEqual(count(), baseline)
        print("fd", baseline, count(), "median/max ms", sorted(samples)[50]*1000, max(samples)*1000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
