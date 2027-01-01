# 115 — The Monster Has a Twitch

**Both encoders independently reached global pass limit.** Production
#118 (41a7fc6) restored by owner. No evidence warrants replacing either
encoder or changing the kernel. Next test is lab only.

## Deterministic Termius replay

**Leave production running.** Paste this single block on clonker-pizero.
No prompts, deadlines or gestures. It uses the development venv, a
temporary source tree and a new log. It never opens a chip, starts the
application, sends commands or changes the checkout or service.

```bash
(
  set -eo pipefail
  cd ~/clonker-20000/app
  git fetch origin assignment-115
  rev=$(git rev-parse FETCH_HEAD)
  lab=$(mktemp -d)
  log=$(mktemp "$HOME/replay-115-XXXXXX")
  echo "Keep $log"
  git archive "$rev" clonker engineering/probes | tar -xC "$lab"
  cd "$lab"
  {
    echo "Assignment 115 $rev"
    nice -n 10 ~/clonker-20000/venv/bin/python -Bu -m engineering.probes.gpio_lab.replay
  } 2>&1 | tee "$log"
)
```

Return the short output including the host and revision. Expect three
baseline losses and three verified rescues **per pin**, then controls and
PASS. Keep any UNEXPECTED result or traceback. No additional physical run.

[Replay](../probes/gpio_lab/replay.py) supplies the [test pattern](../probes/test_twitch.py)
through the listener's opener. A private pipe supplies the fd and wake()
starts each burst after the real RUN guard. Readiness, batch sizes,
edge levels and snapshots are scripted. Run 1 uses the observed sizes,
run 4 uses representative single reads. Both arms receive the same
synthetic one-edge quiet tail. No artificial clock advance or test delay
in timed trials. Only the separate negative and decoder controls use
mock clocks. No GPIO syscalls, electrical transitions or IRQ timing are
being measured.

* Attempt runs from the first burst turn through the failed continuation
  to the loss callback or recheck decision. Loss-to-RUN includes the
  production retry and stability timers. Baseline consumes the tail
  during recovery with a new decoder.
* Yield+check runs from that decision through the extra asyncio yield,
  validation and sample completion. Total includes the original attempt.
  Age ends at the verifying snapshot. These real monotonic intervals
  include Python simulation, tracing and scheduler effects. No fixed
  speedup is implied. The replay checks retry order, mask, A/B, zero
  travel, decoder identity, eligible RUN, event count and silent outputs.
* Controls cover a still-busy queue, race, gap, mismatch, CONFIG, room,
  push, held debounced BCM 27, expired age and insufficient budget.
  **Active Shift remains excluded.** A pass cannot establish that the
  intermittent Shift symptom is fixed.

One archive smoke run, x86-64 cloud host, Python 3.12.14, three trials
each. All six baselines lost globally. All six rechecks reached the same
veto, reset the pair and avoided global loss. Controls passed.

| Script | Baseline loss-to-RUN ms | Yield+check ms | Total to verified ms | Events |
|---|---:|---:|---:|---:|
| Volume A | 80.889–81.475 | 0.050–0.077 | 0.142–0.178 | 13/256 |
| Custom B | 80.794–80.919 | 0.051–0.069 | 0.123–0.177 | 6/256 |

**Pi replay pending.** Review its worst age and any fallback before
considering a production design. Even a clean Pi replay only tests the
chosen tail. Actual queue quietness, timing under application load and
lost detents remain unresolved. Keep the single recheck experimental.
Independent queues would be a larger design decision.

## Owner evidence from clonker-pizero

| Run | Pass setting | Rotary edges | Global inhibitions |
|---|---:|---:|---:|
| 1 | 4 | 282 | 1 |
| 2 | 4 | 408 | 0 |
| 3 | 5 | 928 | 0 |
| 4 | 4 | 615 | 1 |
| 5 | 5 | 1093 | 0 |

No reported per-line gaps. Manual gestures varied. Neither five-pass
run exceeded three passes, so neither exercised the extra allowance.
Changing passes also scales the event budget. No rate comparison.
All eight original `~/twitch-*` files remain on the Pi. Analysis uses
the owner's summaries. The earlier eight production inhibitions in
~59 seconds remain unattributed.

* Run 1, Volume A (BCM 5), gesture unknown. Reads 5, 1, 2, 2, 2.
  Queue still ready twice, snapshot race twice, then queue still ready
  on continuation. All 12 on one line, touched 32. RUN back in 84.404645 ms.
* Run 4, Custom B (BCM 22). Repeated ready queue, then continuation
  snapshot race. Touched 4194304. RUN back in 84.671297 ms.
* Both had first, second, discontinuities and selectors zero, timing None.
  A touched mask describes the consumed prefix. The unread tail could
  include a selector, release or sequence gap. A raced snapshot cannot
  settle that question. Neither overflow nor a trustworthy final state
  follows from these traces.

