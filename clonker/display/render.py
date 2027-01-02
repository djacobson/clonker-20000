# The Clonker 20000
# clonker/display/render.py
# Clonker Designed by David Jacobson

"""Centered monochrome labels. Pillow supplies the font, no OS font paths."""

from dataclasses import dataclass
from functools import lru_cache

from PIL import Image, ImageOps, ImageDraw, ImageFont


@dataclass(frozen=True)
class Frame:
    text: str
    heading: str = ""
    detail: str = ""
    inverted: bool = False
    meridiem: str = ""


@lru_cache(maxsize=16)
def _font(size):
    return ImageFont.load_default(size=size)


def _line(draw, text, center, size, height):
    text = " ".join(text.upper().split())
    if not text:
        return

    # Fit the ink, including bearings. Keep a readable floor for long names.
    for points in range(size, 9, -1):
        font = _font(points)
        left, top, right, bottom = font.getbbox(text)
        if right - left <= 124 and bottom - top <= height:
            break
    else:
        while text and font.getlength(text + "...") > 123:
            text = text[:-1]
        text += "..."
        left, top, right, bottom = font.getbbox(text)

    draw.text(((128 - left - right) // 2, center - (top + bottom) // 2),
              text, font=font, fill=255)


def _snapshot(image, frame):
    # Fit the actual ink, keeping the suffix smaller and baseline aligned.
    def ink(text, points):
        mask = Image.new("L", (320, 96))
        ImageDraw.Draw(mask).text((0, 0), text, font=_font(points), fill=255)
        return mask.crop(mask.getbbox())

    suffix = ink(frame.meridiem, 16)
    digits = ink(frame.text, 80).resize((120 - suffix.width, 50), Image.Resampling.LANCZOS)
    image.paste(digits, (2, 7))
    image.paste(suffix, (126 - suffix.width, 57 - suffix.height))


def render(frame):
    image = Image.new("L", (128, 64))
    if frame.meridiem:
        _snapshot(image, frame)
        return image.convert("1", dither=Image.Dither.NONE)
    draw = ImageDraw.Draw(image)
    _line(draw, frame.heading, 10, 13, 16)
    center = 32 if frame.detail or not frame.heading else 39
    _line(draw, frame.text, center, 24, 22)
    _line(draw, frame.detail, 54, 13, 16)
    image = image.convert("1", dither=Image.Dither.NONE)
    return ImageOps.invert(image) if frame.inverted else image
