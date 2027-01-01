"""Offline dispatch qualification using immutable v5 targets and gated execution."""

import asyncio
import unittest

from clonker.actions import Dispatcher, Outcome, Policy, Result
from clonker.device_config import prepare
from engineering.probes.qualify_033 import MIXED, recipe

CUSTOM = "custom-action-1"
MUTE = "mute-toggle"
POWER = "power-toggle"
VOLUME = "volume-up"


class Execution:
    def __init__(self):
        self.calls = []
        self.started = asyncio.Queue()
        self.cleaning = asyncio.Queue()
        self.gates = {}
        self.cleanup_gates = {}
        self.results = {}
        self.busy = set()
        self.fenced = set()
        self.checks = 0
        self.group = lambda op: op.command.device.endpoint

    def policy(self, op):
        # Recognize the fixture's recipe commands at the execution boundary.
        volume = op.action_id in (VOLUME, "volume-down") or (
            op.step is not None and op.command.data.get("path") in {
                "/goform/formiPhoneAppDirect.xml?MVUP", "/keypress/VolumeUp"})
        return Policy(self.group(op), volume_adjustment=volume)

    def ready(self, op):
        self.checks += 1
        return op.action_id not in self.busy and self.group(op) not in self.fenced

    async def execute(self, op):
        self.calls.append(op)
        self.started.put_nowait(op)
        if op.ticket in self.gates:
            await self.gates[op.ticket].wait()
        result = self.results.get(op.ticket, Result(Outcome.ACCEPTED))
        if isinstance(result, Exception):
            raise result
        return result

    async def cleanup(self, op, result):
        self.cleaning.put_nowait((op, result))
        if op.ticket in self.cleanup_gates:
            await self.cleanup_gates[op.ticket].wait()
            if result.error:
                self.fenced.add(self.group(op))
                raise OSError("secondary")


