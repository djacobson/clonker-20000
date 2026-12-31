"""Bench-only SH1106 page comparisons for the installed 128×64 panel."""

from PIL import Image

from clonker.controls.pins import OLED_ADDRESS


def packed(device, image, *, combined=False):
    from smbus2 import i2c_msg

    if image.mode != "1" or image.size != (128, 64):
        raise ValueError("Expected 128×64 monochrome output")
    # Each rotated row is an original column, bottom first. Pillow packs
    # MSB first, so its last byte holds page zero with the top pixel in bit 0.
    columns = image.transpose(Image.Transpose.ROTATE_270).tobytes()
    for page in range(8):
        data = columns[7-page::8]
        if combined:
            # Co=1 before each command, then Co=0, D/C=1 for the data run.
            prefix = bytes((0x80, 0xb0 + page, 0x80, 2, 0x80, 0x10, 0x40))
            message = i2c_msg.write(OLED_ADDRESS, prefix + data)
            device._serial_interface._bus.i2c_rdwr(message)
        else:
            device.command(0xb0 + page, 2, 0x10)
            device.data(list(data))