Zero 2 W, Raspberry Pi OS Lite Debian 13.8 Trixie, aarch64 SMP PREEMPT
6.18.65+rpt-rpi-v8. Both environments Python 3.13.5, gpiod 2.6.0,
reported API 2.3.2. System libgpiod/tools 2.2.1-2+deb13u1. Root gpioinfo
confirmed active-low, pull-up, both edges and no reported debounce on
/dev/gpiochip0. Volume A/B/push 5/11/9, Custom 10/22/27. Standalone
clonker-svc could import but couldn't open the chip. The unit supplies
supplementary groups. Service and development lab worked. No permission
changes or inventory rerun needed.

### Second physical session at b954b30

Four passes plus ordinary continuation, recheck enabled. All three logs
ended **not exercised**, with zero losses and zero reported line gaps.

| Run | Volume | Custom | Total | Ordinary pressure | Continuations |
|---|---:|---:|---:|---|---:|
| 6 | 452 | 461 | 913 | at most three passes | 0 |
| 7 | 555 | 1049 | 1604 | three four-pass turns | 1 |
| 8 | 0 | 2236 | 2236 | two four-pass turns | 0 |
| Total | 1007 | 3746 | 4753 | | 1 |

The continuation in run 7 succeeded without the experimental path.
These runs provide no evidence that recheck prevented any loss.

Minimum timestamp differences in ns for consecutive same-direction
reports were as follows. These are kernel event timestamps delivered
to userspace, neither measured contact intervals nor Python read times.

| Run | Volume A | Volume B | Custom A | Custom B |
|---|---:|---:|---:|---:|
| 6 | 2344 | 2605 | 1562 | 4427 |
| 7 | 572 | 677 | 1875 | 468 |
| 8 | — | — | 209 | 52 |

**Instrumentation review, 4b9be55 to b954b30.** The same request,
zero-time polls, batch size, snapshots, prediction copy and retry order
remain. With recheck enabled, an extra wrapper tracks turn start and
iterates each batch for edge age and count before Reader processes it.
This adds Python calls and arithmetic before the next poll or snapshot.
After each turn the trace retains the last edge object per line and
compares directions, updating counts and minimum deltas on repeats.
That adds dictionary operations and temporary integers before yielding.
Extra time could group more edges into one read or expose another race.
No added wait, yield or recheck ran in these three sessions. Manual
motion and scheduling varied too. Scripted readiness fixes the outcome
and cannot attribute the change in physical incidence to tracing.

### Why directions can repeat

