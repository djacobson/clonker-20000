# 092 — The Monster Develops a Lighter Touch

David confirms he touched neither the room selector nor CONFIG during
exercise 6 of the second [090 run](091_REFLEXES.md). One selector
notification arrived with no observed level change. Its pin and timing
remain unknown. This supports investigating redundant reports. It proves
neither an electrical fault nor a kernel defect. We cannot attribute the
diagonal or a particular count deficit to that notification.

## Acquisition decisions

[Reader](../probes/rhythm.py) retains the single event-driven grouped
request and signed four-transition decoder from [090](090_RHYTHM.md).
As [087](087_NO_TWITCH.md) through [089](089_LISTENING.md) suggest,
a reported logical edge can repeat an existing level. It wakes the
reader but does not establish physical travel.

* **Narrow exception.** In already eligible RUN, exactly one room report
  on the first pass may preserve fractional travel and live gestures.
  Require valid line history and time, no CONFIG report, no backlog,
  no snapshot race, full prediction agreement and all room contacts
  identical to the previous verified one-hot Room 1. With just one
  selector report these conditions also force its polarity to repeat
  the previous prediction. No selector timer starts. A repeated report
  alone is diagnostic. A hidden excursion between observations remains
  possible even with consecutive counters. This exception cannot
  retroactively classify B6.
* **Stronger veto.** Carry any observed selector difference even from
  a discarded snapshot through the drain. A transient difference without
  a matching report can otherwise disappear on retry. Multiple reports,
  pending transitions, repeated CONFIG and changes that return to their
  starting level all retain inhibition. No action advances during retries.
  On verification cancel live presses against their original room, clear
  travel, mute held inputs and restart affected guards. CONFIG always
  revokes immediately on activity, including gesture progress. Require
  50 ms for assertion, quiet RUN and stable one-hot room changes. Even
  the final validating drain suppresses rotation. Ambiguous contacts and
  Rooms 2 and 3 cannot authorize actions. Stable selector outputs are
  separate from eligibility. In particular run records revocation before
  the RUN guard expires.
* **Keep four passes of up to 64 events.** A fifth pass after yielding
  could finish a short burst. It would require carrying touched inputs,
  prediction disagreement and veto history across scheduling, holding
  guide boundaries and deciding when to cancel an existing press while
  the loop may be delayed. No demonstrated gain justifies that extra
  uncertain interval. Exhaustion (legacy overflow counter) is a user-space
  limit. It establishes no kernel FIFO loss. Cancel and invalidate, yield,
  retry under the same owner with line counters intact, seed only from an
  uncontested read and revalidate with holds muted. Four consecutive
  failed turns stop acquisition. Sequence/time faults and persistent
  mismatch still invalidate. No reconstruction, pacing or idle polling.

## Diagnostic changes only

The [guide](../probes/gpio_090.py) writes assignment 92 JSON after
release. Each attempt, realignment and outside bucket adds up to 1024
trace rows. Further rows increment trace_full and require review.
Existing list limits and 32-attempt ceiling remain. Times below are
monotonic ns. Rows follow acquisition order.

* selector gives inspection time, BCM, reported logical rising boolean
  (false means falling), edge time, prior predicted and verified logical
  levels (null when invalid), line sequence. Active low applies.
* read gives turn start, one-based pass, snapshot completion, active BCMs
  (all others inactive), raced flag. Include unchanged and rejected
  samples. backlog gives start, pass, observation time and batch size.
  mismatch gives time and differing pins. exhausted gives start, end
  and passes. Counters summarize retries.
* redundant, veto and eligible mark classification, guard start/restart
  and restored eligibility at sample time. Veto includes reason and
  pre-reset travel in Volume, Custom order. muted gives emission time,
  pin, sampled room, committed CONFIG, remembered room and room/RUN
  guards clear. Compare with ordered outputs.
* diagonal gives sample time, knob, old/new AB, prior travel and veto.
  invalidate gives time, reason and prior travel. seed gives time and
  active BCMs. Follow across bucket boundaries. Arm clearing remains in
  before_seed and initial. A shutdown or loss can terminate an open veto.
  Read spacing includes scheduling and work. It cannot locate unseen
  shaft motion or measure physical latency.

Portable cost estimate on CPython 3.12.14, median of 51 paired runs of
800 alternating Volume B pipe-fake send/turn calls after seed and room
validation, process CPU per iteration. Main e74e9d3 took 14.70 µs and
092 took 17.51 µs (+2.81 µs including policy checks). Includes fake I/O,
excludes JSON and operator work. Pi cost and fidelity remain unknown.

## Owner card after separate approval

After review, merge and authorized deployment, verify clean main at
the approved revision. Use Termius on clonker-pizero, direct USB wall
power, battery board disconnected, production and monitor stopped.
Leave wiring alone. Room 1, RUN, buttons released, knobs at natural
stops. Leave Custom Action and both knob pushes alone. No dispatch.

Uppercase tokens with Return, **no human deadlines**.

1. **READY** once for preflight.
2. Each row starts with **READY**. Wait for **GO**, do only that row,
   rest one second, enter **DONE**. Stay still through review.
