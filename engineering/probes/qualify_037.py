"""Normalized input and synchronous feedback over the real loopback stack."""

import asyncio
import socket
from unittest.mock import patch

import httpcore

from clonker import device_config
from clonker.actions import Dispatcher, Outcome
from clonker.controls import Controls
from clonker.device_router import DeviceRouter
from engineering.probes.qualify_036 import HOST, MUTE, Loopback


class Synthetic(Loopback):
    def start(self, capacity=128):
        config = device_config.prepare(self.data)
        self.events = []
        self.completed = asyncio.Queue()
        self.router = DeviceRouter(config, denon_port=self.tcp_port)
        self.d = Dispatcher(config, self.router, capacity=capacity, feedback=self.result)
        self.router.wake = self.d.wake
        self.addAsyncCleanup(self.router.close)
        self.addAsyncCleanup(self.d.close)
        self.c = Controls(self.d, lambda *event: self.events.append(event))

    def result(self, op, result):
        self.results.append((op, result))
        self.completed.put_nowait((op, result, asyncio.get_running_loop().time()))

    async def finish(self):
        await asyncio.wait_for(self.d.join(), 3)
        self.assertEqual(self.d.status()["outstanding"], 0)

    def local(self):
        room = self.c.select("room-1")
        count = len(room.custom_actions)
        for i in range(40 * count):
            self.assertIs(self.c.scroll(1), room.custom_actions[(i + 1) % count])
        self.assertEqual(self.events[-1], ("selection", room, room.custom_actions[0], None))

    async def test_navigation_transport_and_shutdown(self):
        before = asyncio.all_tasks()
        self.start()
        names = ["home", "back", "nav-up", "nav-down", "nav-left", "nav-right",
                 "select", "play-pause", "skip-back", "skip-forward"]
        tickets = [self.c.activate(name) for name in names]
        self.assertFalse(self.results)
        self.assertEqual([e[3] for e in self.events if e[0] == "admitted"], tickets)
        await self.finish()
        self.assertEqual([op.ticket for op, _ in self.results], tickets)
        self.assertTrue(all(r.outcome is Outcome.ACCEPTED for _, r in self.results))
        self.assertEqual([h.split()[1] for _, h in self.requests],
                         [self.actions[n]["command"]["path"].encode() for n in names])
        await self.d.close()
        await self.router.close()
        await self.stop_peers()
        self.assertFalse(asyncio.all_tasks() - before)

    async def test_detents_and_accepted_mute_history(self):
        self.start()
        self.c.activate(MUTE)
        for step in (1, 1, -1):
            self.c.volume(step)
        self.c.activate(MUTE)
        self.assertEqual([e[0] for e in self.events],
                         ["admitted"] + ["movement", "admitted"] * 3 + ["admitted"])
        self.assertFalse(self.results)
        await self.finish()
        for command in (b"MUON", b"MVUP", b"MVUP", b"MVDOWN", b"MUON"):
            await self.wire(command)
        self.assertEqual([op.direction for op, _ in self.results], [True, None, None, None, True])
        self.assertTrue(all(r.outcome is Outcome.ACCEPTED for _, r in self.results))

    async def test_selection_and_delayed_original_target(self):
        self.steps[0]["wait_after_ms"] = 80
        self.data["rooms"]["room-2"]["devices"]["device-2"]["endpoint"] = "127.0.0.2"
        self.start()
        first = self.d.room
        self.assertIs(self.c.scroll(-1), first.custom_actions[-1])
        self.c.select("room-1")
        self.assertIs(self.c.scroll(1), first.custom_actions[0])
        ticket = self.c.run_selected()
        op, result, then = await asyncio.wait_for(self.completed.get(), 1)
        self.assertIs(result.outcome, Outcome.ACCEPTED)
        self.assertEqual(op.step, 0)
        second = self.c.select("room-2")
        self.assertIs(self.c.scroll(0), second.custom_actions[0])
        self.c.scroll(1)
        self.local()
        self.c.select("room-3")
        await self.finish()
        op, result, now = self.completed.get_nowait()
        self.assertGreaterEqual(now - then, .075)
        self.assertEqual((op.ticket, op.room is first, op.step), (ticket, True, 1))
        self.assertIs(result.outcome, Outcome.ACCEPTED)
        await self.wire(b"MSQUICK1")
        self.assertEqual(len(self.requests), 1)

    async def test_nonfirst_selection(self):
        self.room["custom_actions"][1]["steps"][0]["wait_after_ms"] = 0
        self.start()
        selected = self.c.scroll(1)
        self.c.run_selected()
        self.c.scroll(-1)
        await self.finish()
        self.assertEqual([op.action_id for op, _ in self.results], [selected.id] * 2)
        await self.wire(b"MSQUICK2")

    async def test_fidget_empty_and_incomplete(self):
        self.room["devices"]["device-2"]["endpoint"] = ""
        self.start()
        self.assertIsNone(self.c.run_selected())
        room = self.c.select("room-3")
        for name in room.actions:
            self.assertIsNone(self.c.activate(name))
        self.assertIsNone(self.c.scroll(-1))
        self.assertIsNone(self.c.run_selected())
        self.assertEqual(self.events[-2:], [("selection", room, None, None),
                                           ("noop", room, None, None)])
        self.assertEqual(self.d.status()["peak_outstanding"], 0)
        self.assertFalse(self.clients or self.results or self.d.last_failure)

    async def test_invalid_input(self):
        self.start()
        for step in (0, 2, True, -1.0):
            self.assertRaises(ValueError, self.c.volume, step)
        self.assertRaises(ValueError, self.c.scroll, .5)
        self.assertRaises(ValueError, self.c.select, "absent")
        for gesture in ("hold", "release"):
            self.assertRaises(TypeError, self.c.activate, "nav-up", gesture)
        self.assertRaises(ValueError, self.c.activate, "nav-up-hold")
        self.assertEqual(self.d.status()["peak_outstanding"], 0)

    async def test_full_and_global_cancel(self):
        self.actions["home"]["command"]["path"] = "/block"
        self.start(2)
        self.c.activate("home")
        await asyncio.wait_for(self.blocked.wait(), 1)
        self.c.activate("back")
        self.assertRaises(OverflowError, self.c.volume, 1)
        self.assertEqual(self.events[-1][0], "full")
        self.c.select("room-3")
        self.assertIsNone(self.c.activate("home"))
        self.local()
        self.d.cancel()
        self.local()
        await self.finish()
        self.local()
        self.assertEqual([r.outcome for _, r in self.results], [Outcome.UNCERTAIN])
        self.assertEqual(len(self.requests), 1)
        self.c.activate(MUTE)
        await self.finish()
        await self.wire(b"MUON")

    async def test_blocked_peer_and_independent_room(self):
        port = await self.listen(self.web)
        self.data["rooms"]["room-2"]["devices"]["device-3"] = dict(
            type="generic-http", endpoint=f"{HOST}:{port}")
        self.actions["home"]["command"]["path"] = "/block"
        self.start()
        original = self.d.room
        ticket = self.c.activate("home")
        await asyncio.wait_for(self.blocked.wait(), 1)
        self.assertFalse(self.results)
        self.local()
        other = self.c.select("room-2")
        self.c.activate("back")
        op, result, _ = await asyncio.wait_for(self.completed.get(), 1)
        self.assertIs(op.room, other)
        self.assertIs(result.outcome, Outcome.ACCEPTED)
        self.release.set()
        await self.finish()
        op, result = self.results[-1]
        self.assertIs(op.ticket, ticket)
        self.assertIs(op.room, original)
        self.assertIs(result.outcome, Outcome.ACCEPTED)

    async def test_failure_drop_and_unsupported(self):
        self.actions["home"]["command"]["path"] = "/reject"
        self.actions["back"]["command"]["path"] = "/drop"
        # Exercise the unsupported path with LG now that Roku executes.
        self.data["rooms"]["room-2"]["actions"]["home"] = dict(
            target="device-1", command=dict(kind="pointer", button="HOME"))
        self.start()
        for name in ("home", "back", MUTE):
            self.c.activate(name)
            await self.finish()
            self.local()
        await self.wire(b"MUON")
        self.c.select("room-2")
        self.c.activate("home")
        await self.finish()
        self.assertIsInstance(self.results[-1][1].error, NotImplementedError)
        self.assertEqual([r.outcome for _, r in self.results],
                         [Outcome.FAILED, Outcome.UNCERTAIN, Outcome.ACCEPTED, Outcome.FAILED])
        self.assertEqual([h.split()[1] for _, h in self.requests], [b"/reject", b"/drop"])

    async def test_injected_connection_and_retirement_gates(self):
        connect = asyncio.get_running_loop().create_connection
        close = httpcore.AsyncHTTPConnection.aclose
        connecting = asyncio.Event()
        proceed = asyncio.Event()

        async def gated_connect(*args, **kwargs):
            connecting.set()
            await proceed.wait()
            return await connect(*args, **kwargs)

        async def gated_close(connection):
            await self.release.wait()
            await close(connection)

        self.actions["home"]["command"]["path"] = "/drop"
        self.start()
        with patch.object(asyncio.get_running_loop(), "create_connection", gated_connect), \
                patch.object(httpcore.AsyncHTTPConnection, "aclose", gated_close):
            try:
                self.c.activate("home")
                await asyncio.wait_for(connecting.wait(), 1)
                self.local()
                proceed.set()
                await self.finish()
                self.assertIsNotNone(self.d.last_cleanup_error)
                self.c.activate(MUTE)
                await asyncio.sleep(0)  # Give the scheduled dispatch one turn.
                self.assertEqual(self.d.status()["pending"], 1)
                self.local()
            finally:
                self.release.set()
            await self.finish()
        await self.wire(b"MUON")

    async def test_power_wake(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as peer:
            peer.bind((HOST, 0))
            peer.setblocking(False)
            wake = dict(kind="wake-on-lan", mac="02:03:04:05:06:07",
                        broadcast=HOST, port=peer.getsockname()[1])
            self.actions["power-toggle"] = dict(target="device-1", on_command=wake, off_command=wake)
            self.start()
            self.c.activate("power-toggle")
            await self.finish()
            packet = await asyncio.wait_for(asyncio.get_running_loop().sock_recv(peer, 200), 1)
            self.assertEqual(packet, b"\xff" * 6 + bytes(range(2, 8)) * 16)
