"""Hardware-free display regression, including a deliberately stalled transfer."""

import asyncio
import threading
import unittest
from unittest.mock import patch

from clonker.display import Display, Frame, State, REFRESH
from clonker.display.oled import Panel
from clonker.display.render import render


class Layout(unittest.TestCase):
    def test_fit(self):
        for text in ("Play", "DAVID SENT ME", "W" * 64):
            image = render(Frame(text, "Living room", "1 unsure / 2 skipped"))
            self.assertEqual((image.mode, image.size), ("1", (128, 64)))
            for start, end in ((0, 20), (20, 44), (44, 64)):
                left, _, right, _ = image.crop((0, start, 128, end)).getbbox()
                self.assertGreater(left, 0)
                self.assertLess(right, 128)
                self.assertAlmostEqual(left + right, 128, delta=4)

    def test_acknowledgment(self):
        normal = render(Frame("Movie")).tobytes()
        inverted = render(Frame("Movie", inverted=True)).tobytes()
        self.assertEqual(inverted, bytes(255 - b for b in normal))

    def test_replacement_timeout_and_wake(self):
        state = State()
        state.room = Frame("Den")
        state.post(Frame("One"), 1, 5)
        state.post(Frame("Two"), 2, 2)
        self.assertEqual(state.current(3), (Frame("Two"), 4))
        self.assertEqual(state.current(4), (state.room, 17))
        self.assertEqual(state.current(17), (None, None))
        state.post(Frame("Play"), 18)
        self.assertEqual(state.current(18), (Frame("Play"), 33))

    def test_persistent_admission_and_replacement(self):
        display = Display(None)
        state = display._state
        with patch("clonker.display.monotonic", side_effect=[0, 3, 9, 20, 21, 22]):
            display.room("Den")
            display.show("Movie", "Den", inverted=True)
            accepted = Frame("Movie", "Den", inverted=True)
            self.assertEqual(state.current(8), (accepted, 18))
            display.show("Music", "Den")
            self.assertEqual(state.current(19), (Frame("Music", "Den"), 24))
            display.show("Done", "Den")
            self.assertEqual(state.current(20), (Frame("Done", "Den"), 35))
            display.show("Mode", "CONFIG")
            self.assertEqual(state.current(21), (Frame("Mode", "CONFIG"), 36))
            display.room("Office")
            self.assertEqual(state.current(36), (Frame("Office", "Room"), 37))
            self.assertEqual(state.current(37), (None, None))

    def test_ordinary_persistence_and_idle_renewal(self):
        display = Display(None)
        with patch("clonker.display.monotonic", side_effect=[0, 14]):
            display.show("Play")
            self.assertEqual(display._state.current(13), (Frame("Play"), 15))
            display.show("Play")
            self.assertEqual(display._state.current(28), (Frame("Play"), 29))
            self.assertEqual(display._state.current(29), (None, None))

    def test_overlapping_and_identical_notices(self):
        state = State()
        state.post(Frame("Play"), 0)
        first, second, repeat = Frame("Full"), Frame("Lost"), Frame("Lost")
        state.post(first, 1, important=True)
        self.assertEqual(state.current(6), (first, None))
        state.presented(first, 6)
        self.assertEqual(state.current(7), (first, 10))
        state.post(second, 8, important=True)
        state.presented(second, 9)
        self.assertEqual(state.current(10), (second, 13))
        state.post(repeat, 11, important=True)
        state.presented(second, 12)  # Late completion for the older request.
        self.assertEqual(state.current(13), (repeat, None))
        state.presented(repeat, 14)
        state.presented(repeat, 15)
        self.assertEqual(state.current(17), (repeat, 18))
        self.assertEqual(state.current(18), (Frame("Play"), 26))

    def test_room_and_scroll_behind_notice(self):
        display = Display(None)
        state = display._state
        with patch("clonker.display.monotonic", return_value=1):
            display.alert("Full", "Den")
            state.presented(state.notice, 1)
            display.room("Office")
            for i in range(1000):
                display.show(str(i), "Office")
            self.assertEqual(state.current(4), (Frame("Full", "Den"), 5))
            self.assertEqual(state.current(5), (Frame("999", "Office"), 16))
        with patch("clonker.display.monotonic", return_value=6):
            display.alert("Lost", "Office")
            state.presented(state.notice, 6)
            display.show("Brief", "Office", duration=2)
            self.assertEqual(state.current(10), (Frame("Office", "Room"), 21))

    def test_slow_notice_outlasts_idle(self):
        state = State()
        state.post(Frame("Play"), 0)
        notice = Frame("Full")
        state.post(notice, 16, important=True)
        self.assertIsNone(state.message)
        state.presented(notice, 35)
        self.assertEqual(state.current(38), (notice, 39))
        self.assertEqual(state.current(39), (None, None))

    def test_same_pixels_and_power(self):
        fake = Fake()
        panel = Panel(fake)
        for frame in (Frame("Play"), Frame("PLAY"), None, None, Frame("Play")):
            panel.update(frame)
        self.assertEqual(len(fake.images), 1)
        self.assertEqual(fake.events, ["display", "hide", "show"])


