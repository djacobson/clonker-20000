"""Application qualification with the grouped pipe request and loopback destinations."""

import asyncio
import os
import signal
from unittest.mock import Mock, patch

from clonker import config_json, main
from clonker.controls import gpio
from clonker.controls.encoders import CUSTOM, VOLUME
from clonker.controls.selectors import CONFIG, ROOMS
from .qualify_046 import Listener, until
from .qualify_049 import RemoteFixture
from .test_controls import MS, Request


class PipeFixture(RemoteFixture):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.panel = Mock()
        self.release_panel = Mock()
        self.open_panel = self.enterContext(patch("clonker.display.oled.open_panel",
                                                return_value=(self.panel, self.release_panel)))

    async def boot(self, room=1, held=(), factory=None):
        self.now = MS
        self.enterContext(patch.object(gpio, "clock", lambda: self.now))

        class Pipe(Request):
            def __enter__(pipe):
                super().__enter__()
                if room:
                    pipe.levels[ROOMS[room-1]] = True
                for pin in held:
                    pipe.levels[pin] = True
                return pipe

        self.pipe = Pipe()
        self.r = main.Requests(physical=True, opener=lambda: self.pipe)
        self.input = self.r.physical
        self.graph = await self.launch(factory)
        await until(lambda: self.input.reader)
        self.reader = self.input.reader
        self.form = dict(revision=self.graph.candidate.revision)
        self.events = []
        observer = self.graph.controls._feedback

        def record(*args):
            self.events.append(args)
            observer(*args)

        self.graph.controls._feedback = record
        self.assertIsNone(self.input.room)
        self.tick(50)

    def tick(self, ms=0):
        self.now += ms * MS
        self.assertIsNone(self.reader.turn())

    def edge(self, pin, active, increment=1):
        self.pipe.send(1, self.reader.lines[pin]+increment, pin, active, self.now)
        self.tick()

    def button(self, pin, active):
        self.edge(pin, active)
        self.tick(30)

    def tap(self, pin):
        self.button(pin, True)
        self.button(pin, False)

    def turn(self, pair, sign=1):
        for pin in (pair[::-sign] * 2):
            self.edge(pin, not self.pipe.levels[pin])

    def select(self, number):
        for index, pin in enumerate(ROOMS, 1):
            if self.pipe.levels[pin] != (index == number):
                self.edge(pin, index == number)
        self.tick(50)

