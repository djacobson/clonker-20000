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
            while seconds > 0:
                await asyncio.sleep(min(seconds, .25))
                display.check()
                seconds -= .25

        room = "Den"
        print("Ready, room, volume replaced by persistent mute, then timed status and room")
        display.show("READY!", "CLONKER")
        await pause()
        display.room(room)
        await pause()
        display.show("VOL +", room)
        await pause(.6)
        display.show("Mute on", room)
        await pause(3)
        display.show("Ready", room, duration=2)
        await pause(3)

        print("Scroll to Movie, inverted admission, local completion")
        for index in range(30):
            display.show(f"Choice {index + 1}", room)
            await pause(.035)
        display.show("Movie", room)
        await pause()
        display.show("Movie", room, inverted=True)
        await pause(3)
        display.show("Movie done", room)
        await pause()
        display.show("Mode", "CONFIG")
        await pause()
        display.show("Mode", "RUN")
        await pause()

        print("Incomplete despite scrolling, then Music, error, Music again, handshake")
        display.alert("2/5 accepted", room, "1 unsure / 2 skipped")
        await pause(.5)
        display.show("Music", room)
        await pause(5)
        display.alert("Queue full", room)
        await pause(5)
        display.handshake()
        print("Expect DAVID SENT ME until blank at 15 s, then wake with Play")
        await pause(17)
        display.show("Play", room)
        await pause()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hardware", required=True, action="store_true",
                        help="Only after electrical, transplant and exercise approval")
    parser.parse_args()
    display = Display(open_panel, strict=True)
    try:
        asyncio.run(exercise(display))
    except KeyboardInterrupt:
        display.check()
    print("Stopped.")


if __name__ == "__main__":
    main()
