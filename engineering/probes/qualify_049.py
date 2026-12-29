"""CONFIG action admission through real application owners and local peers."""

import asyncio
from functools import partial
from unittest.mock import patch

from clonker import main
from clonker.controls import Controls
from engineering.probes.qualify_036 import CUSTOM, MUTE
from engineering.probes.qualify_048 import SiteFixture, until, web

HEADER = "X-Clonker-Revision"
PATH = "/api/action?room=room-1&action=home"


class RemoteFixture(SiteFixture):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.enterContext(patch.object(main, "DeviceRouter",
                                       partial(main.DeviceRouter, denon_port=self.tcp_port)))
        self.room["devices"]["device-3"]["type"] = "roku"
        for name in ("volume-up", "volume-down"):
            self.data["rooms"]["room-2"]["actions"][name] = self.actions[name]
        for room in list(self.data["rooms"].values())[:2]:
            room["devices"]["device-2"]["endpoint"] = f"127.0.0.1:{self.tcp_port}"

    async def action(self, name="home", room="room-1", code=200):
        return await self.call(f"/api/action?room={room}&action={name}", code, post=True,
                               headers={"Origin": self.url, HEADER: self.form["revision"]})

    def paths(self):
        return [head.split(b" HTTP")[0] for _, head in self.requests]


