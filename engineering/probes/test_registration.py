"""Production webOS boundaries with disposable loopback peers only."""

import asyncio
from contextlib import asynccontextmanager
import json
import ssl
import unittest
from unittest.mock import patch

from websockets.asyncio.server import serve

from clonker import admin_web, device_config, main
from clonker.devices import lg_webos as lg
from clonker.net.websocket import Failure, open_channel
from .den_tls import owners
from .qualify_033 import recipe
from .qualify_046 import until
from .qualify_048 import SiteFixture
from .simulated_lg import KEY, Peer as SimulatedPeer
from .test_tls_identity import Certificates


class Peer(SimulatedPeer):
    """Substitute the disposable peer port only within the test scope."""

    @asynccontextmanager
    async def run(self, tls=None, **options):
        async with super().run(tls, **options):
            with patch.object(lg, "WSS_PORT" if tls else "WS_PORT", self.endpoint.port):
                yield self


class ClosingPeer(Peer):
    async def handle(self, ws):
        if self.decision == "stall":
            # Echo the client's 1000 but withhold TCP EOF until the client aborts.
            with patch.object(ws.transport, "write_eof", self.closing.set):
                await super().handle(ws)
        else:
            await super().handle(ws)

    async def reply(self, rid, kind="response", **payload):
        await super().reply(rid, kind, **payload)
        if kind == "registered" and self.decision == "abnormal":
            await self.parent.close(1011)


def resources():
    descriptors, sockets, tasks = owners()
    return descriptors, sockets, tasks - {asyncio.current_task()}


def address(peer):
    return f"{peer.endpoint.host}:{peer.endpoint.port}"


def adapter(peer, key=KEY):
    return lg.Adapter(device_config.Device("tv", "lg-webos", address(peer), key))