3. Enter actual signed mechanical clicks by feel, one token per leg,
   before seeing results. The table assumes exact movement. Use +0
   or signed 1–99 without leading zeros. Never infer from the decoder.
4. **ACCEPT** retains even a discrepancy. For row 7 it also confirms
   correct execution. Repeat from step 2 until finished.

| Row | Movement after GO | Tokens after DONE if exact |
|---|---|---|
|1|Volume five normal clockwise clicks|+5 ACCEPT|
|2|Volume five normal counterclockwise clicks|-5 ACCEPT|
|3|Volume five brisk clockwise clicks|+5 ACCEPT|
|4|Volume five brisk counterclockwise clicks|-5 ACCEPT|
|5|Volume three brisk clockwise then immediately three counterclockwise|+3 -3 ACCEPT|
|6|Volume five normal clockwise clicks, press and release Up once with the other hand while turning, leaving clicks on both sides|+5 ACCEPT|
|7|Pause one second at each stop. Room 2 tap Up, Room 3 tap Up, back through 2 (pause) to 1, CONFIG tap Up, RUN tap Up. Release fully each time.|ACCEPT|

At count entry use **RETRY** for uncertainty or **SKIP** for invalid
execution (wrong knob, extra reversal, missed Up). Neither reveals
decoded counts or asks ACCEPT. At arming SKIP omits a row. At review
RETRY repeats and SKIP advances. Realign only when invited until READY
or SKIP. **STOP** at any prompt aborts. Stop on refused arming or
unexpected setup. Wait for release and the saved path.

Reuse **Clonker - GPIO Rhythm**.

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m engineering.probes.gpio_090
```

Download the printed private file via Termius SFTP from
`~/clonker-20000/runtime/rhythm-<UTC>.json` (0600), including partial
runs. Keep outside Git. Check status and released first.

Require exact ordered signs, zero residual, no unexpected activity,
veto during rotation, loss or diagonal. Up must be bracketed by Volume
outputs in 6. In 7 require rooms 2,3,2,1 then CONFIG and RUN, three
verified suppressed taps and one Room 1 press/release after recovery.
Only a confidently executed valid movement can establish an output
discrepancy. Wrong targets, retries and incomplete evidence need review.
Output order alone cannot prove continuous hand motion.

## Portable verification

[Focused tests](../probes/test_gpio_090.py) plus the
[090 regression command](090_RHYTHM.md#portable-verification) passed
79 checks. No deployment, physical testing or production integration.

## Owner closeout

David passed 092-A on the Zero 2 W at clean `82fce29`, 79/79 in
2.151 s. The private 092-B report completed all seven rows, released
GPIO and returned **review**. ACCEPT retained observations. It did
not clear the discrepancies below.

| Exercise | Confirmed motion | Observed |
|---|---|---|
| 1–2 ordinary Volume | +5 then −5 in separate rows | Both exact, no residual |
| 3 brisk | +5 | Exact, no residual |
| 4 brisk | −5 | −5, ending 11 with −2 transitions remaining |
| 5 brisk reversal | +3 then −3 | Started 11, +3 then −2, ending 00 with −2 remaining |
| 6 ordinary concurrent | +5 and Up | +2, Room 1 Up press and release, +3, no residual |
| 7 selectors | 2 → 3 → 2 → 1 → CONFIG → RUN | Exact selector order, no Up activity |

The guide cleared partial travel at arming before rows 5 and 6.
These independent windows cannot establish what a continuous accumulator
would have emitted. No diagonal, line gap, timestamp fault, persistent
mismatch or exhausted turn was reported. Repeated levels and irregular
global numbering persisted. Rotary output took at most 1.067 ms from
the producing turn's start, excluding prior scheduling and physical
motion. No attribution of the missed count to a particular cause.

David confirmed correct selector operation but omitted **all four**
requested taps in row 7. The guide’s combined sequence/recovery flag
reflects missing evidence. Selector sequencing passed. Inhibition and
recovery remain unverified due to incomplete operator execution, not a
software failure.

### Decision for 093

Close the investigation from [085](085_SURGERY.md#owner-results),
[086](086_TWITCHES.md), [087](087_NO_TWITCH.md), [088](088_GPIO_LAB.md)
and [089](089_LISTENING.md). Adopt the [090](090_RHYTHM.md) grouped
approach with the guards above. Retain [091](091_REFLEXES.md) for the
earlier Custom Action evidence and fast-motion limits. David accepts
occasional missed detents during exceptionally fast gestures to retain
low latency. Ordinary accuracy, correct direction, responsive reversals,
concurrent buttons and selector isolation still matter. No inferred
steps or further stress campaign. The permanent reader has no guide,
per-exercise reset or trace collection. Only the [standalone card](../../docs/DEVELOPMENT.md#schrödingers-switches)
is next for controls after approval. Production integration remains open.

Portable regression including historical tools and permanent acquisition:

```sh
python -m unittest engineering.probes.test_gpio_090 engineering.probes.test_replay_089 engineering.probes.test_gpio_lab engineering.probes.test_gpio_086 engineering.probes.test_controls engineering.probes.test_grouped
```