In the Raspberry Pi 6.18 branch (reference source, exact running build
unconfirmed), [BCM interrupt handling](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/pinctrl/bcm/pinctrl-bcm2835.c#L433-L457)
uses status bits and level checks. In the ordinary unfiltered
[GPIO v2 path](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/gpio/gpiolib-cdev.c#L768-L835),
the hard IRQ normally timestamps and numbers the request. A thread later
reads the logical level to classify a both-edge event, advances the line
counter and queues it. Fast contact reversals can coalesce or leave the
same sampled level twice. Across lines, thread completion can differ from
IRQ order. Compare per-line sequences in delivery order. Do not sort by
global number or insert inferred edges.

A logical rise means active (physical low). The binding delivers event
records. Reader assigns the predicted level, never toggles blindly.
Only verified A/B samples advance travel. Repeats alone neither add
steps nor prove electrical failure. The lab counts consecutive same-line,
same-direction reports with adjacent sequence numbers and minimum signed
timestamp delta separately from gaps. Negative deltas deserve inspection.
Continuous numbering cannot exclude transitions missed before numbering.

## One bounded recheck

[Recheck](../probes/gpio_lab/recheck.py) intercepts the actual production
pass-limit invalidation on the lab reader instance only. The replay
compares both modes automatically.

1. Only after the ordinary continuation fails from readiness or a race
   on one rotary phase in eligible RUN. Reject a pending deadline, live
   or muted button (including Shift), rearm, quarantine, mismatch or gap.
   Reserve 64 events inside the original 256. Freeze decoding and yield
   once through listen. No polling loop or extra sleep.
2. Give the same Reader **one** more verification pass. Require normal
   sequence/timestamp checks, a quiet queue and agreement across all 21
   levels. Restrict touches to that pair plus Up as a navigation witness.
   Cap age from the earlier of turn start and oldest edge at 5 ms through
   snapshot. This experimental acceptance bound is neither a debounce
   setting nor a scheduler guarantee.
3. On success discard the affected pair's partial travel and silently
   seed its A/B. Possible cost is a lost detent. Keep other history,
   advance Up through normal debounce and restore normal reader hooks.
   No outstanding Shift is eligible for rescue. A busy sixth pass, stale
   sample, changed scope or integrity failure falls back globally. Existing
   source error and pressure protections remain. No new dispatch path.

[Deterministic tests](../probes/test_twitch.py) reproduce both vetoes,
using run 1 batch sizes and representative single reads for run 4.
The tail is synthetic. With a quiet tail and Up, verification at a
scripted +0.5 ms preserves a partial turn on the other knob, completes
exactly one healthy step on subsequent movement and emits one Up
press/release without a suspect step. Sustained readiness ends at pass
six. Tests also cover races, gap, stale data, mismatch, CONFIG, room,
push, live gesture, budget and repeated directions. These timings are
inputs to a model. Physical latency and production load remain open.

| Approach | Trade-off |
|---|---|
| More passes | More synchronous work and possibly more buffered events consumed. No new safety evidence from runs 3/5. |
| Bounded recheck | One yield and a verified shared snapshot can avoid global reseed for a transient burst. All new decisions still wait during verification. |
| Mask a pair on the shared request | Can reset travel after verification. Cannot silence its queue traffic or prove selectors are current under sustained noise. |
| Separate requests per rotary pair plus authoritative buttons/selectors | Independent queues and budgets could sustain healthy service. Requires fair fd scheduling, separate decoder baselines, selector checks around commits, ownership and gesture cancellation across streams. Extra wakeups, reads and ordering races need review before implementation. |

Keep global containment for uncertain shared state. A genuinely isolated
pair could rejoin from a verified A/B without repeating room stability.
Changing the 30 ms retry alone leaves the 50 ms selector guard and lost
gesture. Neither interval was shortened. No guarantee of uninterrupted
navigation or Volume under sustained shared pressure.

## What to look for

[Reader.turn](../../clonker/controls/gpio.py) uses one v2 request for 21
active-low pull-up inputs, both logical edges, monotonic clock, no kernel
debounce requested and default kernel buffer. Requirements pin gpiod 2.6.0.
A debounce argument doesn't prove hardware support. Read size doesn't measure FIFO
capacity. No driver defect established.

* One pass polls without blocking, reads at most 64 if ready, validates
  per-line numbering and timestamps and updates predictions. Still ready
  skips sampling. Otherwise it reads all levels and polls again. Readiness
  now discards the snapshot. A first quiet prediction mismatch also retries.
* Four unsuccessful passes normally exhaust the turn. In eligible RUN
  with decoder, no rearm, selector touch or quiet disagreement and at most
  192 events consumed, yield once and try one final pass with retained
  predictions and touches. No deadlines advance on unverified input.
  Scheduling can change which check sees arrivals.
* No consistent shared sample means room, CONFIG and outstanding gestures
  cannot safely advance independently. Existing [recovery](../../clonker/controls/recovery.py)
  can isolate identical quiet mismatches confined to one button or pair on
  passes one and two without selector activity. Busy drains lack that proof.
  Gaps or invalid timestamps invalidate separately. Repeated pressure,
  losses or four consecutive exhausted turns can escalate to source error.
* Exhaustion suspends fd watching for 30 ms, retries, seeds held buttons
  silently and requires 50 ms room stability. About 80 ms minimum plus
  scheduling fits both ~84.5 ms lab recoveries. Renewed activity or another
  retry could extend that to the earlier 90–127 ms.
  Exact contributions unknown. Shift stays cancelled until a fresh press.

The [probe](../probes/gpio_lab/twitch.py) reuses lab names and taps actual
listen, Reader and Recovery. The older lab compares shadow decoders and
[rhythm](../probes/rhythm.py) has a separate reader. Here all rooms are
assigned, outputs go only to memory, and source errors end the run without
application reopen. No equipment, private configuration or application
load. Tracing adds timing overhead. Compare acquisition outputs only.

The last 12 turns through loss or verification and eight subsequent
turns show read counts,
first six edges plus last and gaps per batch (ns, BCM, logical edge,
line then global sequence), active pins, prediction differences before
masking, retries and residual travel. Omitted pins in snapshots are inactive.
Readiness after a read or snapshot explains each marked retry. A quiet diff
can explain another pass. Evidence masks use bit BCM. Global numbering was
irregular in prior work. A line gap shows missing sequence numbers, without
identifying FIFO eviction. Continuous numbers cannot exclude physical edges
never reported. Check Up press/release versus loss and re-enable times.

## Why the Pico could tolerate it

[Clonker 10000 at c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/clonker)
main.py targets 1 ms cooperative physical polls. controls/physical.py scans
selectors, buttons then encoders. encoders.py reads two digitalio pull-ups
sequentially, without an edge FIFO. Both implementations accumulate four
signed transitions, cancel reversals and clear partial travel on a two-bit
jump. Linux feeds verified grouped snapshots, not every queued edge.
Pico buttons.py polls active-low pull-ups with 30 ms knob debounce.
Linux also debounces pushes for 30 ms, **after** raw acquisition. Short
excursions between Pico polls can vanish or cost a step without imposing
a shared drain deadline. Electrical equivalence remains unmeasured.

Replacement would require evidence such as repeatable excess chatter
or dropouts following a component after controlling wiring and input path.
