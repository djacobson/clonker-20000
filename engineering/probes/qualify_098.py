"""Production acquisition faults. Real pipe readiness, controlled GPIO time."""

import asyncio
from unittest import TestCase
from unittest.mock import Mock, patch

from clonker import config_json, main
from clonker.controls import gpio
from clonker.controls.encoders import CUSTOM, VOLUME
from clonker.controls.recovery import Recovery, SECOND
from clonker.controls.selectors import CONFIG, ROOMS
from .qualify_046 import until
from .qualify_097 import PipeFixture
from .test_controls import MS, Request


class Budget(TestCase):
    def test_capped_until_sustained_health(self):
        policy = Recovery()
        delays = []
        for i in range(7):
            now = i * 20 * SECOND
            delays.append(policy.retry(now, "read"))
            policy.verified(now + SECOND)
            policy.verified(now + 10 * SECOND)
        self.assertEqual(delays, [.25, .5, 1, 2, 5, 5, 5])
        policy.verified(now + 11 * SECOND)
        self.assertEqual(policy.retry(now + 12 * SECOND, "read"), .25)


class Faults(PipeFixture):
    def mismatch(self, *pins):
        for pin in pins:
            self.pipe.levels[pin] = not self.pipe.levels[pin]
        self.tick()

    async def test_button_owner_and_volume(self):
        await self.boot(2)
        d = self.graph.dispatcher
        with patch.object(d, "submit", wraps=d.submit) as submit:
            self.button(17, True)
            self.tick(60000)
            self.assertIn(17, self.input.owners)
            self.mismatch(17)
            self.assertFalse(self.input.owners)
            self.assertIsNone(self.reader.watch)
            self.assertFalse(self.reader.decoder.pending)
            self.button(17, True)
            self.tick(250)
            self.assertEqual(self.input.recovery.probes[17,].stage, 1)
            self.turn(VOLUME)
            self.turn(VOLUME, -1)
            self.button(17, False)
            self.tick(500)
            self.tick(49)
            self.assertIn((17,), self.input.recovery.probes)
            self.tick(1)
            self.assertFalse(self.input.recovery.probes)
            self.assertEqual([c.args[0] for c in submit.call_args_list],
                             ["nav-up", "volume-up", "volume-down"])
            self.assertEqual(sum(e[0] == "released" for e in self.events), 1)
            self.tap(17)
            self.assertEqual(submit.call_count, 4)
        d.cancel()

    async def test_pending_and_shutdown(self):
        await self.boot()
        self.edge(7, True)
        self.mismatch(7)
        self.tick(250)
        self.assertFalse(self.reader.decoder.pending)
        self.assertFalse(self.graph.dispatcher.status()["pending"])
        self.assertEqual(await self.finish(), 0)
        self.assertTrue(self.pipe.closed)

    async def test_custom_guard_and_single_wrap(self):
        self.room["custom_actions"] = self.room["custom_actions"][:1]
        await self.boot()
        for pin in CUSTOM:
            self.pipe.send(1, 1, pin, True, self.now)
        self.tick()
        self.edge(CUSTOM[0], False)
        self.assertFalse(self.input.interlocked)
        enc = self.reader.decoder.encoders[CUSTOM]
        self.assertTrue(enc.travel)
        self.mismatch(CUSTOM[1])
        self.assertTrue(self.input.interlocked)
        self.assertEqual(enc.travel, 0)
        self.tick(250)
        self.turn(CUSTOM)
        self.tick(50)
        self.assertIn(CUSTOM, self.input.recovery.probes)
        self.tap(27)
        self.tick(500)
        self.tick(50)
        self.assertFalse(self.input.recovery.probes)
        self.assertEqual(enc.travel, 0)
        self.tap(27)
        d = self.graph.dispatcher
        self.assertFalse(d.status()["pending"])
        self.turn(CUSTOM)
        self.assertTrue(self.input.snapshot and self.input.interlocked)
        self.tap(27)
        self.assertFalse(d.status()["pending"])
        self.turn(CUSTOM)
        self.tap(27)
        self.assertEqual(d.status()["pending"], 1)
        d.cancel()

    async def test_independent_push(self):
        await self.boot(2)
        self.mismatch(*VOLUME)
        self.turn(VOLUME)
        d = self.graph.dispatcher
        with patch.object(d, "submit", wraps=d.submit) as submit:
            self.tap(9)
            self.assertEqual(submit.call_args.args[0], "mute-toggle")
        self.assertFalse(self.input.interlocked)
        d.cancel()

    async def test_ambiguous_gap_and_changed_target(self):
        await self.boot()
        self.mismatch(7, CUSTOM[1])
        self.assertFalse(self.input.recovery.probes)
        self.assertIsNone(self.input.room)
        self.edge(17, True, 2)
        self.assertEqual(self.reader.evidence.discontinuities, 1 << 17)
        self.mismatch(*ROOMS[:2])
        self.assertIsNone(self.input.room)
        self.tick(49)
        self.assertFalse(self.input.owners)
        self.tick(1)
        self.assertEqual(self.input.room, "room-2")
        self.button(17, False)
        self.assertFalse(self.graph.dispatcher.status()["pending"])

    async def test_room_and_switch_revoke_visit(self):
        await self.boot(1, (CONFIG,))
        await until(lambda: self.r.admin)
        self.select(2)
        self.assertEqual(self.reader.decoder.selectors.progress, 1)
        self.mismatch(ROOMS[1])
        self.assertIsNone(self.r.admin)
        self.assertEqual(self.reader.decoder.selectors.progress, 0)
        self.tick(50)
        await until(lambda: self.r.admin)
        self.mismatch(CONFIG)
        self.assertIsNone(self.r.admin)
        self.tap(7)
        self.assertFalse(self.graph.dispatcher.status()["pending"])

    async def test_save_during_quarantine(self):
        await self.boot(1, (CONFIG,))
        await until(lambda: self.r.admin)
        self.mismatch(CUSTOM[0])
        self.room["name"] = "New"
        result = await self.r.save(self.r.admin, self.form["revision"],
                                   config_json.to_json(self.data).encode())
        self.assertEqual(result.status, "saved")
        self.assertIsNot(self.graph, self.r.active)
        self.tick()
        self.assertIn(CUSTOM, self.input.recovery.probes)
        self.tick(250)
        self.tick(50)
        self.assertTrue(self.input.interlocked)
        self.assertFalse(self.r.active.dispatcher.status()["pending"])

    async def test_recurring_immediate_reseeds(self):
        await self.boot()
        for _ in range(3):
            self.mismatch(CONFIG)
        self.pipe.levels[CONFIG] = False
        self.input.wake()
        await until(lambda: self.input.reader is None)
        self.assertTrue(self.pipe.closed)
        self.assertEqual(self.input.recovery.stage, 1)
        self.assertIsNone(self.r.admin)
        self.assertEqual(await self.finish(), 0)

    async def test_backlog_service_and_release(self):
        await self.boot()
        for i in range(1025):
            self.pipe.send(i, i+1, CUSTOM[0], bool(i % 2), self.now)
        await until(lambda: self.reader.decoder is None)
        self.assertIsNone(self.input.room)
        self.assertEqual(len(self.pipe.edges), 1025 - 256)
        await until(lambda: self.input.reader is None)
        self.assertEqual(len(self.pipe.edges), 1)
        self.assertTrue(self.pipe.closed)
        self.assertFalse(self.graph.dispatcher.status()["pending"])

    async def test_stream_reopen_held(self):
        await self.boot()
        self.button(17, True)
        self.pipe.read_edge_events = Mock(return_value=[])
        self.pipe.send(1, 1, 7, True, self.now)
        replacement = Request()
        self.input.opener = lambda: replacement
        await until(lambda: self.input.reader is None)
        self.assertFalse(self.input.owners)
        self.assertTrue(self.pipe.closed)
        self.assertEqual(sum(e[0] == "released" for e in self.events), 1)
        await until(lambda: self.input.reader)
        self.reader = self.input.reader
        self.pipe = replacement
        self.assertIsNone(self.input.room)
        self.edge(ROOMS[1], True)
        self.button(7, True)
        self.tick(50)
        self.button(7, False)
        self.assertEqual(self.input.room, "room-2")
        self.assertFalse(self.r.active.controls.status()["pressed"])
        await self.graph.dispatcher.join()
        self.assertEqual(self.paths(), [b"POST /keypress/Up"])

    async def test_open_failure_then_recovery(self):
        pipe = Request()
        opener = Mock(side_effect=[OSError(), pipe])
        self.r = main.Requests(physical=True, opener=opener)
        await self.launch()
        await until(lambda: self.r.physical.reader)
        self.assertEqual(opener.call_count, 2)
        self.assertTrue(self.r.physical.interlocked)
        self.assertEqual(await self.finish(), 0)
        self.assertTrue(pipe.closed)

    async def test_callback_io_error_is_fatal(self):
        await self.boot()
        self.input.handle = Mock(side_effect=OSError())
        self.pipe.send(1, 2, 7, True, self.now)
        self.assertEqual(await asyncio.wait_for(asyncio.shield(self.task), 3), main.EXIT_INSPECT)
        self.assertTrue(self.r.inspection_required)
        self.assertEqual(self.input.recovery.stage, 0)

    async def test_last_pass_pressure(self):
        await self.boot()
        pin = VOLUME[1]
        for turn in range(16):
            for i in range(193):
                seq = turn * 193 + i + 1
                self.pipe.send(seq, seq, pin, False, self.now)
            if turn < 15:
                self.tick()
        self.input.wake()
        await until(lambda: self.input.reader is None)
        self.assertTrue(self.pipe.closed)
        self.assertEqual(len(self.input.recovery.pressure), 16)
        self.assertFalse(self.input.recovery.probes)
        self.assertFalse(self.graph.dispatcher.status()["pending"])

    async def test_guard_timestamp_and_shared_gap(self):
        await self.boot()
        self.mismatch(17)
        self.pipe.levels[17] = False
        self.tick(250)
        self.tick(50)
        self.pipe.send(1, 1, 17, True, self.now - MS)
        self.tick()
        self.assertIsNone(self.input.room)
        self.assertEqual(self.reader.evidence.timing[3], self.now)
        self.tick(50)
        self.mismatch(7)
        self.edge(7, False, 2)
        self.assertIsNone(self.input.room)
        self.assertIn((7,), self.input.recovery.probes)
        self.tick(50)
        self.assertFalse(self.graph.dispatcher.status()["pending"])

    async def test_read_failure_during_publication(self):
        await self.boot(1, (CONFIG,))
        await until(lambda: self.r.admin)
        entered, release = self.block()
        del self.data["rooms"]["room-1"]
        save = asyncio.create_task(self.r.save(self.r.admin, self.form["revision"],
                                               config_json.to_json(self.data).encode()))
        await until(entered.is_set)
        try:
            replacement = Request()
            self.input.opener = lambda: replacement
            self.pipe.get_values = Mock(side_effect=OSError)
            self.input.wake()
            await until(lambda: self.input.reader is None)
            self.assertIsNone(self.r.admin)
        finally:
            release.set()
        self.assertEqual((await save).status, "saved")
        self.pipe = replacement
        await until(lambda: self.input.reader)
        self.reader = self.input.reader
        self.tick(50)
        self.edge(ROOMS[0], True)
        self.tick(50)
        self.assertNotIn("room-1", self.reader.room_ids)
        self.assertIsNone(self.input.room)
        self.tap(7)
        self.assertFalse(self.r.active.dispatcher.status()["pending"])

    async def test_reopen_retries_and_shutdown(self):
        self.r = main.Requests(physical=True, opener=Mock(side_effect=OSError()))
        await self.launch()
        source = self.r.physical
        await until(lambda: source.recovery.stage == 2)
        self.assertEqual(source.opener.call_count, 2)
        self.assertIsNone(self.r.deadline)
        self.assertEqual(await self.finish(), 0)
        self.assertTrue(source.task.cancelled())


