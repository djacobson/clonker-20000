"""Dispatcher integration on loopback. Fault injection is identified per test."""

import asyncio
import socket
import unittest
from unittest.mock import patch

import httpcore

from clonker import config_json, device_config
from clonker.actions import Dispatcher, Outcome
from clonker.device_router import DeviceRouter
from clonker.devices import device_types
from clonker.net import http
from engineering.probes.qualify_033 import LG, MIXED, recipe

HOST = "127.0.0.1"
DIRECT = "/goform/formiPhoneAppDirect.xml?"
CUSTOM = "custom-action-1"
MUTE = "mute-toggle"


class Registry(unittest.TestCase):
    def test_catalog_and_unchanged_wire(self):
        types = device_types.DEVICE_TYPES
        self.assertEqual(list(types), ["generic-http", "denon", "roku", "lg-webos",
                                       "apple-tv", "fire-tv"])
        self.assertEqual([d["default_port"] for d in types.values()],
                         [80, 8080, 8060, 3000, None, None])
        self.assertEqual([k for k, d in types.items() if d["pairing"]], ["lg-webos"])
        for path, revision in ((LG, "b84d9322"), (MIXED, "a2354e43")):
            self.assertEqual(config_json.revision(recipe(path)), revision)
        for name in ("apple-tv", "fire-tv"):
            data = recipe(MIXED)
            data["rooms"]["room-1"]["devices"]["device-2"]["type"] = name
            self.assertRaises(ValueError, device_config.prepare, data)