class Remote(RemoteFixture):
    async def test_envelope(self):
        await self.start()
        revision = self.form["revision"]
        headers = {"Origin": self.url, HEADER: revision}
        for query in ("", "?room=room-1", "?action=home", "?room=&action=",
                      "?room=room-1&room=room-1&action=home",
                      "?room=room-1&action=home&action=home",
                      "?room=room-1&action=home&revision=" + revision):
            await self.call("/api/action" + query, 400, post=True, headers=headers)
        for values in ([], ["123"], ["ZZZZZZZZ"], [revision, revision]):
            await self.call(PATH, 400, post=True, headers=[
                ("Origin", self.url), *((HEADER, v) for v in values)])
        await self.call(PATH, 413, post=True, headers=headers, data=b"x")
        for extra in ({"Origin": "null"}, {"Host": "other.test"}):
            await self.call(PATH, 403, post=True, headers=headers | extra)
        with patch.object(self.r.admin, "network", web.IPv4Network("10.0.0.0/8")):
            await self.call(PATH, 403, post=True, headers=headers)
        await self.action(room="room-4", code=400)
        await self.action("invalid", code=400)
        self.assertEqual(self.graph.dispatcher.status()["peak_outstanding"], 0)

    async def test_blank_incomplete_and_disabled(self):
        self.room["devices"]["device-3"]["endpoint"] = ""
        self.actions["back"] = dict(target="device-1", command=dict(kind="pointer", button="BACK"))
        self.actions[MUTE]["on_command"]["path"] = ""
        await self.start()
        d = self.graph.dispatcher
        d._feedback = lambda op, result: self.results.append(result)
        await self.action(CUSTOM, code=400)
        blank = await self.action(room="room-3")
        self.assertEqual((blank["status"], blank["configured"]), ("noop", False))
        toggle = await self.action(MUTE)
        self.assertEqual((toggle["status"], toggle["configured"]), ("noop", True))
        self.assertIn("unconfirmed", (await self.action("back"))["message"])
        await d.join()
        self.assertEqual(str(self.results[0].error), "Invalid LG endpoint")
        self.assertFalse(self.requests)
        self.assertTrue(self.commands.empty())

    async def test_shared_prediction_and_sessions(self):
        await self.start()
        d = self.graph.dispatcher
        await self.action(MUTE)
        self.r.control(Controls.activate, MUTE)
        await self.action(MUTE)
        self.r.control(Controls.activate, "volume-down")
        await self.action(MUTE)
        await self.action("volume-up", "room-2")
        peers = [await self.wire(c) for c in
                 (b"MUON", b"MUOFF", b"MUON", b"MVDOWN", b"MUON", b"MVUP")]
        self.assertEqual(len(set(peers)), 1)
        for name in ("nav-up", "play-pause", CUSTOM):
            self.assertEqual((await self.action(name))["status"], "queued")
        await asyncio.wait_for(d.join(), 3)
        self.assertIs(await self.wire(b"MSQUICK1"), peers[0])
        self.assertEqual(self.paths(), [b"POST /keypress/Up", b"POST /keypress/Play",
                                        b"POST /keypress/Home"])
        self.assertEqual(len({w for w, _ in self.requests}), 1)

    async def test_recipe_ownership_and_run(self):
        self.steps[0]["command"]["path"] = "/block"
        await self.start()
        d = self.graph.dispatcher
        d._feedback = lambda op, result: self.results.append(op)
        physical = d.select("room-2")
        initial = self.r.identity
        visit = self.r.admin
        result = await self.action(CUSTOM)
        self.assertEqual((result["room"], result["queue_depth"]), ("room-1", 1))
        await asyncio.wait_for(self.blocked.wait(), 1)
        await self.action("back", "room-2")
        self.r.control(Controls.activate, "volume-down")
        await self.wire(b"MVDOWN")
        self.assertEqual(self.paths(), [b"POST /block"])
        await self.mode(main.RUN)
        self.release.set()
        await asyncio.wait_for(d.join(), 3)
        await self.wire(b"MSQUICK1")
        self.assertEqual(self.paths(), [b"POST /block", b"POST /keypress/Back"])
        recipe = [op for op in self.results if op.action_id == CUSTOM]
        self.assertEqual([op.step for op in recipe], [0, 1])
        self.assertTrue(all(op.room is self.graph.candidate.config.rooms["room-1"] for op in recipe))
        await self.mode(main.CONFIG)
        self.assertIsNot(visit, self.r.admin)
        self.assertIs(self.r.active, self.graph)
        self.assertIs(d.room, physical)
        self.assertEqual(initial, self.r.identity)
        await self.action("home")
        await d.join()
        self.assertEqual(len({w for w, _ in self.requests}), 1)

    async def test_full_and_shutdown(self):
        self.actions["home"]["command"]["path"] = "/block"
        with patch.object(main, "Dispatcher", partial(main.Dispatcher, capacity=1)):
            await self.start()
        await self.action()
        await asyncio.wait_for(self.blocked.wait(), 1)
        await self.action(MUTE, code=429)
        self.assertEqual((await self.action(room="room-3"))["status"], "noop")
        self.r.shutdown()
        self.assertIsNone(self.r.admin)
        self.assertEqual(await self.finish(), 0)
        self.assertEqual(self.paths(), [b"POST /block"])
        self.assertTrue(self.commands.empty())

    async def test_old_keepalive(self):
        await self.start()
        reader, writer = await self.raw(
            f"GET /api/config HTTP/1.1\r\nHost: {self.host}\r\n\r\n".encode())
        head = await reader.readuntil(b"\r\n\r\n")
        size = int(head.split(b"Content-Length: ")[1].splitlines()[0])
        await reader.readexactly(size)
        writer.write((f"POST {PATH} HTTP/1.1\r\nHost: {self.host}\r\nOrigin: {self.url}\r\n"
                      f"{HEADER}: {self.form['revision']}\r\n").encode())
        await writer.drain()
        await self.mode(main.RUN)
        await self.mode(main.CONFIG)
        self.assertEqual(await asyncio.wait_for(reader.read(), 1), b"")
        self.assertEqual(self.graph.dispatcher.status()["peak_outstanding"], 0)
        await self.action()
        await self.graph.dispatcher.join()
        self.assertEqual(self.paths(), [b"POST /keypress/Home"])

    async def test_run_before_admission(self):
        await self.start()
        site = self.r.admin
        allowed = site.allowed

        def leave(request):
            self.r.request_mode(main.RUN)
            return allowed(request)

        with patch.object(site, "allowed", leave):
            await self.action(code=503)
        await until(lambda: self.r.actual == main.RUN)
        self.assertEqual(self.graph.dispatcher.status()["peak_outstanding"], 0)

    async def test_save_boundaries(self):
        await self.start()
        identity = self.r.identity
        entered, release = self.block("_check_disk")
        saving = asyncio.create_task(self.send())
        await until(entered.is_set)
        await self.action(code=503)
        self.r.control(Controls.activate, MUTE)
        await self.wire(b"MUON")
        release.set()
        self.assertEqual((await saving)["status"], "unchanged")
        self.assertEqual(identity, self.r.identity)
        await self.action(MUTE)
        await self.wire(b"MUOFF")
        self.room["name"] = "Changed"
        entered, release = self.block()
        saving = asyncio.create_task(self.send())
        await until(entered.is_set)
        await self.action(code=503)
        release.set()
        result = await saving
        await self.action(code=409)
        self.assertEqual(self.r.identity, identity._replace(
            active_revision=result["revision"], activation_sequence=identity.activation_sequence + 1))
        self.form["revision"] = (await self.call())["revision"]
        self.assertEqual((await self.action())["room_name"], "Changed")
        await self.r.active.dispatcher.join()
        self.assertEqual(self.paths(), [b"POST /keypress/Home"])