class Physical(PipeFixture):
    async def test_held_and_unchanged(self):
        await self.boot(1, (17, 7))
        self.assertEqual(self.input.room, "room-1")
        self.tick(500)
        self.button(17, False)
        self.button(7, False)
        self.assertFalse(self.graph.dispatcher.status()["pending"])
        self.edge(ROOMS[1], True)
        self.assertIsNone(self.input.room)
        self.tap(7)
        self.edge(ROOMS[1], False)
        self.tick(50)
        self.assertEqual(self.input.room, "room-1")
        self.assertFalse(self.requests)
        self.assertFalse(self.input.owners)

    async def test_invalid_missing_and_fidget(self):
        del self.data["rooms"]["room-2"]
        await self.boot(None)
        self.tap(7)
        self.select(2)
        self.tap(7)
        self.assertIsNone(self.input.room)
        self.select(3)
        self.tap(7)
        self.assertEqual(self.input.room, "room-3")
        self.assertEqual(self.events[-1][0], "noop")
        self.assertFalse(self.graph.dispatcher.status()["pending"])

    async def test_fidget_start(self):
        await self.boot(3)
        self.assertEqual(self.graph.controls.status()["room"], "room-3")
        self.tap(17)
        self.assertFalse(self.input.owners)
        self.assertFalse(self.requests)

    async def test_mapping_and_saturation(self):
        await self.boot(2)
        self.assertEqual(self.input.room, "room-2")
        d = self.graph.dispatcher
        with patch.object(d, "submit", wraps=d.submit) as submit:
            for pin in (17, 4, 18, 24, 12, 20, 25, 8, 7, 16, 26, 9):
                self.tap(pin)
            self.turn(VOLUME)
            self.turn(VOLUME, -1)
            self.assertEqual([call.args[0] for call in submit.call_args_list],
                             "nav-up nav-down nav-left nav-right skip-back skip-forward select back home play-pause power-toggle mute-toggle volume-up volume-down".split())
        self.assertFalse(self.input.owners)
        while d.status()["pending"] < 128:
            d.submit("home", delay=60)
        self.turn(VOLUME)
        self.tap(17)
        self.assertFalse(self.graph.controls.status()["pressed"])
        self.assertEqual(d.status()["pending"], 128)
        d.cancel()
        self.assertFalse(d.status()["pending"])

    async def test_selection_and_loss(self):
        await self.boot()
        d = self.graph.dispatcher
        first = d.scroll()
        self.turn(CUSTOM)
        self.assertIsNot(first, d.scroll())
        self.turn(CUSTOM, -1)
        self.assertIs(first, d.scroll())
        self.assertFalse(d.status()["pending"])
        self.assertFalse(self.requests)
        self.button(17, True)
        self.edge(17, True, 2)
        self.assertIsNone(self.input.room)
        self.assertFalse(self.input.owners)
        self.tick(50)
        self.button(17, False)
        self.tap(27)
        self.assertEqual(d.status()["pending"], 1)
        self.assertEqual(sum(e[0] == "released" for e in self.events), 1)
        self.turn(CUSTOM)
        self.turn(CUSTOM, -1)
        self.tap(27)
        self.assertEqual(d.status()["pending"], 2)
        d.cancel()

    async def test_collision(self):
        self.room["custom_actions"][0]["id"] = "home"
        await self.boot()
        self.tap(27)
        self.assertFalse(self.graph.dispatcher.status()["pending"])

    async def test_hold_and_travel(self):
        await self.boot(2)
        self.button(17, True)
        await until(lambda: len(self.requests) >= 2)
        self.edge(ROOMS[1], False)
        self.assertFalse(self.input.owners)
        self.turn(VOLUME)
        self.select(1)
        self.button(17, False)
        await until(lambda: len(self.requests) >= 3)
        self.assertEqual(self.paths(), [b"POST /keypress/Up", b"POST /keydown/Up", b"POST /keyup/Up"])
        self.assertEqual(sum(e[0] == "released" for e in self.events), 1)

    async def test_switch_and_remote(self):
        del self.data["rooms"]["room-2"]
        await self.boot()
        self.r.request_mode("config")
        self.assertEqual(self.r.desired, "run")
        self.edge(CONFIG, True)
        self.tick(49)
        self.assertEqual(self.r.desired, "run")
        self.tick(1)
        await until(lambda: self.r.admin)
        self.r.request_mode("run")
        await self.call()
        with patch.object(self.r.reports, "trigger") as capture:
            for position in (2, 3, 2, 3, 2, 3):
                self.select(position)
            self.assertEqual(self.input.handshakes, 1)
            capture.assert_not_called()
        self.assertEqual((await self.action())["room"], "room-1")
        self.assertEqual(self.input.room, "room-3")
        await self.graph.dispatcher.join()
        self.edge(CONFIG, False)
        self.assertIsNone(self.r.admin)
        await until(lambda: self.r.actual == "run")

    async def test_start_race(self):
        site = Listener()
        gate = asyncio.Event()
        site.start.side_effect = gate.wait
        await self.boot(1, (CONFIG,), lambda: site)
        await until(lambda: site.start.called)
        self.edge(CONFIG, False)
        self.tick(50)
        self.button(7, True)
        gate.set()
        await until(lambda: self.r.actual == "run")
        site.close.assert_awaited_once()
        self.tick()
        self.tick(50)
        self.button(7, False)
        self.assertFalse(self.graph.dispatcher.status()["pending"])

    async def test_restart_with_held_input(self):
        await self.boot()
        self.tap(17)
        await until(lambda: self.requests)
        self.assertEqual(await self.finish(), 0)
        self.requests.clear()
        await self.boot(1, (17,))
        self.tick(500)
        self.button(17, False)
        await self.graph.dispatcher.join()
        self.assertFalse(self.requests)
        self.tap(17)
        await until(lambda: self.requests)
        self.assertEqual(self.paths(), [b"POST /keypress/Up"])

    async def test_listener_failure(self):
        site = Listener()
        site.start.side_effect = OSError()
        await self.boot(1, (CONFIG,), lambda: site)
        await until(lambda: site.close.called and self.r.actual == "config")
        self.tick()
        self.tick(50)
        self.tap(7)
        self.assertFalse(self.graph.dispatcher.status()["pending"])
        self.assertTrue(self.input.config)
        site.start.assert_awaited_once()
        site.start.side_effect = None
        self.edge(CONFIG, False)
        self.tick(50)
        await until(lambda: self.r.actual == "run")
        self.tick()
        self.tick(50)
        self.edge(CONFIG, True)
        self.tick(50)
        await until(lambda: self.r.admin)

    async def test_save_and_exit(self):
        await self.boot(1, (CONFIG,))
        await until(lambda: self.r.admin)
        old = self.graph
        visit = self.r.admin
        rev = self.form["revision"]
        result = await self.r.save(visit, rev, old.candidate.canonical)
        self.assertEqual(result.status, "unchanged")
        self.assertIs(self.r.active, old)
        self.assertEqual(self.input.room, "room-1")
        self.room["name"] = "Changed"
        raw = config_json.to_json(self.data).encode()
        with patch.object(main, "_persist", return_value=("failed", "backup")):
            self.assertEqual((await self.r.save(visit, rev, raw)).status, "failed")
        self.tick()
        self.tick(50)
        self.assertIs(self.r.admin, visit)
        self.assertIs(self.r.active, old)
        self.assertEqual(self.input.room, "room-1")
        entered, release = self.block()
        task = asyncio.create_task(self.r.save(visit, rev, raw))
        await until(entered.is_set)
        self.select(2)
        self.edge(CONFIG, False)
        self.tick(50)
        self.button(17, True)
        self.edge(VOLUME[1], True)
        release.set()
        self.assertEqual((await task).status, "saved")
        await until(lambda: self.r.actual == "run")
        self.tick()
        self.tick(50)
        self.assertEqual(self.input.room, "room-2")
        self.assertIsNot(self.r.active, old)
        self.assertIs(self.input.reader, self.reader)
        self.button(17, False)
        self.assertFalse(self.reader.decoder.encoders[VOLUME].travel)
        self.assertFalse(self.r.active.dispatcher.status()["pending"])
        self.assertFalse(self.requests)

    async def test_source_failure(self):
        await self.boot()
        self.button(17, True)
        self.pipe.get_values = Mock(side_effect=OSError)
        self.input.wake()
        await until(lambda: self.input.reader is None)
        self.assertFalse(self.input.task.done())
        self.assertTrue(self.pipe.closed)
        self.assertFalse(self.input.owners)
        self.assertIsNone(self.input.room)
        self.assertIsNone(self.r.deadline)

    async def test_shutdown(self):
        await self.boot()
        self.button(17, True)
        self.assertEqual(await self.finish(), 0)
        self.assertTrue(self.pipe.closed)
        self.assertTrue(self.input.task.done())
        self.assertFalse(self.input.owners)
        self.assertFalse(self.graph.controls.status()["pressed"])

    async def test_continuous_visit(self):
        await self.boot(1, (CONFIG,))
        await until(lambda: self.r.admin)
        visit, generation = self.r.admin, self.r.generation
        self.select(2)
        del self.data["rooms"]["room-2"]
        result = await self.r.save(visit, self.form["revision"], config_json.to_json(self.data).encode())
        self.assertEqual(result.status, "saved")
        self.tick()
        self.tick(50)
        self.assertIsNone(self.input.room)
        self.assertIs(self.r.admin, visit)
        self.assertEqual(self.r.generation, generation)
        self.assertEqual(self.reader.decoder.selectors.progress, 1)
        self.edge(CONFIG, True, 2)
        self.assertIsNone(self.r.admin)
        self.tick(50)
        await until(lambda: self.r.admin and self.r.admin is not visit)

    async def test_signals(self):
        self.write()
        with patch.object(gpio, "acquire", Request):
            task = asyncio.create_task(main._serve(self.path, main.Requests(physical=True)))
            await asyncio.sleep(0)
            await until(lambda: main._current() and main._current().physical.reader)
            r = main._current()
            try:
                before = r.generation
                for sig in (signal.SIGUSR1, signal.SIGUSR2):
                    os.kill(os.getpid(), sig)
                os.kill(os.getpid(), signal.SIGTERM)
                self.assertEqual(await asyncio.wait_for(task, 3), 0)
                self.assertEqual(r.generation, before)
            finally:
                r.shutdown()
                await task

    async def test_diagonal_and_single_choice(self):
        self.room["custom_actions"] = self.room["custom_actions"][:1]
        await self.boot()
        for pin in CUSTOM:
            self.pipe.send(1, 1, pin, True, self.now)
        self.tick()
        self.tap(27)
        self.assertEqual(self.graph.dispatcher.status()["pending"], 1)
        self.edge(7, False, 2)
        self.tick(50)
        self.tap(27)
        self.assertEqual(self.graph.dispatcher.status()["pending"], 1)
        self.turn(CUSTOM)
        self.assertTrue(self.input.snapshot and self.input.interlocked)
        self.tap(27)
        self.assertEqual(self.graph.dispatcher.status()["pending"], 1)
        self.turn(CUSTOM)
        self.tap(27)
        self.assertEqual(self.graph.dispatcher.status()["pending"], 2)
        self.graph.dispatcher.cancel()

    async def test_rearm_discards_buffered_activity(self):
        await self.boot()
        old = self.graph.controls
        self.button(17, True)
        self.input.pause()
        self.assertFalse(old.status()["pressed"])
        self.pipe.send(1, 1, 7, True, self.now)
        self.input.rearm()
        self.tick()
        self.tick(50)
        self.button(17, False)
        self.button(7, False)
        self.assertEqual(self.graph.dispatcher.status()["pending"], 1)
        self.assertEqual(sum(e[0] == "released" for e in self.events), 1)
        self.assertFalse(self.input.owners)
        self.tap(7)
        self.assertEqual(self.graph.dispatcher.status()["pending"], 2)
        self.graph.dispatcher.cancel()
