# The Clonker 20000
# clonker/display/demo.py
# Clonker Designed by David Jacobson

"""Standalone owner exercise. No hardware access without explicit opt-in."""

import argparse
import asyncio

from . import Display
from .oled import open_panel


async def exercise(display):
    async with display:
        async def pause(seconds=1.5):
            await asyncio.sleep(seconds)
            if display.error:
                raise display.error
            if display.retries:
                raise RuntimeError("Transfer required retry")

        room = "Den"
        print("Ready, room, volume replaced by mute, then room")
        display.show("READY!", "CLONKER")
        await pause()
        display.room(room)
        await pause()
        display.show("VOL +", room)
        await pause(.6)
        display.show("Mute on", room)
        await pause(3)

        print("Scroll to Movie, inverted admission, local completion")
        for index in range(30):
            display.show(f"Choice {index + 1}", room, duration=None)
            await pause(.035)
        display.show("Movie", room, duration=None)
        await pause()
        display.show("Movie", room, inverted=True)
        await pause()
        display.show("Movie done", room)
        await pause()
        display.show("Mode", "CONFIG", duration=None)
        await pause()
        display.show("Mode", "RUN")
        await pause()

        print("Incomplete despite scrolling, then Music, error, handshake")
        display.alert("2/5 accepted", room, "1 unsure / 2 skipped")
        await pause(.5)
        display.show("Music", room, duration=None)
        await pause(5)
        display.alert("Queue full", room)
        await pause(5)
        display.handshake()
        print("Expect room after 2 s, blank at 15 s, then wake with Play")
        await pause(17)
        display.show("Play", room)
        await pause()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hardware", required=True, action="store_true",
                        help="Only after electrical, transplant and exercise approval")
    parser.parse_args()
    try:
        asyncio.run(exercise(Display(open_panel)))
    except KeyboardInterrupt:
        pass
    print("Stopped.")


if __name__ == "__main__":
    main()
