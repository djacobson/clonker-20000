"""Linux loopback and deterministic callback/fault injection."""

import asyncio
import errno
import os
import unittest
from time import monotonic as now, monotonic_ns
from unittest.mock import patch

from clonker.devices.denon import Denon
from clonker.net.tcp import Session
from clonker.net.tcp_async import Readiness
from clonker.net.tcp_native import NativeSession
from readiness_021 import peer, echo


class Qualification(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.loop = asyncio.get_running_loop()
        self.s = Session()
        self.addCleanup(self.s.retire)

    async def connect(self, ready, address):
        s = self.s
        s.begin(address, now()+1)
        while s.pending:
            s.service(0)
            if s.pending:
                await ready.wait()

    async def test_contract(self):
        s = self.s
        with self.assertRaises(RuntimeError):
            s.fileno()
        with self.assertRaises(TypeError):
            Readiness(NativeSession())
        with self.assertRaises(ValueError):
            Readiness(s, "other")
        with self.assertRaises(ValueError):
            Readiness(s, idle=0)
        r = Readiness(s)
        with peer(echo) as (address, _), s:
            await self.connect(r, address)
            fd = s.fileno()
            self.assertFalse(os.get_blocking(fd))
            with s.take() as sock:
                self.assertEqual(fd, sock.fileno())
                with self.assertRaises(RuntimeError):
                    s.fileno()

    async def test_silent_connect(self):
        for mode in ("POLL", "EVENT"):
            s = self.s
            r = Readiness(s, mode, active=5)
            with patch.object(s, "_connect_ex", return_value=errno.EINPROGRESS), \
                    patch.object(self.loop, "add_writer"):
                op = s.begin(("127.0.0.1", 1), now()+.025)
                async with asyncio.timeout(1):
                    while now() < op.deadline:
                        await r.wait(idle=True)
                with self.assertRaises(TimeoutError):
                    s.service(0)
                self.assertEqual(op.outcome, "failed")
                self.assertIsNone(s.endpoint)

    async def test_admission(self):
        for mode in ("POLL", "EVENT"):
            s = self.s
            r = Readiness(s, mode, idle=5)
            with peer(echo) as (address, logs), s:
                await self.connect(r, address)
                work = []
                for reason in ("before", "idle", "read", "timer"):
                    def publish():
                        work.append(reason.encode())
                        if reason in ("read", "timer"):
                            r._notify(r._ticket, reason)
                        r.wake()
                        r.wake()

                    if reason == "before":
                        publish()
                    else:
                        self.loop.call_soon(publish)
                    async with asyncio.timeout(1):
                        await r.wait(idle=True)
                    data = work.pop()
                    op = s.start_write(data, now()+1)
                    reply = s.service(0) or b""
                    while len(reply) < len(data):
                        await r.wait(op.deadline)
                        self.assertLess(now(), op.deadline)
                        reply += s.service(0) or b""
                    self.assertEqual(reply, data)
                    self.assertEqual(op.accepted, len(data))
                self.assertEqual(r.counts["signals"], 8)
            self.assertEqual(b"".join(x for _, x in logs[0][1]), b"beforeidlereadtimer")

    async def test_unwind(self):
        s, loop = self.s, self.loop
        r = Readiness(s)
        with peer(echo) as (address, logs), s:
            await self.connect(r, address)
            fd = s.fileno()
            op = s.start_write(b"never", now()+1)
            install = loop.add_writer

            def broken(*args):
                install(*args)
                raise OSError("writer")

            with patch.object(loop, "add_writer", broken):
                with self.assertRaisesRegex(OSError, "writer"):
                    await r.wait()
            self.assertEqual(r.counts["registration_failed"], 1)
            self.assertFalse(loop.remove_reader(fd))
            self.assertFalse(loop.remove_writer(fd))

            remove = loop.remove_writer

            def secondary(fd):
                remove(fd)
                raise OSError("cleanup")

            with patch.object(loop, "add_writer", broken), patch.object(loop, "remove_writer", secondary):
                with self.assertRaisesRegex(OSError, "writer") as caught:
                    await r.wait()
            self.assertIn("secondary", caught.exception.__notes__[0])
            self.assertFalse(loop.remove_reader(fd))

            def cancel(*args):
                install(*args)
                asyncio.current_task().cancel()

            with patch.object(loop, "add_writer", cancel):
                with self.assertRaises(asyncio.CancelledError):
                    await asyncio.create_task(r.wait())
            self.assertFalse(loop.remove_reader(fd))
            self.assertFalse(loop.remove_writer(fd))
            task = asyncio.create_task(r.wait(now()+2))
            await asyncio.sleep(0)
            with self.assertRaises(RuntimeError):
                await r.wait()
            old = r._ticket
            r._notify(old, "write")
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            loop.call_soon(r._notify, old, "timer")
            s.retire()
            await asyncio.sleep(0)
            self.assertEqual(r.counts["stale"], 1)
            self.assertEqual(op.outcome, "cancelled")
        self.assertFalse(any(log for _, log in logs))

    async def test_owner_shutdown(self):
        for mode in ("EVENT", "POLL"):
            r = Readiness(self.s, mode)
            armed = asyncio.Event()

            async def owner():
                with self.s:
                    await self.connect(r, address)
                    fd = self.s.fileno()
                    armed.set()
                    try:
                        await r.wait(now()+30, idle=True)
                    finally:
                        self.assertFalse(self.loop.remove_reader(fd))
                        self.assertFalse(self.loop.remove_writer(fd))

            with peer(echo) as (address, _):
                async with asyncio.timeout(2):
                    task = asyncio.create_task(owner())
                    await armed.wait()
                    task.cancel()
                    with self.assertRaises(asyncio.CancelledError):
                        await task
                    self.assertIsNone(self.s.endpoint)

    async def test_denon(self):
        for mode in ("POLL", "EVENT"):
            d = Denon(adaptive_pacing=True)
            r = Readiness(d.session, mode)
            reports = []
            with peer(echo) as ((host, port), logs):
                try:
                    d.select(host, tcp_port=port)
                    async with asyncio.timeout(2):
                        for i in range(3):
                            op = d.start("MVUP", now()+1, observed_ns=monotonic_ns())
                            while d.pending:
                                reports.extend(d.service(0))
                                if d.pending:
                                    if d.session.connected and op.write is None:
                                        await r.wait(min(op.deadline, op.eligible))
                                    else:
                                        await r.wait(op.deadline)
                            self.assertEqual(op.outcome, "complete")
                            self.assertGreaterEqual(op.write.started, op.eligible)
                        while len(reports) < 3:
                            await r.wait(idle=True)
                            reports.extend(d.service(0))
                finally:
                    d.close()
            self.assertEqual(reports, [b"MVUP"]*3)
            self.assertEqual(len(logs), 1)
            self.assertEqual(b"".join(x for _, x in logs[0][1]), b"MVUP\r"*3)


if __name__ == "__main__":
    unittest.main()
