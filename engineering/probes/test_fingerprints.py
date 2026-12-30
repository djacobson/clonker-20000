"""Offline production transports with injected sockets, exchanges and channels."""

import asyncio
from contextlib import asynccontextmanager
import gc
import select
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
import weakref

from clonker import device_config, main
from clonker.actions import Dispatcher, Outcome
from clonker.device_router import DeviceRouter
from clonker.devices import lg_webos as lg, roku
from clonker.net import evidence, http, tcp, websocket
from clonker.system import diagnostics, diagnostic_catalog as events
from .qualify_033 import MIXED, recipe


class Evidence(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.ring = diagnostics.FlightRecorder()
        self.enterContext(patch.object(diagnostics, "recorder", self.ring))
        self.enterContext(patch.object(diagnostics, "console", None))

    def rows(self, event):
        return [r.args for r in self.ring.snapshot() if r.number == event.number]

    def tearDown(self):
        history = "\n".join(diagnostics.render(r) for r in self.ring.snapshot())
        self.assertNotIn("canary", history)
        self.assertNotIn("192.0.2.", history)
        self.assertEqual(self.ring.rejected, 0)

    async def test_denon(self):
        config = device_config.prepare(recipe(MIXED))
        router = DeviceRouter(config)
        dispatcher = Dispatcher(config, router, capacity=2)
        self.addAsyncCleanup(router.close)
        self.addAsyncCleanup(dispatcher.close)
        bad, good = Mock(), Mock()
        bad.connect_ex.return_value = good.connect_ex.return_value = 0
        bad.send.side_effect = [2, ConnectionResetError(104, "canary")]
        bad.close.side_effect = OSError(5, "canary")
        good.send.side_effect = len
        poll = Mock()
        poll.poll.return_value = [(0, select.POLLOUT)]
        receiver = router._routes[id(dispatcher.room.actions["volume-up"])].receiver
        with (patch.object(tcp.socket, "socket", side_effect=[bad, good]),
              patch.object(tcp.select, "poll", return_value=poll),
              patch.object(receiver.readiness, "wait", new=AsyncMock()),
              patch.object(receiver, "_idle", new=AsyncMock())):
            first = dispatcher.submit("volume-up")
            dispatcher.submit("volume-up")
            with self.assertRaises(OverflowError):
                dispatcher.submit("volume-down")
            await dispatcher.join()
            dispatcher.submit("volume-down")
            await dispatcher.join()
        receiver.adapter._reports(b"MV1\rMV2\r")
        stats = receiver.statistics()
        self.assertEqual((stats["observed"], stats["reversals"]), (4, 1))
        for key in ("admissions", "executions"):
            self.assertEqual(stats[key]["count"], 3)
            self.assertGreaterEqual(stats[key]["min_s"], 0)
        self.assertEqual((stats["writes"], stats["partial_writes"], stats["reconnects"],
                          stats["reports"]), (3, 1, 1, 2))
        self.assertEqual(stats["short_sends"], 1)
        self.assertGreater(stats["max_send_s"], 0)
        primary, = self.rows(events.TCP_OPERATION_FAILED)
        self.assertEqual(primary[:2], (first.invocation, 0))
        self.assertEqual(primary[3:6], ("send", "ConnectionResetError", 104))
        self.assertEqual(primary[-1], "uncertain")
        self.assertEqual(stats["tcp_failure"], primary)
        self.assertEqual(stats["close_failure"], (primary[2], "OSError", 5))
        self.assertEqual([row[3] for row in self.rows(events.TCP_WRITE)], [False, False, True])
        self.assertNotIn("canary", repr(stats))

    async def test_roku(self):
        owner = roku.Roku(("192.0.2.1", 8060), DeviceRouter._request, lambda: None)
        self.addAsyncCleanup(owner.close)
        session = owner.session
        conn = Mock(aclose=AsyncMock(), is_closed=Mock(return_value=True))

        async def exchange(op, *args):
            op.possible_send = True
            op.phase = "receive_response_headers"
            if op.number == 1:
                raise ConnectionResetError(104, "canary")
            op.status = 204
            return SimpleNamespace(status=204), True

        with (patch.object(http.httpcore, "AsyncHTTPConnection", return_value=conn),
              patch.object(session, "_exchange", exchange)):
            token = evidence.bind(51, 2)
            try:
                result = await owner.execute("POST", b"/canary", "VolumeUp")
                self.assertIs(result.outcome, Outcome.UNCERTAIN)
                await owner._start()
            finally:
                evidence.reset(token)
        first, release = self.rows(events.HTTP_START)
        self.assertEqual(first[:2], (51, 2))
        self.assertEqual(release[:2], (None, None))
        self.assertEqual(release[4], 2)
        self.assertEqual(session.failure, (51, 2, session.owner_id, 1, "receive_response_headers",
                                           "ConnectionResetError", 104, "uncertain"))
        self.assertEqual(self.rows(events.ROKU_RELEASE)[0][-1], "ACCEPTED")
        self.assertEqual(session.statistics()["cleanup"], "closed")
        self.assertFalse(owner.statistics()["volume"])

    async def test_http_translation_and_cleanup(self):
        session = http.Session(("192.0.2.2", 80))

        @asynccontextmanager
        async def stream(*args, extensions, **kwargs):
            trace = extensions["trace"]
            await trace("http11.send_request_body.failed", {"exception": BrokenPipeError(32, "canary")})
            raise RuntimeError("canary")
            yield

        conn = Mock(stream=stream, aclose=AsyncMock(side_effect=OSError(5, "canary")))
        with patch.object(http.httpcore, "AsyncHTTPConnection", return_value=conn):
            with self.assertRaises(RuntimeError):
                await session.request("POST", b"/canary")
        self.assertEqual(session.failure[4:], ("send_request_body", "BrokenPipeError", 32, "uncertain"))
        self.assertEqual(session.last.error, "RuntimeError errno=None")
        self.assertTrue(session.recovery_required)
        self.assertIn("errno=5", session.statistics()["cleanup_error"])
        self.assertNotIn("canary", repr(session.statistics()))

    async def test_lg(self):
        commands = lg.Commands(SimpleNamespace(type="lg-webos", endpoint="192.0.2.3"))
        child = websocket.Channel(Mock(state=websocket.State.OPEN,
                                       send=AsyncMock(side_effect=BrokenPipeError(32, "canary"))))
        session = commands._session = lg._Session(commands.adapter, Mock(is_open=True),
                                                  "clonker-7", "192.0.2.3", 1e10)
        session.pointer = child
        session.maintenance = asyncio.create_task(asyncio.sleep(60))
        receipt = lg.Transmission()
        token = evidence.bind(52, 3)
        try:
            with self.assertRaises(websocket.Failure):
                await commands.execute({"kind": "pointer", "button": "HOME"}, receipt)
        finally:
            evidence.reset(token)
        self.assertIsNone(session.pointer)
        self.assertEqual(child.failure[3:7], ("send", "io", "BrokenPipeError", 32))
        self.assertEqual(receipt.failure[:7], (52, 3, "clonker-7", "button send",
                                              "uncertain", "Failure", 32))
        self.assertEqual(commands.statistics()["failure"], receipt.failure)
        self.assertEqual([r.number for r in self.ring.snapshot()], [9201, 9303, 9302])

    async def test_isolation(self):
        child = websocket.Channel(Mock(send=AsyncMock(side_effect=BrokenPipeError(32, "canary"))))
        with patch.object(self.ring, "append", side_effect=RuntimeError):
            with self.assertRaises(websocket.Failure) as caught:
                await child.send("canary", 1e10)
        self.assertEqual(caught.exception.code, 32)
        self.assertEqual(child.failure[5], "BrokenPipeError")

    async def test_current_graph(self):
        requests = main.Requests()
        self.enterContext(patch.object(main, "_current", weakref.ref(requests)))
        config = device_config.prepare(recipe(MIXED))
        requests.active = SimpleNamespace(router=DeviceRouter(config))
        old = weakref.ref(requests.active.router)
        for name in ("denon", "http", "roku"):
            self.assertTrue(main._component(name))
        await requests.active.router.close()
        requests.active = None
        gc.collect()
        self.assertIsNone(old())
        self.assertIsNone(main._component("denon"))
        loop = Mock()
        loop.time.return_value = 4.25
        main._tick(loop, requests, 4)
        self.assertEqual(main._runtime(), dict(samples=1, max_late_s=.25))

    async def test_http_cancellation(self):
        session = http.Session(("192.0.2.2", 80))
        entered = asyncio.Event()

        async def wait(op, *args):
            op.possible_send = True
            entered.set()
            await asyncio.Future()

        conn = Mock(aclose=AsyncMock())
        with (patch.object(http.httpcore, "AsyncHTTPConnection", return_value=conn),
              patch.object(session, "_exchange", wait)):
            task = asyncio.create_task(session.request("POST", b"/canary"))
            await entered.wait()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
        self.assertEqual(self.rows(events.HTTP_CANCELLED)[0][-1], "uncertain")
        self.assertEqual([r.number for r in self.ring.snapshot()], [9105, 9102, 9104, 9103])
        self.assertFalse(session.recovery_required)

    async def test_cancelled_write_keeps_origin(self):
        stream = tcp.Session()
        sock = Mock()
        sock.connect_ex.return_value = 0
        deadline = tcp.monotonic() + 1
        with patch.object(tcp.socket, "socket", return_value=sock):
            stream.begin(("192.0.2.1", 23), deadline)
        token = evidence.bind(53, 4)
        try:
            stream.start_write(b"canary", deadline)
        finally:
            evidence.reset(token)
        stream.retire()
        write, = self.rows(events.TCP_WRITE)
        self.assertEqual(write[:2], (53, 4))
        self.assertEqual(write[-2], "cancelled")
        sock.send.assert_not_called()
