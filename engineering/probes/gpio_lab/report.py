"""Deferred analysis. All times in monotonic ns unless explicitly labelled."""

from collections import Counter, defaultdict
from math import ceil
from statistics import median
import resource

from . import FILTER, MODES, NAMES, PAIRS, UP


def stats(values):
    if not values:
        return "n=0"
    v = sorted(values)
    return f"n={len(v)} median={median(v):g} p95={v[ceil(.95*len(v))-1]} max={v[-1]}"


def score(block, actions):
    counts = Counter(kind for kind, p, v in actions)
    taps = [(kind, p) for kind, p, v in actions if kind in ("press", "release")]
    states = [f"room{v}" if kind == "room" else kind for kind, p, v in actions
              if kind in ("config", "run", "room", "handshake")]
    expected = [("press", block.button), ("release", block.button)] * block.taps
    steps = [v for kind, p, v in actions if kind == block.knob]
    correct = sum(v * block.steps > 0 for v in steps)
    wrong = sum(v * block.steps < 0 for v in steps)
    missing = max(0, abs(block.steps)-correct)
    extra = len(steps)-correct-wrong + max(0, correct-abs(block.steps))
    extra += counts["scroll" if block.knob == "volume" else "volume"]
    issues = {k: counts[k] for k in ("loss", "cancel", "local", "anchor", "baseline", "held")}
    ok = (not (wrong or missing or extra)
          and taps == expected and tuple(states) == block.states)
    return ok, (f"{block.knob}={steps} correct={correct} wrong={wrong} missed={missing} "
                f"phantom/excess={extra} buttons={taps} selectors={states} {issues}")


REFERENCE = {"control": "completing batch receipt", "fifo": "completing batch receipt",
             "paired": "grouped sample end"}


def analyze(block, rows, peaks, result):
    actions = defaultdict(list)
    times = defaultdict(list)
    flags = Counter()
    sizes, rotary, buttons = [], [], []
    start = cpu = None
    details = []
    unresolved = set(REFERENCE)
    invalid = []
    ended = False
    overlap = 0
    for mode, attempt, t, kind, *data in rows:
        if kind == "batch":
            seen, batch, anomalies, ambiguous = data
            sizes.append(len(batch))
            flags.update(anomalies)
            for e in batch:
                times["kernel to receipt"].append(seen-e.timestamp_ns)
                if start is not None and e.timestamp_ns < start:
                    flags["pre_GO"] += 1
                if e.line_offset in PAIRS[block.knob]:
                    rotary.append(e.timestamp_ns)
                if e.line_offset == UP:
                    buttons.append(e.timestamp_ns)
        elif kind == "emit":
            name, event, pin, value, seen, drain = data
            actions[name].append((event, pin, value))
            if event in PAIRS:
                times[f"{name} {REFERENCE[name]} to {event}"].append(t-seen)
                times[f"{name} drain start to {event}"].append(t-drain)
            elif seen is not None and event in ("press", "release", "room", "config", "run"):
                times[name+" receipt to "+event].append(t-seen)
        elif kind == "sample":
            times["group read"].append(data[1]-data[0])
            flags["sample_race"] += data[3]
        elif kind == "control_ns":
            times["control batch"].append(data[0])
            times["integrity and recording"].append(data[1])
        elif kind == "cost":
            times["paired work" if data[0] else "fifo work"].append(data[1])
        elif kind == "turn" and data[2]:
            times["drain total"].append(t-data[0])
        elif kind == "state":
            name, state, reasons = data
            if not reasons:
                unresolved.discard(name)
            details.append(f"{name} final selectors(room,CONFIG,progress)={state['selectors']} "
                           f"unresolved={reasons or 'none'}")
        elif kind == "GO":
            start, cpu = t, data[0]
        elif kind == "end" and start is not None and t > start:
            ended = True
            details.append(f"CPU ns={data[0]-cpu} one core %={100*(data[0]-cpu)/(t-start):.2f}")
    details.append(f"batches={len(sizes)} peak={max(sizes, default=0)} edges={sum(sizes)} "
                   f"full64={sizes.count(64)} anomalies={dict(flags)}")
    if block.steps and len(rotary) > 1 and max(rotary) > min(rotary):
        rate = abs(block.steps)*1e9/(max(rotary)-min(rotary))
        overlap = sum(min(rotary) <= b <= max(rotary) for b in buttons)
        details.append(f"declared detents/event-span s={rate:.2f} overlapping Up edges={overlap}")
    if result == "incomplete" or not ended:
        invalid.append("incomplete measurement")
    if block.steps and block.taps and not overlap:
        invalid.append("concurrency unverified")
    if block.task.startswith("1 ") and sizes:
        invalid.append("stationary activity")
    if flags["pre_GO"]:
        invalid.append("late pre-GO evidence")
    details.append("Measurement window " + ("REVIEW " + ", ".join(invalid) if invalid else "no timing or activity veto"))
    results = {}
    for name in REFERENCE:
        accurate, summary = score(block, actions[name])
        safety = any(kind in ("loss", "cancel", "local", "baseline") for kind, _, _ in actions[name])
        ok = accurate and not safety and name not in unresolved and not invalid and result == "DONE"
        results[name] = ok
        accuracy = "counts/order agree" if accurate else "discrepancy"
        if not ended or result == "incomplete":
            accuracy = "incomplete"
        details.append(f"{name} {'match' if ok else 'REVIEW'} {summary} accuracy={accuracy} "
                       f"recovery/ambiguity={safety} unresolved/missing state={name in unresolved}")
        samples = times.get(f"{name} drain start to {block.knob}")
        if samples:
            peaks[mode, name].extend(samples)
    details.extend(f"{key} ns {stats(v)}" for key, v in times.items())
    return results, details


