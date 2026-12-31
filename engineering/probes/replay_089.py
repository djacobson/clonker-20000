"""Offline only. Run with python -m engineering.probes.replay_089 REPORT ..."""

from ast import literal_eval
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
import sys
from types import SimpleNamespace

from clonker.controls.encoders import Encoder
from .gpio_lab import PAIRS, REST, UP
from .gpio_lab.report import stats
from .gpio_lab.shadows import Candidate, Control, Integrity, rising


class EdgeType:
    RISING_EDGE = "RISING_EDGE"
    FALLING_EDGE = "FALLING_EDGE"


def records(lines):
    """Keep original batch boundaries and delivery order."""
    batch = None
    for line in lines:
        if line.startswith("  "):
            p, direction, global_n, local_n, stamp = line.split()
            if direction not in (EdgeType.RISING_EDGE, EdgeType.FALLING_EDGE):
                raise ValueError(direction)
            batch.append(SimpleNamespace(Type=EdgeType, event_type=direction,
                                         line_offset=int(p), global_seqno=int(global_n),
                                         line_seqno=int(local_n), timestamp_ns=int(stamp)))
            continue
        if batch is not None:
            yield header, (receipt, batch)
            batch = None
        mode, attempt, time, kind, data = line.split(maxsplit=4)
        header = mode, int(attempt), int(time), kind
        if kind == "batch":
            receipt = int(data.split()[0])
            batch = []
        else:
            yield header, literal_eval(data)
    if batch is not None:
        yield header, (receipt, batch)


