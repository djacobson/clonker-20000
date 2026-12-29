"""Published v5 Picture Cycle through the real queue, router and loopback peers."""

import asyncio
from contextlib import AsyncExitStack
import unittest
from unittest.mock import patch

from clonker.actions import Dispatcher, Outcome
from clonker.device_config import prepare
from clonker.device_router import DeviceRouter
from clonker.devices import lg_webos as lg
from . import qualify_036 as mixed
from .qualify_033 import recipe
from .qualify_046 import until
from .simulated_lg import KEY, POINTER
from .test_registration import Peer, address, resources
from .test_tls_identity import Certificates

LAUNCH = "ssap://system.launcher/launch"
QUICK = {"id": "com.webos.app.quicksettings"}
DEN, SUN = "room-1", "room-2"


class Pictures(Certificates, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.loop = asyncio.get_running_loop()
        self.loop.set_debug(False)
        self.before = resources()
        self.stack = AsyncExitStack()
        self.addAsyncCleanup(self.stack.aclose)
        enter = self.stack.enter_async_context
        self.stack.enter_context(patch.object(lg, "ANCHOR", self.anchor))
        self.den = await enter(Peer().run(self.servers["legacy"]))
        self.sun = await enter(Peer().run(host="127.0.0.2"))
        self.stack.enter_context(patch.dict(lg._POINTER_PORTS, {
            "ws": self.sun.endpoint.port, "wss": self.den.endpoint.port}))
        self.raw = recipe()
        for room, peer in ((DEN, self.den), (SUN, self.sun)):
            self.raw["rooms"][room]["devices"]["device-1"].update(
                endpoint=address(peer), client_key=KEY)
        self.results = []
        self.starts = []
        self.costs = []

    async def asyncTearDown(self):
        await self.stack.aclose()
        await until(lambda: resources() == self.before)
        print("restored", self.before[0], len(self.before[1]), len(self.before[2]))

    def start(self, **options):
        config = prepare(self.raw)
        router = DeviceRouter(config, lg_loopback=True, **options)
        execute = router.execute
        clock = self.loop.time
        original = lg._Session._prepare

        async def measured(session, deadline):
            start = clock()
            child = await original(session, deadline)
            self.costs.append(round(1000 * (clock() - start), 3))
            return child

        async def timed(op):
            self.starts.append(clock())
            result = await execute(op)
            self.results.append((clock(), result.outcome))
            return result

        self.stack.enter_context(patch.object(lg._Session, "_prepare", measured))
        router.execute = timed
        self.d = Dispatcher(config, router)
        router.wake = self.d.wake
        self.stack.push_async_callback(router.close)
        self.stack.push_async_callback(self.d.close)
        return router

    def cycle(self, room=DEN):
        self.d.select(room)
        action = self.d.scroll()
        self.assertEqual(action.name, "Picture Cycle")
        self.d.submit(action.id)
        self.d.select(SUN if room == DEN else DEN)
        return [step.wait_after_ms for step in action.steps]

    async def launch(self):
        rid = await asyncio.wait_for(self.den.requests.get(), 3)
        self.assertEqual(self.den.messages[-1], dict(
            id=rid, type="request", uri=LAUNCH, payload=QUICK))
        return rid

    async def drain(self, outcome=Outcome.ACCEPTED):
        await asyncio.wait_for(self.d.join(), 8)
        self.assertEqual(self.results[-1][1], outcome)
        self.assertIsNone(self.d.last_cleanup_error)

    async def repeat(self, room, peer, names, waits):
        self.start()
        for _ in range(2):
            self.starts.clear()
            self.results.clear()
            self.assertEqual(self.cycle(room), waits)
            if room == DEN:
                rid = await self.launch()
                await asyncio.sleep(.05)
                self.assertFalse(self.results)
                await peer.reply(rid, returnValue=True)
            await self.drain()
            self.assertEqual(len(self.results), len(waits))
            for index, (finished, outcome) in enumerate(self.results):
                self.assertEqual(outcome, Outcome.ACCEPTED)
                if index + 1 < len(waits):
                    self.assertGreaterEqual(self.starts[index+1], finished + waits[index]/1000)
            for name in names.split():
                self.assertEqual(await asyncio.wait_for(peer.buttons.get(), 1),
                                 f"type:button\nname:{name}\n\n")
            self.assertTrue(peer.buttons.empty())
            self.assertEqual(peer.registrations, 1)
            self.assertEqual(peer.targets, ["/", peer.target])
        self.assertEqual(peer.uris, [POINTER] if room == SUN else [LAUNCH, POINTER, LAUNCH])
        self.assertEqual((self.den if room == SUN else self.sun).registrations, 0)
        print(peer.endpoint.scheme, "preparation ms", self.costs)

    async def test_g1(self):
        await self.repeat(SUN, self.sun, "MENU RIGHT ENTER RIGHT MENU", [500, 250, 250, 500, 0])

    async def test_c6h(self):
        await self.repeat(DEN, self.den, "DOWN DOWN ENTER RIGHT BACK BACK",
                          [750, 250, 250, 500, 750, 250, 0])

    async def test_rejection(self):
        self.start()
        self.cycle()
        await self.den.reply(await self.launch(), returnValue=False)
        await self.drain(Outcome.FAILED)
        self.assertEqual(self.den.uris, [LAUNCH])
        self.assertTrue(self.den.buttons.empty())

    async def test_cancel_before_button(self):
        self.sun.decision = "manual"
        self.start()
        self.cycle(SUN)
        await asyncio.wait_for(self.sun.discoveries.get(), 3)
        self.d.cancel()
        await self.drain(Outcome.CANCELLED)
        self.assertTrue(self.sun.buttons.empty())
        self.assertEqual(self.sun.targets, ["/"])

    async def test_cancel_after_launch(self):
        self.start()
        self.cycle()
        rid = await self.launch()
        self.d.cancel()
        await self.drain(Outcome.UNCERTAIN)
        self.d.submit("volume-up", room_id=DEN)
        next_id = await asyncio.wait_for(self.den.requests.get(), 3)
        await self.den.reply(rid)
        await self.den.reply(next_id)
        await self.drain()
        self.assertEqual(self.den.uris, [LAUNCH, "ssap://audio/volumeUp"])
        self.assertNotIn("payload", self.den.messages[-1])

    async def test_alias_and_gate(self):
        with self.assertRaises(ValueError):
            DeviceRouter(prepare(recipe()), lg_loopback=True)
        device = self.raw["rooms"][SUN]["devices"]["device-1"]
        device.update(endpoint=address(self.den), client_key="different")
        with self.assertRaises(ValueError):
            DeviceRouter(prepare(self.raw), lg_loopback=True)
        device.update(client_key=KEY)
        self.start()
        self.d.submit("mute-toggle", room_id=DEN)
        self.d.submit("home", room_id=SUN)
        rid = await asyncio.wait_for(self.den.requests.get(), 3)
        self.assertEqual(self.den.messages[-1]["payload"], {"mute": True})
        await self.den.reply(rid)
        await self.drain()
        self.assertEqual(self.den.uris, ["ssap://audio/setMute", POINTER])
        self.assertEqual(self.den.registrations, 1)

    async def test_parent_loss(self):
        self.start()
        self.cycle()
        await self.launch()
        await self.den.parent.close(1011)
        await self.drain(Outcome.UNCERTAIN)
        self.d.submit("back", room_id=DEN)
        await self.drain()
        self.assertEqual(self.den.registrations, 2)
        self.assertEqual(self.den.uris, [LAUNCH, POINTER])
        self.assertEqual(await asyncio.wait_for(self.den.buttons.get(), 1),
                         "type:button\nname:BACK\n\n")

    async def test_timeout(self):
        self.start()
        with patch.object(lg, "SETUP", .5):
            self.cycle()
            await self.launch()
            await self.drain(Outcome.UNCERTAIN)
        self.assertEqual(self.den.uris, [LAUNCH])

    async def test_nested_payload(self):
        payload = {"values": [None, True, {"mode": "cinema", "gain": 1.5}]}
        self.raw["rooms"][DEN]["actions"]["volume-down"]["command"]["payload"] = payload
        self.start()
        self.d.submit("volume-down")
        rid = await asyncio.wait_for(self.den.requests.get(), 3)
        self.assertEqual(self.den.messages[-1]["payload"], payload)
        await self.den.reply(rid)
        await self.drain()

    async def test_mixed(self):
        # Reuse the dispatcher qualification peers and their cleanup.
        self.commands = asyncio.Queue()
        self.requests = []
        async def listen(handler):
            async def serve(reader, writer):
                try:
                    await handler(self, reader, writer)
                except (asyncio.IncompleteReadError, ConnectionError):
                    pass
                finally:
                    writer.close()
                    await writer.wait_closed()
            server = await asyncio.start_server(serve, "127.0.0.1", 0)
            await self.stack.enter_async_context(server)
            return server.sockets[0].getsockname()[1]

        tcp = await listen(mixed.Loopback.denon)
        http = await listen(mixed.Loopback.web)
        room = self.raw["rooms"][SUN]
        for number, kind, action, method, path in (
                (2, "denon", "volume-up", "GET", mixed.DIRECT + "MVUP"),
                (3, "roku", "home", "POST", "/keypress/Home")):
            target = f"device-{number}"
            room["devices"][target].update(type=kind, endpoint=f"127.0.0.1:{http if number == 3 else tcp}")
            room["actions"][action] = dict(target=target, command=dict(
                kind="http", method=method, path=path))
        self.start(denon_port=tcp)
        self.cycle()
        rid = await self.launch()
        for count in (1, 2):
            if count == 2:
                await self.den.reply(rid)
                await until(lambda: len(self.results) == 3)
            self.d.submit("volume-up")
            self.d.submit("home")
            self.assertEqual((await asyncio.wait_for(self.commands.get(), 2))[1], b"MVUP\r")
            await until(lambda: len(self.requests) == count)
            self.assertIn(b"/keypress/Home ", self.requests[-1][1])
            await until(lambda: len(self.results) == count*3-1)
            self.assertEqual(self.den.uris, [LAUNCH])
        self.d.cancel()
        await self.drain()
        self.assertTrue(all(outcome == Outcome.ACCEPTED for _, outcome in self.results))

    async def test_cancel_during_button(self):
        from clonker.net.websocket import Channel

        original = Channel.send

        async def blocked(channel, message, deadline):
            await original(channel, message, deadline)
            if message.startswith("type:button"):
                await asyncio.Future()  # Peer sees the frame before send returns.

        self.start()
        with patch.object(Channel, "send", blocked):
            self.cycle(SUN)
            self.assertEqual(await asyncio.wait_for(self.sun.buttons.get(), 3),
                             "type:button\nname:MENU\n\n")
            self.d.cancel()
            await self.drain(Outcome.UNCERTAIN)
        self.d.submit("home", room_id=SUN)
        await self.drain()
        self.assertEqual(await asyncio.wait_for(self.sun.buttons.get(), 2),
                         "type:button\nname:HOME\n\n")
        self.assertEqual(self.sun.uris, [POINTER, POINTER])
        self.assertEqual(self.sun.registrations, 1)

    async def test_default_off(self):
        config = prepare(self.raw)
        router = DeviceRouter(config)
        dispatcher = Dispatcher(config, router)
        self.stack.push_async_callback(router.close)
        self.stack.push_async_callback(dispatcher.close)
        dispatcher.submit("home")
        await asyncio.wait_for(dispatcher.join(), 2)
        self.assertIsInstance(dispatcher.last_failure[1].error, NotImplementedError)
        self.assertFalse(self.den.targets)

    async def test_catalog(self):
        room = self.raw["rooms"][SUN]
        # Exercise the off command without sending a Wake-on-LAN datagram.
        off = room["actions"]["power-toggle"]["off_command"]
        room["actions"]["play-pause"]["command"] = off
        self.start()
        for action, uri, payload in (
                ("mute-toggle", "audio/setMute", {"mute": True}),
                ("mute-toggle", "audio/setMute", {"mute": False}),
                ("volume-up", "audio/volumeUp", None),
                ("volume-down", "audio/volumeDown", None),
                ("play-pause", "system/turnOff", None)):
            self.d.submit(action, room_id=SUN)
            rid = await asyncio.wait_for(self.sun.requests.get(), 3)
            expected = dict(type="request", id=rid, uri="ssap://" + uri)
            if payload is not None:
                expected["payload"] = payload
            self.assertEqual(self.sun.messages[-1], expected)
            await self.sun.reply(rid)
            await self.drain()
        for action, button in zip(("nav-up", "nav-down", "nav-left", "nav-right",
                                   "select", "home", "back"),
                                  "UP DOWN LEFT RIGHT ENTER HOME BACK".split(), strict=True):
            self.d.submit(action, room_id=SUN)
            await self.drain()
            self.assertEqual(await asyncio.wait_for(self.sun.buttons.get(), 1),
                             f"type:button\nname:{button}\n\n")
