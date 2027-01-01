"""Full application with disposable files, real CONFIG HTTP and loopback equipment."""

import asyncio
import gc
from unittest.mock import patch

from engineering.probes.catalog_capture import capture
from clonker import main
from clonker.actions import Outcome
from clonker.controls import Controls
from clonker.devices import lg_webos as lg
from clonker.net.websocket import Channel
from clonker.system import diagnostics, diagnostic_catalog as events
from .qualify_033 import recipe
from .qualify_036 import DIRECT
from .qualify_046 import until
from .qualify_049 import RemoteFixture
from .qualify_053 import ticker
from .qualify_054 import Monitor
from .test_picture import DEN, SUN, LAUNCH
from .test_registration import Certificates, KEY, Peer, address, resources


class Application(Certificates, RemoteFixture):
    asyncTearDown = RemoteFixture.asyncTearDown

    async def asyncSetUp(self):
        self.loop = asyncio.get_running_loop()
        self.loop.set_debug(False)
        self.before = resources()
        self.addAsyncCleanup(self.restored)
        await RemoteFixture.asyncSetUp(self)
        self.enterContext(patch.object(lg, "ANCHOR", self.anchor))
        self.den = await self.enterAsyncContext(Peer().run(self.servers["legacy"]))
        self.sun = await self.enterAsyncContext(Peer().run(host="127.0.0.2"))
        self.enterContext(patch.dict(lg._POINTER_PORTS, {
            "ws": self.sun.endpoint.port, "wss": self.den.endpoint.port}))
        self.data = recipe()
        self.rooms = self.data["rooms"]
        for room, peer in ((DEN, self.den), (SUN, self.sun)):
            self.device(room).update(endpoint=address(peer), client_key=KEY)

    async def restored(self):
        await until(lambda: resources() == self.before)
        print("restored", self.before[0], len(self.before[1]), len(self.before[2]))

    def device(self, room):
        return self.rooms[room]["devices"]["device-1"]

    async def button(self, peer, name="HOME"):
        self.assertEqual(await asyncio.wait_for(peer.buttons.get(), 3),
                         f"type:button\nname:{name}\n\n")

    async def pair(self, peer):
        visit = self.r.admin
        response = await self.call("/api/pair/begin", post=True, json=dict(
            type="lg-webos", endpoint=address(peer), revision=self.form["revision"]))
        self.token = dict(session=response["session"])
        return visit.pair

    async def drain(self):
        await asyncio.wait_for(self.r.active.dispatcher.join(), 5)

    async def test_cycles(self):
        await self.start()
        samples = {"gap": [], "late": []}
        stage = {}
        observer = Monitor(light=False)
        gc.callbacks.append(observer.collection)
        clock = asyncio.create_task(ticker(samples, stage, observer))
        try:
            for remote in (False, True):
                stage.update(mode=main.CONFIG if remote else main.RUN, room=None)
                await self.mode(stage["mode"])
                for room in (SUN, DEN):
                    stage["room"] = room
                    if remote:
                        await self.action(self.rooms[room]["custom_actions"][0]["id"], room)
                    else:
                        self.r.control(Controls.select, room)
                        self.r.control(Controls.run_selected)
                        self.r.control(Controls.select, DEN if room == SUN else SUN)
                    if room == DEN:
                        rid = await asyncio.wait_for(self.den.requests.get(), 3)
                        self.assertEqual(self.den.uris[-1], LAUNCH)
                        await self.den.reply(rid, returnValue=True)
                        for name in "DOWN DOWN ENTER RIGHT BACK BACK".split():
                            await self.button(self.den, name)
                    else:
                        for name in "MENU RIGHT ENTER RIGHT MENU".split():
                            await self.button(self.sun, name)
                    await self.drain()
                if remote:
                    self.assertEqual((await self.send())["status"], "unchanged")
                    self.assertIs(self.r.active, self.graph)
                    await self.action(room=SUN)
                    await self.button(self.sun)
            for peer in (self.sun, self.den):
                self.assertEqual(peer.targets, ["/", peer.target])
                self.assertTrue(peer.buttons.empty())
            self.assertIsNone(self.graph.dispatcher.last_failure)
            self.assertEqual(await self.finish(), 0)
        finally:
            gc.callbacks.remove(observer.collection)
            clock.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await clock
        print("application 20ms ticks", len(samples["gap"]),
              "max gap ms", round(max(samples["gap"]) * 1000, 3),
              "max late ms", round(max(samples["late"]) * 1000, 3),
              "over 100ms", sum(gap > .1 for gap in samples["gap"]))

    async def test_pairing_pending_recipe_and_independent_traffic(self):
        room = self.rooms[SUN]
        for number, kind, action, method, path, port in (
                (2, "denon", "volume-up", "GET", DIRECT + "MVUP", self.tcp_port),
                (3, "roku", "back", "POST", "/keypress/Home", self.port)):
            target = f"device-{number}"
            room["devices"][target].update(type=kind, endpoint=f"127.0.0.1:{port}")
            room["actions"][action] = dict(target=target, command=dict(
                kind="http", method=method, path=path))
        await self.start()
        await self.action(room["custom_actions"][0]["id"], SUN)
        await self.button(self.sun, "MENU")
        former = self.sun.parent
        self.sun.decision = "timeout"
        pair = await self.pair(self.sun)
        await until(lambda: pair.deadline)
        self.assertEqual(former.close_code, 1000)
        await self.action(room=SUN, code=503)
        self.r.control(Controls.select, SUN)
        with self.assertRaises(RuntimeError):
            self.r.control(Controls.run_selected)
        await self.action(room=DEN)
        await self.action("volume-up", SUN)
        await self.action("back", SUN)
        await self.button(self.den)
        await self.drain()
        self.assertEqual(self.commands.get_nowait()[1], b"MVUP\r")
        self.assertIn(b"/keypress/Home ", self.requests[-1][1])
        await self.call("/api/pair/cancel", post=True, json=self.token)
        self.sun.decision = "approve"
        await self.action(room=SUN)
        await self.button(self.sun)
        await self.drain()
        self.assertTrue(self.sun.buttons.empty())

    async def test_alias_take_then_save(self):
        self.device(SUN)["endpoint"] = "127.0.0.2"
        self.device(DEN).update(endpoint=address(self.sun), client_key=KEY)
        await self.start()
        self.assertEqual(len(self.graph.router._lg), 1)
        await self.action(room=DEN)
        await self.button(self.sun)
        pair = await self.pair(self.sun)
        await until(pair.task.done)
        self.assertTrue(pair.key)
        await self.action(room=DEN, code=503)
        await self.action(room=SUN, code=503)
        await self.call("/api/pair/take", post=True, json=self.token)
        for room in (DEN, SUN):
            self.device(room)["client_key"] = "draft"
        await self.action(room=DEN)
        await self.button(self.sun)
        self.assertEqual((await self.send())["status"], "saved")
        self.assertIsNot(self.graph, self.r.active)
        self.assertFalse(self.sun.registered)
        self.assertEqual(self.sun.registrations, 3)
        self.r.active.dispatcher.submit("home", room_id=SUN)
        await self.drain()
        self.assertEqual(self.sun.registrations, 4)
        self.assertIs(self.r.active.dispatcher.last_failure[1].outcome, Outcome.FAILED)
        self.assertTrue(self.sun.buttons.empty())

    async def test_invalid_aliases(self):
        await self.start()
        for endpoint, key in ((address(self.den), ""), (address(self.den), "different"),
                              ("127.0.0.1", KEY), ("127.0.0.1:1234", KEY),
                              ("127.000.0.1", KEY)):
            self.device(SUN).update(endpoint=endpoint, client_key=key)
            result = await self.send()
            self.form["revision"] = result["revision"]
            await self.action(room=DEN)
            await self.drain()
            self.assertIs(self.r.active.dispatcher.last_failure[1].outcome, Outcome.FAILED)
        self.assertFalse(self.den.targets)
        self.device(SUN).update(endpoint=address(self.sun), client_key=" ")
        self.form["revision"] = (await self.send())["revision"]
        await self.action(room=DEN)
        await self.button(self.den)
        self.assertFalse(self.sun.targets)

    async def test_idle_loss(self):
        ring = diagnostics.FlightRecorder()
        self.enterContext(patch.object(diagnostics, "recorder", ring))
        await self.start()
        await self.action(room=SUN)
        await self.button(self.sun)
        await self.sun.parent.close(1011)
        owner = self.graph.router._lg[lg.destination(address(self.sun))]
        await until(lambda: not owner._session.active)
        self.assertEqual(self.sun.registrations, 1)
        await self.action(room=SUN)
        await self.button(self.sun)
        self.assertEqual(self.sun.registrations, 2)
        opened = [r.args for r in ring.snapshot() if r.number == events.WS_OPEN.number]
        self.assertEqual(len(opened), 4)
        self.assertIsNotNone(opened[0][0])
        self.assertEqual(opened[0][:2], opened[1][:2])
        self.assertNotEqual(opened[0][0], opened[2][0])
        self.assertTrue(any(r.number == events.WS_FAILED.number and r.args[:2] == (None, None)
                            and r.args[2] == opened[0][2] and r.args[6] == 1011
                            for r in ring.snapshot()))
        self.assertEqual(ring.rejected, 0)

    async def test_failed_save_then_delayed_replacement(self):
        await self.start()
        await self.action(room=SUN)
        await self.button(self.sun)
        self.rooms[DEN]["name"] = "Changed"
        for phase in ("backup", "primary"):
            original = main.replace_bytes
            def fail(path, *args):
                if (path == self.path) == (phase == "primary"):
                    raise main.WriteFailure(path, "write", False)
                original(path, *args)
            with patch.object(main, "replace_bytes", fail):
                self.assertEqual((await self.send(500))["status"], "failed")
            self.assertIs(self.graph, self.r.active)
            self.assertTrue(self.sun.registered)
        await self.action(self.rooms[SUN]["custom_actions"][0]["id"], SUN)
        await self.button(self.sun, "MENU")
        self.assertEqual((await self.send())["status"], "saved")
        self.assertFalse(self.sun.registered)
        self.assertTrue(self.sun.buttons.empty())
        self.assertEqual(self.sun.registrations, 1)

    async def test_unresolved_replacement(self):
        await self.start()
        for room, peer in ((DEN, self.den), (SUN, self.sun)):
            await self.action(room=room)
            await self.button(peer)
        owner = self.graph.router._lg[lg.destination(address(self.den))]
        owner.adapter._unresolved["reader"] = object()
        self.rooms[DEN]["name"] = "Saved only"
        result = await self.r.save(self.r.admin, self.form["revision"],
                                   main.config_json.to_json(self.data).encode())
        self.assertEqual((result.status, result.phase), ("inactive", "retirement"))
        self.assertIn(b"Saved only", self.path.read_bytes())
        self.assertEqual(await self.finish(), main.EXIT_INSPECT)
        self.assertFalse(self.sun.registered)
        self.assertEqual(self.den.registrations, 1)
        self.assertEqual(self.r.activation_sequence, 1)

    async def test_persisted_publication_failure(self):
        await self.start()
        await self.action(room=DEN)
        await self.button(self.den)
        self.rooms[DEN]["name"] = "Changed"
        with patch.object(self.r, "_publish", side_effect=RuntimeError):
            result = await self.r.save(self.r.admin, self.form["revision"],
                                       main.config_json.to_json(self.data).encode())
        self.assertEqual((result.status, result.phase), ("inactive", "publication"))
        self.assertEqual(await self.finish(), main.EXIT_INSPECT)
        self.assertFalse(self.den.registered)

    async def test_pair_retirement_failure(self):
        await self.start()
        await self.action(room=SUN)
        await self.button(self.sun)
        owner = self.graph.router._lg[lg.destination(address(self.sun))]
        owner.adapter._unresolved["reader"] = object()
        pair = await self.pair(self.sun)
        await until(pair.task.done)
        self.assertEqual(await self.finish(), main.EXIT_INSPECT)
        self.assertEqual(self.sun.registrations, 1)

    async def test_shutdown_pair_and_ssap(self):
        await self.start()
        await self.action("mute-toggle", DEN)
        await asyncio.wait_for(self.den.requests.get(), 3)
        self.sun.decision = "timeout"
        pair = await self.pair(self.sun)
        await until(lambda: pair.deadline)
        self.assertEqual(await self.finish(), 0)
        self.assertTrue(pair.task.done())
        self.assertIs(self.graph.dispatcher.last_failure[1].outcome, Outcome.UNCERTAIN)

    async def test_shutdown_registration_discovery(self):
        self.den.decision = "timeout"
        self.sun.decision = "manual"
        await self.start()
        for room in (DEN, SUN):
            await self.action(room=room)
        await asyncio.wait_for(self.sun.discoveries.get(), 3)
        await until(lambda: self.den.registrations)
        self.assertEqual(await self.finish(), 0)
        self.assertFalse(self.sun.buttons.qsize())

    async def test_shutdown_pointer(self):
        await self.start()
        original = Channel.send
        async def hold(channel, message, deadline):
            await original(channel, message, deadline)
            if message.startswith("type:button"):
                await asyncio.Future()
        with patch.object(Channel, "send", hold):
            await self.action(room=SUN)
            await self.button(self.sun)
            self.assertEqual(await self.finish(), 0)
        self.assertIs(self.graph.dispatcher.last_failure[1].outcome, Outcome.UNCERTAIN)

    async def test_cancel_while_draining_active_target(self):
        await self.start()
        await self.action("mute-toggle", DEN)
        await asyncio.wait_for(self.den.requests.get(), 3)
        owner = self.graph.router._lg[lg.destination(address(self.den))]
        entered, release = asyncio.Event(), asyncio.Event()
        close = owner.close

        async def wait_close():
            entered.set()
            await release.wait()
            await close()

        with patch.object(owner, "close", wait_close):
            pair = await self.pair(self.den)
            try:
                await asyncio.wait_for(entered.wait(), 2)
                self.assertIs(self.graph.dispatcher.last_failure[1].outcome, Outcome.UNCERTAIN)
                pair.cancel()  # expiry while control cleanup owns the host
                await self.action(room=DEN, code=503)
                await self.action(room=SUN)
                await self.button(self.sun)
                self.assertEqual(self.den.registrations, 1)
            finally:
                release.set()
            await until(pair.task.done)
        self.assertEqual(self.den.registrations, 1)
        await self.action(room=DEN)
        await self.button(self.den)

    async def test_pairing_future_step(self):
        room = self.rooms[SUN]
        room["devices"]["device-2"] = self.device(DEN).copy()
        action = room["custom_actions"][0]
        action["steps"][0] = dict(target="device-2", wait_after_ms=1,
                                  command=dict(kind="ssap", uri=LAUNCH))
        await self.start()
        await self.action(action["id"], SUN)
        rid = await asyncio.wait_for(self.den.requests.get(), 3)
        pair = await self.pair(self.sun)
        await until(pair.task.done)
        await self.action(action["id"], SUN, code=503)
        await self.mode(main.RUN)
        await self.den.reply(rid, returnValue=True)
        await self.drain()
        self.assertIsNone(self.graph.dispatcher.last_failure)
        self.assertEqual(self.sun.targets, ["/"])
        self.assertTrue(self.sun.buttons.empty())

    async def test_shutdown_delayed(self):
        await self.start()
        await self.action(self.rooms[SUN]["custom_actions"][0]["id"], SUN)
        await self.button(self.sun, "MENU")
        await until(lambda: self.graph.dispatcher.status()["pending"])
        self.assertEqual(await self.finish(), 0)
        self.assertEqual(self.graph.dispatcher.status()["outstanding"], 0)
        self.assertTrue(self.sun.buttons.empty())

    async def test_feedback_and_unresolved_pair(self):
        await self.start()
        owner = self.graph.router._lg[lg.destination(address(self.sun))]
        with patch.object(owner, "execute", side_effect=RuntimeError(KEY + self.sun.target)):
            with capture() as log:
                await self.action(room=SUN)
                await self.drain()
            message = str(log.output) + str(self.graph.dispatcher.last_failure[1])
            self.assertNotIn(KEY, message)
            self.assertNotIn(self.sun.target, message)
            self.assertIn("room=" + SUN, message)

        async def unresolved(endpoint, waiting, report, *, owner):
            owner._unresolved["parent"] = object()
            raise lg.RegistrationError("Retirement unresolved")

        with patch.object(lg, "pair", unresolved):
            pair = await self.pair(self.sun)
            await until(pair.task.done)
            self.assertEqual(await self.finish(), main.EXIT_INSPECT)
        self.assertFalse(self.sun.targets)
