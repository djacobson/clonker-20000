"""Roku ECP over real loopback, with explicit clock and peer faults."""

import asyncio
import socket
import unittest
from unittest.mock import patch

import httpcore

from clonker import device_config
from clonker.actions import Dispatcher, Outcome
from clonker.controls import Controls
from clonker.device_router import DeviceRouter
from clonker.devices import roku
from engineering.probes.qualify_033 import LG, recipe
from engineering.probes.qualify_036 import CUSTOM, HOST, MUTE, Loopback

UP = "volume-up"
DOWN = "volume-down"
START = "/keydown/VolumeUp"
STOP = "/keyup/VolumeUp"


class Transfer(unittest.TestCase):
    def test_recognition(self):
        for action, keys in [(a, roku.BUTTONS) for a in roku.BUTTON_ACTIONS] + [
                (UP, roku.VOLUME), (DOWN, roku.VOLUME),
                *((a, [k]) for a, k in roku.TAPS.items())]:
            for key in keys:
                path = "/keypress/" + key
                self.assertEqual(roku.recognize(action, "POST", path), key)
                self.assertIsNone(roku.recognize(action, "GET", path))
                self.assertIsNone(roku.recognize(None, "POST", path))
                for bad in (path.lower(), path + "/", path + "?x", "/keydown/" + key):
                    self.assertIsNone(roku.recognize(action, "POST", bad))
        for action, key in (("home", "Back"), (UP, "Up"), ("nav-up", "VolumeUp"),
                            ("power-toggle", "Power")):
            self.assertIsNone(roku.recognize(action, "POST", "/keypress/" + key))
        self.assertTrue(device_config.prepare(recipe(LG)).rooms)

    def test_estimator(self):
        brake = roku.Adaptive()
        for ms, expected in [(20, 60), (45, 60), (50, 66), (60, 86), (70, 104),
                             (80, 120), (100, 150), (150, 200), (200, 200)]:
            brake.previous = 0
            self.assertEqual(brake.observe(ms * 10**6), expected * 10**6)
        for value in (200_000_000, 1, None, 2):
            self.assertEqual(brake.observe(value), 100_000_000)
        self.assertEqual((brake.samples, brake.minimum, brake.maximum), (9, 60000000, 200000000))


