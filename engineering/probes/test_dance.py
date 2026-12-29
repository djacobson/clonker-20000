"""Exercise the owner procedure on disposable peers with compressed waits."""

import asyncio
from functools import partial
import io
from unittest.mock import patch

from . import dance, test_lg_application as app
from .qualify_049 import RemoteFixture
from .test_registration import Certificates


class Dance(Certificates, RemoteFixture):
    asyncSetUp = app.Application.asyncSetUp
    asyncTearDown = RemoteFixture.asyncTearDown
    device = app.Application.device
    restored = app.Application.restored

    def prepare(self):
        self.path.write_text(dance.config_json.to_json(self.data))
        candidate = dance.main._candidate(self.path.read_bytes())
        plans = {name: dance.plan(candidate.config, peer.endpoint)
                 for name, peer in (("sunroom", self.sun), ("den", self.den))}
        return candidate, plans

    async def test_mixed(self):
        for room in (app.SUN, app.DEN):
            for step in self.rooms[room]["custom_actions"][0]["steps"][:-1]:
                step["wait_after_ms"] = 10
        candidate, plans = self.prepare()
        self.enterContext(patch.object(dance, "PORT", self.number))
        self.enterContext(patch.object(dance, "URL", self.url))
        self.enterContext(patch.object(dance, "pause"))
        self.enterContext(patch.object(dance, "Receiver", partial(dance.Receiver, port=self.tcp_port)))
        player = dance.roku.Roku
        self.enterContext(patch.object(dance.roku, "Roku",
            lambda ep, *args: player((ep[0], self.port), *args)))
        prompts = self.enterContext(patch.object(dance, "confirm"))

        async def reply():
            while True:
                await self.den.reply(await self.den.requests.get(), returnValue=True)

        task = asyncio.create_task(reply())
        try:
            await dance.run(self.path, candidate, plans, ("127.0.0.1",)*2, io.StringIO())
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.assertEqual(prompts.await_count, 17)
        self.assertEqual(self.commands.qsize(), 8)
        while not self.commands.empty():
            self.assertEqual(self.commands.get_nowait()[1], b"MV?\r")
        self.assertEqual(self.paths(), [b"GET /query/active-app"] * 40)
        for peer, count in ((self.sun, 20), (self.den, 24)):
            self.assertEqual(peer.buttons.qsize(), count)
            self.assertEqual(peer.targets, ["/", peer.target])

    async def test_refusal(self):
        candidate, plans = self.prepare()
        with patch.object(dance, "confirm", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                await dance.run(self.path, candidate, {"den": plans["den"]}, None, io.StringIO())
        self.assertFalse(self.den.targets)

    async def test_unsafe(self):
        action = self.rooms[app.DEN]["custom_actions"][0]
        action["id"] = "home"
        with self.assertRaises(RuntimeError):
            self.prepare()
        action["id"] = "safe-id"
        action["steps"][0]["command"] = dict(kind="pointer", button="POWER")
        with self.assertRaises(RuntimeError):
            self.prepare()

    async def test_uncertain_screen(self):
        candidate, plans = self.prepare()
        with patch.object(dance, "confirm", side_effect=[None, PermissionError]):
            with self.assertRaises(PermissionError):
                await dance.run(self.path, candidate, {"sunroom": plans["sunroom"]},
                                None, io.StringIO())
        self.assertEqual(self.sun.buttons.qsize(), 5)
        self.assertFalse(self.den.targets)
