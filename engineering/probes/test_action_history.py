"""Offline production action evidence with controlled LG receipts. No sockets."""

import asyncio
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from multidict import CIMultiDict

from clonker import admin_web, config_json, main
from clonker.actions import Dispatcher
from clonker.controls import Controls
from clonker.device_router import DeviceRouter
from clonker.devices import lg_webos
from clonker.system import diagnostic_catalog as events, diagnostics
from engineering.probes.qualify_033 import recipe


class History(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.ring = diagnostics.FlightRecorder()
        self.enterContext(patch.object(diagnostics, "recorder", self.ring))
        raw = recipe()
        for index, room in enumerate(raw["rooms"].values(), 1):
            room["devices"]["device-1"].update(endpoint=f"192.0.2.{index}", client_key="canary")
            for step in room["custom_actions"][0]["steps"][:-1]:
                step["wait_after_ms"] = 5
        candidate = main._candidate(config_json.to_json(raw).encode())
        self.router = DeviceRouter(candidate.config, lg_control=True)
        self.addAsyncCleanup(self.router.close)
        self.ends = []
        self.d = Dispatcher(candidate.config, self.router, capacity=1, graph=1,
                            revision=candidate.revision, terminal=self.ends.append)
        self.addAsyncCleanup(self.d.close)
        self.router.wake = self.d.wake
        self.c = Controls(self.d)
        self.action = self.d.scroll().id
        self.graph = main.Graph(candidate, self.router, self.d, self.c)
        self.calls = []
        self.fault = self.gate = None
        self.enterContext(patch.object(lg_webos.Commands, "execute", side_effect=self.execute))

    async def execute(self, data, receipt):
        index = len(self.calls)
        self.calls.append(data["kind"])
        receipt.generation = "clonker-1"
        receipt.stage = "button send" if data["kind"] == "pointer" else "SSAP response"
        if not index:
            receipt.request_id = "clonker-1-2"
        if self.gate:
            await self.gate.wait()
        if self.fault == index:
            receipt.outcome = "uncertain"
            raise TimeoutError("canary")
        receipt.outcome = "local" if index else "accepted"

    def records(self, event):
        return [r.args for r in self.ring.snapshot() if r.number == event.number]

    async def drain(self):
        await asyncio.wait_for(self.d.join(), 2)
        self.assertEqual(self.ring.rejected, 0)
        self.assertNotIn("canary", repr(self.ring.snapshot()))
        self.assertNotIn("192.0.2.", repr(self.ring.snapshot()))

    async def test_success(self):
        ticket = self.c.run_selected()
        self.c.select("room-2")
        await self.drain()
        self.assertEqual(self.calls, ["ssap"] + ["pointer"] * 6)
        self.assertEqual(self.records(events.ACTION_REQUEST), [
            (ticket.invocation, "selected", 1, self.graph.candidate.revision,
             "room-1", self.action, "CustomAction", None)])
        steps = self.records(events.DISPATCH)
        self.assertEqual([row[1] for row in steps], list(range(7)))
        self.assertEqual(len({row[2] for row in steps}), 1)
        for record in self.ring.snapshot():
            if record.number == events.DISPATCH.number:
                rendered = diagnostics.render(record)
                self.assertIn("age_ms=", rendered)
                self.assertIn("late_ms=", rendered)
        self.assertEqual([row[3] for row in steps[1:]],
                         [row[2] for row in self.records(events.CONTINUE)])
        self.assertEqual([row[-1] for row in self.records(events.OPERATION)], [5] * 6 + [None])
        self.assertEqual(self.ends, [(ticket, "completed", 7, None, "ACCEPTED", 0, False)])
        self.assertEqual(len(self.records(events.TERMINAL)), 1)

    async def test_picture(self):
        self.fault = 2
        cleanup = self.router.cleanup

        async def secondary(op, result):
            if op.step == 2:
                raise OSError("canary")
            await cleanup(op, result)

        self.enterContext(patch.object(self.router, "cleanup", secondary))
        ticket = self.c.run_selected()
        await self.drain()
        self.assertEqual(self.ends, [(ticket, "uncertain", 2, 2, "UNCERTAIN", 4, True)])
        self.assertEqual([r.number for r in self.ring.snapshot()[-4:]],
                         [events.LG_FAULT.number, events.INTERRUPTED.number,
                          events.CLEANUP_FAILED.number, events.TERMINAL.number])
        self.assertEqual(self.records(events.LG_FAULT)[0][-2:], ("uncertain", "TimeoutError"))
        self.assertEqual(len(self.calls), 3)

    async def test_remote(self):
        requests = main.Requests(main.CONFIG)
        requests._publish(self.graph)
        visit = admin_web.Visit(requests, (None, None, []))
        request = SimpleNamespace(query=dict(room="room-1", action=self.action),
                                  headers=CIMultiDict({"X-Clonker-Revision": self.d.revision}))
        self.assertEqual(visit.action(request).status, 200)
        self.assertEqual(visit.action(request).status, 429)
        request.query["action"] = "canary"
        self.assertEqual(visit.action(request).status, 400)
        request.headers.clear()
        self.assertEqual(visit.action(request).status, 400)
        decisions = self.records(events.ADMISSION)
        self.assertEqual([row[1] for row in decisions], ["queued", "full", "unknown"])
        ids = [row[0] for row in decisions]
        self.assertEqual([(r[0], r[1]) for r in self.records(events.ACTION_REQUEST)],
                         [(i, "remote") for i in ids])
        self.assertEqual(len(set(ids + [self.records(events.REMOTE_REJECTED)[0][0]])), 4)
        self.d.cancel()
        await self.drain()
        self.assertEqual(self.records(events.TERMINAL), [
            (ids[0], "cancelled", 0, None, None, 7, False, 0)])

    async def test_cancel_before_entry(self):
        ticket = self.c.run_selected()
        asyncio.get_running_loop().call_soon(self.d.cancel)
        await self.drain()
        self.assertFalse(self.calls)
        self.assertEqual(self.ends, [(ticket, "cancelled", 0, None, None, 7, False)])

    async def test_stop_after(self):
        self.gate = asyncio.Event()
        ticket = self.c.run_selected()
        async with asyncio.timeout(1):
            while not self.calls:
                await asyncio.sleep(0)
        self.d.exclude(lambda command: command.data["kind"] == "pointer")
        self.gate.set()
        await self.drain()
        self.assertEqual(self.ends, [(ticket, "stop_after", 1, None, "ACCEPTED", 6, False)])

    async def test_failure_then_recovery(self):
        with patch.object(self.router, "execute", side_effect=ValueError("canary")):
            first = self.c.run_selected()
            await self.drain()
        second = self.c.activate("home")
        await self.drain()
        self.assertEqual(self.ends, [(first, "failed", 0, 0, "FAILED", 6, False),
                                     (second, "completed", 1, None, "ACCEPTED", 0, False)])

    async def test_broken_recorder(self):
        with patch.object(self.ring, "append", side_effect=MemoryError):
            ticket = self.c.run_selected()
            await self.drain()
        self.assertEqual(self.ends, [(ticket, "completed", 7, None, "ACCEPTED", 0, False)])
        self.assertEqual(len(self.calls), 7)

    async def test_cleanup_after_acceptance(self):
        with patch.object(self.router, "cleanup", side_effect=OSError("canary")):
            ticket = self.c.activate("home")
            await self.drain()
        self.assertEqual(self.ends, [(ticket, "cleanup_failed", 1, None, "ACCEPTED", 0, True)])

    async def test_wait_removed_and_excluded(self):
        def stop_after_cleanup(op, result):
            # The task's done callback requeues before this second loop turn.
            loop = asyncio.get_running_loop()
            loop.call_soon(loop.call_soon, self.d.exclude, lambda command: True)

        self.d._feedback = stop_after_cleanup
        ticket = self.c.run_selected()
        await self.drain()
        self.assertEqual(self.ends, [(ticket, "excluded", 1, None, None, 6, False)])
        with self.assertRaises(RuntimeError):
            self.c.run_selected()
        self.assertEqual(self.records(events.ADMISSION)[-1][1], "excluded")
        self.assertEqual(self.records(events.STOP), [(ticket.invocation, "excluded", "pending")])

    async def test_active_cancel(self):
        self.gate = asyncio.Event()
        ticket = self.c.run_selected()
        async with asyncio.timeout(1):
            while not self.calls:
                await asyncio.sleep(0)
        self.d.cancel()
        await self.drain()
        self.assertEqual(self.ends, [(ticket, "cancelled", 0, 0, "CANCELLED", 6, False)])

    async def test_feedback_failure(self):
        def broken(summary):
            raise RuntimeError("canary")

        self.d._terminal = broken
        ticket = self.c.activate("home")
        await self.drain()
        self.assertEqual(self.records(events.TERMINAL_OBSERVER_FAILED),
                         [(ticket.invocation, "RuntimeError")])
        self.assertEqual(self.records(events.TERMINAL)[0][1], "completed")