class Replay:
    """Condition replay on recorded reseed decisions, never on scored actions."""

    def __init__(self, mode):
        self.mode = mode
        self.history = Integrity()
        self.actions = defaultdict(list)
        self.control = Control(self.sink("control"))
        self.tests = {name: Candidate(name == "paired", mode == "C", self.sink(name))
                      for name in ("fifo", "paired")}
        self.pending = []
        self.uncertain = set()
        self.loss = False
        self.levels = None
        self.samples = {}
        self.predicted = None
        self.fast = defaultdict(list)
        self.common = defaultdict(dict)
        self.completed = None

    def sink(self, name):
        def emit(kind, pin, value):
            if kind != "baseline":
                self.actions[name].append((kind, pin, value))
        return emit

    def sample(self, start, end, active, race):
        if race:
            return
        levels = REST.copy() if self.mode == "B" else dict.fromkeys(REST, False)
        for pin in ([UP] if self.mode == "B" else REST):
            levels[pin] = pin in active
        self.levels = levels
        # Probe only the phase information available after an uncontested read.
        # Keep travel across drains. Never infer a skipped intermediate state.
        for name, (a, b) in PAIRS.items():
            state = (levels[a] << 1) | levels[b]
            if name not in self.samples:
                self.samples[name] = Encoder(state)
            enc = self.samples[name]
            if enc.state ^ state == 3:
                self.paths[name].append("diagonal")
            if enc.state != state:
                self.paths[name].append(format(state, "02b"))
            step = enc.sample(state)
            if step:
                self.steps[name].append(step)
                if name == "volume":
                    self.completed = end
        if not self.history.levels or any(c.d is None for c in self.tests.values()):
            self.history.levels.update(levels)
        if self.control.decoder:
            self.control.quiet(levels, start, end)
        for c in self.tests.values():
            if self.loss:
                c.loss("line discontinuity or future time")
            else:
                c.apply(self.pending, levels, end, self.uncertain)
        self.pending.clear()
        self.uncertain.clear()
        self.loss = False

    def window(self, rows, fast=False):
        self.actions.clear()
        recorded = defaultdict(list)
        counts = Counter()
        costs = defaultdict(list)
        self.paths = defaultdict(list)
        self.steps = defaultdict(list)
        for (_, _, t, kind), data in rows:
            if kind == "batch":
                receipt, edges = data
                flags, pairs = self.history.check(edges, receipt)
                counts.update(flags)
                counts["edges"] += len(edges)
                counts["ambiguous batches"] += bool(pairs)
                if not self.control.decoder:
                    counts["control drained"] += len(edges)
                self.control.batch(edges, receipt)
                self.pending.extend(edges)
                self.uncertain.update(pairs)
                self.loss |= bool(flags["line_loss"] or flags["future"])
                for e in edges:
                    if self.predicted is not None:
                        self.predicted[e.line_offset] = rising(e)
                    costs["kernel to receipt"].append(receipt-e.timestamp_ns)
            elif kind == "sample":
                counts["race"] += data[3]
                costs["read"].append(data[1]-data[0])
                self.sample(*data)
                if not data[3]:
                    if self.predicted is not None and self.predicted != self.levels:
                        counts["sample disagreement"] += 1
                    self.predicted = self.levels.copy()
            elif kind == "reanchor":
                if data[1] in self.tests:
                    self.tests[data[1]].cancel("boundary reanchor")
            elif kind == "emit":
                name, event, pin, value, ref, drain = data
                if event == "baseline":
                    shadow = self.control if name == "control" else self.tests[name]
                    shadow.seed(self.levels, value)
                    counts[name+" seeds"] += 1
                elif value != "shutdown":
                    recorded[name].append((event, pin, value))
                if drain is not None:
                    costs[name+" drain to "+event].append(t-drain)
                    if fast and event == "volume":
                        self.common[drain][name] = t-drain
                elif ref is not None and event in ("press", "release"):
                    costs[name+" receipt to "+event].append(t-ref)
            elif kind == "state" and data[2]:
                print("unresolved", data[0], data[2])
            elif kind == "control_ns":
                costs["control batch"].append(data[0])
                costs["instrumentation"].append(data[1])
            elif kind == "turn" and data[2]:
                costs["turn"].append(t-data[0])
                if self.completed is not None:
                    costs["Volume completing sample from drain"].append(self.completed-data[0])
                    self.completed = None
            elif kind == "cost":
                costs["paired" if data[0] else "fifo"].append(data[1])
        if self.actions != recorded:
            raise ValueError(f"replay divergence {dict(self.actions)} vs {dict(recorded)}")
        print(dict(+counts))
        for name, path in self.paths.items():
            print(name, "samples", *path, "steps", self.steps[name])
        for name, events in recorded.items():
            print(name, events)
        for key, values in costs.items():
            print(key, "ns", stats(values))
            if fast:
                self.fast[key].extend(values)

    def summary(self):
        if not self.fast:
            return
        print(self.mode, "accepted fast Volume including concurrent")
        for key, values in self.fast.items():
            print(key, "ns", stats(values))
        for name in ("fifo", "paired"):
            values = [v[name] for v in self.common.values() if "fifo" in v and "paired" in v]
            print(name, "common drains ns", stats(values))


def replay(path):
    cards, raw = path.read_text().split("\nEvidence in delivery order.", 1)
    outcomes = {}
    for line in cards.splitlines():
        fields = line.split()
        if len(fields) >= 4 and fields[1] == "attempt" and fields[0] in ("A", "B", "C"):
            outcomes[int(fields[2])] = line
        if line.startswith("Measurement window"):
            outcomes[max(outcomes)] += " | " + line
    _, evidence = raw.split("GO/end process CPU ns\n", 1)
    rows = records(evidence.splitlines())
    for mode, stream in groupby(rows, lambda row: row[0][0]):
        if mode == "-":
            continue
        decoder = Replay(mode)
        for number, window in groupby(stream, lambda row: row[0][1]):
            print(outcomes[number] if number else mode+" outside")
            card = outcomes.get(number, "")
            fast = (" DONE " in card and "comfortably fast" in card
                    and "no timing or activity veto" in card)
            decoder.window(window, fast)
        decoder.summary()


if __name__ == "__main__":
    for filename in sys.argv[1:]:
        replay(Path(filename))
