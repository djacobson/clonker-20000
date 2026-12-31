# The Clonker 20000
# clonker/controls/monitor.py
# Clonker Designed by David Jacobson

"""Schrödinger’s Switches. Observe decoded controls without starting the app."""

import asyncio

from .buttons import BUTTONS, MONITOR_HOLD_NS
from .encoders import CUSTOM, VOLUME
from .gpio import CHIP, listen
from .selectors import CONFIG, ROOMS, unique_room


def initial(levels):
    print("Schrödinger’s Switches · BCM numbers · inactive does not prove connection")
    for pin, name in BUTTONS.items():
        print(f"  {pin:2} {name}: {'pressed' if levels[pin] else 'released'}")
    for name, (a, b) in (("Volume", VOLUME), ("Custom Action", CUSTOM)):
        print(f"  {name} A/B ({a}/{b}) active bits: {int(levels[a])}{int(levels[b])}")
    room = unique_room(levels) or ("overlap" if any(levels[p] for p in ROOMS) else "open")
    print(f"  Room {room} (1/2/3 on {ROOMS})")
    print(f"  {CONFIG} {'CONFIG pending' if levels[CONFIG] else 'RUN'} · Ctrl-C to exit")


def report(kind, pin, value):
    if kind == "loss":
        print(f"GPIO loss: {value}. Resetting controls.")
    elif kind == "handshake":
        print("Secret handshake · DAVID SENT ME")
    elif kind in ("volume", "scroll"):
        name, (a, b) = ("Volume", VOLUME) if kind == "volume" else ("Custom Action", CUSTOM)
        direction = "clockwise" if value > 0 else "counterclockwise"
        print(f"{name} BCM {a}/{b} {value:+d} detent {direction}")
    elif kind == "room":
        print(f"Room {value} BCM {pin}")
    elif pin == CONFIG:
        print(f"{kind.upper()} BCM {pin}")
    else:
        print(f"{BUTTONS[pin]} BCM {pin} {kind}")


def held(pin):
    print(f"{BUTTONS[pin]} BCM {pin} held {MONITOR_HOLD_NS // 1_000_000} ms")


def status(message, pin):
    if pin is None:
        print(f"Controls {message}")
    else:
        print(f"{BUTTONS[pin]} BCM {pin} {message}")


def main():
    try:
        print("Monitor only · Room 1 assigned · Rooms 2 and 3 unassigned")
        asyncio.run(listen(report, initial, observe_hold=held, observe=status,
                           room_ids={"room-1"}))
    except KeyboardInterrupt:
        print("\nStopped.")
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        raise SystemExit(f"GPIO {CHIP}: {error}") from None


if __name__ == "__main__":
    main()
