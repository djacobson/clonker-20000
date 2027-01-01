# The Clonker 20000
# clonker/display/oled.py
# Clonker Designed by David Jacobson

"""Synchronous SH1106 output. Construct, update and close on one worker."""

from .render import render


class Panel:
    def __init__(self, device):
        self.device = device
        self.last = None
        self.awake = True

    def invalidate(self):
        # An interrupted command can leave both RAM and power state uncertain.
        self.last = self.awake = None

    def update(self, frame):
        if frame is None:
            if self.awake is not False:
                self.device.hide()
                self.awake = False
            return

        image = render(frame)
        pixels = image.tobytes()
        # On the Pi the I²C transfer dominated frame time. Different
        # messages can render identically, so compare the actual pixels.
        if pixels != self.last:
            self.device.display(image)
            self.last = pixels
        if not self.awake:
            self.device.show()
            self.awake = True


def open_panel():
    """Return device and bus release callback. Physical operation only."""
    from luma.core.interface.serial import i2c
    from luma.oled.device import sh1106
    from clonker.controls.pins import OLED_ADDRESS

    class OLED(sh1106):
        def cleanup(self):
            # luma registers an atexit hook even before initialization finishes.
            # The worker explicitly hides the panel and closes the bus instead.
            pass

    serial = i2c(port=1, address=OLED_ADDRESS)
    try:
        return OLED(serial, width=128, height=64), serial.cleanup
    except Exception:
        serial.cleanup()
        raise