class Continuation(PipeFixture):
    def burst(self, sizes, pin=CUSTOM[0]):
        read = self.pipe.read_edge_events
        batches = iter(sizes)

        seq = self.reader.lines[pin]

        def send_batch():
            nonlocal seq
            for _ in range(next(batches, 0)):
                seq += 1
                self.pipe.send(seq, seq, pin, False, self.now)

        def arriving(max_events):
            batch = read(max_events)
            send_batch()
            return batch

        send_batch()
        self.pipe.read_edge_events = arriving

    async def test_small_batches_yield_and_preserve_release(self):
        await self.boot()
        self.button(17, True)
        self.pipe.send(2, 2, 17, False, self.now)
        self.burst([6, 8, 4, 3, 1])
        seen = []
        read = self.pipe.read_edge_events

        def observe(max_events):
            batch = read(max_events)
            if batch[-1].line_seqno == 21:
                asyncio.get_running_loop().call_soon(
                    lambda: seen.append((self.reader.lines[CUSTOM[0]], bool(self.input.owners))))
            return batch

        self.pipe.read_edge_events = observe
        self.input.wake()
        await until(lambda: self.reader.lines[CUSTOM[0]] == 22)
        self.assertEqual(seen, [(21, True)])
        self.assertFalse(self.input.recovery.losses)
        self.assertEqual(len(self.input.recovery.pressure), 1)
        self.tick(30)
        self.assertFalse(self.input.owners)
        self.assertEqual(sum(e[0] == "released" for e in self.events), 1)
        await self.graph.dispatcher.join()

    async def test_snapshot_race_then_quiet(self):
        await self.boot()
        self.events.clear()
        read = self.pipe.get_values
        pin = VOLUME[0]

        def race(pins):
            values = read(pins)
            seq = self.reader.lines[pin] + 1
            if seq <= 4:
                self.pipe.send(seq, seq, pin, bool(seq % 2), self.now)
            return values

        self.pipe.get_values = race
        self.tick()
        self.assertIsNotNone(self.reader.deferred)
        self.tick()
        self.assertIsNone(self.reader.deferred)
        self.assertFalse(self.input.recovery.losses)
        self.assertFalse(self.events)
        self.assertEqual(self.reader.lines[pin], 4)

    async def test_selector_blocks_deferral(self):
        await self.boot()
        self.burst([1]*5, CONFIG)
        self.assertEqual(self.reader.turn(), "queue still ready")
        self.assertIsNone(self.reader.deferred)
        self.assertIsNone(self.input.room)

    async def test_gap_after_yield(self):
        await self.boot()
        self.burst([5, 12, 10, 4, 1])
        self.tick()
        self.pipe.edges[0].line_seqno += 1
        self.tick()
        self.assertEqual(len(self.input.recovery.losses), 1)
        self.assertIsNone(self.input.room)
        self.tick(50)
        self.assertEqual(self.input.room, "room-1")
        self.assertTrue(self.input.interlocked)
        self.assertFalse(self.requests)

    async def test_one_yield_only_with_live_shift(self):
        await self.boot()
        self.button(27, True)
        self.burst([1]*6)
        self.tick()
        self.assertEqual(self.reader.turn(), "queue still ready")
        self.assertIsNone(self.reader.deferred)
        self.assertIsNone(self.input.room)
        self.assertEqual(len(self.pipe.edges), 1)
        self.assertIsNone(self.input.pending_run)
        self.tick()
        self.tick(50)
        self.button(27, False)
        self.assertFalse(self.graph.dispatcher.status()["peak_outstanding"])
        self.assertIsNone(self.input.pending_run)
        self.button(27, True)
        self.assertTrue(self.input.pending_run)
        self.button(27, False)
        self.assertFalse(self.graph.dispatcher.status()["peak_outstanding"])

    async def test_room_travel_during_yield_cancels_owner(self):
        await self.boot()
        self.button(17, True)
        self.burst([1]*5)
        self.tick()
        self.assertIsNotNone(self.reader.deferred)
        self.edge(ROOMS[0], False)
        self.assertFalse(self.input.owners)
        self.assertIsNone(self.input.room)
        self.assertFalse(self.input.recovery.losses)
        self.button(17, False)
        self.assertEqual(sum(e[0] == "released" for e in self.events), 1)
        await self.graph.dispatcher.join()

    async def test_repeated_continuations_count_as_pressure(self):
        await self.boot()
        self.input.recovery.pressure.extend([self.now]*15)
        self.burst([1]*5)
        self.tick()
        with self.assertRaisesRegex(gpio.SourceError, "persistent drain pressure"):
            self.tick()
        self.assertIsNone(self.input.room)
        self.assertFalse(self.requests)
