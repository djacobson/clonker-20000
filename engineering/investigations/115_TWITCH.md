# 115 — The Monster Has a Twitch

**Investigation closed. Production decision pending.** Both encoders can
exhaust the shared reader without a reported line gap. A bounded recheck
resolved both modeled bursts on the Pi. Recommend one narrowly gated
recheck before declaring global loss, with a silent reset of the affected
pair. Keep global protection for uncertainty, including an active Shift
hold. No encoder replacement, kernel work or further reproduction hunt.

Production #118 (`41a7fc6`) remains operational. This PR changes engineering
material only. [Owner decisions and proposed implementation](#production-proposal)
are for review. Implementation, merge and deployment each need approval.

## Experiment 9 — owner Pi replay

Revision `700e73c88891f06bc29426ef2c225d53238714d0`. Owner log
`/home/clonker/replay-115-wmgoS9`. Zero 2 W, Debian 13 Trixie,
Linux 6.18.65+rpt-rpi-v8, Python 3.13.5. Production ran concurrently.
Replay ran at nice +10. **Scripted input, real monotonic elapsed ms.**

| BCM / trial | Baseline attempt | Loss to RUN | Experimental attempt | Yield + recheck | Experimental total | Age at snapshot |
|---|---:|---:|---:|---:|---:|---:|
| 5 / 1 | 0.867 | 82.461 | 0.939 | 0.559 | 1.498 | 1.298 |
| 5 / 2 | 3.936 | 82.081 | 0.827 | 0.451 | 1.278 | 1.101 |
| 5 / 3 | 0.837 | 82.047 | 0.886 | 0.440 | 1.325 | 1.168 |
| 22 / 1 | 0.526 | 81.994 | 0.557 | 0.422 | 0.979 | 0.827 |
| 22 / 2 | 0.489 | 84.073 | 0.540 | 0.417 | 0.957 | 0.802 |
| 22 / 3 | 0.498 | 83.017 | 0.549 | 0.411 | 0.959 | 0.809 |

**PASS.** All six baselines reached global pass limit. All six experimental
runs reached the same veto, verified on the extra pass and reset only
the affected pair without global loss. Volume used 13/256 events and
Custom 6/256. Worst successful age 1.298/5 ms. All four untimed control
test groups passed. Mean loss-to-RUN was 82.612 ms. Mean additional yield
and verification was 0.450 ms. These are different intervals. Totals
are independently rounded. Even the baseline attempts varied substantially.

The [replay](#deterministic-termius-replay) supplies a quiet tail.
It measures algorithm cost on this hardware, including scheduling and
tracing. It cannot establish that a real queue will go quiet in time.
Runs 6–8 never reached recheck. Physical effectiveness, the cause of
the original Shift incident and any effect on its recurrence remain open.

### Hardware disposition

Keep both Bourns PEC11Rs installed. Mechanical bounce near a detent
is plausible. The same-direction reports on both knobs can also arise
from how Linux classifies interrupts. Neither observation measures
contact wear. The established weakness is sensitivity to queue timing
in the shared acquisition policy. Custom selection inaccuracies on the
Pico leave degradation possible but unproven.

Reconsider replacement for repeatable dropouts, chatter at rest or
during a steady hold, or worsening missed or reversed steps isolated
to one control in ordinary use. Check ground, pull-ups, wiring and
shaft coupling first. Replace if a fault follows the component across
a known-good input path or independent contact measurements confirm
failure. Keep software resilience independent of that decision.

## Production proposal

### Options and decision

| Option | Benefit | Decision |
|---|---|---|
| A. Keep current policy | Simplest, already qualified, fails closed | Safe fallback. A small burst on either knob can still cancel every gesture and cost ~84 ms. |
| B. Five ordinary passes | One constant change could also drain these quiet tails | Adds synchronous work before yielding, raises the derived budget to 320 and moves pressure accounting. No scope, freshness or travel guard specific to rescue. Runs 3/5 never tested the extra pass. |
| C. One asynchronous recheck | One more verification only at the observed boundary, with explicit freshness, scope and budget limits | Recommend. The extra yield lets other tasks run. No claim of superior success rate over B. |
| D. Local containment | Discard uncertain travel without clearing healthy history | Combine only the pair reset with C after whole-request verification. A mask cannot stop queue traffic. Separate requests would require cross-stream selector ordering, fairness and owner fences. Defer. |
| E. Shorten global recovery | Could reduce time lost after a veto | Avoid entering recovery on verified success. Keep current global timings otherwise. |

The 30 ms retry is backoff policy. Removing fd watching prevents a
readable queue spinning during that pause. A shorter delay might meet
the same burst again and exhaust retry limits sooner. The 50 ms guard
re-establishes room authority from a new baseline, with CONFIG evaluated
under its existing rules. After actual loss, cancel demand through its
original owner, discard travel, seed held buttons silently and require
fresh gestures. A matching final level cannot reconstruct intervening
selector or button history. Keep both timers on global exhaustion.
If continuity is verified **before** invalidation, the existing settled
room remains authoritative and resetting A/B needs neither timer.

### One follow-up assignment, subject to owner approval

Approve or decline these choices together before implementation.

1. Add C only to the production policy in [controls/gpio.py](../../clonker/controls/gpio.py).
   Retain one request, four passes, existing continuation, 64 per read,
   256 total and current pressure/loss limits. No lab wrappers in production.
2. Use stricter rotary-only scope than the lab. No Up witness in production.
   Keep live gestures excluded. Accept losing partial travel and require
   a fresh scroll before Run after an uncertain Custom reset.
3. Approve the event-age accounting below, including its difference from
   the lab. Keep the global path and all stability intervals unchanged.
   Evaluate through existing Flight Recorder captures in ordinary use.

**Reader changes.** Extend the existing deferred record only on exhaustion.
Carry touched pins, reason, remaining events, oldest event timestamp,
any unrelated raced-level change and a stage distinguishing the normal
continuation from the final recheck. Carry the candidate pair and start
time only for the latter. Today the local remaining counter starts over
on resume. Preserve the actual remainder across both yields. No additional
persistent queue, task or timer.

* Before the first yield retain current eligibility. On raced snapshots
  remember differences from the last committed levels for rescue purposes,
  even if a subsequent snapshot agrees. Never use a discarded snapshot
  to advance input. Keep ordinary continuation behavior unchanged.
* Only if that continuation also fails from readiness or snapshot race,
  require exactly one reported rotary phase, no observed change outside
  its pair, at least 64 events left and age within 5 ms. Require an intact
  decoder, settled assigned RUN, no pending deadlines, active or muted
  buttons, recovery probes, rearm, selector activity, quiet mismatch, gap or
  timing violation. Otherwise follow existing protection immediately.
* Use the existing listener yield once more. No deadline, hold, selection
  or action advances while unverified. Recheck gates after yielding,
  including rearm. Cancellation exits immediately through normal cleanup.
  Allow one final pass with the original predictions and sequence checks. Require no other touches, a drained
  queue, one unraced grouped snapshot matching predictions, unchanged
  non-pair state and age still within bound. Preserve pressure escalation.
  On failure take the appropriate original loss or source-error path once.
  Never defer again, replay events or undo an earlier invalidation.
* On success seed only the affected encoder to verified A/B with zero
  travel before sampling. Emit no detent across the gap. Preserve the
  other pair, button histories, selectors and graph. For Custom emit the
  existing `interlock` before resuming. A discarded step could otherwise
  leave an unintended recipe selected. Only deliberate decoded selection
  clears it. Volume neither sets nor clears that interlock. This adds
  application protection beyond the memory-only replay, consistent with
  [physical integration decisions](../decisions/APPLICATION_ARCHITECTURE.md#physical-integration-decisions).

**Ordinary path cost target.** No added GPIO reads, calls, allocations,
clock reads, yields, diagnostics or persistent writes on first-pass
success. Initialize an oldest-time local and reuse the already-read
integer edge timestamps with one minimum comparison/update per edge.
Keep stage checks under the existing resume/exhaustion branches. Reuse
the existing remaining-event subtraction. No per-edge containers or normal-path duration arithmetic. Inspect extra
raced levels only on retries. No debounce or pacing changes.

The lab starts its age window at the earlier of turn entry and oldest
event. To avoid an extra clock read, propose bounding the **oldest event**
through verification using the existing snapshot clock, rejecting bursts
without a first-pass read. Include every batch, even out-of-order times.
Time before the first reported edge can then fall outside the window.
This is a deliberate difference requiring approval and boundary tests.
If exact turn-entry parity is required, budget one monotonic read per
new turn instead. Do not infer turn start from the last batch. Take
exceptional timestamps only for admission, final freshness and reporting.

### Shift safety

[Physical.command and handle](../../clonker/controls/physical.py) distinguish
`pending_run=True` (release may execute), `False` (Shift still active,
Run consumed) and `None` (no gesture). A lost rotary step might have
consumed Run. Preserving True could execute an unintended recipe. A
Custom interlock also clears pending Shift today. Reader alone has no
authority to reconstruct either intent or the owning application graph.

Excluding holds is conservative, not a fundamental electrical constraint.
Preserving an established modifier would require the same settled room,
graph and gesture owner across the yield, continuously verified BCM 27
down with no touch, gap, pending transition or conflicting input, and
no CONFIG or room evidence. A separate application contract would need
to consume ordinary Run even if the lost step was ambiguous, retain only
modifier intent and prevent the interlock from reviving or silently
dropping it. Only a subsequent fresh Power or Mute press could then
correct locally once. Never reinterpret a press seen during uncertainty
or dispatch it as an ordinary toggle. Release would end that hold silently.

Defer that contract. Reject rescue for any live gesture or new button
activity. On loss, invalidate Shift, end owned demand, suppress held
inputs through release and require a fresh press. Verified ordinary
holds retain existing release and local correction behavior. **This
proposal does not fix interruptions during Shift.**

### Evidence and acceptance

* Reuse [recovery.report](../../clonker/controls/recovery.py) and
  **20123 ACQUISITION** unchanged. One exceptional outcome per candidate,
  scope Volume or Custom, phase `rotary verified`, `rotary declined` or
  `rotary failed`, compact evidence for cause, events, age and elapsed
  microseconds where available. Use existing all-scope inhibition reason,
  gap/mismatch evidence and verified-after timing for global fallback.
  A verified result stands alone. A decline (ineligible before yield)
  or failure (attempted but unverified) accompanies the normal global
  record. Keep source errors authoritative. Distinguish unverified
  pressure from observed discontinuity. No edge
  logs. Keep **20124 LOCAL_CORRECTION** and all IDs unchanged.
* Production code target is GPIO Reader only. Reuse Recovery and Physical
  contracts. Extend the [scripted tests](../probes/test_twitch.py) and
  [physical integration tests](../probes/qualify_099.py). Exercise both vetoes and quiet tails,
  healthy partial travel, Custom interlock and fresh scroll, Volume with
  existing interlock, rejection of Up and held Shift, no stray release
  action, ordinary Shift Power/Mute, selector changes even if reversed,
  rearm across yield, cancellation, pressure, gap and stale timestamps.
  Check exactly 192 versus 193 events before reservation, 5 ms boundary,
  out-of-order timestamps, diagnostic outcomes and unchanged ordinary
  read/yield counts. Compare the approved production candidate against
  #118 in replay without stacking the lab hook.
* After separate deployment approval, use a safe assigned room. Check
  brisk Volume reversal, Custom selection, Shift Power/Mute corrections
  with silent release, then room and CONFIG priority. Confirm normal
  service health. Do not require a spontaneous fault. Review 20123
  during ordinary use for pair, outcome, delay and repeated fallback.
* Stop acceptance for stray actions, selector or ownership errors,
  sluggish Volume or recurring pressure. Preserve capture and use the
  [documented rollback](../../docs/APPLIANCE.md#exceptional-manual-maintenance) to the verified prior
  release with owner approval. No settings migration or OS changes.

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

## Production baseline and trace interpretation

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
never reported.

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

## What the lab tested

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
inputs to a model. Experiment 9 reports actual execution time separately.

## Deterministic Termius replay

Archived procedure for future use. No further run requested.
Only this deterministic replay can run alongside production. The
[live Twitch probe](../probes/gpio_lab/twitch.py) still requires exclusive
GPIO ownership with the service stopped, as in the
[archived live procedure](https://github.com/djacobson/clonker-20000/blob/b954b307aaccf82fbb046a239ed1fcebfd7db286/engineering/investigations/115_TWITCH.md#short-termius-round).
Replay needs no prompts, deadlines or gestures. It uses the development venv, a
temporary source tree and a new log. It never opens a chip, starts the
application, sends commands or changes the checkout or service.

```bash
(
  set -eo pipefail
  cd ~/clonker-20000/app
  rev=700e73c88891f06bc29426ef2c225d53238714d0
  git fetch origin "$rev"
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

Expect three baseline losses and three verified rescues **per pin**, then controls and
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
