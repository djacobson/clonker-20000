# 101 — Taming the Monster

Verified GitHub main and local HEAD at #104,
`5b96d5b53fb3acb668b19d62d8849c6fcbd4aaf7`. Continue the
[Chapter 15 roadmap](../decisions/CHAPTER_ROADMAP.md#chapter-15--physical-integration)
and [approved boundaries](../decisions/APPLICATION_ARCHITECTURE.md#physical-integration-decisions).
[Owner results](100_WAKES.md#owner-results) establish integrated operation
on the Zero 2 W with simulated destinations. The exact running SHA and raw
edge traces were not supplied with these observations.

## Final-card baseline

| Owner timing (ms) | Median | Maximum |
|---|---:|---:|
| Pillow rendering | 7.645 | 14.779 |
| SMBus | 146.070 | 159.986 |
| Conversion and overhead | 12.490 | 13.968 |
| Post to output | 173.475 | 333.741 |
| Volume edge to decode | 1.053 | 2.852 |
| Volume decode to admission | 0.631 | 0.705 |
| Custom scroll decode to post | 0.325 | 0.384 |

Different intervals overlap. Do not sum percentiles or extrapolate to
Card 1 losses. Stopped-action and cleanup output intervals of about
4.110 and 4.176 s are consistent with four seconds protected **after
successful presentation**, then ordinary output work. They do not
measure ordinary latency. A newer protected notice can supersede one.

## What exhausted acquisition?

[Reader.turn](../../clonker/controls/gpio.py) takes both edges on 21
active-low pull-up inputs. Linux GPIO v2's [default buffer request](https://docs.kernel.org/userspace-api/gpio/chardev.html)
is 16 events per line (336 shared, actual allocation kernel dependent).
That differs from the 64-event userspace read cap. Four passes bound
one turn to 256 inspected events. A static 257-event queue alone can
exhaust it without kernel overflow. Four arrivals racing four grouped
snapshots can do the same with tiny batches. Even a first quiet mismatch
on the last pass leaves no reconciliation opportunity.

A ready queue or raced snapshot shows pressure. Neither establishes lost
edges, nor can either certify current levels. Check per-line continuity,
time fences and predicted levels. Request-wide numbering has been irregular.
A gap or bad timestamp invalidates immediately. Repeated quiet disagreement
allows confinement only on the first two clean passes with matching evidence
in one eligible group and no selector activity. Discarded snapshots can still
veto targeting. Preserve release ownership and [098 recovery](098_NERVES.md),
including the 30 ms short retry, reseeding, guards, automatic rejoin,
four consecutive exhausted turns, recurrent loss and fourth-pass pressure
limits. No kernel suppression.

None of the three Card 1 lines identifies a pin, queue depth, race or
overflow. At one revolution/s an ideal encoder generates 96 changes/s.
[091 accepted buckets](091_REFLEXES.md#comparable-costs) had 593 and 643
notifications for 61 and 51 timed outputs, including 291 and 361 repeated
levels. Bounce, delayed sampling and simultaneous unrelated activity can
cluster reports. These are aggregate counts, not measured peak rates.
Larger reads might help sustained full batches but lengthen loop occupancy
and can collapse more real motion into one sample. Extra passes also
change escalation and fairness. No evidence yet justifies either.

[Bench](../probes/timing_100.py) tracks the latest timestamp per pin
before verification. It now retains four batch references and logs size,
first/last ns plus existing drain reason, touched, selector, mismatch and
gap masks on pressure. Recent batches may precede this turn. Masks are
BCM bitsets for the turn, not attribution of cause. Final reason alone
does not reconstruct earlier passes. On this Linux host, best of five
100,000-call runs of Timing.read with synthetic SimpleNamespace edges
took ~0.25 µs for one and ~7 µs for 64 per call. This excludes kernel
reads, snapshot hooks, scheduling, worker contention and instrumented
dispatch. Timing and log work can widen races or delay the next turn.
[094](094_GRIP.md) saw exhaustion without this bench. Material contribution
on the Pi remains unknown. If recurrent, compare matched isolated runs
with read timing disabled before seeking approval for budget changes.

## Both PEC11R-4215F-S0024 encoders

[091](091_REFLEXES.md), the standalone monitor and production share the
four-transition model. Compared [donor poller](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/controls/encoders.py)
and its [1 ms hardware test](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/tests/hardware/test_rotary_encoder.py).
Nominal 24 pulses and 24 detents per turn support one complete cycle per
click. Inverting both bits preserves direction. Linux uses verified samples
of 00→01→11→10→00 or reverse. Repeats add nothing, adjacent backtracking
cancels, diagonals clear partial travel. Slow partials survive pauses.
Rapid movement can hide an entire cycle or alias three steps as one
opposite step. Replaying noisy notifications or guessing diagonals
could add false steps. No reliable resting phase or safe timeout emerged.

A final quarter transition during 30 ms push stabilization can complete
a selection. Already due button work precedes rotation in the same sample.
The Movie/Music observation cannot distinguish actual shaft movement,
residual travel or sampling artifacts. No defect established. Keep both
decoders unchanged. Push freezes, fixed-phase gates and delays could lose
valid turns or execute the previous choice. Volume stays inline and Custom
scroll stays local. No compensation tied to an individual unit.

## Output decision

Traced open_panel with pinned luma.oled 3.16.0, luma.core 2.6.0 and
smbus2 0.6.1. Mock SMBus before opening, reset its call history after
initialization and display a 128×64 mode-1 image. Observed eight pairs at
0x3c. Each page sends write_i2c_block_data control 00 with B0–B7, 02,
10 then one I2C_RDWR write of 129 bytes (40 control + 128 packed columns).
Managed luma supports 4096-byte data chunks already. The 32-byte SMBus
limit would fragment unmanaged data. Wake adds a command.

Including addresses, 8 × (5 + 130) × 9 clocks gives 97.2 ms at 100 kHz
before start/stop and gaps. The ~49 ms difference from the measured median
cannot be attributed to Python alone. Timers include smbus2, ioctl and
driver waits, while luma packing and message construction largely fall
outside. The bench now splits command and data totals per written frame.
Raw i2c-dev writes still need page addressing. A single page stream with
continuation controls would save eight calls but add control bytes and
require controller verification. Do not assume the bcm2835 adapter accepts
arbitrary chained writes. No straightforward block-size win. Retain full
frames, worker, retry, pixel comparison, layout and governor.

At 400 kHz the same ideal traffic takes 24.3 ms. The installed 1.3-inch
SH1106 breakout revision and harness capacitance are unverified. [085](085_SURGERY.md#owner-results)
measured 3.059 kΩ between SDA and SCL, consistent with ~1.53 kΩ per
line (Pi 1.8 kΩ parallel inferred 10 kΩ). Check sink current (~1.9 mA
at 0.4 V), actual 3.3 V rails, wiring, other clients and waveform at
the module. A nominal 300 ns rise allows ~231 pF. Verify fall, high/low
times and Pi divider against [Fast-mode criteria](100_WAKES.md#conditional-bus-trial--separate-owner-approval-and-reboot-required).
Keep 100 kHz. No boot edits or faster trial without approval.

## One production adjustment

Starting a ~146 ms transfer on the first room edge can occupy the panel
well past 50 ms selector verification. Allow one 100 ms presentation
window for No room and Unassigned together. Keep the previous pixels
briefly, allow immediate replacement by assigned rooms or other feedback,
and never extend the pending window on repeated samples. Alerts bypass
the wait. Persistent warnings can start after the window subject to worker
availability and protection. Slower travel may still show intermediate
positions. No changes to input inhibition, authority, handshake or focus.

## Focused Pi recheck

Only after deployment approval. Reuse [100 preflight, launch and stops](100_WAKES.md#termius-after-separate-approval)
with direct USB, battery disconnected, isolated loopback, diagnostics on,
100 kHz and 100 ms. Confirmation order below, one token per prompt,
no response deadline. Use next only to navigate the reused bench for
this subset. Record skipped checks explicitly. Do not claim a new full run.

1. `USB-ISOLATED`, then `mark` in RUN 1. For each knob count five clicks
   each way slowly, then rapidly, reverse and try a partial return and
   immediate push at rest. Check signed Volume traffic, mute, local-only
   scrolling and selected recipe on push. Wait for completion. Mix Home
   and held Down with turns, verify release. After settling use `report`,
   `log`. Compare counts, losses, recent batches, timing tails and loop
   lateness. Stop on wrong traffic or unresolved loss.
2. Travel 1→3 briskly via 2, then dwell at 2. Expect less flashing, Room 3
   then persistent Unassigned and silent Home. If mechanically possible
   without force, pause open for No room. Return 1. Use `log`, `next`,
   `next` (skip CONFIG), then follow only the two Card 3 alert gestures
   with `mark`, `stop`, `log`, `report`, `normal`, `cleanup`, `log`,
   `report`, `normal`. Check original Den and ≥4 s from successful
   output to replacement for each.
3. `next`, `mark`, `local`, verify Volume ±3 and Home while Custom
   isolated, `clear`. Reselect and run Music. After quiet use `wide`,
   hold Up through `clear` and verified recovery, then release. Explicitly
   confirm the hold and absence of stale traffic. Check fresh Home,
   Volume and deliberate Custom reselection. `log`, `report`, `quit`.
   Expect early stop, status 0, dark panel, released resources. Compare
   final-card median/max against the table, command/data split, frame
   counts and retries. No transfer speedup assumed. Retain private logs.

## Software verification

Linux CPython 3.12.14, [combined regression](../../docs/DEVELOPMENT.md#physical-application-regression)
with test_100 added to the Bash list, 333/333 passed in 53.581 s with
loopback enabled. Includes deterministic travel replacement, persistent
warnings and priority, both phase pairs through bounce, pause, push and
reversal, 257-event pressure evidence and split bus metrics. Pipe GPIO
and fake displays cannot qualify electrical timing or subjective response.
No deployment, physical rerun or household commands in 101.