class Dispatch(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.raw = recipe(MIXED)
        self.room = self.raw["rooms"]["room-1"]
        self.steps = self.room["custom_actions"][0]["steps"]
        self.steps[0]["wait_after_ms"] = 0
        self.io = Execution()
        self.feedback = []
        self.addAsyncCleanup(self.stop)

    def start(self, capacity=8):
        self.config = prepare(self.raw)
        self.d = Dispatcher(self.config, self.io, capacity=capacity,
                            feedback=lambda op, r: self.feedback.append((op, r)))
        return self.d

    async def stop(self):
        for gate in self.io.cleanup_gates.values():
            gate.set()
        if hasattr(self, "d"):
            await asyncio.wait_for(self.d.close(), 2)
            self.assertEqual(self.d.status()["outstanding"], 0)

    async def next_call(self):
        return await asyncio.wait_for(self.io.started.get(), 2)

    async def drain(self):
        await asyncio.wait_for(self.d.join(), 2)

    async def test_admission_saturation_and_fidget(self):
        d = self.start(1)
        before = asyncio.all_tasks()
        ticket = d.submit("home")
        self.assertEqual(before, asyncio.all_tasks())
        self.assertFalse(self.io.calls)
        with self.assertRaises(OverflowError):
            d.submit("back")
        d.select("room-3")
        for action in d.room.actions:
            self.assertIsNone(d.submit(action))
        self.assertIsNone(d.scroll(-1))
        self.assertEqual(d.status()["outstanding"], 1)
        await self.drain()
        self.assertEqual([op.ticket for op in self.io.calls], [ticket])
        self.assertIsNone(d.last_failure)

    async def test_invalid_and_incomplete_recipe(self):
        self.room["devices"]["device-2"]["endpoint"] = ""
        d = self.start()
        for action in (CUSTOM, "unknown"):
            with self.assertRaises(ValueError):
                d.submit(action)
        with self.assertRaises(ValueError):
            d.submit("home", delay=-1)
        with self.assertRaises(ValueError):
            d.submit("home", room_id="unknown")
        self.assertIsNone(d.submit(VOLUME))
        self.assertEqual(d.status()["peak_outstanding"], 0)

    async def test_scroll_and_original_targets_during_stall(self):
        d = self.start(2)
        original = d.room
        ticket = d.submit(CUSTOM)
        gate = self.io.gates[ticket] = asyncio.Event()
        first = await self.next_call()
        d.submit("back")
        self.assertIs(d.scroll(-1), original.custom_actions[-1])
        d.select("room-2")
        self.assertIs(d.scroll(), d.room.custom_actions[0])
        for _ in range(500):
            d.scroll(1)
        self.assertIs(first.room, original)
        self.assertIs(first.command, original.custom_actions[0].steps[0])
        gate.set()
        await self.drain()
        last = self.io.calls[-1]
        self.assertIs(last.ticket, ticket)
        self.assertIs(last.command, original.custom_actions[0].steps[1])
        self.assertIs(last.command.device, original.devices["device-2"])
        self.assertEqual(first.admitted_at, last.admitted_at)

    async def test_busy_barrier_and_external_wake(self):
        d = self.start()
        self.io.busy.add("home")
        d.submit("home")
        d.submit("back")
        gate = self.io.gates[d.submit(VOLUME)] = asyncio.Event()
        self.assertEqual((await self.next_call()).action_id, VOLUME)
        await asyncio.sleep(0)
        checks = self.io.checks
        for _ in range(5):
            await asyncio.sleep(0)
        self.assertEqual(checks, self.io.checks)
        gate.set()
        self.io.busy.clear()
        d.wake()
        await self.drain()
        self.assertEqual([o.action_id for o in self.io.calls], [VOLUME, "home", "back"])

    async def test_active_barrier_and_selective_cancellation(self):
        d = self.start()
        ticket = d.submit("home")
        self.io.gates[ticket] = asyncio.Event()
        d.submit("back")
        d.submit(VOLUME)
        first = await self.next_call()
        self.assertEqual((await self.next_call()).action_id, VOLUME)
        d.cancel(lambda op: op.command.device is first.command.device)
        await self.drain()
        self.assertEqual(len(self.io.calls), 2)
        self.assertEqual(self.feedback[-1][1].outcome, Outcome.CANCELLED)

    async def test_zero_wait_tail_same_group_at_capacity(self):
        self.io.group = lambda op: 1
        d = self.start(2)
        d.submit(CUSTOM)
        d.submit("home")
        await self.drain()
        self.assertEqual([o.step for o in self.io.calls], [0, None, 1])

    async def test_deadline_from_acceptance_and_wait_bypass(self):
        self.steps[0]["wait_after_ms"] = 30
        self.io.group = lambda op: 1
        d = self.start()
        ticket = d.submit(CUSTOM)
        gate = self.io.gates[ticket] = asyncio.Event()
        await self.next_call()
        await asyncio.sleep(.035)  # let an incorrect admission deadline expire
        loop = asyncio.get_running_loop()
        earliest = loop.time() + .030
        gate.set()
        await asyncio.wait_for(self.io.cleaning.get(), 2)
        d.submit("back")
        self.assertEqual((await self.next_call()).action_id, "back")
        self.assertEqual((await self.next_call()).step, 1)
        self.assertGreaterEqual(loop.time(), earliest)
        await self.drain()

    async def test_rapid_toggles_without_adapter_serialization(self):
        self.io.group = lambda op: None
        d = self.start()
        for name in (MUTE, MUTE, POWER, MUTE, POWER):
            d.submit(name)
        await self.drain()
        for name, expected in ((MUTE, [True, False, True]), (POWER, [True, False])):
            self.assertEqual([o.direction for o in self.io.calls if o.action_id == name],
                             expected)

    async def test_blank_direction_sticks(self):
        self.room["actions"][MUTE]["off_command"]["path"] = ""
        d = self.start()
        d.submit(MUTE)
        d.submit(MUTE)
        await self.drain()
        self.assertIsNone(d.submit(MUTE))
        self.assertEqual(len(self.io.calls), 1)

    async def test_room_history_native_toggle_and_reset(self):
        d = self.start()
        ticket = d.submit(MUTE)
        gate = self.io.gates[ticket] = asyncio.Event()
        await self.next_call()
        d.select("room-2")
        d.submit(MUTE)
        native = await self.next_call()
        gate.set()
        await self.drain()
        d.cancel()
        d.submit(MUTE)
        d.submit(MUTE, room_id="room-1")
        await self.drain()
        self.assertEqual([o.direction for o in self.io.calls], [True, True, False, False])
        self.assertEqual(native.command.data, self.io.calls[2].command.data)
        self.assertIs(d.room, native.room)
        await d.close()
        self.start().submit(MUTE)
        await self.drain()
        self.assertTrue(self.io.calls[-1].direction)

    async def test_local_prediction_with_outstanding_work(self):
        d = self.start()
        d.submit(POWER)
        self.assertIs(d.correct_toggle(POWER), False)
        self.assertIs(d.correct_toggle(MUTE), False)
        self.assertEqual(d.status()["outstanding"], 1)
        self.assertFalse(self.io.calls)
        await self.drain()
        self.assertIs(self.io.calls[0].direction, False)

        d.select("room-2")
        self.assertIs(d.correct_toggle(MUTE), False)
        d.select("room-1")
        ticket = d.submit(MUTE)
        gate = self.io.gates[ticket] = asyncio.Event()
        self.assertEqual((await self.next_call()).action_id, POWER)
        self.assertIs((await self.next_call()).direction, False)
        self.assertIs(d.correct_toggle(MUTE), True)
        self.assertIs(d.correct_toggle(MUTE), False)
        gate.set()
        await self.drain()
        # Acceptance still advances from the dispatched OFF branch.
        self.assertIs(d.correct_toggle(MUTE), False)
        d.submit(VOLUME)
        d.submit(MUTE)
        await self.drain()
        self.assertEqual([op.direction for op in self.io.calls], [False, False, None, True])

    async def test_unmute_orders_across_groups(self):
        self.io.group = lambda op: op.action_id
        d = self.start()
        d.submit(MUTE)
        d.submit(VOLUME)
        d.submit(MUTE)
        await self.drain()
        self.assertEqual([o.direction for o in self.io.calls], [True, None, True])

    async def test_recipe_unmute_and_other_target(self):
        self.steps[0].update(self.room["actions"][VOLUME])
        self.steps.pop()
        d = self.start()
        d.submit(MUTE)
        await self.drain()
        d.submit(VOLUME, room_id="room-2")
        await self.drain()
        d.submit(MUTE)
        d.submit(MUTE)
        d.submit(CUSTOM)
        d.submit(MUTE)
        await self.drain()
        self.assertEqual([o.direction for o in self.io.calls if o.action_id == MUTE],
                         [True, False, True, True])

    async def test_unsuccessful_volume_preserves_history(self):
        d = self.start()
        for outcome in (Outcome.CANCELLED, Outcome.FAILED, Outcome.UNCERTAIN):
            d.submit(MUTE)
            self.io.results[d.submit(VOLUME)] = Result(outcome)
            d.submit(MUTE)
            await self.drain()
            self.assertFalse(self.io.calls[-1].direction)

    async def test_shared_toggle_targets_and_native_volume_down(self):
        d = self.start()
        for room in self.config.rooms.values():
            for name in (MUTE, POWER):
                toggle = room.actions[name]
                self.assertIs(toggle.on_command.device, toggle.off_command.device)
        room = d.select("room-2")
        for name in (MUTE, "volume-down", MUTE):
            d.submit(name)
        await self.drain()
        self.assertIs(self.io.calls[-1].command, room.actions[MUTE].on_command)
        self.assertEqual(self.io.calls[-1].command.data["path"], "/keypress/VolumeMute")

    async def test_nonvolume_recipe_does_not_reset_history(self):
        d = self.start()
        d.submit(MUTE)
        d.submit(CUSTOM)
        await self.drain()
        d.submit(MUTE)
        await self.drain()
        self.assertFalse(self.io.calls[-1].direction)

    async def test_failure_and_uncertainty_abandon_only_recipe(self):
        d = self.start()
        for outcome in (Outcome.FAILED, Outcome.UNCERTAIN, Outcome.CANCELLED):
            self.io.results[d.submit(CUSTOM)] = Result(outcome)
            self.io.results[d.submit(MUTE)] = Result(outcome)
            d.submit("back")
            await self.drain()
        self.assertEqual([o.step for o in self.io.calls if o.action_id == CUSTOM], [0] * 3)
        self.assertEqual(sum(o.action_id == "back" for o in self.io.calls), 3)
        d.submit(MUTE)
        await self.drain()
        self.assertTrue(self.io.calls[-1].direction)

    async def test_cleanup_preserves_primary(self):
        d = self.start(1)
        ticket = d.submit("home")
        primary = self.io.results[ticket] = TimeoutError("primary")
        gate = self.io.cleanup_gates[ticket] = asyncio.Event()
        await asyncio.wait_for(self.io.cleaning.get(), 2)
        self.assertIs(d.last_failure[1].error, primary)
        gate.set()
        await self.drain()
        self.assertIs(d.last_failure[1].error, primary)
        self.assertEqual(str(d.last_cleanup_error[1]), "secondary")

    async def test_cleanup_failure_fences_only_unresolved_owner(self):
        d = self.start(2)
        ticket = d.submit("home")
        self.io.results[ticket] = TimeoutError("primary")
        gate = self.io.cleanup_gates[ticket] = asyncio.Event()
        first = await self.next_call()
        gate.set()
        await self.drain()
        self.assertEqual(d.status()["outstanding"], 0)
        self.assertEqual(str(d.last_failure[1].error), "primary")
        self.assertEqual(str(d.last_cleanup_error[1]), "secondary")

        d.submit("back")
        independent = d.submit(VOLUME)
        self.io.gates[independent] = asyncio.Event()
        self.assertIs((await self.next_call()).ticket, independent)
        self.assertEqual(d.status()["pending"], 1)
        self.io.fenced.remove(self.io.group(first))
        d.wake()
        self.assertEqual((await self.next_call()).action_id, "back")
        self.io.gates[independent].set()
        await self.drain()

    async def test_global_cancel_cleanup_and_recovery(self):
        d = self.start(2)
        ticket = d.submit(MUTE)
        self.io.gates[ticket] = asyncio.Event()
        cleanup = self.io.cleanup_gates[ticket] = asyncio.Event()
        d.submit("back", delay=60)
        await self.next_call()
        d.cancel()
        await asyncio.wait_for(self.io.cleaning.get(), 2)
        d.cancel()
        d.select("room-2")
        self.assertIsNotNone(d.scroll(1))
        d.submit("home")
        with self.assertRaises(OverflowError):
            d.submit("back")
        cleanup.set()
        await self.drain()
        d.submit(MUTE, room_id="room-1")
        await self.drain()
        self.assertEqual([o.action_id for o in self.io.calls], [MUTE, "home", MUTE])
        self.assertTrue(self.io.calls[-1].direction)

    async def test_cancel_after_acceptance(self):
        d = self.start()
        for name in (MUTE, CUSTOM):
            ticket = d.submit(name)
            gate = self.io.cleanup_gates[ticket] = asyncio.Event()
            await asyncio.wait_for(self.io.cleaning.get(), 2)
            d.cancel(lambda op: op.ticket is ticket)
            gate.set()
            await self.drain()
        d.submit(MUTE)
        await self.drain()
        self.assertEqual([o.direction for o in self.io.calls], [True, None, False])

    async def test_wake_without_endpoint_and_blank_off(self):
        self.room["devices"]["device-3"]["endpoint"] = ""
        self.room["actions"][POWER]["on_command"] = dict(
            kind="wake-on-lan", mac="02:00:00:00:00:01",
            broadcast="192.0.2.255", port=9)
        d = self.start()
        d.submit(POWER)
        await self.drain()
        self.assertEqual(self.io.calls[0].command.data["kind"], "wake-on-lan")
        self.assertIsNone(d.submit(POWER))

    async def test_explicit_recipe_command_is_not_a_toggle(self):
        self.steps[0].update(target="device-2",
                             command=self.room["actions"][MUTE]["on_command"])
        self.steps.pop()
        d = self.start()
        d.submit(CUSTOM)
        d.submit(MUTE)
        await self.drain()
        self.assertEqual([o.direction for o in self.io.calls], [None, True])

    async def test_cancel_before_task_entry(self):
        d = self.start(1)
        d.submit("home")
        # Dispatch callback has claimed the item when cancel runs, but the
        # newly created task has not had a turn to enter the executor.
        asyncio.get_running_loop().call_soon(d.cancel)
        await self.drain()
        self.assertFalse(self.io.calls)
        d.submit("back")
        await self.drain()
        self.assertEqual(len(self.io.calls), 1)

    async def test_delayed_bypass_and_cancel_waiting_recipe(self):
        self.steps[0]["wait_after_ms"] = 60000
        d = self.start()
        delayed = d.submit("back", delay=60)
        ticket = d.submit(CUSTOM)
        self.assertIs((await self.next_call()).ticket, ticket)
        d.submit("home")
        self.assertEqual((await self.next_call()).action_id, "home")
        d.cancel(lambda op: op.ticket is ticket and op.step == 1)
        d.cancel(lambda op: op.ticket is delayed)
        await self.drain()
        self.assertEqual(len(self.io.calls), 2)

    async def test_same_room_unrelated_target(self):
        self.steps[0].update(target="device-3", command=dict(
            kind="http", method="POST", path="/keypress/VolumeUp"))
        self.steps.pop()
        d = self.start()
        d.submit(MUTE)
        await self.drain()
        d.submit(CUSTOM)
        await self.drain()
        d.submit(MUTE)
        await self.drain()
        self.assertFalse(self.io.calls[-1].direction)

    async def test_eligibility_failure_does_not_strand_other_work(self):
        d = self.start()

        def ready(op):
            if op.action_id == "home":
                raise OSError("owner unavailable")
            return True

        self.io.ready = ready
        d.submit("home")
        d.submit("back")
        await self.drain()
        self.assertEqual(d.last_failure[0].action_id, "home")
        self.assertEqual([o.action_id for o in self.io.calls], ["back"])

    async def test_idle_cycles_and_shutdown(self):
        d = self.start()
        before = asyncio.all_tasks()
        for _ in range(30):
            d.submit("home")
            await self.drain()
            await self.next_call()
        ticket = d.submit("home")
        self.io.gates[ticket] = asyncio.Event()
        d.submit("back", delay=60)
        await self.next_call()
        await d.close()
        self.assertEqual(asyncio.all_tasks(), before)
        with self.assertRaises(RuntimeError):
            d.submit("back")


if __name__ == "__main__":
    unittest.main()
