"""Controlled production SSAP and cold child qualification. Loopback only."""

import asyncio
from contextlib import asynccontextmanager
import threading
import unittest
from unittest.mock import patch

from websockets.asyncio.server import serve

from clonker.devices import lg_webos as lg
from clonker.net import websocket
from .qualify_046 import until
from .simulated_lg import POINTER, STATUS
from .test_registration import Peer, adapter, resources
from .test_tls_identity import Certificates


def end(seconds=3):
    return asyncio.get_running_loop().time() + seconds


async def acquire(session, deadline=None, overlap=False):
    async with session.child(deadline or end(), _overlap=overlap) as child:
        return child


class Discovery(Certificates, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.baseline = resources()
        self.enterContext(patch.object(lg, "ANCHOR", self.anchor))

    async def asyncTearDown(self):
        await until(lambda: resources() == self.baseline)
        print("restored", self.baseline[0], len(self.baseline[1]), len(self.baseline[2]))

    @asynccontextmanager
    async def setup_peer(self, secure=False, wrong=False, hook=None):
        tls = self.servers["legacy"] if secure else None
        async with Peer("manual").run(tls) as peer:
            peer.target = "/ptr/%2f%41?a=1&a=%3F+%26&b=/?:"
            async with serve(peer.handle, "127.0.0.1", 0, process_request=hook,
                             ssl=self.servers["wrong"] if wrong else tls) as listener:
                port = listener.sockets[0].getsockname()[1]
                scheme = peer.endpoint.scheme
                peer.pointer_url = f"{scheme}://127.0.0.1:{port}" + peer.target
                with patch.dict(lg._POINTER_PORTS, {("127.0.0.1", scheme): {port}}):
                    async with adapter(peer).session(end(10)) as session:
                        yield peer, session
                        self.assertEqual(peer.registrations, 1)
                        self.assertFalse(session.pending)
                        self.assertEqual(session.admitted, 0)
                        self.assertIsNone(session.attempt)

    async def test_upgrade(self):
        for secure in (False, True):
            async with self.setup_peer(secure) as (peer, session):
                peer.decision = "approve"
                async with session.child(end()) as child:
                    await child.send("controlled", end())
                    self.assertEqual(await peer.buttons.get(), "controlled")
                await peer.child.wait_closed()
                self.assertTrue(child.closed_normally)
                self.assertTrue(peer.buttons.empty())
                self.assertEqual(peer.targets, ["/", peer.target])
                self.assertEqual(peer.uris, [POINTER])

    async def test_routing(self):
        for overlap in (False, True):
            async with self.setup_peer() as (peer, session):
                earlier = [asyncio.create_task(session.request(STATUS, end())) for _ in range(2)]
                first, second = [await peer.requests.get() for _ in earlier]
                start = end(0)
                opening = asyncio.create_task(acquire(session, overlap=overlap))
                await until(lambda: session.attempt is not None)
                later = asyncio.create_task(session.request(STATUS, end()))
                await peer.reply(None)
                await peer.reply("old")
                await peer.reply(second, "error")
                await peer.reply(second, value=9)
                with self.assertRaises(lg.SessionError):
                    await earlier[1]
                await until(lambda: session.ignored == 3)
                if overlap:
                    discovery = await peer.discoveries.get()
                    latency = (end(0) - start) * 1000
                    await peer.reply(discovery, socketPath=peer.pointer_url)
                    await opening
                    self.assertFalse(earlier[0].done())
                else:
                    self.assertTrue(peer.discoveries.empty() and peer.requests.empty())
                ticks = 0
                release = end(.050)
                while end(0) < release:
                    await asyncio.sleep(.002)
                    ticks += 1
                await peer.reply(first, value=1)
                if not overlap:
                    discovery = await peer.discoveries.get()
                    latency = (end(0) - start) * 1000
                    await peer.reply(discovery, socketPath=peer.pointer_url)
                    await opening
                await peer.reply(discovery, socketPath="invalid")
                await peer.reply(await peer.requests.get(), value=3)
                self.assertEqual(await earlier[0], {"value": 1})
                self.assertEqual(await later, {"value": 3})
                self.assertEqual(session.ignored, 4)
                self.assertGreater(ticks, 0)
                self.assertEqual(peer.uris, [STATUS, STATUS, POINTER, STATUS])
                print("overlap", overlap, "ticks", ticks, "discovery ms", round(latency, 2))

    async def test_capacity(self):
        async with self.setup_peer() as (peer, session):
            tasks = [asyncio.create_task(session.request(STATUS, end())) for _ in range(8)]
            ids = [await peer.requests.get() for _ in tasks]
            with self.assertRaises(lg.SessionError):
                await acquire(session, overlap=True)
            self.assertTrue(peer.discoveries.empty())
            for rid in reversed(ids):
                await peer.reply(rid, result=rid)
            self.assertEqual([r["result"] for r in await asyncio.gather(*tasks)], ids)
            self.assertEqual(len(set(ids)), 8)

    async def test_interruptions(self):
        async with self.setup_peer() as (peer, session):
            prior = asyncio.create_task(session.request(STATUS, end()))
            first = await peer.requests.get()
            for overlap in (False, True):
                for cancel in (True, False):
                    task = asyncio.create_task(acquire(session, end(2 if cancel else .1), overlap))
                    await until(lambda: session.attempt is not None)
                    if overlap:
                        rid = await peer.discoveries.get()
                    if cancel:
                        task.cancel()
                    with self.assertRaises(asyncio.CancelledError if cancel else TimeoutError):
                        await task
                    if overlap:
                        await peer.reply(rid, socketPath=peer.pointer_url)
                    self.assertTrue(peer.discoveries.empty())
                    self.assertEqual(session.admitted, 1)
            await peer.reply(first)
            await prior
            self.assertEqual(session.ignored, 2)
            self.assertEqual(peer.targets, ["/"])

    async def test_bad_response(self):
        async with self.setup_peer() as (peer, session):
            good = peer.pointer_url
            for body in ({}, {"socketPath": None}, {"socketPath": good, "returnValue": False},
                         {"socketPath": good, "error": "secret"}, {"socketPath": peer.endpoint.origin + "/"}):
                task = asyncio.create_task(acquire(session))
                await peer.reply(await peer.discoveries.get(), **body)
                with self.assertRaises(lg.SessionError):
                    await task
            task = asyncio.create_task(acquire(session))
            rid = await peer.discoveries.get()
            await peer.parent.send('{"id":"%s","type":"response","payload":{},"payload":{}}' % rid)
            with self.assertRaises(lg.SessionError):
                await task
            self.assertEqual(peer.targets, ["/"])

    def test_authority(self):
        with patch.dict(lg._POINTER_PORTS, {("127.0.0.1", "ws"): {1234}}):
            for value in ("wss://127.0.0.1:1234/", "ws://127.0.0.2:1234/",
                          "ws://u@127.0.0.1:1234/", "ws://127.0.0.1/",
                          *("ws://127.0.0.1:" + s for s in (
                              "01234/", "0/", "65536/", "1234", "1234/?", "1234/#",
                              "1234/\\", "1234/\t", "1234/ ", "1234/%zz", "1234@x/"))):
                with self.assertRaises(lg.SessionError):
                    lg._pointer_uri(value, "127.0.0.1", False)
            with self.assertRaises(lg.SessionError):
                lg._pointer_uri("ws://127.0.0.1:1234/", "127.0.0.1", True)

    async def test_replacement(self):
        async with Peer("manual").run() as peer:
            owner = adapter(peer)
            async with owner.session(end()) as old:
                task = asyncio.create_task(acquire(old))
                stale = await peer.discoveries.get()
            async with owner.session(end()) as new:
                with self.assertRaises(lg.SessionError):
                    await task
                with self.assertRaises(lg.SessionError):
                    await acquire(old)
                await peer.reply(stale, socketPath=peer.pointer_url)
                await until(lambda: new.ignored == 1)
                task = asyncio.create_task(acquire(new))
                self.assertNotEqual(stale, await peer.discoveries.get())
                await peer.parent.close(1011)
                with self.assertRaises(lg.SessionError):
                    await task
            self.assertEqual(peer.targets, ["/", "/"])

    async def test_replacement_after_response(self):
        # Stop at child trust preparation, after validation but before dialing.
        entered, release = threading.Event(), threading.Event()
        trust = lg._trust

        def paused():
            entered.set()
            release.wait(5)
            return trust()

        async with Peer().run(self.servers["legacy"]) as peer:
            owner = adapter(peer)
            with patch.dict(lg._POINTER_PORTS, {("127.0.0.1", "wss"): {peer.endpoint.port}}):
                try:
                    async with owner.session(end()) as old:
                        with patch.object(lg, "_trust", paused):
                            task = asyncio.create_task(acquire(old))
                            await until(entered.is_set)
                            with self.assertRaises(lg.SessionError):
                                await acquire(old)
                    async with owner.session(end()) as new:
                        release.set()
                        with self.assertRaises(lg.SessionError):
                            await task
                        self.assertTrue(new.active)
                finally:
                    release.set()
            self.assertEqual(peer.targets, ["/", "/"])
            self.assertEqual(peer.uris, [POINTER])

    async def test_loss_during_upgrade(self):
        entered = asyncio.Event()
        release = asyncio.Event()

        async def stall(ws, request):
            entered.set()
            await release.wait()

        async with self.setup_peer(hook=stall) as (peer, session):
            peer.decision = "approve"
            task = asyncio.create_task(acquire(session))
            try:
                await entered.wait()
                await peer.parent.close(1011)
                await until(lambda: not session.active)
            finally:
                release.set()
            with self.assertRaises(lg.SessionError):
                await task
            # The fenced upgrade can be cancelled before the server publishes it.
            self.assertIn(peer.targets, (["/"], ["/", peer.target]))
            self.assertTrue(peer.buttons.empty())

    async def test_uncertain_send(self):
        async with self.setup_peer() as (peer, session):
            send = websocket.Channel.send

            async def stalled(channel, message, deadline):
                await send(channel, message, deadline)
                await asyncio.Future()

            with patch.object(websocket.Channel, "send", stalled):
                task = asyncio.create_task(acquire(session))
                await peer.discoveries.get()
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            with self.assertRaises(lg.SessionError):
                await acquire(session)
            self.assertEqual(peer.uris, [POINTER])

    async def test_upgrade_cancel(self):
        entered = asyncio.Event()
        release = asyncio.Event()

        async def stall(ws, request):
            entered.set()
            await release.wait()
            return ws.respond(403, "stop")

        async with self.setup_peer(hook=stall) as (peer, session):
            peer.decision = "approve"
            task = asyncio.create_task(acquire(session))
            await entered.wait()
            task.cancel()
            release.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertTrue(session.active)
            self.assertEqual(peer.targets, ["/"])

    async def test_rejections(self):
        calls = []

        def redirect(ws, request):
            calls.append(1)
            response = ws.respond(302, "stop")
            response.headers["Location"] = peer.endpoint.origin + "/private"
            return response

        for tls in (True, False):
            async with self.setup_peer(tls, tls, redirect) as (peer, session):
                peer.decision = "approve"
                with self.assertRaises(websocket.Failure) as error:
                    await acquire(session)
                self.assertEqual(error.exception.kind, "certificate" if tls else "upgrade")
                self.assertEqual(peer.targets, ["/"])
        self.assertEqual(len(calls), 1)

    async def test_cleanup(self):
        original = websocket._close

        async def unresolved(ws):
            await original(ws)
            raise TimeoutError

        async with self.setup_peer() as (peer, session):
            peer.decision = "approve"
            with patch.object(websocket, "_close", unresolved), self.assertLogs(websocket.__name__) as logs:
                with self.assertRaisesRegex(RuntimeError, "primary"):
                    async with session.child(end()):
                        raise RuntimeError("primary")
            self.assertIn("close unresolved", logs.output[0])
