"""Compare the pinned luma driver and both bench modes without opening I2C."""

import random
import unittest
from unittest.mock import patch

from PIL import Image

from clonker.display.oled import open_panel
from .oled_102 import packed


class Transfers(unittest.TestCase):
    def setUp(self):
        bus = self.enterContext(patch("smbus2.SMBus")).return_value
        self.device, close = open_panel()
        self.addCleanup(close)
        self.writes = []
        bus.write_i2c_block_data.side_effect = lambda addr, reg, data: self.writes.append(
            (addr, bytes([reg, *data])))
        bus.i2c_rdwr.side_effect = lambda msg: self.writes.append((msg.addr, bytes(msg)))
        self.bus = bus

    def test_pages(self):
        for pixels in (bytes(1024), b"\xff"*1024, random.Random(102).randbytes(1024)):
            image = Image.frombytes("1", (128, 64), pixels)
            self.writes.clear()
            self.device.display(image)
            stock = self.writes.copy()
            self.assertEqual(len(stock), 16)
            self.writes.clear()
            packed(self.device, image)
            self.assertEqual(self.writes, stock)
            self.writes.clear()
            packed(self.device, image, combined=True)
            self.assertEqual(len(self.writes), 8)
            for page, (addr, message) in enumerate(self.writes):
                self.assertEqual(addr, 0x3c)
                self.assertEqual(message[:6:2], b"\x80"*3)
                self.assertEqual(stock[2*page], (addr, b"\0" + message[1:6:2]))
                self.assertEqual(stock[2*page+1], (addr, message[6:]))

    def test_failure_stops_frame(self):
        for combined in (False, True):
            self.bus.i2c_rdwr.reset_mock()
            self.bus.i2c_rdwr.side_effect = [None, OSError("NACK")]
            with self.assertRaisesRegex(OSError, "NACK"):
                packed(self.device, Image.new("1", (128, 64)), combined=combined)
            self.assertEqual(self.bus.i2c_rdwr.call_count, 2)
