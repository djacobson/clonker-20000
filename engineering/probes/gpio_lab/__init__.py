"""Guided GPIO comparison. No application or device dispatch."""

from dataclasses import dataclass

from clonker.controls.decode import INPUTS, ROOMS, VOLUME, CUSTOM, CONFIG
from clonker.controls.pins import UP_BUTTON_PIN as UP, DOWN_BUTTON_PIN as DOWN
from engineering.probes.gpio_086 import NAMES

REST = {p: p == ROOMS[0] for p in INPUTS}
FILTER = (UP, DOWN, *ROOMS)
PAIRS = {"volume": VOLUME, "scroll": CUSTOM}
MODES = {"A": "grouped raw", "B": "Up alone raw", "C": "grouped mixed 5 ms"}
SAFETY = ("Confirm production and monitor stopped, direct USB wall power, battery board "
          "disconnected. Room 1, RUN, buttons released, knobs stationary at stops (00).")


@dataclass(frozen=True)
class Block:
    task: str
    steps: int = 0
    knob: str = "volume"
    taps: int = 0
    button: int = UP
    states: tuple = ()

    def expected(self):
        return (f"{self.knob} {self.steps:+} detents, {self.taps} {NAMES[self.button]} "
                f"press/release pairs, selector changes {self.states or 'none'}, nothing else")


def plan(mode):
    if mode == "A":
        yield Block("1 Stay still for at least three seconds.")
    stage = {"A": 2, "B": 8, "C": 9}[mode]
    yield Block(f"{stage} Press and release Up three times, pause a second between edges.", taps=3)
    if mode != "B":
        yield Block(f"{stage} Press and release Down once.", taps=1, button=DOWN)
    yield Block(f"{stage} Tap Up twice quickly but distinctly, releasing fully.", taps=2)
    if mode == "B":
        return
    for stage, count, pace, taps in [(3, 2, "slow", 0), (5, 10, "comfortably fast", 0),
                                     (6, 10, "comfortably fast", 1), (7, 2, "slow", 0)]:
        if stage == 5:
            yield Block("4 Ease Volume partway clockwise, reverse to original stop without clicking.")
        knob = "Custom Action" if stage == 7 else "Volume"
        for sign, direction in [(1, "clockwise"), (-1, "counterclockwise")]:
            extra = " With free hand press and release Up once during rotation." if taps else ""
            yield Block(f"{stage} Turn {knob} {count} {pace} detents {direction}.{extra}",
                        sign * count, "scroll" if stage == 7 else "volume", taps)
    yield Block("7 Room 1 to 2, pause a second, back to 1.", states=("room2", "room1"))
    if mode == "A":
        yield Block("7 Switch to CONFIG for a second then RUN.", states=("config", "run"))
