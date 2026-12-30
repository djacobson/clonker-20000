# The Clonker 20000
# clonker/controls/selectors.py
# Clonker Designed by David Jacobson

"""Physical selectors and handshake. Room assignment belongs to the caller."""

from . import pins

ROOMS = (pins.ROOM_SELECTOR_A_PIN, pins.ROOM_SELECTOR_B_PIN, pins.ROOM_SELECTOR_C_PIN)
CONFIG = pins.CONFIG_SWITCH_PIN
STABLE_NS = 50_000_000
HANDSHAKE_NS = 10_000_000_000
SEQUENCE = (2, 3, 2, 3, 2, 3)


def unique_room(levels):
    active = [number for number, pin in enumerate(ROOMS, 1) if levels[pin]]
    return active[0] if len(active) == 1 else None


class Selectors:
    """Keep last unique room through travel. Only physical low can enter CONFIG."""

    def __init__(self, levels, emit, now, pending):
        self.emit = emit
        self.room = unique_room(levels)
        self.config = False
        self.progress = 0

        if levels[CONFIG]:
            pending["config", CONFIG] = now + STABLE_NS

    def edge(self, pin, active, now, pending):
        if pin != CONFIG:
            pending["room", None] = now + STABLE_NS
        elif active:
            pending["config", CONFIG] = now + STABLE_NS
        else:
            pending.pop(("config", CONFIG), None)
            self.run()

    def commit(self, kind, levels, due):
        if kind == "room":
            self.select(unique_room(levels), due)
        else:
            self.config = True
            self.emit("config", CONFIG, None)

    def assigned_room(self, room_ids):
        """Gate new commands on membership. Never gate release cleanup."""
        if self.room is not None and (key := f"room-{self.room}") in room_ids:
            return key
        return None

    def run(self):
        self.progress = 0
        if self.config:
            self.config = False
            self.emit("run", CONFIG, None)

    def select(self, room, now):
        if room is None or room == self.room:
            return
        self.room = room
        self.emit("room", ROOMS[room - 1], room)
        if not self.config:
            return

        if self.progress and now - self.started > HANDSHAKE_NS:
            self.progress = 0
        if room != SEQUENCE[self.progress]:
            self.progress = 0
            return
        if not self.progress:
            self.started = now
        self.progress += 1
        if self.progress == len(SEQUENCE):
            self.progress = 0
            self.emit("handshake", CONFIG, None)
