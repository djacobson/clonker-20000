"""Hardware-free display regression, including a deliberately stalled transfer."""

import asyncio
import threading
import unittest
from unittest.mock import patch

from clonker.display import Display, Frame, State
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
    async def test_slow_transfer_and_scroll(self):
        fake = Fake()
        fake.gate.clear()
        display = Display(fake.open)
        display.room("Den")
        async with display:
            await until(lambda: "display" in fake.events)
            for i in range(1000):
                display.show(str(i), "Den", duration=None)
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
                display.show("Music", "Den", duration=None)
                await until(lambda: fake.images)
                await asyncio.sleep(.15)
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

    async def test_failed_transfer(self):
        fake = Fake(2)
        display = Display(fake.open)
        display.show("Play")
        with self.assertRaisesRegex(OSError, "bus failed"):
            async with display:
                await until(lambda: display.error)
        self.assertEqual(fake.events[-2:], ["hide", "close"])

    async def test_open_failure(self):
        def unavailable():
            raise OSError("no panel")

        with self.assertRaisesRegex(OSError, "no panel"):
            async with Display(unavailable) as display:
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
