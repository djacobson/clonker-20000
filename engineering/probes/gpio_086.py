"""Record one bounded GPIO session. Run as a module from app/."""

import asyncio
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
import platform
import time

from clonker.controls import monitor
from engineering.probes import legacy_gpio as gpio
from clonker.controls.decode import BUTTONS, CONFIG, CUSTOM, Decoder, INPUTS, ROOMS, VOLUME

LIMIT = 4096
NAMES = {
    **BUTTONS, CONFIG: "CONFIG",
    **{pin: f"Room {i}" for i, pin in enumerate(ROOMS, 1)},
    **{pin: f"Volume {phase}" for pin, phase in zip(VOLUME, "AB")},
    **{pin: f"Custom Action {phase}" for pin, phase in zip(CUSTOM, "AB")},
}


class Full(Exception):
    pass


class Capture:
    """Intercept reads, including events drained by production baseline()."""

    def __init__(self, request, records):
        self.get_values = request.get_values
        self.wait_edge_events = request.wait_edge_events
        self.request = request
        self.records = records
        self.remaining = LIMIT
        self.decoder = None
        self.fence = None

    def read_edge_events(self, max_events):
        edges = self.request.read_edge_events(max_events=min(max_events, self.remaining))
        observed = time.monotonic_ns()
        previous = self.decoder.levels.copy() if self.decoder else None
        self.records.append(("batch", edges, observed, self.fence, previous))
        self.remaining -= len(edges)
        start = time.monotonic_ns()
        sample = gpio.snapshot(self)
        self.records.append(("sample", start, time.monotonic_ns(), sample))
        if not self.remaining:
            raise Full
        return edges


async def run(records, opener=gpio.acquire):
    sequence = gpio.Sequence()
    loop = asyncio.get_running_loop()
    with opener() as request:
        tap = Capture(request, records)
        first = True
        while True:
            tap.decoder = tap.fence = None
            levels, tap.fence = await gpio.baseline(tap, sequence)
            records.append(("baseline", tap.fence, levels))
            tap.decoder = Decoder(levels, tap.fence, lambda *event: records.append(("emit", *event)))
            if first:
                monitor.initial(levels)
                print(f"Baseline {tap.fence} ns. Recording silently until Ctrl-C or {LIMIT} edges.",
                      flush=True)
                first = False
            ready = asyncio.Event()
            loop.add_reader(request.fd, ready.set)
            try:
                await gpio.consume(tap, tap.decoder, sequence, ready, tap.fence)
            finally:
                loop.remove_reader(request.fd)


def counter(previous):
    return None if previous is None else (previous + 1) % 2**32


def batch_lines(sequence, edges, observed, fence, previous):
    # Replay every predicate, even those skipped by consume's short circuit.
    levels = previous.copy() if previous is not None else None
    lost = False
    for edge in edges:
        pin = edge.line_offset
        total, line = sequence.total, sequence.lines.get(pin)
        seq_fail = not sequence.accept(edge)
        active = edge.event_type == edge.Type.RISING_EDGE
        delta = old = time_fail = level_fail = None
        if levels is not None:
            delta = edge.timestamp_ns - fence
            old = levels[pin]
            time_fail = edge.timestamp_ns < fence
            level_fail = old == active
        yield (
            f"BCM{pin} {NAMES[pin]} edge={edge.event_type.name}({edge.event_type.value}) "
            f"global={edge.global_seqno} prev_global={total} expected_global={counter(total)} "
            f"line={edge.line_seqno} prev_line={line} expected_line={counter(line)} "
            f"kernel_ns={edge.timestamp_ns} observed_ns={observed} baseline_delta_ns={delta} "
            f"previous={old} inferred={active} sequence_fail={seq_fail} "
            f"timestamp_fail={time_fail} level_fail={level_fail} already_lost={lost}"
        )
        if levels is not None:
            lost |= seq_fail or time_fail or level_fail
            if not lost:
                levels[pin] = active


def bits(levels):
    return " ".join(f"{pin}={int(levels[pin])}" for pin in INPUTS)


def report(records):
    sequence = gpio.Sequence()
    yield "Logical BCM values (1 active). None = unavailable. Sample times bracket get_values."
    yield " | ".join(f"{pin} {NAMES[pin]}" for pin in INPUTS)
    for kind, *data in records:
        if kind == "baseline":
            yield f"baseline_ns={data[0]} {bits(data[1])}"
        elif kind == "sample":
            yield f"sample_start_ns={data[0]} sample_end_ns={data[1]} {bits(data[2])}"
        elif kind == "batch":
            yield "baseline drain" if data[2] is None else "consume batch"
            yield from batch_lines(sequence, *data)
        else:
            yield f"decoder {data}"


def main():

    directory = Path.home() / "clonker-20000/runtime"
    directory.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    path = directory / f"gpio-086-{stamp}.txt"
    records = []
    with path.open("x", encoding="utf-8") as output:
        print(stamp, platform.freedesktop_os_release()["PRETTY_NAME"], platform.platform(),
              "Python", platform.python_version(), "gpiod", version("gpiod"),
              gpio.CHIP, time.get_clock_info("monotonic"), file=output)
        print(f"Capture: {path}")
        stop = "aborted"
        try:
            asyncio.run(run(records))
        except KeyboardInterrupt:
            stop = "Ctrl-C"
        except Full:
            stop = f"capture limit ({LIMIT} events), stopped early"
        finally:
            for row in report(records):
                print(row, file=output)
            print(stop, file=output)
    print(f"\n{stop}. Saved {path}")


if __name__ == "__main__":
    main()
