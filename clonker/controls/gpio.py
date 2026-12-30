# The Clonker 20000
# clonker/controls/gpio.py
# Clonker Designed by David Jacobson

"""Own one libgpiod v2 request on the asyncio loop.

A baseline replaces all previous input state. On loss the consumer must
cancel outstanding gestures and invalidate CONFIG before accepting a new
baseline. No hardware imports are needed for replay.
"""

import asyncio
import time

from .decode import Decoder, INPUTS

CHIP = "/dev/gpiochip0"


def acquire():
    import gpiod
    from gpiod.line import Bias, Clock, Direction, Edge

    settings = gpiod.LineSettings(
        direction=Direction.INPUT, bias=Bias.PULL_UP, active_low=True,
        edge_detection=Edge.BOTH, event_clock=Clock.MONOTONIC,
    )
    return gpiod.request_lines(CHIP, consumer="clonker", config={INPUTS: settings})


def snapshot(request):
    return dict(zip(INPUTS, (bool(v.value) for v in request.get_values(INPUTS)), strict=True))


class Sequence:
    """Track request-wide and individual unsigned 32-bit counters."""

    def __init__(self):
        self.total = 0
        self.lines = dict.fromkeys(INPUTS, 0)

    def accept(self, edge):
        pin = edge.line_offset
        valid = edge.global_seqno == (self.total + 1) % 2**32
        if not valid:
            # Missing edges could belong to any line. A level snapshot
            # cannot restore counters. Relearn each on its next event.
            self.lines.clear()
        previous = self.lines.get(pin)
        if previous is not None and edge.line_seqno != (previous + 1) % 2**32:
            valid = False
        self.total = edge.global_seqno
        self.lines[pin] = edge.line_seqno
        return valid


async def baseline(request, sequence):
    # Discard startup chatter and anything racing the level read.
    for _ in range(100):
        await asyncio.sleep(.005)
        if not request.wait_edge_events(0):
            levels = snapshot(request)
            # Fence the completed read before the last readiness check.
            # A later-delivered older interrupt cannot safely be replayed.
            now = time.monotonic_ns()
            if not request.wait_edge_events(0):
                return levels, now
        for edge in request.read_edge_events(max_events=64):
            sequence.accept(edge)
    raise RuntimeError("GPIO inputs did not settle")


async def listen(emit, initial, opener=acquire, *, observe_hold=None):
    """Call initial(levels) at startup and each resync. Cancel to release."""
    loop = asyncio.get_running_loop()
    ready = asyncio.Event()
    sequence = Sequence()
    with opener() as request:
        while True:
            levels, now = await baseline(request, sequence)
            decoder = Decoder(levels, now, emit, observe_hold=observe_hold)
            initial(levels)
            loop.add_reader(request.fd, ready.set)
            try:
                await consume(request, decoder, sequence, ready, now)
            finally:
                loop.remove_reader(request.fd)


async def consume(request, decoder, sequence, ready, baseline_ns):
    """Drain bounded batches before advancing quiet timers to the current monotonic time."""
    loop = asyncio.get_running_loop()
    while True:
        now = time.monotonic_ns()
        if request.wait_edge_events(0):
            batch = request.read_edge_events(max_events=64)
            if not batch:
                raise RuntimeError("GPIO event stream closed")
            lost = False
            for edge in batch:
                pin = edge.line_offset
                # Kernel edge names already reflect active_low.
                active = edge.event_type == edge.Type.RISING_EDGE
                if (not sequence.accept(edge)
                        or edge.timestamp_ns < baseline_ns
                        or decoder.levels[pin] == active):
                    lost = True
                if not lost:
                    decoder.edge(pin, active, edge.timestamp_ns)
            if lost:
                decoder.emit("loss", None, "sequence, timestamp or level discontinuity")
                return
            await asyncio.sleep(0)
            continue

        due = decoder.deadline
        if due is not None and due <= now:
            levels = snapshot(request)
            if request.wait_edge_events(0):
                continue
            if levels != decoder.levels:
                decoder.emit("loss", None, "level mismatch")
                return
            decoder.advance(now)
            continue

        ready.clear()
        timer = None
        if due is not None:
            timer = loop.call_later((due - now) / 1e9, ready.set)
        try:
            await ready.wait()
        finally:
            if timer is not None:
                timer.cancel()
