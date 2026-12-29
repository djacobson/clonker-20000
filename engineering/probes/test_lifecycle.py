"""Controlled retained LG connections and transport retirement. Loopback only."""

import asyncio
from contextlib import asynccontextmanager
import unittest
from unittest.mock import patch

from websockets.asyncio.client import ClientConnection

from clonker.devices import lg_webos as lg
from clonker.net import websocket
from clonker.net.websocket import Cleanup, Failure
from .qualify_046 import until
from .simulated_lg import POINTER, STATUS
from .test_pointer import end
from .test_registration import Peer, adapter, resources
from .test_tls_identity import Certificates


class Lifecycle(Certificates, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.baseline = resources()
        self.enterContext(patch.object(lg, "ANCHOR", self.anchor))

    async def asyncTearDown(self):
        await until(lambda: resources() == self.baseline)
        print("restored", self.baseline[0], len(self.baseline[1]), len(self.baseline[2]))

    @asynccontextmanager
    async def pair(self, secure=False, **options):
        async with Peer().run(self.servers["legacy"] if secure else None, **options) as peer:
            with patch.dict(lg._POINTER_PORTS, {peer.endpoint.scheme: peer.endpoint.port}):
                yield peer, adapter(peer)

    async def test_warm(self):
        for secure in (False, True):
            async with self.pair(secure) as (peer, owner), owner.session(end(10)) as session:
                for bad in ("", "down", "UP\n", "UP\rname:X", "UP\0", "Ü", "X" * 65):
                    with self.assertRaises(ValueError):
                        await session.button(bad, end())
                start = end(0)
                await session.prepare(end())
                cold = end(0) - start
                self.assertIsNone(session.last_use)
                self.assertTrue(peer.buttons.empty())
                ticket = asyncio.create_task(session.request(STATUS, end()))
                rid = await peer.requests.get()
                await peer.child.send("unsolicited")
                await until(lambda: session.unsolicited == 1)
                pong = await peer.child.ping()
                await asyncio.wait_for(pong, 2)
                baseline = resources()
                for idle in (0, .05, .25):
                    await asyncio.sleep(idle)
                    start = end(0)
                    result = await session.button("UP", end())
                    self.assertEqual(result.outcome, "local")
                    self.assertEqual(await peer.buttons.get(), "type:button\nname:UP\n\n")
                    print(peer.endpoint.scheme, "cold ms", round(cold*1000, 2), "idle", idle,
                          "warm to peer ms", round((end(0)-start)*1000, 2))
                    self.assertEqual(resources(), baseline)
                self.assertFalse(ticket.done())
                await peer.reply(rid, volume=1)
                self.assertEqual(await ticket, {"volume": 1})
                self.assertEqual(peer.uris, [POINTER, STATUS])
                self.assertEqual(peer.registrations, 1)
                self.assertEqual(peer.targets, ["/", peer.target])
                self.assertTrue(peer.buttons.empty())
                self.assertFalse(session.pending)
            self.assertEqual(owner.cleanup, dict(parent=Cleanup.RETIRED, pointer=Cleanup.RETIRED))

    async def test_order(self):
        for overlap in (False, True):
            async with self.pair() as (peer, owner), owner.session(end()) as session:
                peer.decision = "manual"
                earlier = asyncio.create_task(session.request(STATUS, end()))
                first = await peer.requests.get()
                prepare = asyncio.create_task(session.prepare(end(), _overlap=overlap))
                await until(lambda: session.attempt is not None)
                if not overlap:
                    self.assertTrue(peer.discoveries.empty())
                    await peer.reply(first)
                await peer.reply(await peer.discoveries.get(), socketPath=peer.pointer_url)
                await prepare
                self.assertTrue(peer.buttons.empty())
                if overlap:
                    self.assertFalse(earlier.done())
                    await peer.reply(first)
                await earlier
                await asyncio.gather(*(session.button(n, end()) for n in ("A", "B", "C")))
                for n in "ABC":
                    self.assertEqual(await peer.buttons.get(), f"type:button\nname:{n}\n\n")
                self.assertEqual(peer.uris, [STATUS, POINTER])

    async def test_child_loss(self):
        for secure in (False, True):
            async with self.pair(secure) as (peer, owner), owner.session(end(10)) as session:
                work = asyncio.create_task(session.request(STATUS, end()))
                rid = await peer.requests.get()
                for i in range(5):
                    await session.button("DOWN", end(), _overlap=True)
                    self.assertEqual(await peer.buttons.get(), "type:button\nname:DOWN\n\n")
                    old = session.pointer
                    await peer.child.close(1011)
                    await until(session.maintenance.done)
                    self.assertFalse(old.closed_normally)
                    self.assertIs(old.cleanup, Cleanup.RETIRED)
                    self.assertIsNone(session.pointer)
                    self.assertIsNone(session.attempt)
                    peer.target = f"/next/{i}"
                    peer.pointer_url = peer.endpoint.origin + peer.target
                await peer.reply(rid)
                await work
                self.assertEqual(peer.registrations, 1)
                self.assertEqual(peer.uris, [STATUS] + [POINTER]*5)

    async def test_parent_loss(self):
        for secure in (False, True):
            async with self.pair(secure) as (peer, owner):
                async with owner.session(end()) as old:
                    await old.prepare(end())
                    task = asyncio.create_task(old.request(STATUS, end()))
                    stale = await peer.requests.get()
                    await peer.parent.close(1011)
                    with self.assertRaises(lg.SessionError):
                        await task
                    await until(old.reader.done)
                    await peer.child.wait_closed()
                    self.assertTrue(old.maintenance.done())
                    self.assertFalse(old.pending or old.operations)
                async with owner.session(end()) as new:
                    await peer.reply(stale)
                    await until(lambda: new.ignored == 1)
                    with self.assertRaises(lg.SessionError):
                        await old.button("UP", end())
                    await new.prepare(end())
                    self.assertTrue(peer.buttons.empty())
                self.assertEqual(peer.registrations, 2)

    async def test_cancel_open(self):
        entered, release = asyncio.Event(), asyncio.Event()

        async def stall(ws, request):
            if request.path != "/":
                entered.set()
                await release.wait()
                return ws.respond(403, "stop")

        async with self.pair(process_request=stall) as (peer, owner), owner.session(end()) as session:
            for discovery in (True, False):
                peer.decision = "manual" if discovery else "approve"
                receipt = lg.Transmission()
                task = asyncio.create_task(session.button("DOWN", end(), receipt=receipt))
                if discovery:
                    await peer.discoveries.get()
                else:
                    await entered.wait()
                task.cancel()
                if not discovery:
                    release.set()
                with self.assertRaises(asyncio.CancelledError):
                    await task
                if not discovery:
                    self.assertIs(owner.cleanup["pointer"], Cleanup.ABORTED)
                self.assertEqual(receipt.outcome, "not started")
                self.assertTrue(session.maintenance.done())
                self.assertTrue(session.active)
                self.assertFalse(session.pending or session.attempt)
            self.assertTrue(peer.buttons.empty())

    async def test_uncertain(self):
        async with self.pair() as (peer, owner), owner.session(end()) as session:
            await session.prepare(end())
            send = session.pointer.send

            async def stalled(message, deadline):
                await send(message, deadline)
                await asyncio.Future()

            receipt = lg.Transmission()
            with patch.object(session.pointer, "send", stalled):
                task = asyncio.create_task(session.button("ENTER", end(), receipt=receipt))
                self.assertEqual(await peer.buttons.get(), "type:button\nname:ENTER\n\n")
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            self.assertEqual(receipt.outcome, "uncertain")
            self.assertTrue(session.active and session.maintenance.done())
            self.assertTrue(peer.buttons.empty())
            self.assertEqual(peer.uris, [POINTER])

    async def test_retirement_barrier(self):
        entered, release = asyncio.Event(), asyncio.Event()
        original = websocket._close

        async def pause(ws):
            entered.set()
            await release.wait()
            return await original(ws)

        async def visit():
            async with owner.session(end()) as session:
                await session.prepare(end())

        async with self.pair() as (peer, owner):
            self.enterContext(patch.object(websocket, "_close", pause))
            task = asyncio.create_task(visit())
            await entered.wait()
            task.cancel()
            await asyncio.sleep(0)
            task.cancel()
            with self.assertRaises(RuntimeError):
                async with owner.session(end()):
                    self.fail()
            self.assertFalse(task.done())
            release.set()
            with self.assertRaises(asyncio.CancelledError):
                await task
            async with owner.session(end()):
                self.assertEqual(peer.registrations, 2)

    async def test_unresolved(self):
        original = websocket._close

        async def fault(ws):
            await original(ws)
            raise TimeoutError

        async with self.pair() as (peer, owner):
            with self.assertLogs(websocket.__name__), patch.object(websocket, "_close", fault):
                with self.assertRaisesRegex(RuntimeError, "primary"):
                    async with owner.session(end()) as session:
                        await session.prepare(end())
                        child = session.pointer
                        raise RuntimeError("primary")
            self.assertIs(child.cleanup, Cleanup.UNRESOLVED)
            self.assertEqual(set(owner.unresolved), {"parent", "pointer"})
            with self.assertRaises(lg.SessionError):
                async with owner.session(end()):
                    self.fail()
            self.assertEqual(peer.registrations, 1)

    async def test_abort(self):
        async def stall(ws):
            await asyncio.Future()

        async with self.pair() as (peer, owner):
            with patch.object(ClientConnection, "close", stall), self.assertLogs(websocket.__name__):
                with self.assertRaises(Failure):
                    async with owner.registered() as channel:
                        self.assertIs(channel.cleanup, Cleanup.PENDING)
                        with self.assertRaises(AttributeError):
                            channel.cleanup = Cleanup.RETIRED
            self.assertIs(channel.cleanup, Cleanup.ABORTED)
            self.assertFalse(channel.is_open)
            async with owner.registered():
                self.assertEqual(peer.registrations, 2)

    def test_pointer_policy(self):
        from .discover_lg import metadata

        host = "127.0.0.1"
        for scheme, port in (("ws", 3000), ("wss", 3001)):
            good = f"{scheme}://{host}:{port}/private?q=%20"
            for url in (good, good.replace(host, "127.0.0.2"),
                        good.replace(scheme, "wss" if scheme == "ws" else "ws"),
                        good + "%", good + "#", good.replace("q=%20", ""),
                        *(good.replace(f":{port}", alt) for alt in
                          ("", ":03000", ":3002", ":443", f":{6001-port}"))):
                evidence = metadata(url, host, scheme)
                self.assertEqual(evidence["policy_except_allowlist"]
                                 and evidence["port"] == port, url == good)
                if url == good:
                    self.assertEqual(lg._pointer_uri(url, host, scheme == "wss"), good)
                else:
                    with self.assertRaises(lg.SessionError):
                        lg._pointer_uri(url, host, scheme == "wss")

    async def test_connect(self):
        from . import discover_lg

        for secure in (False, True):
            async with self.pair(secure) as (peer, owner):
                with patch.object(discover_lg, "record") as report:
                    await discover_lg.connect(owner)
                events = {call.args[0]: call.kwargs for call in report.call_args_list}
                for phase in ("ready", "retained"):
                    self.assertEqual(events[phase], dict(same_generation=True, both_open=True))
                for role in ("parent_tls", "child_tls"):
                    self.assertIs(events["connection"][role], True if secure else None)
                self.assertGreaterEqual(events["quiet"]["duration_ms"], 1000)
                self.assertTrue(events["child_first"]["confirmed"])
                self.assertTrue(events["retirement"]["restored"])
                self.assertEqual(peer.targets, ["/", peer.target])
                self.assertEqual(peer.registrations, 1)
                self.assertEqual(peer.uris, [POINTER])
                self.assertTrue(peer.buttons.empty())
                self.assertNotIn("private", str(events))
                self.assertNotIn("127.0.0.1", str(events))

    async def test_connect_loss(self):
        from . import discover_lg

        async with self.pair() as (peer, owner):
            with patch.object(discover_lg, "record") as report:
                task = asyncio.create_task(discover_lg.connect(owner))
                await until(lambda: any(c.args[0] == "connection" for c in report.call_args_list))
                await peer.child.close()
                with self.assertRaises(ConnectionError):
                    await task
            events = {call.args[0]: call.kwargs for call in report.call_args_list}
            self.assertFalse(events["retained"]["both_open"])
            self.assertTrue(events["retirement"]["restored"])
            self.assertEqual(peer.targets, ["/", peer.target])

    async def test_connect_failure(self):
        from . import discover_lg

        attempts = []

        def reject(ws, request):
            if request.path != "/":
                attempts.append(request.path)
                return ws.respond(403, "private")

        async with self.pair(process_request=reject) as (peer, owner):
            with patch.object(discover_lg, "record") as report, self.assertRaises(Failure):
                await discover_lg.connect(owner)
            self.assertEqual(attempts, [peer.target])
            self.assertIs(owner.cleanup["parent"], Cleanup.RETIRED)
            self.assertFalse(owner.unresolved)
            self.assertTrue(report.call_args.kwargs["restored"])
            self.assertTrue(peer.buttons.empty())

    async def test_received_but_unrouted(self):
        from . import coexist

        received = asyncio.Event()
        release = asyncio.Event()
        receive = websocket.Channel.receive

        async def paused(channel, deadline):
            raw = await receive(channel, deadline)
            if isinstance(raw, str) and '"volume"' in raw:
                received.set()
                await release.wait()
            return raw

        async with self.pair() as (peer, owner):
            with (patch.object(websocket.Channel, "receive", paused),
                  patch.object(coexist, "record") as log):
                async with owner.session(end()) as session:
                    async def slow_consumer():
                        await received.wait()
                        self.assertFalse(next(iter(session.pending.values())).done())
                        try:
                            await session.button("MENU", end())
                        finally:
                            release.set()

                    async def answer():
                        await peer.reply(await peer.requests.get(), volume=17)

                    await session.prepare(end())
                    async with asyncio.TaskGroup() as group:
                        group.create_task(answer())
                        await coexist.alongside(session, "warm", end(), slow_consumer)
                    self.assertTrue(log.call_args.kwargs["operation_tx"])
                    self.assertFalse(log.call_args.kwargs["tcp_overlap"])
                    self.assertGreater(log.call_args.kwargs["parent_rx_bytes"], 0)

    async def test_coexistence(self):
        from . import coexist, discover_lg as probe

        self.enterContext(patch.object(probe, "observe"))
        log = self.enterContext(patch.object(coexist, "record", wraps=coexist.record))
        for secure, target in ((False, "sunroom"), (True, "den")):
            for order in ("drain", "status", "discovery"):
                async with self.pair(secure) as (peer, owner):
                    peer.decision = "manual"
                    baseline = order == "drain"
                    async with asyncio.timeout(10):
                        log.reset_mock()
                        task = asyncio.create_task(probe.connect(
                            owner, comparison="drain" if baseline else "overlap",
                            buttons=None if baseline else target))
                        try:
                            status = await peer.requests.get()
                            if baseline:
                                await asyncio.sleep(.04)
                                self.assertTrue(peer.discoveries.empty())
                                await peer.reply(status, volume=17)
                            discovery = await peer.discoveries.get()
                            self.assertNotEqual(status, discovery)
                            if order == "status":
                                await peer.reply(status, volume=17)
                            await peer.reply(discovery, socketPath=peer.pointer_url)
                            if order == "discovery":
                                await peer.reply(status, volume=17)
                            if not baseline:
                                warm = await peer.requests.get()
                                for index, (name, _) in enumerate(probe.SEQUENCES[target]):
                                    self.assertEqual(await peer.buttons.get(),
                                                     f"type:button\nname:{name}\n\n")
                                    if index == 0:
                                        await peer.reply(warm, volumeStatus={"volume": 17})
                            await task
                        finally:
                            task.cancel()
                            await asyncio.gather(task, return_exceptions=True)
                    self.assertEqual(peer.registrations, 1)
                    self.assertEqual(peer.targets, ["/", peer.target])
                    cold = log.call_args_list[0].kwargs
                    expected = ["status", "discovery"]
                    if order == "discovery":
                        expected.reverse()
                    self.assertEqual(cold["reply_order"], expected)
                    self.assertEqual(cold["tcp_overlap"], not baseline)
                    if not baseline:
                        warm = log.call_args.kwargs
                        self.assertEqual(warm["phase"], "warm")
                        self.assertEqual(warm["generation"], cold["generation"])
                        self.assertTrue(warm["tcp_overlap"])
                    self.assertEqual(peer.uris, [coexist.STATUS, POINTER] +
                                     ([] if baseline else [coexist.STATUS]))
                    self.assertTrue(peer.buttons.empty())

    async def test_bad_status_stops_before_buttons(self):
        from . import discover_lg as probe

        async with self.pair() as (peer, owner):
            with patch.object(probe, "observe") as observe:
                async with asyncio.TaskGroup() as group:
                    async def reject():
                        await peer.reply(await peer.requests.get(), wrong=True)

                    group.create_task(reject())
                    with self.assertRaises(ValueError):
                        await probe.connect(owner, comparison="overlap", buttons="sunroom")
                observe.assert_not_called()
                self.assertTrue(peer.buttons.empty())
                self.assertFalse(owner.unresolved)

    async def test_buttons(self):
        from . import discover_lg as probe

        for secure, target, names, tokens in (
            (False, "sunroom", ("MENU", "MENU"), ("OPEN", "CLOSED")),
            (True, "den", ("DOWN", "BACK"), ("MOVED", "CLOSED")),
        ):
            async with self.pair(secure) as (peer, owner):
                with (patch.object(probe, "record") as log,
                      patch.object(probe, "observe") as observe):
                    await probe.connect(owner, buttons=target)
                self.assertEqual([c.args[0] for c in observe.await_args_list],
                                 ["READY", *tokens])
                self.assertEqual(peer.targets, ["/", peer.target])
                self.assertEqual(peer.registrations, 1)
                self.assertEqual(peer.uris, [POINTER])
                for name in names:
                    self.assertEqual(peer.buttons.get_nowait(), f"type:button\nname:{name}\n\n")
                self.assertTrue(peer.buttons.empty())
                events = {c.args[0]: c.kwargs for c in log.call_args_list}
                self.assertTrue(events["child_first"]["confirmed"])
                self.assertTrue(events["retirement"]["restored"])
                self.assertGreaterEqual(events["quiet"]["duration_ms"], 1000)
                self.assertEqual(events["button"]["outcome"], "local")
                self.assertNotIn("private", str(log.call_args_list))

    async def test_observation_tty(self):
        import os
        import pty
        from . import discover_lg as probe

        master, slave = pty.openpty()
        with os.fdopen(master), os.fdopen(slave) as tty, patch.object(probe.sys, "stdin", tty):
            loop = asyncio.get_running_loop()
            os.write(master, b"OPEN\n")
            with self.assertRaises(TimeoutError):
                await probe.observe("OPEN", loop.time() + .05)
            for answer in (b"STOP\n", b"UNEXPECTED\n"):
                loop.call_soon(os.write, master, answer)
                with self.assertRaises(PermissionError):
                    await probe.observe("OPEN", loop.time() + 1)
            loop.call_soon(os.write, master, b"OPEN\n")
            await probe.observe("OPEN", loop.time() + 1)

    async def test_buttons_not_ready(self):
        from . import discover_lg as probe

        async with self.pair(True) as (peer, owner):
            with (patch.object(probe, "record") as log,
                  patch.object(probe, "observe", side_effect=PermissionError),
                  self.assertRaises(PermissionError)):
                await probe.connect(owner, buttons="den")
            self.assertTrue(peer.buttons.empty())
            self.assertTrue(log.call_args.kwargs["restored"])

    async def test_buttons_stop(self):
        from . import discover_lg as probe

        for failure in (PermissionError, TimeoutError, asyncio.CancelledError, ConnectionError):
            async with self.pair(failure is ConnectionError) as (peer, owner):
                async def stop(token, deadline):
                    if token == "READY":
                        return
                    if failure is ConnectionError:
                        await peer.child.close()
                        await asyncio.sleep(.05)
                        return
                    raise failure

                with (patch.object(probe, "record") as log,
                      patch.object(probe, "observe", stop), self.assertRaises(failure)):
                    await probe.connect(owner, buttons="sunroom")
                self.assertEqual(peer.buttons.qsize(), 1)
                self.assertEqual(peer.targets, ["/", peer.target])
                self.assertTrue(log.call_args.kwargs["restored"])

    async def test_buttons_uncertain(self):
        from . import discover_lg as probe

        send = websocket.Channel.send

        async def uncertain(channel, message, deadline):
            await send(channel, message, deadline)
            if message.startswith("type:button"):
                raise ConnectionError

        async with self.pair() as (peer, owner):
            with (patch.object(probe, "observe"),
                  patch.object(websocket.Channel, "send", uncertain),
                  patch.object(probe, "record") as log, self.assertRaises(ConnectionError)):
                await probe.connect(owner, buttons="sunroom")
            self.assertEqual(peer.buttons.qsize(), 1)
            self.assertEqual(peer.targets, ["/", peer.target])
            self.assertIn("uncertain", str(log.call_args_list))
            self.assertTrue(log.call_args.kwargs["restored"])

    def test_buttons_permission(self):
        from . import discover_lg

        for target, token in (("sunroom", "SUNROOM-G1"), ("den", "DEN-C6H")):
            with (patch.object(discover_lg.sys, "argv", ["probe", "--buttons", target]),
                  patch.object(discover_lg, "profile"),
                  patch.object(discover_lg, "select_device") as select,
                  patch.object(discover_lg, "confirm", side_effect=PermissionError) as gate,
                  patch.object(lg, "Adapter") as adapter_class):
                select.return_value.client_key = "saved"
                self.assertEqual(discover_lg.main(), 1)
                self.assertEqual(gate.call_args.args[1],
                                 ((token, 30), ("BUTTONS", 30), ("START", 15)))
                adapter_class.assert_not_called()

    def test_connect_permission(self):
        from . import discover_lg

        for target, token in (("sunroom", "SUNROOM-G1"), ("den", "DEN-C6H")):
            with (patch.object(discover_lg.sys, "argv", ["probe", "--connect", target]),
                  patch.object(discover_lg, "profile"),
                  patch.object(discover_lg, "select_device") as select,
                  patch.object(discover_lg, "confirm", side_effect=PermissionError) as gate,
                  patch.object(lg, "Adapter") as adapter_class):
                select.return_value.client_key = "saved"
                self.assertEqual(discover_lg.main(), 1)
                self.assertEqual(gate.call_args.args[1],
                                 ((token, 30), ("CONNECT", 30), ("START", 15)))
                adapter_class.assert_not_called()

    async def test_discovery_only(self):
        from . import discover_lg

        for secure in (False, True):
            async with self.pair(secure) as (peer, owner):
                peer.decision = "manual"
                with patch.object(discover_lg, "record") as report:
                    task = asyncio.create_task(discover_lg.discover(owner))
                    rid = await asyncio.wait_for(peer.discoveries.get(), 2)
                    self.assertTrue(peer.registered)
                    await peer.reply("unrelated", socketPath="invalid")
                    await peer.reply(rid, socketPath=peer.pointer_url)
                    await task
                self.assertEqual(peer.targets, ["/"])
                self.assertEqual(peer.uris, [POINTER])
                self.assertTrue(peer.buttons.empty())
                evidence, cleanup = report.call_args_list
                self.assertEqual(evidence.kwargs["port"], peer.endpoint.port)
                self.assertEqual(evidence.kwargs["scheme"], peer.endpoint.scheme)
                for field in ("policy_except_allowlist", "path_ok", "query_present", "host_match"):
                    self.assertTrue(evidence.kwargs[field])
                self.assertTrue(cleanup.kwargs["restored"])
                self.assertNotIn("private", str(report.call_args_list))
                self.assertNotIn("127.0.0.1", str(report.call_args_list))

    async def test_discovery_stop(self):
        from . import discover_lg

        for url, field, expected in (
            ("ws://127.0.0.1/private", "port", "omitted"),
            ("ws://127.0.0.1:65536/private", "port", "invalid"),
            ("ws://user@127.0.0.1:10/private", "host_match", False),
            ("ws://127.0.0.2:10/private", "host_match", False),
            ("wss://127.0.0.1:10/private", "scheme", "wss"),
            ("ws://127.0.0.1:10/private%xx", "path_ok", False),
            ("ws://127.0.0.1:10/private?", "path_ok", False),
            (None, "scheme", "invalid"),
        ):
            async with self.pair() as (peer, owner):
                peer.pointer_url = url
                with patch.object(discover_lg, "record") as report, self.assertRaises(ValueError):
                    await discover_lg.discover(owner)
                evidence, cleanup = report.call_args_list
                self.assertEqual(evidence.kwargs[field], expected)
                self.assertFalse(evidence.kwargs["policy_except_allowlist"])
                self.assertNotIn("private", str(report.call_args_list))
                self.assertTrue(cleanup.kwargs["restored"])
                self.assertEqual(owner.cleanup, dict(parent=Cleanup.RETIRED))
                self.assertEqual(peer.targets, ["/"])
                self.assertTrue(peer.buttons.empty())

    async def test_discovery_prompt(self):
        from . import discover_lg

        async with self.pair() as (peer, owner):
            peer.decision = "prompt"
            with patch.object(discover_lg, "record") as report, self.assertRaises(lg.Rejected):
                await discover_lg.discover(owner)
            self.assertEqual(peer.registrations, 1)
            self.assertEqual(peer.uris, [])
            self.assertEqual(peer.targets, ["/"])
            self.assertTrue(report.call_args.kwargs["restored"])

    def test_discovery_permission(self):
        from . import discover_lg

        for target, token in (("sunroom", "SUNROOM-G1"), ("den", "DEN-C6H")):
            with (patch.object(discover_lg.sys, "argv", ["probe", target, "/unused"]),
                  patch.object(discover_lg, "profile"),
                  patch.object(discover_lg, "select_device") as select,
                  patch.object(discover_lg, "confirm", side_effect=PermissionError) as gate,
                  patch.object(discover_lg.lg, "Adapter") as adapter_class):
                select.return_value.client_key = "saved"
                self.assertEqual(discover_lg.main(), 1)
                self.assertEqual(gate.call_args.args[1],
                                 ((token, 30), ("DISCOVER", 30), ("START", 15)))
                adapter_class.assert_not_called()
                gate.reset_mock()
                select.return_value.client_key = None
                self.assertEqual(discover_lg.main(), 1)
                gate.assert_not_called()
                adapter_class.assert_not_called()

    async def test_join_timeout(self):
        release = asyncio.Event()
        entered = asyncio.Event()

        async def stubborn():
            async with session.child(end()):
                entered.set()
                try:
                    await asyncio.Future()
                except asyncio.CancelledError:
                    await release.wait()

        async with self.pair() as (peer, owner):
            try:
                with patch.object(lg, "_JOIN_LIMIT", .05), self.assertRaises(lg.SessionError):
                    async with owner.session(end()) as session:
                        task = asyncio.create_task(stubborn())
                        await entered.wait()
                self.assertIn("operations", owner.unresolved)
                with self.assertRaises(lg.SessionError):
                    async with owner.session(end()):
                        self.fail()
                self.assertEqual(peer.registrations, 1)
            finally:
                release.set()
                await task

    async def test_child_retirement(self):
        original = websocket._close
        entered, release = asyncio.Event(), asyncio.Event()

        async def fault(ws):
            await original(ws)
            entered.set()
            await release.wait()
            raise TimeoutError

        async with self.pair() as (peer, owner), owner.session(end()) as session:
            await session.prepare(end())
            with patch.object(websocket, "_close", fault), self.assertLogs(websocket.__name__):
                await peer.child.close(1011)
                await entered.wait()
                with self.assertRaises(lg.SessionError):
                    await session.prepare(end())
                release.set()
                await until(session.maintenance.done)
            self.assertIs(owner.cleanup["pointer"], Cleanup.UNRESOLVED)
            with self.assertRaises(lg.SessionError):
                await session.prepare(end())
            self.assertEqual(peer.uris, [POINTER])
            self.assertTrue(session.active)

    async def test_idle_tcp(self):
        def respond(reader, writer):
            writer.write(b"ok")
            writer.close()

        async with await asyncio.start_server(respond, "127.0.0.1", 0) as server:
            for secure in (False, True):
                async with self.pair(secure) as (peer, owner), owner.session(end(15)) as session:
                    await session.button("A", end())
                    await peer.buttons.get()
                    last = session.last_use, session.parent_activity, session.pointer_activity
                    start = end(0)
                    for _ in range(10):
                        await asyncio.sleep(.2)
                        reader, writer = await asyncio.open_connection(*server.sockets[0].getsockname())
                        self.assertEqual(await reader.read(), b"ok")
                        writer.close()
                        await writer.wait_closed()
                    self.assertEqual(last, (session.last_use, session.parent_activity,
                                            session.pointer_activity))
                    await session.button("B", end())
                    self.assertEqual(await peer.buttons.get(), "type:button\nname:B\n\n")
                    print(peer.endpoint.scheme, "10 TCP + reuse seconds", round(end(0)-start, 3))
                    self.assertEqual(peer.registrations, 1)
                    self.assertEqual(peer.uris, [POINTER])

    async def test_abort_unconfirmed(self):
        from .test_pointer import acquire

        def reject(ws, request):
            if request.path != "/":
                return ws.respond(403, "stop")

        original = websocket._aborted

        async def fault(ws):
            await original(ws)
            raise TimeoutError

        async with self.pair(process_request=reject) as (peer, owner), owner.session(end()) as session:
            with patch.object(websocket, "_aborted", fault), self.assertLogs(websocket.__name__):
                with self.assertRaises(Failure) as error:
                    await acquire(session)
            self.assertEqual(error.exception.kind, "upgrade")
            self.assertIs(error.exception.channel.cleanup, Cleanup.UNRESOLVED)
            with self.assertRaises(lg.SessionError):
                await session.prepare(end())
            self.assertEqual(peer.uris, [POINTER])

    async def test_loss_during_send(self):
        for parent in (False, True):
            async with self.pair() as (peer, owner), owner.session(end()) as session:
                await session.prepare(end())
                receipt = lg.Transmission()
                send = session.pointer.send

                async def stalled(message, deadline):
                    await send(message, deadline)
                    await asyncio.Future()

                with patch.object(session.pointer, "send", stalled):
                    task = asyncio.create_task(session.button("UP", end(), receipt=receipt))
                    self.assertEqual(await peer.buttons.get(), "type:button\nname:UP\n\n")
                    await (peer.parent if parent else peer.child).close(1011)
                    with self.assertRaises(lg.SessionError):
                        await task
                self.assertTrue(session.maintenance.done())
                self.assertEqual(session.active, not parent)
                self.assertFalse(session.operations)
                self.assertEqual(receipt.outcome, "uncertain")
                self.assertTrue(peer.buttons.empty())
                self.assertEqual(peer.uris, [POINTER])

    async def test_stubborn_prepare(self):
        for loss in (False, True):
            entered, release = asyncio.Event(), asyncio.Event()
            original = lg._Session._request

            async def stalled(session, *args, **kwargs):
                result = await original(session, *args, **kwargs)
                entered.set()
                while not release.is_set():
                    try:
                        await release.wait()
                    except asyncio.CancelledError:
                        pass
                return result

            async with self.pair() as (peer, owner):
                with patch.object(lg, "_JOIN_LIMIT", .08), patch.object(lg._Session, "_request", stalled):
                    try:
                        async with owner.session(end()) as session:
                            task = asyncio.create_task(session.prepare(end()))
                            await entered.wait()
                            if loss:
                                await peer.parent.close(1011)
                            else:
                                task.cancel()
                            try:
                                done, _ = await asyncio.wait({task}, timeout=.5)
                                self.assertIn(task, done)
                                with self.assertRaises(lg.SessionError if loss else asyncio.CancelledError):
                                    await task
                                self.assertTrue(owner.unresolved)
                                self.assertFalse(session.maintenance.done())
                            finally:
                                release.set()
                                await asyncio.gather(task, session.maintenance, return_exceptions=True)
                    except lg.SessionError:
                        self.assertIn("operations", owner.unresolved)
                    self.assertIsNone(session.pointer)
                    self.assertEqual(peer.targets, ["/"])
                    with self.assertRaises(lg.SessionError):
                        async with owner.session(end()):
                            self.fail()

    async def test_failed_maintenance(self):
        async with self.pair() as (peer, owner), owner.session(end()) as session:
            await session.prepare(end())
            old = session.maintenance
            with patch.object(session.pointer, "receive", side_effect=RuntimeError("injected")):
                await peer.child.send("next")
                await until(old.done)
            await session.prepare(end())
            self.assertEqual(session.maintenance_failures, 1)
            self.assertIsNot(old, session.maintenance)
            self.assertEqual(peer.uris, [POINTER, POINTER])
            self.assertIs(owner.cleanup["pointer"], Cleanup.PENDING)

    async def test_stubborn_child_retirement(self):
        release, retiring = asyncio.Event(), asyncio.Event()
        original = websocket._close

        async def stalled(ws):
            outcome = await original(ws)
            retiring.set()
            await release.wait()
            return outcome

        async def send(message, deadline):
            raise RuntimeError("primary")

        async with self.pair() as (peer, owner), owner.session(end()) as session:
            await session.prepare(end())
            with patch.object(session.pointer, "send", send), patch.object(websocket, "_close", stalled), \
                    patch.object(lg, "_JOIN_LIMIT", .06):
                operation = asyncio.create_task(session.button("UP", end()))
                await retiring.wait()
                try:
                    for _ in range(3):
                        operation.cancel()
                        await asyncio.sleep(0)
                    done, _ = await asyncio.wait({operation}, timeout=.4)
                    self.assertIn(operation, done)
                    with self.assertRaises(asyncio.CancelledError):
                        await operation
                    self.assertTrue(owner.unresolved)
                    self.assertFalse(session.maintenance.done())
                    with self.assertRaises(lg.SessionError):
                        await session.prepare(end())
                finally:
                    release.set()
                    await asyncio.gather(operation, session.maintenance, return_exceptions=True)

    async def test_stalled_parent(self):
        release = asyncio.Event()

        async def stuck(session):
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                await release.wait()

        async with self.pair() as (peer, owner):
            with patch.object(lg._Session, "read", stuck), patch.object(lg, "_JOIN_LIMIT", .05), \
                    patch.object(lg, "_RETIRE_LIMIT", .05):
                try:
                    with self.assertRaisesRegex(lg.SessionError, "Owner unresolved"):
                        async with owner.session(end()) as session:
                            pass
                    self.assertIn("reader", owner.unresolved)
                    self.assertFalse(session.reader.done())
                    with self.assertRaises(lg.SessionError):
                        await session.button("UP", end())
                finally:
                    release.set()
                    await session.reader
            with self.assertRaises(lg.SessionError):
                async with owner.session(end()):
                    self.fail()
            self.assertEqual(peer.registrations, 1)

    async def test_late_close_worker(self):
        original = websocket._close
        release = asyncio.Event()

        async def stalled(ws):
            await original(ws)
            await release.wait()
            raise RuntimeError("late")

        async with self.pair() as (peer, owner):
            with patch.object(websocket, "_close", stalled), patch.object(websocket, "_RETIRE_LIMIT", .2):
                try:
                    with self.assertLogs(websocket.__name__), self.assertRaisesRegex(ValueError, "primary"):
                        async with owner.registered() as channel:
                            raise ValueError("primary")
                    self.assertIs(channel.cleanup, Cleanup.UNRESOLVED)
                    self.assertIn("parent", owner.unresolved)
                    self.assertFalse(channel._unresolved_worker.done())
                finally:
                    release.set()
                    await until(channel._unresolved_worker.done)
            self.assertIs(channel.cleanup, Cleanup.UNRESOLVED)
            with self.assertRaises(lg.SessionError):
                async with owner.session(end()):
                    self.fail()
            self.assertEqual(peer.registrations, 1)

    async def test_prepare_deadline(self):
        release = asyncio.Event()
        cancelled = asyncio.Event()

        async def stalled(*args, **kwargs):
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                cancelled.set()
                await release.wait()
                raise RuntimeError("late failure")

        async with self.pair() as (peer, owner), owner.session(end()) as session:
            with patch.object(session, "_request", stalled), patch.object(lg, "_JOIN_LIMIT", .08):
                operation = asyncio.create_task(session.prepare(end(.1)))
                try:
                    await asyncio.wait_for(cancelled.wait(), 1)
                    done, _ = await asyncio.wait({operation}, timeout=.5)
                    self.assertIn(operation, done)
                    with self.assertRaises(TimeoutError):
                        await operation
                    self.assertIn("maintenance", owner.unresolved)
                    self.assertFalse(session.active)
                    self.assertFalse(peer.uris)
                finally:
                    release.set()
                    await until(session.maintenance.done)
                await until(lambda: session.maintenance_failures == 1)
                self.assertIn("maintenance", owner.unresolved)