class Session(Certificates, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)
        self.baseline = resources()

    async def asyncTearDown(self):
        await until(lambda: resources() == self.baseline)
        print("restored fd/socket/background tasks", self.baseline[0],
              len(self.baseline[1]), len(self.baseline[2]))

    async def test_lg_ports(self):
        host = "127.0.0.1"
        self.assertEqual(lg.destination(host), (host, 3000))
        for port in (3000, 3001):
            self.assertEqual(lg.destination(f"{host}:{port}"), (host, port))
        with patch.object(lg, "open_channel") as opening:
            for port in ("", "0", "300", "03000", "3002", "3100", "443", "65536", "300l"):
                endpoint = f"{host}:{port}"
                device = device_config.Device("tv", "lg-webos", endpoint, KEY)
                with self.assertRaises(ValueError):
                    async with lg.Adapter(device).registered():
                        self.fail()
                with self.assertRaises(ValueError):
                    await lg.pair(endpoint, lambda end: None)
            opening.assert_not_called()

    async def test_registration(self):
        for tls in (None, self.servers["legacy"]):
            async with Peer().run(tls) as peer:
                owner = adapter(peer)
                with patch.object(lg, "ANCHOR", self.anchor):
                    self.assertEqual(await lg.pair(address(peer), lambda end: None), KEY)
                    async with owner.registered() as first:
                        generation = owner.generation
                        with self.assertRaises(RuntimeError):
                            async with owner.registered():
                                self.fail()
                    self.assertIsNone(owner.generation)
                    self.assertEqual(first.close_code, 1000)
                    async with owner.registered() as second:
                        self.assertNotEqual(generation, owner.generation)
                        self.assertFalse(first.is_open)
                        await peer.parent.close(1011)
                        with self.assertRaises(Failure) as error:
                            await second.receive(asyncio.get_running_loop().time() + 1)
                        self.assertEqual(error.exception.code, 1011)

    async def pairing_status(self, endpoint):
        visit = admin_web.Pairing(endpoint)
        try:
            await visit.task
            status = visit.report()
            self.assertNotIn(KEY, json.dumps(status))
            return status
        finally:
            await visit.close()

    async def test_progress(self):
        for tls in (None, self.servers["legacy"]):
            async with Peer().run(tls) as peer:
                with patch.object(lg, "ANCHOR", self.anchor):
                    status = await self.pairing_status(address(peer))
                self.assertTrue(status["key_available"])
                self.assertEqual(status["responses"], [
                    "TLS verified. WSS connected." if tls else "WS connected.",
                    "Pairing request sent.", "Registration successful.",
                    "Client key received.", "Temporary connection retired.",
                ])

    async def test_local_failures(self):
        async with Peer().run(self.servers["wrong"]) as peer:
            with patch.object(lg, "ANCHOR", self.anchor):
                status = await self.pairing_status(address(peer))
            self.assertEqual(status["responses"], [])
            self.assertIn("TLS verification failed", status["error"])
            self.assertIn("62", status["error"])
        async with Peer("timeout").run() as peer:
            with patch.object(lg, "APPROVAL", .1):
                status = await self.pairing_status(address(peer))
            self.assertEqual(status["state"], "timed_out")
            self.assertEqual(status["responses"], ["WS connected.", "Pairing request sent."])
            endpoint = address(peer)
        with patch.object(lg, "WS_PORT", peer.endpoint.port):
            status = await self.pairing_status(endpoint)
        self.assertEqual(status["responses"], [])
        self.assertIn("Connection failed", status["error"])

    async def test_server_diagnostics(self):
        async def handler(ws):
            await ws.recv()
            await ws.send(json.dumps(frame))
            await ws.wait_closed()

        literal = "401 Not Allowed! <script>alert('x')</script> & ‘TV’"
        async with serve(handler, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            self.enterContext(patch.object(lg, "WS_PORT", port))
            endpoint = f"127.0.0.1:{port}"
            for description, expected in (
                ("403 Invalid client-key", "403 Invalid client-key"),
                (literal, literal), ("Denied. (APP: 42)", "Denied. (APP: 42)"),
                (None, None), ({"error": KEY}, None), ("  ", None),
                ("oops\nblocked\u202e!", "oops blocked !"),
                ("Bad " * 200, "Bad " * 63 + "Bad…"),
                ("client-key=" + KEY, "[redacted]"),
                ("Bearer " + KEY, "[redacted]"),
                (json.dumps({"type": "registered"}), "[redacted]"),
            ):
                frame = dict(type="error", error=description)
                status = await self.pairing_status(endpoint)
                self.assertEqual(status["error"], "LG reported a registration error.")
                lines = ["WS connected.", "Pairing request sent."]
                if expected:
                    lines.append("LG response: " + expected)
                self.assertEqual(status["responses"], lines)
                self.assertFalse(status["key_available"])

            for payload, expected in (
                (dict(errorCode=-42, errorText="No access!"), "-42 No access!"),
                (dict(errorCode="403", errorMessage="403 No permission"), "403 No permission"),
                (dict(errorCode=401), "401"),
                ({"errorCode": -42, "errorText": "Denied: " + KEY, "client-key": KEY},
                 "-42 [redacted]"),
            ):
                frame = dict(type="response", payload=dict(payload, returnValue=False))
                status = await self.pairing_status(endpoint)
                self.assertEqual(status["error"], "Registration rejected by LG.")
                self.assertEqual(status["responses"][-1], "LG response: " + expected)

            for label in ("clientKey", "API_KEY", "passphrase", "Secret", "accessToken",
                          "Authorization", "Basic", "Bearer", "credential", "cookie", "key"):
                with self.subTest(label=label):
                    frame = {"type": "error", label: "x7", "error": "Denied x7"}
                    status = await self.pairing_status(endpoint)
                    self.assertEqual(status["responses"][-1], "LG response: [redacted]")
                    frame = dict(type="error", error="Denied x7", payload={label: "x7"})
                    status = await self.pairing_status(endpoint)
                    self.assertEqual(status["responses"][-1], "LG response: [redacted]")

            frame = dict(type="error", error="Denied x7", payload={"reason": "x7"})
            status = await self.pairing_status(endpoint)
            self.assertEqual(status["responses"][-1], "LG response: Denied x7")

            frame = dict(id="unrelated", type="error", error="Ignore this")
            status = await self.pairing_status(endpoint)
            self.assertEqual(status["error"], "Unexpected registration")
            self.assertEqual(status["responses"], ["WS connected.", "Pairing request sent."])

            for payload in ({}, {"client-key": " "}):
                frame = dict(type="registered", payload=payload)
                status = await self.pairing_status(endpoint)
                self.assertEqual(status["responses"][-1], "Registration successful.")
                self.assertEqual(status["error"], "Invalid client key")
                self.assertFalse(status["key_available"])

    async def test_wrong_identity(self):
        async with Peer().run(self.servers["wrong"]) as peer:
            with patch.object(lg, "ANCHOR", self.anchor), self.assertRaises(Failure) as error:
                async with adapter(peer).registered():
                    self.fail()
            self.assertEqual(error.exception.code, 62)
            self.assertIsNone(peer.parent)

    async def test_rejection(self):
        for decision, key in (("prompt", KEY), ("refuse", KEY), ("wrong", KEY),
                              ("approve", "invalid"), ("approve", "")):
            async with Peer(decision).run() as peer:
                with self.assertRaises(lg.RegistrationError) as error:
                    async with adapter(peer, key).registered():
                        self.fail()
                self.assertNotIn(KEY, str(error.exception))
                if not key:
                    self.assertIsNone(peer.parent)

    async def test_bad_frames(self):
        async def handler(ws):
            await ws.recv()
            await ws.send(frame)
            await ws.wait_closed()

        async with serve(handler, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            self.enterContext(patch.object(lg, "WS_PORT", port))
            endpoint = f"127.0.0.1:{port}"
            for frame in (b"{}", "{", "[]", '{"type":"registered"}',
                          '{"type":"response"}', '{"type":"error","type":"registered"}',
                          '{"type":"registered","payload":{"returnValue":false}}'):
                with self.assertRaises(lg.RegistrationError):
                    await lg.pair(endpoint, lambda end: None)

    async def test_cancel_and_timeout(self):
        async def login():
            async with owner.registered():
                self.fail()

        for pairing in (True, False):
            async with Peer("timeout").run() as peer:
                owner = adapter(peer)
                def attempt():
                    return lg.pair(address(peer), lambda end: None) if pairing else login()

                task = asyncio.create_task(attempt())
                await until(lambda: peer.parent)
                await asyncio.sleep(.02)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                await until(lambda: peer.parent.close_code is not None)
                with patch.object(lg, "APPROVAL" if pairing else "SETUP", .1):
                    with self.assertRaises(Failure) as error:
                        await attempt()
                    self.assertEqual(error.exception.kind, "timeout")
                peer.decision = "approve"
                async with owner.registered() as ws:
                    self.assertTrue(ws.is_open)

    async def test_rejection_latches(self):
        async with Peer("prompt").run() as peer:
            owner = adapter(peer)
            for _ in range(2):
                with self.assertRaises(lg.Rejected):
                    async with owner.registered():
                        self.fail()
                peer.decision = "approve"
            async with adapter(peer).registered() as ws:
                self.assertTrue(ws.is_open)

    async def test_echo(self):
        async def echo(ws):
            await ws.send(await ws.recv())
            await ws.wait_closed()

        async with serve(echo, "127.0.0.1", 0) as server:
            uri = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}/"
            deadline = asyncio.get_running_loop().time() + 2
            async with open_channel(uri, deadline) as channel:
                await channel.send("hello", deadline)
                self.assertEqual(await channel.receive(deadline), "hello")
                with self.assertRaises(Failure) as caught:
                    await channel.send("late", 0)
                self.assertEqual(caught.exception.kind, "timeout")
            self.assertEqual(channel.close_code, 1000)

    async def test_gate(self):
        from .register_lg import qualify

        for tls in (None, self.servers["legacy"]):
            async with Peer().run(tls) as peer:
                device = device_config.Device("tv", "lg-webos", address(peer), KEY)
                with patch.object(lg, "ANCHOR", self.anchor):
                    await qualify(device, 2)

    async def test_login_replies(self):
        async def handler(ws):
            await ws.recv()
            await ws.send(json.dumps(reply))
            await ws.wait_closed()

        async with serve(handler, "127.0.0.1", 0) as server:
            port = server.sockets[0].getsockname()[1]
            self.enterContext(patch.object(lg, "WS_PORT", port))
            endpoint = f"127.0.0.1:{port}"
            device = device_config.Device("tv", "lg-webos", endpoint, KEY)
            reply = {"type": "registered"}
            async with lg.Adapter(device).registered() as channel:
                self.assertTrue(channel.is_open)
            for payload in ({"client-key": "changed"}, {"returnValue": False}):
                reply["payload"] = payload
                with self.assertRaises(lg.Rejected):
                    async with lg.Adapter(device).registered():
                        self.fail()

    async def test_protective_abort(self):
        from websockets.asyncio.client import ClientConnection

        async def stuck_close(ws):
            await asyncio.Future()

        for decision, expected in (("approve", Failure), ("refuse", lg.Rejected)):
            async with Peer(decision).run() as peer:
                with patch.object(ClientConnection, "close", stuck_close), self.assertLogs(
                        "clonker.net.websocket", level="WARNING") as logs:
                    with self.assertRaises(expected) as caught:
                        await lg.pair(address(peer), lambda end: None)
                self.assertIn("close aborted", logs.output[0])
                self.assertNotIn(KEY, str(logs.output))
                if decision == "approve":
                    self.assertEqual(caught.exception.kind, "aborted")
                await until(lambda: peer.parent.close_code is not None)

    async def test_cancel_during_retirement(self):
        from clonker.net import websocket

        entered = asyncio.Event()
        release = asyncio.Event()
        original = websocket._close

        async def pause(ws):
            entered.set()
            await release.wait()
            return await original(ws)

        async def visit():
            async with owner.registered():
                pass

        async with Peer().run() as peer:
            owner = adapter(peer)
            with patch.object(websocket, "_close", pause):
                task = asyncio.create_task(visit())
                await asyncio.wait_for(entered.wait(), 2)
                task.cancel()
                await asyncio.sleep(0)
                self.assertFalse(task.done())
                self.assertIsNone(owner.generation)
                release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertEqual(peer.parent.close_code, 1000)

    async def test_gate_selection(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from .register_lg import select_device

        async with Peer().run() as peer:
            with TemporaryDirectory() as directory:
                path = Path(directory) / "primary"
                data = recipe()
                device = data["rooms"]["room-1"]["devices"]["device-1"]
                device.update(client_key=KEY, endpoint=address(peer))
                data["rooms"]["room-2"]["devices"]["device-1"]["endpoint"] = ""
                path.write_text(json.dumps(data))
                path.chmod(0o600)
                selected = select_device(path, peer.endpoint)
                async with lg.Adapter(selected).registered() as ws:
                    self.assertTrue(ws.is_open)
                data["rooms"]["room-2"]["devices"]["device-1"].update(device)
                path.write_text(json.dumps(data))
                with self.assertRaises(ValueError):
                    select_device(path, peer.endpoint)
                path.chmod(0o644)
                with self.assertRaises(PermissionError):
                    select_device(path, peer.endpoint)

    async def test_transport(self):
        deadline = asyncio.get_running_loop().time() + 3
        for uri, options in (("ws://127.0.0.1", dict(server_hostname="example")),
                             ("wss://127.0.0.1", dict(server_hostname="")),
                             ("wss://127.0.0.1", dict(context=ssl._create_unverified_context()))):
            with self.assertRaises(ValueError):
                async with open_channel(uri, deadline, **options):
                    self.fail()

        def redirect(ws, request):
            response = ws.respond(302, "stop")
            response.headers["Location"] = "/elsewhere"
            return response

        async with Peer().run(process_request=redirect) as peer:
            with self.assertRaises(Failure) as error:
                async with open_channel(peer.endpoint.origin, deadline):
                    self.fail()
            self.assertEqual(error.exception.code, 302)


class Editor(SiteFixture):
    async def begin(self, peer):
        self.data = recipe()
        self.device = self.data["rooms"]["room-1"]["devices"]["device-1"]
        self.device.update(client_key="previous", endpoint=address(peer))
        await self.start()
        request = dict(type="lg-webos", endpoint=address(peer), revision=self.form["revision"])
        await self.call("/api/pair/begin", 409, post=True, json=dict(request, revision="stale"))
        result = await self.call("/api/pair/begin", post=True, json=request)
        self.token = dict(session=result["session"])
        await self.call("/api/pair/begin", 409, post=True, json=request)
        await self.send(409)

    async def operation(self, op, code=200):
        return await self.call("/api/pair/" + op, code, post=True, json=self.token)

    async def test_save(self):
        async with Peer().run() as peer:
            await self.begin(peer)
            await until(lambda: self.r.admin.pair.task.done())
            status = await self.operation("status")
            self.assertNotIn(KEY, json.dumps(status))
            self.assertEqual(status["state"], "approved")
            self.device["client_key"] = (await self.operation("take"))["client_key"]
            await self.operation("take", 409)
            before = self.path.read_bytes()
            with patch.object(main, "replace_bytes", side_effect=main.WriteFailure(
                    self.path, "write", False)):
                await self.send(500)
            self.assertEqual(before, self.path.read_bytes())
            await self.send()
            saved = device_config.load(self.path).rooms["room-1"].devices["device-1"]
            self.assertNotIn(KEY, repr(saved))
            async with lg.Adapter(saved).registered() as channel:
                self.assertTrue(channel.is_open)

    async def test_reject(self):
        async with Peer("refuse").run() as peer:
            await self.begin(peer)
            await until(lambda: self.r.admin.pair.task.done())
            status = await self.operation("status")
            self.assertEqual(status["state"], "failed")
            self.assertIn("LG reported", status["error"])
            self.assertNotIn("LG response:", str(status))
            await self.operation("take", 409)
            await self.operation("cancel")
            self.assertIn(b"previous", self.path.read_bytes())

    async def test_exit(self):
        async with Peer("timeout").run() as peer:
            await self.begin(peer)
            pair = self.r.admin.pair
            await until(lambda: pair.deadline)
            await self.mode(main.RUN)
            self.assertTrue(pair.task.done())
            self.assertIsNone(pair.token)
            await self.mode(main.CONFIG)
            await self.operation("take", 409)

    async def test_abandoned(self):
        async with Peer().run() as peer:
            await self.begin(peer)
            pair = self.r.admin.pair
            await until(pair.task.done)
            self.assertTrue(pair.key)
            pair.cancel()  # same callback as the 60 s timer
            self.assertIsNone(pair.key)
            await self.operation("take", 409)
            self.assertEqual((await self.send())["status"], "unchanged")

    async def test_cancel_waiting(self):
        async with Peer("timeout").run() as peer:
            await self.begin(peer)
            pair = self.r.admin.pair
            await until(lambda: pair.deadline)
            self.assertEqual(await self.operation("cancel"), {"state": "cancelled"})
            self.assertTrue(pair.task.done())
            await self.operation("status", 409)
            self.assertIn(b"previous", self.path.read_bytes())

    async def failed_retirement(self, decision):
        async with ClosingPeer(decision).run() as peer:
            peer.closing = asyncio.Event()
            await self.begin(peer)
            await until(self.r.admin.pair.task.done)
            status = await self.operation("status")
            self.assertEqual(status["state"], "failed")
            self.assertFalse(status["key_available"])
            self.assertNotIn("retired", str(status))
            self.assertNotIn(KEY, str(status))
            self.assertIn("retirement failed", status["error"])
            if decision == "stall":
                self.assertTrue(peer.closing.is_set())
                self.assertIn("1000", status["error"])
            else:
                self.assertIn("1011", status["error"])
            await self.operation("take", 409)
            await self.operation("cancel")
            self.assertIn(b"previous", self.path.read_bytes())

    async def test_abnormal_close(self):
        await self.failed_retirement("abnormal")

    async def test_close_timeout(self):
        await self.failed_retirement("stall")

    async def test_cancel_retirement(self):
        async with ClosingPeer("stall").run() as peer:
            peer.closing = asyncio.Event()
            await self.begin(peer)
            await until(peer.closing.is_set)
            pair = self.r.admin.pair
            await self.operation("cancel")
            self.assertTrue(pair.task.cancelled())
            self.assertIsNone(pair.key)
            await self.operation("take", 409)
            self.assertIn(b"previous", self.path.read_bytes())

    async def test_port_typo(self):
        await self.start()
        request = dict(type="lg-webos", endpoint="127.0.0.1:3002",
                       revision=self.form["revision"])
        await self.call("/api/pair/begin", 400, post=True, json=request)
        self.assertIsNone(self.r.admin.pair)