class Fake:
    def __init__(self, failures=0):
        self.images = []
        self.events = []
        self.threads = set()
        self.failures = failures
        self.gate = threading.Event()
        self.gate.set()

    def record(self, event):
        self.threads.add(threading.get_ident())
        self.events.append(event)

    def open(self):
        self.record("open")
        return self, lambda: self.record("close")

    def display(self, image):
        self.record("display")
        if not self.gate.wait(3):
            raise AssertionError("event loop failed to release transfer")
        if self.failures:
            self.failures -= 1
            raise OSError("bus failed")
        self.images.append(image.tobytes())

    def hide(self):
        self.record("hide")

    def show(self):
        self.record("show")


async def until(condition):
    async with asyncio.timeout(2):
        while not condition():
            await asyncio.sleep(.005)


class Worker(unittest.IsolatedAsyncioTestCase):
    def test_travel_grace(self):
        for replacement, expected, start in (
                ("Den", "Den", .05), ("Unassigned", "Unassigned", .100),
                ("No room", "No room", .100), ("alert", "Stopped", .05)):
            display = Display(None)
            clock = 0
            starts = []

            class Output:
                def update(self, frame):
                    starts.append((frame.text, clock))
                    display._stop = True

            def wait(seconds):
                nonlocal clock
                if clock:
                    clock += seconds
                    return
                clock = .05
                if replacement == "alert":
                    display.alert("Stopped")
                else:
                    display.room(replacement, transitional=replacement != "Den")

            with patch("clonker.display.monotonic", lambda: clock), patch.object(
                    display._changed, "wait", wait):
                display.room("No room", transitional=True)
                display._refresh(Output())
            self.assertEqual(starts, [(expected, start)])

    def test_refresh_start_spacing(self):
        display = Display(None)
        clock = 0
        starts = []

        class Output:
            def update(self, frame):
                nonlocal clock
                starts.append(clock)
                if len(starts) == 3:
                    display._stop = True
                    return
                clock += .02 if len(starts) == 1 else .25
                display.show(str(clock))

        def wait(seconds):
            nonlocal clock
            clock += seconds

        with patch("clonker.display.monotonic", lambda: clock), patch.object(
                display._changed, "wait", wait):
            display.show("Start")
            display._refresh(Output())
        self.assertEqual(starts, [0, REFRESH, REFRESH + .25])

    async def test_slow_transfer_and_scroll(self):
        fake = Fake()
        fake.gate.clear()
        display = Display(fake.open)
        display.room("Den")
        async with display:
            await until(lambda: "display" in fake.events)
            for i in range(1000):
                display.show(str(i), "Den")
            await asyncio.sleep(.02)
            self.assertFalse(fake.images)
            fake.gate.set()
            await until(lambda: len(fake.images) == 2)
        self.assertEqual(fake.images[-1], render(Frame("999", "Den")).tobytes())
        self.assertEqual(fake.events, ["open", "display", "display", "hide", "close"])
        self.assertEqual(len(fake.threads), 1)
        self.assertNotIn(threading.get_ident(), fake.threads)

    async def test_protected_even_before_output(self):
        fake = Fake()
        with patch("clonker.display.NOTICE", .25):
            async with Display(fake.open) as display:
                display.alert("Full", "Den")
                display.show("Music", "Den")
                await until(lambda: fake.images)
                await until(lambda: display._state.dismiss is not None)
                first = display._state.dismiss
                display.alert("Full", "Den")
                await until(lambda: (display._state.dismiss or 0) > first)
                self.assertEqual(fake.images, [render(Frame("Full", "Den")).tobytes()])
                await until(lambda: len(fake.images) == 2)
                self.assertEqual(fake.images[-1], render(Frame("Music", "Den")).tobytes())

    async def test_retry(self):
        fake = Fake(1)
        async with Display(fake.open) as display:
            display.handshake()
            await until(lambda: fake.images)
            self.assertEqual(display.retries, 1)
            self.assertEqual(fake.images[0], render(Frame("DAVID SENT ME")).tobytes())

    async def test_strict_retry(self):
        fake = Fake(1)
        with self.assertRaisesRegex(RuntimeError, "required retry"):
            async with Display(fake.open, strict=True) as display:
                display.show("Play")
                await until(lambda: fake.images)
        self.assertEqual(fake.events[-1], "close")

    async def test_optional_output_failure(self):
        fake = Fake(2)
        async with Display(fake.open) as display:
            display.show("Play")
            await until(lambda: display.error)
            for i in range(1000):
                display.show(str(i))
            self.assertEqual(display._state.message, Frame("Play"))
            self.assertIsInstance(display.error, OSError)
        self.assertEqual(fake.events.count("display"), 2)
        self.assertEqual(fake.events[-1], "close")

    async def test_render_failure(self):
        fake = Fake()
        with patch("clonker.display.oled.render", side_effect=ValueError("font")):
            async with Display(fake.open) as display:
                display.show("Play")
                await until(lambda: display.error)
        self.assertIsInstance(display.error, ValueError)
        self.assertEqual(fake.events[-1], "close")

    async def test_shutdown_failure(self):
        def release():
            raise OSError("close failed")

        fake = Fake()
        for strict in (False, True):
            display = Display(lambda: (fake, release), strict=strict)
            if strict:
                with self.assertRaisesRegex(OSError, "close failed"):
                    async with display:
                        pass
            else:
                async with display:
                    pass
                self.assertIsInstance(display.error, OSError)

    async def test_failed_transfer(self):
        fake = Fake(2)
        display = Display(fake.open, strict=True)
        display.show("Play")
        with self.assertRaisesRegex(OSError, "bus failed"):
            async with display:
                await until(lambda: display.error)
        self.assertEqual(fake.events[-2:], ["hide", "close"])

    async def test_open_failure(self):
        def unavailable():
            raise OSError("no panel")

        async with Display(unavailable) as display:
            await until(lambda: display.error)
            display.show("Still running")
        self.assertIsInstance(display.error, OSError)
        with self.assertRaisesRegex(OSError, "no panel"):
            async with Display(unavailable, strict=True) as display:
                await until(lambda: display.error)

    async def test_cancel_during_write(self):
        fake = Fake()
        fake.gate.clear()
        display = Display(fake.open)
        display.show("Play")

        async def run():
            async with display:
                await asyncio.Event().wait()

        task = asyncio.create_task(run())
        await until(lambda: "display" in fake.events)
        task.cancel()
        await asyncio.sleep(.02)
        self.assertFalse(task.done())
        self.assertNotIn("close", fake.events)
        fake.gate.set()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(fake.events[-2:], ["hide", "close"])

    async def test_cancel(self):
        fake = Fake()

        async def run():
            async with Display(fake.open) as display:
                display.room("Den")
                await asyncio.Event().wait()

        task = asyncio.create_task(run())
        await until(lambda: fake.images)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(fake.events[-2:], ["hide", "close"])


if __name__ == "__main__":
    # The installed Pi invocation also requires its pinned display libraries.
    # Ordinary unittest discovery remains usable with just Pillow.
    from importlib.metadata import version
    from unittest.mock import create_autospec

    class InstalledStack(unittest.TestCase):
        def test_pinned_stack(self):
            import smbus2
            from luma.core.interface.serial import i2c
            from luma.oled.device import sh1106

            for package, pin in (("Pillow", "13.0.0"), ("luma.core", "2.6.0"),
                                 ("luma.oled", "3.16.0"), ("smbus2", "0.6.1")):
                self.assertEqual(version(package), pin, package)

            # Supply an existing fake bus. Never construct SMBus or call open_panel.
            bus = create_autospec(smbus2.SMBus, instance=True)
            serial = i2c(bus=bus, address=0x3C)
            device = sh1106(serial, width=128, height=64)
            bus.reset_mock()
            panel = Panel(device)
            panel.update(Frame("Movie", "Den", inverted=True))
            panel.update(None)
            panel.update(Frame("Mode", "CONFIG"))
            device.cleanup()
            bus.write_i2c_block_data.assert_called()
            bus.open.assert_not_called()

    unittest.main(verbosity=2)