class Integration(Loopback):
    async def test_extended_alias_queue(self):
        self.start()
        self.assertEqual(self.owner.session.limits, roku.Limits(connect=1.5))
        connect = self.loop.sock_connect

        async def slow(*args):
            self.blocked.set()
            await asyncio.sleep(1.05)
            await connect(*args)

        with patch.object(self.loop, "sock_connect", slow):
            self.c.activate("home")
            await self.until(self.blocked.is_set)
            self.c.select("room-1")
            self.c.activate("home")
            self.c.activate("back")
            await self.run_actions()
        self.assertEqual(self.paths, ["/keypress/Home"] * 2 + ["/keypress/Back"])
        self.assertEqual(self.owner.session.generation, 1)

    async def test_extended_release(self):
        self.disconnect = START
        self.start()
        await self.run_actions(UP)
        connect = self.loop.sock_connect

        async def slow(*args):
            self.blocked.set()
            await asyncio.sleep(1.05)
            await connect(*args)

        with patch.object(self.loop, "sock_connect", slow):
            await self.until(self.blocked.is_set)
            self.c.volume(-1)
            await asyncio.sleep(.65)
            self.assertTrue(self.owner.volume.releasing)
            self.assertEqual(self.paths, [START])
            await self.run_actions()
        await self.until(lambda: not self.owner.volume)
        await self.run_actions("home")
        self.assertEqual(self.paths, [START, STOP, "/keydown/VolumeDown",
                                      "/keyup/VolumeDown", "/keypress/Home"])

    async def test_extended_failure_recovery(self):
        self.start()

        async def stalled(*args):
            await asyncio.Future()

        with patch.object(self.loop, "sock_connect", stalled):
            await self.run_actions("home")
        session = self.owner.session
        self.assertGreaterEqual(session.last.elapsed, 1.49)
        self.assertEqual(session.failure[-1], "unsent")
        await self.run_actions("back")
        self.assertEqual(self.paths, ["/keypress/Back"])

    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.second = self.data["rooms"]["room-2"]
        self.keys = self.second["actions"]
        self.gate = self.drop = self.reject = self.disconnect = None
        self.times = []
        self.loop = asyncio.get_running_loop()

    async def web(self, reader, writer):
        while True:
            head = await reader.readuntil(b"\r\n\r\n")
            self.requests.append((writer, head))
            self.times.append(asyncio.get_running_loop().time())
            path = head.split()[1].decode()
            if path == self.gate:
                self.blocked.set()
                await self.release.wait()
            if path == self.drop:
                return
            code = b"503 Busy\r\nContent-Length: 0" if path == self.reject else b"204 OK"
            close = b"Connection: close\r\n" if path == self.disconnect else b""
            writer.write(b"HTTP/1.1 " + code + b"\r\n" + close + b"\r\n")
            await writer.drain()
            if close:
                return

    def start(self, capacity=128, *, expect_error=False, **options):
        config = device_config.prepare(self.data)
        self.router = DeviceRouter(config, denon_port=self.tcp_port, **options)
        self.d = Dispatcher(config, self.router, capacity=capacity,
                            feedback=lambda op, r: self.results.append((op, r)))
        self.router.wake = self.d.wake
        self.c = Controls(self.d)
        self.c.select("room-2")
        self.owner = self.router._roku[HOST, self.port]
        if not expect_error:
            self.addAsyncCleanup(self.router.close)
        self.addAsyncCleanup(self.d.close)

    @property
    def paths(self):
        return [h.split()[1].decode() for _, h in self.requests]

    async def until(self, check):
        async with asyncio.timeout(2):
            while not check():
                await asyncio.sleep(.002)

    async def test_taps_and_reuse(self):
        self.start()
        names = ["nav-up", "nav-down", "nav-left", "nav-right", "skip-back", "skip-forward",
                 "home", "back", "select", "play-pause", MUTE, MUTE, "power-toggle", "power-toggle"]
        for name in names:
            self.c.activate(name)
        await self.run_actions()
        self.assertEqual(self.paths, ["/keypress/" + k for k in
                         "Up Down Left Right Rev Fwd Home Back Select Play VolumeMute VolumeMute Power Power".split()])
        self.assertEqual(len({w for w, _ in self.requests}), 1)
        self.assertTrue(self.owner.session.last.reused)
        self.assertTrue(all(r.outcome is Outcome.ACCEPTED for _, r in self.results))

    async def test_literal_and_recipe_history(self):
        self.keys[UP]["command"].update(method="GET")
        self.keys[DOWN]["command"].update(path="/keypress/VolumeDown?x")
        self.keys["home"]["command"].update(path="/keydown/Left")
        self.keys["back"]["command"].update(path="/keyup/Left")
        self.second["custom_actions"][0]["steps"] = [
            dict(target="device-3", command=dict(kind="http", method="POST",
                                                path="/keypress/VolumeDown"), wait_after_ms=0)]
        self.start()
        await self.run_actions(UP, DOWN, "home", "back", MUTE, CUSTOM, MUTE)
        self.assertEqual(self.paths, ["/keypress/VolumeUp", "/keypress/VolumeDown?x",
                         "/keydown/Left", "/keyup/Left", "/keypress/VolumeMute",
                         "/keypress/VolumeDown", "/keypress/VolumeMute"])
        self.assertTrue(self.requests[0][1].startswith(b"GET "))
        self.assertEqual(self.owner.starts, 0)
        self.assertTrue(self.results[-1][0].direction)

    async def test_remap_reversal_extension_and_history(self):
        self.keys[UP]["command"]["path"] = "/keypress/VolumeDown"
        self.keys[DOWN]["command"]["path"] = "/keypress/VolumeUp"
        self.keys["nav-up"]["command"]["path"] = "/keypress/Fwd"
        self.start()
        await self.run_actions("nav-up", UP, MUTE, UP, MUTE, DOWN, UP)
        self.assertEqual(self.paths, ["/keypress/Fwd", "/keydown/VolumeDown", "/keypress/VolumeMute",
                         "/keypress/VolumeMute", "/keyup/VolumeDown", START, STOP, "/keydown/VolumeDown"])
        self.assertEqual((self.owner.extensions, self.owner.reversals), (1, 2))
        self.assertEqual([op.direction for op, _ in self.results if op.action_id == MUTE], [True, True])

    async def test_slow_ack_saturation_detent_order(self):
        self.gate = START
        self.start(8)
        tickets = [self.c.volume(1) for _ in range(8)]
        with self.assertRaises(OverflowError):
            self.c.volume(-1)
        await self.until(self.blocked.is_set)
        await asyncio.sleep(.12)
        self.release.set()
        await self.run_actions()
        self.assertEqual([op.ticket for op, _ in self.results], tickets)
        self.assertEqual(len({op.admitted_at for op, _ in self.results}), 8)
        self.assertEqual(self.owner.extensions, 7)
        self.assertTrue(all(r.outcome is Outcome.ACCEPTED for _, r in self.results))
        await self.until(lambda: self.owner.volume is None)
        self.assertEqual(self.paths, [START, STOP])
        self.assertGreaterEqual(self.times[1] - self.times[0], .22)

    async def test_caps_expiry_and_restart(self):
        self.start()
        owner = self.owner
        await owner.button_down("Rev")
        self.assertAlmostEqual(owner.button.due - owner.button.started, 30)
        await self.run_actions(UP)
        self.assertAlmostEqual(owner.volume.due - owner.volume.started, .1)
        # Move the origin back while demand is still current.
        owner.volume.started = self.loop.time() - 1.95
        await self.run_actions(UP)
        self.assertEqual(owner.volume.due, owner.volume.started + 2)
        owner.volume.due = owner.button.due = self.loop.time()
        owner._arm()
        await self.run_actions(UP)
        self.assertEqual(self.paths, ["/keydown/Rev", START, STOP, "/keyup/Rev", START])

    async def test_missing_observation_uses_service_clock(self):
        self.start(roku_adaptive=True)
        brake = self.owner.adaptive
        now = self.loop.time()
        with patch.object(self.owner, "_now", return_value=now) as clock:
            await self.owner.execute("POST", None, "VolumeUp")
            clock.return_value += .05
            await self.owner.execute("POST", None, "VolumeUp")
            self.assertAlmostEqual(brake.interval, 50_000_000, delta=1)
            self.assertAlmostEqual(self.owner.volume.due, now + .116)

    async def test_adaptive_and_discrete(self):
        self.start(roku_adaptive=True)
        brake = self.owner.adaptive
        for stamp in (0, 60_000_000):
            await self.owner.execute("POST", None, "VolumeUp", stamp)
        self.assertEqual(brake.idle, 86_000_000)
        await self.until(lambda: not self.owner.volume)
        self.assertIsNone(brake.previous)
        self.assertEqual(brake.samples, 1)
        await self.d.close()
        await self.router.close()
        self.start(roku_discrete=True)
        await self.run_actions(UP, UP)
        self.assertEqual(self.paths, [START, STOP] + ["/keypress/VolumeUp"] * 2)

    async def test_button_guards_and_independent_maintenance(self):
        self.start()
        o = self.owner
        self.assertTrue(await o.button_up("Up"))
        with self.assertRaises(ValueError):
            await o.button_down("Home")
        await o.button_down("Fwd")
        await o.button_down("Fwd")
        with self.assertRaises(RuntimeError):
            await o.button_down("Rev")
        with self.assertRaises(ValueError):
            await o.button_up("Rev")
        await self.run_actions(UP)
        self.reject = "/keyup/Fwd"
        self.assertFalse(await o.button_up("Fwd"))
        self.reject = None
        await self.until(lambda: o.button is None)
        self.assertEqual(self.paths, ["/keydown/Fwd", START, "/keyup/Fwd", STOP, "/keyup/Fwd"])

    async def test_alias_priority_and_room_switch(self):
        self.gate = "/keypress/Home"
        self.start()
        await self.run_actions(UP)
        self.c.select("room-1")
        self.c.activate("home")
        self.c.activate("back")
        await self.until(self.blocked.is_set)
        await asyncio.sleep(.11)
        self.assertEqual(len(self.requests), 2)
        self.release.set()
        await self.run_actions()
        self.assertEqual(self.paths, [START, self.gate, STOP, "/keypress/Back"])
        self.assertEqual(len({w for w, _ in self.requests}), 1)
        self.assertGreater(self.owner.last_release[3], 0)

    async def test_two_rooms_one_hold_separate_history(self):
        self.room["devices"]["device-3"]["type"] = "roku"
        for name in (UP, MUTE):
            self.actions[name] = self.keys[name]
        self.start()
        await self.run_actions(UP, MUTE)
        self.c.select("room-1")
        await self.run_actions(MUTE, UP)
        self.c.select("room-2")
        await self.run_actions(MUTE)
        self.assertEqual(self.owner.extensions, 1)
        self.assertEqual([op.direction for op, _ in self.results if op.action_id == MUTE],
                         [True, True, False])

    async def test_independent_progress(self):
        for room in self.data["rooms"].values():
            room["devices"]["device-2"]["endpoint"] = f"{HOST}:8080"
        port = await self.listen(self.web)
        self.room["devices"]["device-3"].update(type="roku", endpoint=f"{HOST}:{port}")
        self.gate = START
        self.start()
        self.c.volume(1)
        await self.until(self.blocked.is_set)
        self.c.select("room-1")
        self.c.activate("back")
        self.c.activate(MUTE)
        await self.wire(b"MUON")
        await self.until(lambda: len(self.results) == 2)
        self.assertEqual(self.paths, [START, "/keypress/Back"])
        self.release.set()
        await self.run_actions()

    async def test_pending_and_active_cancel(self):
        self.gate = START
        self.start(2)
        self.c.volume(1)
        self.c.volume(-1)
        await self.until(self.blocked.is_set)
        self.c.select("room-1")
        self.d.cancel()
        await self.run_actions()
        self.assertIs(self.results[0][1].outcome, Outcome.UNCERTAIN)
        await self.until(lambda: not self.owner.volume)
        self.assertEqual(self.paths, [START, STOP])

    async def test_cancel_before_send(self):
        self.start()

        async def connecting(*args, **kwargs):
            self.blocked.set()
            await self.release.wait()
            raise OSError()

        with patch.object(self.loop, "create_connection", connecting):
            self.c.volume(1)
            await self.until(self.blocked.is_set)
            self.d.cancel()
            await self.run_actions()
        self.assertIs(self.results[0][1].outcome, Outcome.CANCELLED)
        self.assertFalse(self.requests)
        self.assertIsNone(self.owner.volume)

    async def test_lost_down_and_peer_retirement(self):
        self.drop = START
        self.disconnect = STOP
        self.start()
        await self.run_actions(UP)
        await self.until(lambda: not self.owner.volume)
        self.assertIs(self.d.last_failure[1].outcome, Outcome.UNCERTAIN)
        await self.run_actions("home")
        self.assertEqual(self.paths, [START, STOP, "/keypress/Home"])
        self.assertEqual(self.owner.session.generation, 3)
        self.assertEqual(self.owner.session.last_retirement.retirement, "peer")

    async def test_fenced_after_acceptance(self):
        self.disconnect = START
        self.start()
        close = httpcore.AsyncHTTPConnection.aclose

        async def delayed(connection):
            await self.release.wait()
            await close(connection)

        with patch.object(httpcore.AsyncHTTPConnection, "aclose", delayed):
            try:
                await self.run_actions(UP)
                self.assertIs(self.results[0][1].outcome, Outcome.ACCEPTED)
                self.assertIsNotNone(self.d.last_cleanup_error)
                self.d.submit("back", room_id="room-1")
                await asyncio.sleep(.12)
                self.assertEqual(self.paths, [START])
                self.assertEqual(self.owner.attempts, 0)
            finally:
                self.release.set()
            await self.run_actions()
        self.assertEqual(self.paths, [START, STOP, "/keypress/Back"])

    async def test_abandonment_and_shutdown(self):
        self.reject = STOP
        self.start(expect_error=True)
        with patch.object(self.loop, "call_exception_handler") as report:
            await self.run_actions(UP)
            await self.until(lambda: self.owner.attempts == 1)
            await self.until(lambda: self.owner.attempts == 2)
            async with asyncio.timeout(3):
                while not self.owner.unknown:
                    await asyncio.sleep(.01)
            self.assertIn("unknown", report.call_args.args[0]["message"])
        self.assertEqual(self.paths, [START, STOP, STOP, STOP])
        self.assertGreaterEqual(self.times[2] - self.times[1], .5)
        self.assertGreaterEqual(self.times[3] - self.times[2], 2)
        await self.run_actions(DOWN, "home")
        self.assertEqual([r.outcome for _, r in self.results][-2:], [Outcome.FAILED, Outcome.ACCEPTED])
        with self.assertRaises(RuntimeError):
            await self.owner.button_down("Up")
        await self.d.close()
        with self.assertRaisesRegex(ExceptionGroup, "Router shutdown"):
            await self.router.close()

    async def test_recipe_fairness(self):
        self.gate = "/keypress/Home"
        self.steps[0]["wait_after_ms"] = 50
        self.room["devices"]["device-3"]["type"] = "roku"
        self.steps[1].update(target="device-3", command=self.actions["back"]["command"])
        self.start()
        self.c.select("room-1")
        self.c.run_selected()
        self.c.activate("select")
        await self.until(self.blocked.is_set)
        await asyncio.sleep(.06)
        then = self.loop.time()
        self.release.set()
        await self.run_actions()
        self.assertEqual(self.paths, ["/keypress/Home", "/keypress/Select", "/keypress/Back"])
        self.assertGreaterEqual(self.times[2] - then, .05)

    async def test_udp(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as peer:
            peer.bind((HOST, 0))
            peer.setblocking(False)
            wake = dict(kind="wake-on-lan", mac="02:03:04:05:06:07",
                        broadcast=HOST, port=peer.getsockname()[1])
            self.keys["power-toggle"] = dict(target="device-3", on_command=wake, off_command=wake)
            self.start()
            self.c.activate("power-toggle")
            self.assertEqual(self.d.status()["outstanding"], 1)
            await self.run_actions()
            packet = await asyncio.wait_for(self.loop.sock_recv(peer, 200), 1)
            self.assertEqual(packet, b"\xff"*6 + bytes(range(2, 8))*16)
            self.assertFalse(self.requests)

    async def test_shutdown(self):
        before = asyncio.all_tasks()
        self.start()
        await self.owner.button_down("Down")
        await self.run_actions(UP)
        async with asyncio.timeout(2):
            await self.d.close()
            await self.router.close()
            await self.stop_peers()
        self.assertCountEqual(self.paths[2:], [STOP, "/keyup/Down"])
        self.assertFalse(asyncio.all_tasks() - before)

    async def test_cancel_waiting_reversal_spares_release(self):
        self.gate = STOP
        self.start()
        await self.run_actions(UP)
        self.c.volume(-1)
        await self.until(self.blocked.is_set)
        self.d.cancel()
        await self.run_actions()
        self.assertIs(self.results[-1][1].outcome, Outcome.CANCELLED)
        self.release.set()
        await self.until(lambda: not self.owner.volume)
        self.assertEqual(self.paths, [START, STOP])
        self.assertIsNone(self.owner.last_failure)

    async def test_reversal_after_retry(self):
        self.reject = STOP
        self.start()
        await self.run_actions(UP)
        self.c.volume(-1)
        await self.until(lambda: self.owner.last_failure)
        self.reject = None
        await self.run_actions()
        self.assertEqual(self.paths, [START, STOP, STOP, "/keydown/VolumeDown"])
        self.assertIs(self.results[-1][1].outcome, Outcome.ACCEPTED)

    async def test_complete_before_cancellation(self):
        self.disconnect = START
        self.start()
        close = httpcore.AsyncHTTPConnection.aclose

        async def delayed(connection):
            self.blocked.set()
            await self.release.wait()
            await close(connection)

        with patch.object(httpcore.AsyncHTTPConnection, "aclose", delayed):
            self.c.volume(1)
            await self.until(self.blocked.is_set)
            self.d.cancel()
            await self.run_actions()
            self.release.set()
            self.assertIs(self.results[0][1].outcome, Outcome.ACCEPTED)
            self.assertIsNotNone(self.d.last_cleanup_error)
            await self.until(lambda: not self.owner.volume)
        self.assertEqual(self.paths, [START, STOP])

    async def test_failed_retirement_preserves_debt(self):
        port = await self.listen(self.web)
        self.room["devices"]["device-3"].update(type="roku", endpoint=f"{HOST}:{port}")
        self.drop = START
        self.start(expect_error=True)
        close = httpcore.AsyncHTTPConnection.aclose

        async def failed(connection):
            await close(connection)
            raise OSError("injected retirement failure")

        with patch.object(httpcore.AsyncHTTPConnection, "aclose", failed):
            await self.run_actions(UP)
        self.assertIs(self.d.last_failure[1].outcome, Outcome.UNCERTAIN)
        self.assertIsNotNone(self.d.last_cleanup_error)
        self.c.activate("home")
        self.d.submit("back", room_id="room-1")
        await self.until(lambda: len(self.results) == 2)
        self.assertEqual(self.paths, [START, "/keypress/Back"])
        self.assertEqual(self.d.status()["pending"], 1)
        await self.d.close()
        with self.assertRaises(ExceptionGroup) as errors:
            await self.router.close()
        self.assertIn("unknown", str(errors.exception.exceptions[0]))
        self.assertEqual(self.owner.volume.attempts, 0)
        self.assertEqual(self.owner.volume.key, "VolumeUp")

    async def test_cancel_retired_holds_before_alias_traffic(self):
        self.start()
        self.assertIsNone(self.owner.adaptive)
        self.assertFalse(self.owner.discrete)
        await self.owner.button_down("Left")
        await self.run_actions(UP)
        self.assertEqual(self.d.status()["outstanding"], 0)
        self.c.select("room-1")
        self.d.cancel()
        for hold in (self.owner.volume, self.owner.button):
            self.assertTrue(hold.releasing)
            self.assertLessEqual(hold.due, self.loop.time())
        await self.run_actions("home")
        self.assertEqual(self.paths, ["/keydown/Left", START, STOP, "/keyup/Left", "/keypress/Home"])

    async def test_cancel_idle_button_and_preserve_retry(self):
        self.reject = "/keyup/Rev"
        self.start()
        await self.owner.button_down("Rev")
        self.d.cancel()
        await self.until(lambda: self.owner.last_failure)
        due = self.owner.button.due
        self.reject = None
        self.d.cancel()
        self.assertEqual(self.owner.button.due, due)
        await self.until(lambda: self.owner.button is None)
        self.assertEqual(self.paths, ["/keydown/Rev", "/keyup/Rev", "/keyup/Rev"])
        self.assertGreaterEqual(self.times[2] - self.times[1], .5)

    async def test_failure_and_selective_cancel_leave_button_alone(self):
        self.reject = "/keypress/Home"
        self.start()
        await self.owner.button_down("Right")
        await self.run_actions("home")
        self.assertIs(self.results[-1][1].outcome, Outcome.FAILED)
        self.d.cancel(lambda op: True)
        self.assertFalse(self.owner.button.releasing)
        self.assertTrue(await self.owner.button_up("Right"))

    async def test_accepted_literals_preserve_mute_history(self):
        for action, method, path in [(UP, "GET", "/keypress/VolumeUp"),
                                     (DOWN, "POST", "/keypress/VolumeDown?x")]:
            self.keys[action]["command"].update(method=method, path=path)
        self.actions[UP] = dict(target="device-3", command=dict(
            kind="http", method="POST", path="/unrelated"))
        self.room["devices"]["device-3"]["type"] = "roku"
        self.actions[MUTE] = self.keys[MUTE]
        self.start()
        await self.run_actions(MUTE, UP, MUTE, MUTE, DOWN, MUTE)
        self.c.select("room-1")
        await self.run_actions(MUTE, UP, MUTE)
        self.assertTrue(all(r.outcome is Outcome.ACCEPTED for _, r in self.results))
        self.assertEqual([op.direction for op, _ in self.results if op.action_id == MUTE],
                         [True, False] * 3)
        self.assertEqual([h.split()[:2] for _, h in self.requests[1::3]],
                         [[b"GET", b"/keypress/VolumeUp"], [b"POST", b"/keypress/VolumeDown?x"],
                          [b"POST", b"/unrelated"]])

    async def test_discrete_remap_reconciles_mute(self):
        self.keys[UP]["command"]["path"] = "/keypress/VolumeDown"
        self.start(roku_discrete=True)
        await self.run_actions(MUTE, UP, MUTE)
        self.assertEqual(self.paths, ["/keypress/VolumeMute", "/keypress/VolumeDown",
                                      "/keypress/VolumeMute"])
        self.assertTrue(self.results[-1][0].direction)
        self.assertIsNone(self.owner.volume)
