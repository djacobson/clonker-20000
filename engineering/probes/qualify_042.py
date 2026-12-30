"""Offline cancellation boundaries. All HTTP goes to the 040 loopback peer."""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
from unittest.mock import patch

import httpcore
from httpcore._backends.anyio import AnyIOStream

from clonker.net.http import RetirementError
from engineering.probes import qualify_040 as base
from engineering.probes.qualify_041 import Fixture


class Race(Fixture):
    def cancel_on_return(self):
        exchange = self.session._exchange

        async def finish(*args):
            try:
                return await exchange(*args)
            finally:
                asyncio.get_running_loop().call_soon(self.t.d.cancel)

        return patch.object(self.session, "_exchange", finish)


class Boundaries(Race):
    async def recover(self, outcome, paths):
        await asyncio.wait_for(self.t.d.join(), 2)
        self.assertEqual(self.t.events[-1]["outcome"], outcome)
        self.assertFalse(self.t.c._gestures)
        self.assertEqual(self.t.d.status()["outstanding"], 0)
        self.assertEqual(self.session.last.cleanup, "closed")
        self.assertFalse(self.session.recovery_required)
        self.t.release("nav-right")
        self.t.c.activate("home")
        await asyncio.wait_for(self.t.d.join(), 2)
        self.assertEqual(self.t.events[-1]["outcome"], "ACCEPTED")
        self.assertEqual(self.session.generation, 2)
        self.assertEqual(self.paths(), paths + ["/keypress/Home"])

    async def test_before_send(self):
        async def blocked(*args):
            self.blocked.set()
            await self.release.wait()

        with patch.object(self.session, "_exchange", blocked):
            self.t.c.press("nav-right")
            await asyncio.wait_for(self.blocked.wait(), 2)
            self.assertFalse(self.session.last.possible_send)
            self.t.d.cancel()
            await asyncio.wait_for(self.t.d.join(), 2)
        await self.recover("CANCELLED", [])

    async def incomplete(self, reply, status=None):
        async def partial(reader, writer):
            self.requests.append((writer, await reader.readuntil(b"\r\n\r\n")))
            writer.write(reply)
            await reader.read()

        self.partial = partial
        read = AnyIOStream.read
        consumed = bytearray()

        async def observed(stream, *args, **kwargs):
            # Parser requested another read after consuming the entire prefix.
            if self.requests and consumed == reply:
                self.blocked.set()
            data = await read(stream, *args, **kwargs)
            consumed.extend(data)
            return data

        with patch.object(AnyIOStream, "read", observed):
            self.t.c.press("nav-right")
            if reply:
                await asyncio.wait_for(self.blocked.wait(), 2)
            else:
                async with asyncio.timeout(2):
                    while not self.requests:
                        await asyncio.sleep(0)
            op = self.session.last
            self.assertTrue(op.possible_send)
            self.assertEqual(op.status, status)
            self.t.d.cancel()
        await self.recover("UNCERTAIN", ["/keypress/Right"])
        self.assertIsNone(op.validated_at)

    async def test_no_reply(self):
        await self.incomplete(b"")

    async def test_partial_head(self):
        await self.incomplete(b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n")

    async def test_missing_final_chunk(self):
        await self.incomplete(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n1\r\nx\r\n", 200)

    async def test_complete_rejection(self):
        async def reject(reader, writer):
            self.requests.append((writer, await reader.readuntil(b"\r\n\r\n")))
            writer.write(b"HTTP/1.1 503 Busy\r\nContent-Length: 0\r\n\r\n")
            await writer.drain()

        self.partial = reject
        with self.cancel_on_return():
            self.t.c.press("nav-right")
            await asyncio.wait_for(self.t.d.join(), 2)
        self.assertEqual(self.session.last.outcome, "complete")
        self.assertEqual(str(self.t.d.last_failure[1].error), "HTTP 503")
        await self.recover("FAILED", ["/keypress/Right"])

    async def test_body_complete_but_stream_exit_pending(self):
        stream = httpcore.AsyncHTTPConnection.stream

        @asynccontextmanager
        async def held(*args, **kwargs):
            async with stream(*args, **kwargs) as response:
                yield response
                self.blocked.set()
                await self.release.wait()

        with patch.object(httpcore.AsyncHTTPConnection, "stream", held):
            self.t.c.press("nav-right")
            await asyncio.wait_for(self.blocked.wait(), 2)
            self.assertEqual(self.session.last.received, 2)
            self.assertIsNone(self.session.last.validated_at)
            self.t.d.cancel()
            await asyncio.wait_for(self.t.d.join(), 2)
        await self.recover("UNCERTAIN", ["/keypress/Right"])

    async def test_deadline_at_stream_exit(self):
        stream = httpcore.AsyncHTTPConnection.stream

        @asynccontextmanager
        async def expired(*args, **kwargs):
            async with stream(*args, **kwargs) as response:
                yield response
            self.session.last.deadline = asyncio.get_running_loop().time()

        with patch.object(httpcore.AsyncHTTPConnection, "stream", expired), self.cancel_on_return():
            self.t.c.press("nav-right")
            await asyncio.wait_for(self.t.d.join(), 2)
        op = self.session.last
        self.assertGreaterEqual(op.validated_at, op.deadline)
        self.assertEqual(op.event, 9102)
        await self.recover("UNCERTAIN", ["/keypress/Right"])

    def deadline_after_validation(self):
        exchange = self.session._exchange

        async def completed(op, *args):
            response = await exchange(op, *args)
            # Place the cutoff between the two loop turns.
            op.deadline = asyncio.get_running_loop().time()
            return response

        return patch.object(self.session, "_exchange", completed)

    async def test_late_waiter_without_cancellation(self):
        with self.deadline_after_validation():
            self.t.c.activate("home")
            await asyncio.wait_for(self.t.drain(), 2)
        self.assertLess(self.session.last.validated_at, self.session.last.deadline)
        self.assertEqual(self.t.events[-1]["outcome"], "ACCEPTED")
        self.assertEqual(self.paths(), ["/keypress/Home"])

    async def test_waiter_after_deadline(self):
        with self.deadline_after_validation(), self.cancel_on_return():
            self.t.c.press("nav-right")
            await asyncio.wait_for(self.t.d.join(), 2)
        self.assertLess(self.session.last.validated_at, self.session.last.deadline)
        await self.recover("ACCEPTED", ["/keypress/Right"])

    async def test_delayed_retirement(self):
        finish = self.session._finish

        async def delayed(writer):
            self.blocked.set()
            await self.release.wait()
            await finish(writer)

        with patch.object(self.session, "_finish", delayed), self.cancel_on_return():
            self.t.c.press("nav-right")
            await asyncio.wait_for(self.blocked.wait(), 2)
            self.assertTrue(self.session.recovery_required)
            self.assertEqual(self.session.last.outcome, "complete")
            self.assertEqual(self.t.d.status()["outstanding"], 1)
            self.release.set()
            await asyncio.wait_for(self.t.d.join(), 2)
        await self.recover("ACCEPTED", ["/keypress/Right"])

    async def test_cancelled_recipe_stays_stopped(self):
        room = self.t.d.room
        home = room.actions["home"]
        recipe = replace(room.custom_actions[0], steps=(home, home))
        # The dispatcher identifies the selected room by snapshot identity.
        dispatcher = self.t.d
        key = dispatcher.room_id(room)
        dispatcher.room = replace(room, custom_actions=(recipe,))
        dispatcher._config = replace(dispatcher._config,
                                     rooms={**dispatcher._config.rooms, key: dispatcher.room})
        with self.cancel_on_return():
            self.t.c.run_selected()
            await asyncio.wait_for(self.t.d.join(), 2)
        self.assertEqual(self.t.events[-1]["outcome"], "ACCEPTED")
        self.assertEqual(self.t.d.status()["outstanding"], 0)
        self.assertEqual(self.paths(), ["/keypress/Home"])

    async def test_original_owner_after_selection(self):
        async with asyncio.timeout(2):
            await self.t.establish("Right")
            owner = self.t.c._gestures["nav-right"].target
            self.t.c.select(base.DEN)
            self.t.d.cancel()
            self.t.release("nav-right")
            await self.t.up_result.wait()
            await self.t.drain()
        self.assertIsNone(owner.button)
        self.assertFalse(owner.unknown)
        self.assertEqual(self.paths(), ["/keypress/Right", "/keydown/Right", "/keyup/Right"])
        rows = [e for e in self.t.events if e["event"] == "http"]
        self.assertTrue(all(e["destination"] == self.t.destinations[self.session] for e in rows))

    async def test_missed_window(self):
        press = self.t.c.press

        def late(action):
            ticket = press(action)
            self.t.c._gestures[action].due = 0
            return ticket

        with patch.object(self.t.c, "press", late):
            with self.assertRaisesRegex(RuntimeError, "Missed pre-promotion"):
                await self.t.run()
        self.assertFalse(self.t.c._pressed)
        self.assertFalse(self.t._roku[self.session.endpoint].button)
        self.assertEqual(self.session.last.cleanup, "closed")
        self.assertEqual(self.paths(), ["/keypress/Right"])

    async def test_missed_window_with_debt(self):
        drain = self.t.drain

        async def resume_after_down():
            await self.t.down_result.wait()
            await drain()

        with patch.object(self.t, "drain", resume_after_down):
            with self.assertRaisesRegex(RuntimeError, "Missed pre-promotion"):
                await self.t.run()
        self.assertIn("coverage", self.t.failures())
        self.assertFalse(self.t.events[-1]["debt"])
        self.assertEqual(self.t.events[-1]["cleanup"], "closed")
        self.assertEqual(self.paths(), ["/keypress/Right", "/keydown/Right", "/keyup/Right"])


class FailedClose(Race):
    async def close_trial(self):
        with self.assertRaises(ExceptionGroup) as errors:
            await self.t.close()
        self.assertIsInstance(errors.exception.exceptions[0], RetirementError)

    async def test_failed_retirement(self):
        close = httpcore.AsyncHTTPConnection.aclose

        async def failed(conn):
            await close(conn)
            raise OSError("injected close failure")

        with patch.object(httpcore.AsyncHTTPConnection, "aclose", failed), self.cancel_on_return():
            self.t.c.press("nav-right")
            await asyncio.wait_for(self.t.d.join(), 2)
        self.assertEqual(self.t.events[-1]["outcome"], "ACCEPTED")
        self.assertIsInstance(self.t.d.last_cleanup_error[1], RetirementError)
        self.assertEqual(self.session.last.cleanup, "failed")
        self.assertEqual(self.t.d.status()["outstanding"], 0)
        self.t.release("nav-right")
        with self.assertRaises(RetirementError):
            await self.session.request("GET", b"/blocked")
        self.assertEqual(self.paths(), ["/keypress/Right"])