class Loopback(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.requests = []
        self.commands = asyncio.Queue()
        self.results = []
        self.blocked = asyncio.Event()
        self.release = asyncio.Event()
        self.clients = set()
        self.tcp_port = await self.listen(self.denon)
        self.port = await self.listen(self.web)
        self.data = recipe(MIXED)
        self.room = self.data["rooms"]["room-1"]
        self.actions = self.room["actions"]
        self.steps = self.room["custom_actions"][0]["steps"]
        self.steps[0]["wait_after_ms"] = 10
        for room in self.data["rooms"].values():
            for device in room["devices"].values():
                if device["endpoint"]:
                    device["endpoint"] = f"{HOST}:{self.port}"
        self.room["devices"]["device-3"]["type"] = "generic-http"
        self.addAsyncCleanup(self.stop_peers)

    async def listen(self, handler, host=HOST, port=0):
        async def serve(reader, writer):
            self.clients.add(asyncio.current_task())
            try:
                await handler(reader, writer)
            except (asyncio.IncompleteReadError, ConnectionError):
                pass
            finally:
                writer.close()
                await writer.wait_closed()
        server = await asyncio.start_server(serve, host, port)
        self.addAsyncCleanup(server.wait_closed)
        self.addCleanup(server.close)
        return server.sockets[0].getsockname()[1]

    async def stop_peers(self):
        self.release.set()
        await asyncio.wait_for(asyncio.gather(*self.clients), 2)

    async def denon(self, reader, writer):
        while True:
            self.commands.put_nowait((writer, await reader.readuntil(b"\r")))

    async def web(self, reader, writer):
        while True:
            head = await reader.readuntil(b"\r\n\r\n")
            self.requests.append((writer, head))
            path = head.split()[1]
            if path == b"/block":
                self.blocked.set()
                await self.release.wait()
            if path == b"/eof":
                writer.write(b"HTTP/1.1 200 OK\r\n\r\nbody")
                return
            if path == b"/short":
                writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\nab")
                return
            if path == b"/drop":
                return
            status = b"403 Forbidden" if path == b"/reject" else b"200 OK"
            close = b"Connection: close\r\n" if path == b"/close" else b""
            writer.write(b"HTTP/1.1 " + status + b"\r\n" + close + b"Content-Length: 2\r\n\r\nOK")
            await writer.drain()

    def start(self, **options):
        config = device_config.prepare(self.data)
        self.router = DeviceRouter(config, denon_port=self.tcp_port, **options)
        self.d = Dispatcher(config, self.router, feedback=lambda op, r: self.results.append((op, r)))
        self.router.wake = self.d.wake
        self.addAsyncCleanup(self.router.close)
        self.addAsyncCleanup(self.d.close)

    async def run_actions(self, *names):
        for name in names:
            self.d.submit(name)
        await asyncio.wait_for(self.d.join(), 3)

    async def wire(self, expected):
        writer, command = await asyncio.wait_for(self.commands.get(), 1)
        self.assertEqual(command, expected + b"\r")
        return writer


class Routing(Loopback):
    async def test_fundamental_recipe_reuse_and_volume(self):
        self.steps[0].update(target="device-2", command=self.actions["volume-down"]["command"])
        self.start(adaptive_pacing=True)
        await self.run_actions(MUTE, "volume-up", MUTE, CUSTOM)
        await self.run_actions(MUTE)
        peers = [await self.wire(name) for name in
                 (b"MUON", b"MVUP", b"MUON", b"MVDOWN", b"MSQUICK1", b"MUON")]
        self.assertEqual(len(set(peers)), 1)
        self.assertFalse(self.requests)
        self.assertTrue(all(r.outcome == Outcome.ACCEPTED for _, r in self.results))
        await self.d.close()
        await self.router.close()
        await self.stop_peers()

    async def test_http_aliases_literal_paths_and_reuse(self):
        self.actions["home"]["command"].update(method="GET", path=DIRECT + "MVUP")
        self.actions["back"]["command"].update(path=DIRECT + "MUON")
        self.actions["back"]["target"] = "device-2"
        self.actions["volume-down"]["command"]["path"] = DIRECT + "PWSTANDBY"
        self.start()
        await self.run_actions("home", "back", "volume-down")
        self.assertEqual([head.split(b" HTTP")[0] for _, head in self.requests],
                         [(verb + DIRECT + name).encode() for verb, name in
                          (("GET ", "MVUP"), ("POST ", "MUON"), ("GET ", "PWSTANDBY"))])
        self.assertIn(b"Content-Length: 0", self.requests[1][1])
        self.assertEqual(len({w for w, _ in self.requests}), 1)
        self.assertTrue(self.commands.empty())

    async def test_room_change_during_recipe(self):
        self.data["rooms"]["room-2"]["devices"]["device-2"]["endpoint"] = "127.0.0.2"
        self.steps[0]["command"]["path"] = "/block"
        self.start()
        original = self.d.room
        self.d.submit(CUSTOM)
        await asyncio.wait_for(self.blocked.wait(), 1)
        self.d.select("room-2")
        self.release.set()
        await self.run_actions()
        await self.wire(b"MSQUICK1")
        self.assertEqual([op.step for op, _ in self.results], [0, 1])
        self.assertTrue(all(op.room is original for op, _ in self.results))

    async def test_cross_protocol_order_and_independent_progress(self):
        other = await self.listen(self.web)
        self.data["rooms"]["room-2"]["devices"]["device-3"] = dict(
            type="generic-http", endpoint=f"{HOST}:{other}")
        self.actions["home"]["command"]["path"] = "/block"
        self.start()
        ticket = self.d.submit("home")
        self.d.submit(MUTE)
        await asyncio.wait_for(self.blocked.wait(), 1)
        self.d.submit("back", room_id="room-2")
        async with asyncio.timeout(1):
            while not self.results:
                await asyncio.sleep(.001)
        self.assertEqual([op.action_id for op, _ in self.results], ["back"])
        self.d.cancel(lambda op: op.ticket is ticket)
        await self.run_actions()
        self.assertEqual(self.results[1][1].outcome, Outcome.UNCERTAIN)
        await self.wire(b"MUON")

    async def test_two_receivers_and_shared_receiver_alias(self):
        await self.listen(self.denon, "127.0.0.2", self.tcp_port)
        second = self.data["rooms"]["room-2"]
        second["devices"]["device-2"]["endpoint"] = "127.0.0.2"
        second["actions"][MUTE] = self.actions[MUTE]
        self.room["devices"]["device-3"] = dict(type="denon", endpoint="127.000.0.1:8080")
        self.actions["home"]["command"].update(method="GET", path=DIRECT + "MSMOVIE")
        self.actions["back"].update(target="device-2")
        self.actions["back"]["command"]["path"] = "/block"
        self.start()
        self.d.submit("back")
        self.d.submit("home")
        self.d.submit(MUTE, room_id="room-2")
        await asyncio.wait_for(self.blocked.wait(), 1)
        peer = await self.wire(b"MUON")
        self.assertEqual(peer.get_extra_info("sockname")[0], "127.0.0.2")
        self.release.set()
        await self.run_actions(MUTE)
        self.assertIs(await self.wire(b"MSMOVIE"), await self.wire(b"MUON"))

    async def test_http_status_lost_reply_and_recovery(self):
        self.actions["back"]["command"]["path"] = "/reject"
        self.actions["home"]["command"]["path"] = "/drop"
        self.start()
        await self.run_actions("back", "home", "select")
        self.assertEqual([r.outcome for _, r in self.results],
                         [Outcome.FAILED, Outcome.UNCERTAIN, Outcome.ACCEPTED])
        self.assertEqual(len(self.requests), 3)

    async def test_idle_reports_and_explicit_reconnect(self):
        self.start()
        await self.run_actions(MUTE)
        peer = await self.wire(b"MUON")
        receiver = self.router._receivers["denon", HOST]
        peer.write(b"MUOFF\r")
        async with asyncio.timeout(1):
            while not receiver.adapter.session.received:
                await asyncio.sleep(.001)
        peer.close()
        async with asyncio.timeout(1):
            while receiver.idle_error is None:
                await asyncio.sleep(.001)
        await self.run_actions(MUTE)
        self.assertIsNot(peer, await self.wire(b"MUOFF"))

    async def test_invalid_target_does_not_inherit_prior_send(self):
        self.actions["home"]["command"]["path"] = "/bad path"
        self.start()
        await self.run_actions("back", "home", "select")
        self.assertEqual([r.outcome for _, r in self.results],
                         [Outcome.ACCEPTED, Outcome.FAILED, Outcome.ACCEPTED])
        self.assertEqual(len(self.requests), 2)

    async def test_simulated_tcp_failures_never_replay_or_reset(self):
        self.start()
        await self.run_actions(MUTE)
        receiver = self.router._receivers["denon", HOST]
        for accepted, expected in ((0, Outcome.FAILED), (1, Outcome.UNCERTAIN)):
            def fail():
                receiver.adapter.session.write.accepted = accepted
                raise TimeoutError()
            with patch.object(receiver.adapter.session, "_send", fail):
                await self.run_actions("volume-up")
            self.assertEqual(self.results[-1][1].outcome, expected)
        self.assertFalse(self.requests)
        await self.run_actions(MUTE)
        await self.wire(b"MUON")
        await self.wire(b"MUOFF")

    async def test_cancel_during_pacing(self):
        self.start(mode="POLL")
        await self.run_actions(MUTE)
        receiver = self.router._receivers["denon", HOST]
        receiver.adapter.eligible = asyncio.get_running_loop().time() + 10
        self.d.submit("volume-down")
        async with asyncio.timeout(1):
            while receiver.adapter.pending is None:
                await asyncio.sleep(.001)
        self.d.cancel()
        await self.run_actions()
        self.assertEqual(self.results[-1][1].outcome, Outcome.CANCELLED)
        await self.run_actions(MUTE)
        await self.wire(b"MUON")
        await self.wire(b"MUOFF")

    async def test_injected_slow_retirement_fences_then_wakes(self):
        close = httpcore.AsyncHTTPConnection.aclose
        gate = asyncio.Event()

        async def slow(connection):
            await gate.wait()
            await close(connection)

        self.actions["home"]["command"]["path"] = "/drop"
        self.start()
        with patch.object(httpcore.AsyncHTTPConnection, "aclose", slow):
            try:
                await self.run_actions("home")
                self.assertEqual(self.d.last_failure[1].outcome, Outcome.UNCERTAIN)
                self.assertIsInstance(self.d.last_cleanup_error[1], http.RetirementError)
                self.d.submit(MUTE)
                await asyncio.sleep(.02)
                self.assertEqual(len(self.results), 1)
                self.assertEqual(self.d.status()["pending"], 1)
            finally:
                gate.set()
            await self.run_actions()
        await self.wire(b"MUON")

    async def test_cancel_after_complete_reply_during_injected_close_delay(self):
        closing = asyncio.Event()
        close = httpcore.AsyncHTTPConnection.aclose

        async def slow(connection):
            closing.set()
            await self.release.wait()
            await close(connection)

        self.actions["home"]["command"]["path"] = "/close"
        self.start()
        with patch.object(httpcore.AsyncHTTPConnection, "aclose", slow):
            try:
                self.d.submit("home")
                await asyncio.wait_for(closing.wait(), 1)
                self.d.cancel()
                await self.run_actions()
                self.assertEqual(self.results[0][1].outcome, Outcome.ACCEPTED)
                self.assertIsNone(self.d.last_failure)
                self.assertIsInstance(self.d.last_cleanup_error[1], http.RetirementError)
            finally:
                self.release.set()
        await self.run_actions("back")
        self.assertEqual(self.results[-1][1].outcome, Outcome.ACCEPTED)

    async def test_endpoint_free_udp_power_and_recipe(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as peer:
            peer.bind((HOST, 0))
            peer.setblocking(False)
            wol = dict(kind="wake-on-lan", mac="02:03:04:05:06:07",
                       broadcast=HOST, port=peer.getsockname()[1])
            self.room["devices"]["device-1"]["endpoint"] = ""
            self.actions["power-toggle"] = dict(target="device-1", on_command=wol, off_command=wol)
            self.steps[:] = [dict(target="device-1", command=wol, wait_after_ms=0)]
            self.start()
            await self.run_actions("power-toggle", CUSTOM)
            for _ in range(2):
                packet = await asyncio.wait_for(asyncio.get_running_loop().sock_recv(peer, 200), 1)
                self.assertEqual(packet, b"\xff"*6 + bytes(range(2, 8))*16)

    async def test_noop_and_deferred_adapters(self):
        self.actions["back"] = dict(target="device-1", command=dict(kind="pointer", button="BACK"))
        # Exercise the unsupported path with LG now that Roku executes.
        self.data["rooms"]["room-2"]["actions"]["home"] = dict(
            target="device-1", command=dict(kind="pointer", button="HOME"))
        self.start()
        self.assertIsNone(self.d.submit("home", room_id="room-3"))
        self.d.submit("home", room_id="room-2")
        await self.run_actions("back")
        self.assertEqual(len(self.results), 2)
        for _, result in self.results:
            self.assertIsInstance(result.error, NotImplementedError)
        self.assertFalse(self.requests)

    async def test_completed_write_survives_service_error_and_cancellation(self):
        self.start()
        receiver = self.router._receivers["denon", HOST]
        stream = receiver.adapter.session
        send = stream._send
        for error in (OSError("after send"), asyncio.CancelledError()):
            with self.subTest(error=type(error).__name__):
                await self.run_actions(MUTE)
                await self.wire(b"MUON")

                def interrupt():
                    send()
                    raise error

                with patch.object(stream, "_send", interrupt):
                    await self.run_actions("volume-up")
                await self.wire(b"MVUP")
                self.assertEqual(stream.write.outcome, "complete")
                self.assertEqual(self.results[-1][1].outcome, Outcome.ACCEPTED)
                self.assertIsNone(self.d.last_failure)
                self.assertFalse(stream.connected)
        await self.run_actions(MUTE)
        await self.wire(b"MUON")
        self.assertFalse(self.requests)

    async def test_cancel_connect_and_partial_write(self):
        self.start()
        receiver = self.router._receivers["denon", HOST]
        stream = receiver.adapter.session
        # Hold setup pending before polling a real loopback connect.
        with patch.object(stream, "service", side_effect=asyncio.CancelledError):
            await self.run_actions("volume-up")
        self.assertIsNotNone(stream.connect)
        self.assertIsNone(stream.write)
        self.assertEqual(self.results[-1][1].outcome, Outcome.CANCELLED)
        self.assertIsNone(stream.endpoint)

        def interrupt():
            stream.write.accepted = 2  # Simulated prefix acceptance.
            raise asyncio.CancelledError

        with patch.object(stream, "_send", interrupt):
            await self.run_actions("volume-down")
        self.assertEqual(self.results[-1][1].outcome, Outcome.UNCERTAIN)
        self.assertIsNone(stream.endpoint)
        await self.run_actions(MUTE)
        await self.wire(b"MUON")
        self.assertFalse(self.requests)

    async def test_cancel_idle_handoff_then_shutdown(self):
        self.start()
        receiver = self.router._receivers["denon", HOST]
        wait = receiver.readiness.wait
        observing = asyncio.Event()

        async def cancel_during_join(*args, **kwargs):
            if not kwargs.get("idle") or observing.is_set():
                return await wait(*args, **kwargs)
            observing.set()
            try:
                return await wait(*args, **kwargs)
            finally:
                # Dispatcher task is awaiting this reader's termination.
                self.d.cancel()

        with patch.object(receiver.readiness, "wait", cancel_during_join):
            await self.run_actions(MUTE)
            await asyncio.wait_for(observing.wait(), 1)
            reader = receiver._reader
            await self.run_actions("volume-up")
        self.assertTrue(reader.done())
        self.assertEqual(self.results[-1][1].outcome, Outcome.CANCELLED)
        self.assertIsNone(receiver.adapter.pending)
        self.assertFalse(receiver.fenced)
        replacement = receiver._reader
        self.assertFalse(replacement.done())
        await self.run_actions(MUTE)
        self.assertTrue(replacement.done())
        self.assertIs(await self.wire(b"MUON"), await self.wire(b"MUOFF"))
        final = receiver._reader
        await self.d.close()
        await self.router.close()
        self.assertTrue(final.done())
        self.assertIsNone(receiver._reader)
        self.assertIsNone(receiver.adapter.session.endpoint)
        await self.stop_peers()

    async def test_selector_failure_fences_only_original_receiver(self):
        await self.listen(self.denon, "127.0.0.2", self.tcp_port)
        second = self.data["rooms"]["room-2"]
        second["devices"]["device-2"]["endpoint"] = "127.0.0.2"
        second["actions"][MUTE] = self.actions[MUTE]
        self.start()
        await self.run_actions(MUTE)
        await self.wire(b"MUON")
        receiver = self.router._receivers["denon", HOST]
        fd = receiver.adapter.session.fileno()
        loop = asyncio.get_running_loop()
        remove = loop.remove_reader

        def fail_removal(number):
            removed = remove(number)  # Keep the real loop clean.
            if number == fd:
                raise OSError("simulated selector failure")
            return removed

        with patch.object(loop, "remove_reader", fail_removal):
            await self.run_actions("volume-up")
        self.assertTrue(receiver.fenced)
        self.assertEqual(self.d.last_failure[1].outcome, Outcome.FAILED)
        self.assertIsInstance(self.d.last_cleanup_error[1], RuntimeError)
        self.d.submit("home")  # Same receiver via HTTP alias.
        self.d.submit(MUTE)
        self.d.submit(MUTE, room_id="room-2")
        peer = await self.wire(b"MUON")
        self.assertEqual(peer.get_extra_info("sockname")[0], "127.0.0.2")
        self.assertEqual(self.d.status()["pending"], 2)
        self.assertFalse(self.requests)
        await self.d.close()
        await self.router.close()
        self.assertIsNone(receiver.adapter.session.endpoint)

    async def test_cleanup_error_preserves_accepted_volume(self):
        self.start()
        await self.run_actions(MUTE)
        receiver = self.router._receivers["denon", HOST]
        finish = receiver.finish

        def fail_after_cleanup():
            finish()
            raise OSError("simulated secondary failure")

        with patch.object(receiver, "finish", fail_after_cleanup):
            await self.run_actions("volume-down")
        self.assertEqual(self.results[-1][1].outcome, Outcome.ACCEPTED)
        self.assertIsInstance(self.d.last_cleanup_error[1], OSError)
        self.assertIsNone(self.d.last_failure)
        await self.run_actions(MUTE)
        for name in (b"MUON", b"MVDOWN", b"MUON"):
            await self.wire(name)

    async def test_http_peer_close_and_incomplete_response(self):
        self.actions["home"]["command"]["path"] = "/close"
        self.actions["back"]["command"]["path"] = "/eof"
        self.actions["volume-down"]["command"]["path"] = "/short"
        self.start()
        await self.run_actions("home", "back", "volume-down", "select", "nav-up")
        self.assertEqual([r.outcome for _, r in self.results],
                         [Outcome.ACCEPTED, Outcome.ACCEPTED, Outcome.UNCERTAIN,
                          Outcome.ACCEPTED, Outcome.ACCEPTED])
        peers = [w for w, _ in self.requests]
        self.assertEqual(len(peers), 5)
        self.assertEqual(len(set(peers[:4])), 4)
        self.assertIs(peers[3], peers[4])
        self.assertEqual(self.requests[2][1].split()[1], b"/short")
        self.assertTrue(self.commands.empty())

    async def test_http_idle_expiry_and_fresh_demand(self):
        self.start()
        await self.run_actions("home")
        session = self.router._http[HOST, self.port]
        async with asyncio.timeout(3):
            while not session.last_retirement or session.recovery_required:
                await asyncio.sleep(.01)
        self.assertEqual(session.last_retirement.retirement, "idle")
        self.assertEqual(session.last_retirement.cleanup, "closed")
        await self.run_actions("back")
        self.assertEqual(len(self.requests), 2)
        self.assertIsNot(self.requests[0][0], self.requests[1][0])