def report(j, status):
    by_attempt = defaultdict(list)
    for row in j.rows:
        by_attempt[row[1]].append(row)
    peaks = defaultdict(list)
    reviews = Counter()
    cards = []
    outcomes = Counter()
    flagged = []
    for i, (mode, block, result) in j.blocks.items():
        cards.extend(["", f"{mode} attempt {i} {result} {block.task}", "Declared target " + block.expected()])
        outcomes[result] += 1
        results, details = analyze(block, by_attempt[i], peaks, result)
        if not all(results.values()):
            flagged.append(i)
        cards.extend(details)
        for name, ok in results.items():
            if not ok:
                reviews[name] += 1
    yield "GPIO Laboratory | " + status + " | engineering observations only, no qualification"
    yield f"Session status describes collection only. Attempts {dict(outcomes)}. Only DONE is accepted."
    yield f"REVIEW attempts {flagged} including repeats and incomplete. Per shadow {dict(reviews)}"
    for row in by_attempt[0]:
        if row[3] == "reanchor":
            preceding, name, reasons, fence = row[4:]
            where = f"after attempt {preceding}" if preceding else "before measurement"
            yield f"REVIEW {row[0]} boundary intervention {where} {name} {reasons} fence={fence}"
    yield f"Peak RSS KiB (Linux) {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}"
    for key, values in peaks.items():
        yield f"{key} live drain start to detent ns all attempts {stats(values)}"
        if key[0] == "C" and peaks.get(("A", key[1])) and max(values) > max(peaks["A", key[1]]):
            yield "REVIEW worst delay exceeds grouped raw"
    for mode in MODES:
        events = [row for row in by_attempt[0] if row[0] == mode and row[3] == "batch"]
        yield f"{mode} outside blocks including startup/recovery: {sum(len(r[5]) for r in events)} edges"
    yield "Platform"
    for key, value in j.info.items():
        yield f"{key} = {value}"
    for mode in MODES:
        lifecycle = [r[3] for r in by_attempt[0] if r[0] == mode and r[3] in ("request", "opened", "released")]
        yield f"{mode} lifecycle {lifecycle or 'not reached'}"
    yield f"Requests {MODES} active low pull up both edges monotonic. C filter BCM {FILTER}."
    yield f"BCM logical names {NAMES}"
    yield "B samples only Up. Other decoder inputs fixed at rest. Equal counters structural."
    yield "C success cannot distinguish software fallback from hardware. Cached reads and late workers possible."
    yield "Live shadows share scheduling. Control uses full switch timers even in C (not fair filtered latency)."
    yield "Rotary control/FIFO use completing batch receipt. Paired uses sample end, excluding acquisition."
    yield "Compare drain start to emission across shadows. This includes validation and racing reads."
    yield "Switch times use latest report on line or room group. Delayed control reconstruction can reference a later edge."
    yield "control_ns = control work then integrity/recording. Decoder order control, fifo, paired biases timings."
    yield "Grouped reads include both pairs, no electrical simultaneity guarantee. Cost includes Python."
    yield "Owner counts and partial excursions unverified. Event span excludes travel before first report."
    yield "Kernel time is not physical time. No hand-to-command latency. Lost round trips can be invisible."
    yield "Review races, cancellations, idle edges, unresolved loss and responsiveness even with matching counts."
    yield from cards
    yield "\nEvidence in delivery order. Request attempt (0 outside blocks) time_ns kind data"
    yield "batch receipt_ns flags uncertain_pairs then BCM edge global line kernel_ns"
    yield "sample start end active_BCM raced | emit shadow event pin value reference_ns rotary_drain_start"
    yield "state shadow snapshot reasons | reanchor preceding_attempt shadow reasons fence"
    yield "turn start sample_end edges | cost paired_bool ns | GO/end process CPU ns"
    for mode, attempt, t, kind, *data in j.rows:
        prefix = f"{mode} {attempt} {t} {kind}"
        if kind == "batch":
            seen, batch, flags, ambiguous = data
            yield f"{prefix} {seen} {dict(flags)} {ambiguous}"
            for e in batch:
                yield f"  {e.line_offset} {e.event_type.name} {e.global_seqno} {e.line_seqno} {e.timestamp_ns}"
        else:
            if kind in ("rest", "sample"):
                k = 2 if kind == "sample" else 0
                data[k] = [p for p, active in data[k].items() if active and (mode != "B" or p == UP)]
            yield f"{prefix} {data}"
