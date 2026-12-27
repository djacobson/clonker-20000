"""Loopback only. Characterize cancellation without changing 040's pass criteria."""

import asyncio
from unittest.mock import patch

from engineering.probes import qualify_040 as base


class Fixture(base.Loopback):
    paths = base.Integrated.paths
    trial = base.Integrated.trial

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.t = self.trial("cancel")
        self.addAsyncCleanup(self.close_trial)
        self.addAsyncCleanup(self.t.d.close)
        self.session, = self.t.destinations

    async def close_trial(self):
        await self.t.close()

    async def web(self, reader, writer):
        if getattr(self, "partial", None) and not self.requests:
            return await self.partial(reader, writer)
        await super().web(reader, writer)


class Cancellation(Fixture):
    async def test_accepted_timer(self):
        t = self.t
        t.c.press("nav-right")
        await asyncio.wait_for(t.drain(), 2)
        gesture = t.c._gestures["nav-right"]
        self.assertIsNone(gesture.down)
        self.assertEqual(self.session.last.outcome, "complete")
        t.d.cancel()
        self.assertTrue(gesture.timer.cancelled())
        t.release("nav-right")
        t.c.activate("home")
        await asyncio.wait_for(t.drain(), 2)
        self.assertEqual(self.paths(), ["/keypress/Right", "/keypress/Home"])

    async def check_interruption(self):
        t = self.t
        t.release("nav-right")
        with self.assertRaisesRegex(RuntimeError, "failed or uncertain"):
            await asyncio.wait_for(t.drain(), 2)
        attempt = self.session.last
        self.assertEqual((attempt.status, attempt.outcome, attempt.cleanup),
                         (200, "cancelled", "closed"))
        _, result = t.d.last_failure
        self.assertIsInstance(result.error, asyncio.CancelledError)
        self.assertEqual(result.outcome.name, "UNCERTAIN")
        self.assertFalse(t.c._gestures)
        self.assertEqual(t.d.status()["outstanding"], 0)
        # Separate recovery observation. The original trial remains failed.
        t.c.activate("home")
        await asyncio.wait_for(t.d.join(), 2)
        self.assertTrue(t.failed)
        self.assertEqual(t.events[-1]["outcome"], "ACCEPTED")
        self.assertEqual(self.session.last.generation, 2)
        self.assertEqual(self.paths(), ["/keypress/Right", "/keypress/Home"])

    async def test_partial_body(self):
        async def partial(reader, writer):
            self.requests.append((writer, await reader.readuntil(b"\r\n\r\n")))
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nO")
            await writer.drain()
            await reader.read()

        # Only the first connection gets the truncated response.
        self.partial = partial
        self.t.c.press("nav-right")
        async with asyncio.timeout(2):
            while not self.session.last or not self.session.last.received:
                await asyncio.sleep(0)
        self.t.d.cancel()
        await self.check_interruption()

    async def test_writer_done_before_waiter_resumes(self):
        exchange = self.session._exchange

        async def finished(*args):
            response = await exchange(*args)
            asyncio.get_running_loop().call_soon(self.t.d.cancel)
            return response

        with patch.object(self.session, "_exchange", finished):
            self.t.c.press("nav-right")
            await asyncio.wait_for(self.t.d.join(), 2)
        attempt = self.session.last
        self.assertEqual((attempt.status, attempt.outcome, attempt.cleanup),
                         (200, "complete", "closed"))
        self.assertLess(attempt.validated_at, attempt.deadline)
        self.assertEqual(attempt.event, 9102)
        self.assertEqual(self.t.events[-1]["outcome"], "ACCEPTED")
        self.assertFalse(self.t.c._gestures)
        self.assertEqual(self.t.d.status()["outstanding"], 0)
        self.t.release("nav-right")
        self.t.c.activate("home")
        await asyncio.wait_for(self.t.drain(), 2)
        self.assertEqual(self.session.last.generation, 2)
        self.assertEqual(self.paths(), ["/keypress/Right", "/keypress/Home"])
