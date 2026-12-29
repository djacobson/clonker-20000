"""Native verification on disposable loopback TLS and WSS channels."""

import asyncio
import ssl
import threading
import time
import unittest
from unittest.mock import patch

from websockets.asyncio.server import serve
from websockets.exceptions import InvalidStatus

from . import den_native as native
from . import den_tls
from .qualify_lg import Endpoint
from .test_tls_identity import HOST, Certificates, peer


class Gates(Certificates, unittest.IsolatedAsyncioTestCase):
    async def run_gate(self, gate, endpoint, seconds=10):
        await native.qualify(gate, endpoint, self.anchor, time.monotonic() + seconds)

    async def test_service_identity(self):
        self.assertNotEqual(self.der["legacy"], self.der["other"])
        for case in ("legacy", "other"):
            with peer(self.servers[case]) as (endpoint, names, data):
                await self.run_gate("A", endpoint)
            self.assertEqual(names, [native.LABEL])
            self.assertEqual(data, [b""])

    async def test_native_rejections(self):
        for gate in "AB":
            for case, code in [
                ("wrong", 62), ("dns", 62), ("foreign", 20), ("signature", 7),
                ("expired", 10), ("future", 9), ("purpose", 26),
            ]:
                with self.subTest(gate=gate, case=case):
                    with peer(self.servers[case]) as (endpoint, names, data):
                        with self.assertRaises(ssl.SSLCertVerificationError) as caught:
                            await self.run_gate(gate, endpoint)
                    self.assertEqual(caught.exception.verify_code, code)
                    self.assertEqual(names, [native.LABEL])
                    self.assertEqual(data, [])

    async def test_anchor(self):
        ctx = native.policy(native.ANCHOR)
        self.assertEqual(len(ctx.get_ca_certs()), 1)
        self.assertTrue(ctx.hostname_checks_common_name)
        for flag in (ssl.VERIFY_X509_PARTIAL_CHAIN, ssl.VERIFY_X509_STRICT):
            self.assertTrue(ctx.verify_flags & flag)
        with self.assertRaises(FileNotFoundError):
            native.policy(self.anchor.with_name("absent"))
        with peer(self.servers["legacy"]) as (endpoint, names, data):
            with self.assertRaises(ssl.SSLCertVerificationError):
                await native.qualify("B", endpoint, native.ANCHOR, time.monotonic() + 10)
        self.assertEqual(data, [])

    async def test_upgrade(self):
        seen = []
        names = []
        ctx = self.servers["legacy"]
        ctx.sni_callback = lambda sock, name, initial: names.append(name)

        async def handler(ws):
            seen.append((ws.request.headers["Host"], ws.request.path))
            async for message in ws:
                seen.append(message)
            seen.append(ws.close_code)

        with patch("websockets.asyncio.client.get_proxy", side_effect=AssertionError):
            async with serve(handler, HOST, 0, ssl=ctx) as server:
                port = server.sockets[0].getsockname()[1]
                await self.run_gate("B", Endpoint("wss", HOST, port))
        self.assertEqual(names, [native.LABEL])
        self.assertEqual(seen, [(f"{HOST}:{port}", "/"), 1000])

    async def test_redirect(self):
        requests = []

        def redirect(ws, request):
            requests.append(request.path)
            response = ws.respond(302, "stop")
            response.headers["Location"] = "/elsewhere"
            return response

        async with serve(None, HOST, 0, ssl=self.servers["legacy"],
                         process_request=redirect) as server:
            port = server.sockets[0].getsockname()[1]
            with self.assertRaises(InvalidStatus):
                await self.run_gate("B", Endpoint("wss", HOST, port))
        self.assertEqual(requests, ["/"])

    async def test_stall(self):
        for gate in "AB":
            for cancel in (False, True):
                accepted = threading.Event()
                with peer(None, stall=accepted) as (endpoint, _, _):
                    task = asyncio.create_task(self.run_gate(gate, endpoint, 2 if cancel else 0.2))
                    async with asyncio.timeout(1):
                        while not accepted.is_set():
                            await asyncio.sleep(0.005)
                    if cancel:
                        task.cancel()
                    with self.assertRaises(asyncio.CancelledError if cancel else TimeoutError):
                        await task


    async def test_abnormal_close(self):
        async def handler(ws):
            await ws.close(1011)

        async with serve(handler, HOST, 0, ssl=self.servers["legacy"]) as server:
            port = server.sockets[0].getsockname()[1]
            with self.assertRaises(ConnectionError):
                await self.run_gate("B", Endpoint("wss", HOST, port))


class Operator(unittest.TestCase):
    def test_stop_before_network(self):
        for gate, prompts in native.PROMPTS.items():
            answers = [token.encode() + b"\n" for token, _ in prompts]
            for index, (_, seconds) in enumerate(prompts):
                for bad in (b"", b"wrong\n", None):
                    replies = answers[:index] + [answers[index] if bad is None else bad]
                    times = [0] * (2 * index + 1) + [seconds if bad is None else 0]
                    with (
                        self.subTest(gate=gate, index=index, bad=bad),
                        patch.object(native.sys, "argv", ["probe", gate]),
                        patch.object(native, "profile"),
                        patch.object(native, "qualify") as opening,
                        patch.object(den_tls.os, "isatty", return_value=True),
                        patch.object(den_tls.termios, "tcflush"),
                        patch.object(den_tls.select, "select", return_value=([1], [], [])),
                        patch.object(den_tls.os, "read", side_effect=replies) as read,
                        patch.object(den_tls.time, "monotonic", side_effect=times),
                    ):
                        self.assertEqual(native.main(), 1)
                        self.assertEqual(read.call_count, index + 1)
                        opening.assert_not_called()
