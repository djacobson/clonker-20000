"""Non-interactive loopback qualification, including a pseudo-terminal."""

import asyncio
import contextlib
import io
import logging
import os
import pty
import ssl
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from websockets.exceptions import ConnectionClosed, InvalidStatus

from . import qualify_lg as q
from .peer_053 import identities
from .simulated_lg import Peer, Rejected, Session


def now():
    return asyncio.get_running_loop().time()


def owners():
    directory = Path("/proc/self/fd")
    sockets = {os.readlink(p) for p in directory.iterdir() if p.is_socket()}
    return len(os.listdir(directory)), sockets, asyncio.all_tasks()


class Cases(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        asyncio.get_running_loop().set_debug(False)
        self.before = owners()
        self.end = now() + 5

    async def asyncTearDown(self):
        await asyncio.sleep(0.02)
        after = owners()
        self.assertEqual(self.before[:2], after[:2])
        self.assertEqual(len(self.before[2]), len(after[2]))
        print(
            "fd/socket/task",
            *((row[0], len(row[1]), len(row[2])) for row in (self.before, after)),
        )

    async def test_registration(self):
        client, tls, _ = identities("test")
        for ctx, server in ((None, None), (client, tls)):
            for decision, key, error in (
                ("approve", None, None),
                ("refuse", None, Rejected),
                ("timeout", None, TimeoutError),
                ("wrong", "synthetic-only", Rejected),
                ("prompt", "synthetic-only", Rejected),
                ("approve", "bad", Rejected),
            ):
                async with Peer(decision).run(server) as peer:
                    session = Session(peer.endpoint, ctx)
                    with (
                        self.assertRaises(error) if error else contextlib.nullcontext()
                    ):
                        async with session.start(
                            now() + (0.15 if decision == "timeout" else 1), key
                        ) as new:
                            self.assertEqual(new, "synthetic-only")

    async def test_association(self):
        async with Peer().run() as peer:
            s = Session(peer.endpoint, None)
            async with s.start(self.end):
                start = now()
                a, b = await s.send(self.end), await s.send(self.end)
                self.assertEqual(await peer.requests.get(), a[1])
                self.assertEqual(await peer.requests.get(), b[1])
                with self.assertRaises(BlockingIOError):
                    await s.pointer(self.end)
                for rid in (None, "wrong", "unsolicited", b[1], b[1]):
                    await peer.reply(rid, returnValue=True)
                self.assertTrue((await s.receive(b, self.end))["returnValue"])
                self.assertFalse(a[2].done())
                with self.assertRaises(TimeoutError):
                    await s.receive(a, now() + 0.02)
                await peer.reply(a[1])
                for kind, data in (
                    ("response", {}),
                    ("response", {"returnValue": False}),
                    ("error", {}),
                ):
                    ticket = await s.send(self.end)
                    await peer.reply(ticket[1], kind, **data)
                    with (
                        self.assertRaises(Rejected)
                        if data or kind == "error"
                        else contextlib.nullcontext()
                    ):
                        await s.receive(ticket, self.end)
                self.assertEqual(s.ignored, 5)
                print("first local ms", round((a[0] - start) * 1000, 3))
                for _ in range(8):
                    await s.send(self.end)
                with self.assertRaises(BlockingIOError):
                    await s.send(self.end)
            self.assertFalse(s.pending)

    async def test_pointer_idle_and_disconnect(self):
        client, tls, _ = identities("peer")
        for ctx, server in ((None, None), (client, tls)):
            async with Peer().run(server) as peer:
                s = Session(peer.endpoint, ctx)
                async with s.start(self.end):
                    await s.pointer(self.end)
                    await asyncio.sleep(0.03)
                    for ws in (s.parent, s.child):
                        await (await ws.ping())
                    await s.button("MENU", self.end)
                    self.assertEqual(
                        await peer.buttons.get(), "type:button\nname:MENU\n\n"
                    )
                    pending = await s.send(self.end)
                    peer.parent.transport.abort()
                    await s.child.wait_closed()
                    self.assertTrue(pending[2].cancelled())
                    with self.assertRaises(ConnectionError):
                        await s.button("RIGHT", self.end)
                fresh = Session(peer.endpoint, ctx)
                async with fresh.start(self.end):
                    ticket = await fresh.send(self.end)
                    await peer.reply(pending[1])
                    await peer.reply(ticket[1])
                    await fresh.receive(ticket, self.end)
                    self.assertEqual(fresh.ignored, 1)
                    await fresh.pointer(self.end)
                    await fresh.button("BACK", self.end)
                    await peer.buttons.get()
                    peer.child.transport.abort()
                    await fresh.child.wait_closed()
                    with self.assertRaises(ConnectionClosed):
                        await fresh.button("MENU", self.end)
                    self.assertFalse(fresh.active)
                    self.assertTrue(peer.buttons.empty())

    async def test_destinations(self):
        client, tls, _ = identities("test")
        async with Peer().run(tls) as peer:
            s = Session(peer.endpoint, client)
            async with s.start(self.end):
                base = peer.endpoint.origin
                for url in (
                    base,
                    base + "/#x",
                    base + "//evil",
                    base + "/\n",
                    base + "/\\evil",
                    base.replace("127", "128") + "/",
                    base.replace("wss", "ws") + "/",
                    base.replace("127", "user@127") + "/",
                    base + "1/x",
                ):
                    peer.pointer_url = url
                    with self.assertRaises(ValueError):
                        await s.pointer(self.end)
                self.assertIsNone(peer.child)

    async def test_redirect(self):
        calls = []

        def redirect(ws, request):
            calls.append(1)
            response = ws.respond(302, "private")
            response.headers["Location"] = peer.endpoint.origin + "/secret"
            return response

        async with Peer().run(process_request=redirect) as peer:
            with self.assertRaises(InvalidStatus):
                await q.inspect(peer.endpoint)
        self.assertEqual(len(calls), 1)

    async def test_certificate_change(self):
        # Both identities verify for loopback. Rotate at either verified
        # probe or at upgrade, including after a policy already succeeded.
        for change, phase in ((2, "first"), (3, "second"), (4, "upgrade")):
            with self.subTest(phase=phase):
                await self.check_rotation(change, phase)

    async def check_rotation(self, change, phase):
        client, initial, _ = identities("initial")
        other, replacement, _ = identities("replacement")
        client.load_verify_locations(cadata=other.get_ca_certs(binary_form=True)[0])
        connections = 0

        def rotate(tls, name, context):
            nonlocal connections
            connections += 1
            if connections >= change:
                tls.context = replacement

        initial.sni_callback = rotate
        output = io.StringIO()
        async with Peer().run(initial) as peer:
            with (
                self.assertLogs("lg.simulator", logging.ERROR),
                contextlib.redirect_stdout(output),
                self.assertRaises(q.LeafMismatch),
            ):
                await q.inspect(peer.endpoint, {"first": client, "second": client})
            self.assertEqual(connections, change)
            if phase == "upgrade":
                await asyncio.wait_for(peer.parent.wait_closed(), 1)
            else:
                self.assertIsNone(peer.parent)
        self.assertIn(
            f'"event": "leaf_mismatch", "phase": "{phase}"', output.getvalue()
        )
        self.assertNotIn('"event": "complete"', output.getvalue())

    async def test_wrong_identity(self):
        with patch("engineering.probes.peer_053.HOST", "127.0.0.2"):
            client, tls, _ = identities("wrong-ip")
        output = io.StringIO()
        async with Peer().run(tls) as peer:
            with (
                self.assertLogs("lg.simulator", logging.ERROR),
                contextlib.redirect_stdout(output),
                self.assertRaises(PermissionError),
            ):
                await q.inspect(peer.endpoint, {"lab": client})
            self.assertIsNone(peer.parent)
            self.assertIn('"ip_match": false', output.getvalue())
            self.assertIn('"code": 64', output.getvalue())

    async def test_stalled_upgrade(self):
        closed = asyncio.Event()

        async def stall(reader, writer):
            try:
                await reader.read()
            finally:
                writer.close()
                await writer.wait_closed()
                closed.set()

        async with await asyncio.start_server(stall, "127.0.0.1", 0) as server:
            endpoint = q.Endpoint("ws", "127.0.0.1", server.sockets[0].getsockname()[1])
            with self.assertRaises(TimeoutError):
                await q.inspect(endpoint, seconds=0.08)
            await asyncio.wait_for(closed.wait(), 1)

    async def test_cancel_open(self):
        seen = asyncio.Event()
        closed = asyncio.Event()

        async def stall(reader, writer):
            try:
                await reader.readexactly(1)
                seen.set()
                await reader.read()
            finally:
                writer.close()
                await writer.wait_closed()
                closed.set()

        async with await asyncio.start_server(stall, "127.0.0.1", 0) as server:
            endpoint = q.Endpoint(
                "wss", "127.0.0.1", server.sockets[0].getsockname()[1]
            )
            task = asyncio.create_task(q.inspect(endpoint))
            await asyncio.wait_for(seen.wait(), 1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            await asyncio.wait_for(closed.wait(), 1)

    async def test_inspection(self):
        client, tls, expired = identities("private")
        wrong = identities("other")[0]
        q.contexts()
        for server, ctx, ok in (
            (None, None, True),
            (tls, client, True),
            (tls, wrong, False),
            (expired, client, False),
        ):
            output = io.StringIO()
            async with Peer().run(server) as peer:
                with (
                    contextlib.redirect_stdout(output),
                    (
                        self.assertLogs("lg.simulator", logging.ERROR)
                        if server
                        else contextlib.nullcontext()
                    ),
                    (
                        contextlib.nullcontext()
                        if ok
                        else self.assertRaises(PermissionError)
                    ),
                ):
                    await q.inspect(peer.endpoint, {"lab": ctx})
                self.assertEqual(peer.parent is not None, ok)
                self.assertFalse(peer.registered)
                for secret in ("private", "127.0.0.1", "synthetic-only"):
                    self.assertNotIn(secret, output.getvalue())
                if server:
                    self.assertIn("sha256", output.getvalue())
                    self.assertIn('"ip_match": true', output.getvalue())
                    unsafe = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                    unsafe.check_hostname = False
                    unsafe.verify_mode = ssl.CERT_NONE
                    with self.assertRaises(PermissionError):
                        await q.open_ws(peer.endpoint, unsafe)
            print(output.getvalue())

    async def test_cancel_nested(self):
        entered = asyncio.Event()

        async def stuck():
            entered.set()
            await asyncio.Future()

        child = Mock(
            close=AsyncMock(side_effect=stuck),
            wait_closed=AsyncMock(side_effect=OSError),
        )
        child.transport.abort.side_effect = OSError

        async def operation():
            async with (
                Peer().run() as peer,
                q.owned(q.open_ws(peer.endpoint, None), "parent") as parent,
            ):
                self.parent = parent
                async with q.owned(asyncio.sleep(0, result=child), "child"):
                    raise ValueError

        task = asyncio.create_task(operation())
        await entered.wait()
        for _ in range(5):
            task.cancel()
            await asyncio.sleep(0.01)
        with self.assertRaises(asyncio.CancelledError):
            await task
        child.transport.abort.assert_called_once()
        self.assertTrue(self.parent.transport.is_closing())

    async def test_cancel_real(self):
        async with Peer().run() as peer:
            s = Session(peer.endpoint, None)

            async def operation():
                async with s.start(self.end):
                    await s.pointer(self.end)
                    await s.receive(await s.send(self.end), self.end)

            task = asyncio.create_task(operation())
            await peer.requests.get()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertFalse(s.pending)
            self.assertTrue(s.child.transport.is_closing())
            self.assertTrue(s.parent.transport.is_closing())


class Operator(unittest.TestCase):
    def test_no_pipe(self):
        with open(os.devnull) as stream, self.assertRaises(PermissionError):
            q.confirm("den", stream.fileno())

    def test_terminal(self):
        master, slave = pty.openpty()
        try:
            for target, (name, *_) in q.TARGETS.items():
                waits = []

                def answer(r, w, x, timeout, name=name, waits=waits):
                    os.write(
                        master, ([name, "INSPECT", "START"][len(waits)] + "\n").encode()
                    )
                    waits.append(timeout)
                    return r, w, x

                with patch.object(q.select, "select", answer):
                    q.confirm(target, slave)
                self.assertEqual(waits, [30, 30, 15])
            with (
                patch.object(q.select, "select", return_value=([], [], [])),
                self.assertRaises(TimeoutError),
            ):
                q.confirm("den", slave)
            waits.clear()
            with (
                patch.object(q.select, "select", answer),
                self.assertRaises(PermissionError),
            ):
                q.confirm("sunroom", slave)
        finally:
            os.close(master)
            os.close(slave)

    def test_invocation(self):
        for target in q.TARGETS:
            args = ["qualify_lg", "--target", target, "--case", "inspect"]
            endpoint = q.Endpoint("ws", "127.0.0.1", 3000)
            with (
                patch.object(q.sys, "argv", args),
                patch.object(q, "profile", return_value=endpoint),
                patch.object(q, "confirm") as confirm,
                patch.object(q, "inspect") as inspect,
                patch.object(q.logging, "disable"),
                patch.object(q.sys, "stdin", Mock()),
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                confirm.side_effect = PermissionError("private")
                self.assertEqual(q.main(), 1)
                inspect.assert_not_called()
                confirm.side_effect = None
                self.assertIsNone(q.main())
                inspect.assert_awaited_once_with(endpoint)
                self.assertNotIn("private", output.getvalue())

    def test_private(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "den"
            for value in (
                "SUNROOM-G1 10.0.0.1",
                "DEN-C6H localhost",
                "DEN-C6H 8.8.8.8",
                "DEN-C6H 10.0.0.1:3001",
            ):
                path.write_text(value)
                path.chmod(0o600)
                with self.assertRaises(ValueError):
                    q.profile("den", root)
            path.write_text("DEN-C6H 10.0.0.1")
            self.assertEqual(q.profile("den", root).origin, "wss://10.0.0.1:3001")
            path.chmod(0o644)
            with self.assertRaises(PermissionError):
                q.profile("den", root)
