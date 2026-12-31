# 088 — The Monster’s GPIO Laboratory

Chapter 14, engineering only. Await ChatGPT review and David’s approval.
No deployment or physical test performed. [085](085_SURGERY.md) remains
suspended. Keep production stopped, battery disconnected and OLED untouched.
The [laboratory](../probes/gpio_lab/) never starts the application, creates
a dispatcher, transmits commands, enables CONFIG services or changes boot
settings. Request settings last for the exclusive request. Schrödinger’s
Switches remains the everyday monitor.

## One proposed owner session after separate authorization

Allow roughly 10–20 minutes for 30 short blocks. One reviewed installation
and one SSH session on direct USB wall power. Battery board disconnected,
production and standalone monitor stopped. Room 1, RUN, buttons released,
knobs at their stops. Never adjust live wiring.

Type each token in uppercase and press Return. **No response deadlines.**

1. At preflight, **READY** confirms every safety item.
2. For each block, **READY** arms it. Stay still until GO.
3. Follow the displayed movement, finish at rest and pause a second.
   **DONE** accepts this attempt. **REPEAT** saves it and returns to
   the same block’s READY prompt. Use this for an uncertain count.
4. **STOP** at any prompt or Ctrl-C interrupts. Wait for the saved path.
   A failed acquisition, bad rest, exhausted capacity or interrupted
   session gives a partial report. Stop for review, never force a release.

Suggested Termius snippet **Clonker - GPIO Laboratory**

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m engineering.probes.gpio_lab
```

* **A** observes at least three seconds still. Up three times slowly,
  Down once, two distinct quick Up taps. Volume two slow clicks each way.
  Reverse within one click and return to the original stop. Then ten
  comfortably fast clicks each way, again with one Up press and release
  during each turn using the free hand. Custom Action two clicks each way
  without pushing. Room 1 → 2 → 1, then CONFIG → RUN. Pause a second
  at intermediate selector positions. Each direction has its own prompt.
* **B** repeats only both Up blocks. Keep other controls still.
* **C** repeats the A button, rotary, concurrent and room blocks.
  The CLI reuses the original movement numbers under Stage 9. No need
  for another stationary or CONFIG exercise.
* After release and final analysis download the **one printed absolute
  path** via Termius SFTP on the same host, normally
  `/home/clonker/clonker-20000/runtime/gpio-lab-<UTC>.txt`. Provide the
  file privately to ChatGPT, including partial or disappointing results.

## What changes and what stays fixed

The [086 capture](086_TWITCHES.md) and [087 analysis](087_NO_TWITCH.md)
showed consecutive observed line counters even across request jumps,
duplicates and inversions. Repeated logical rises tripped production
before debounce. None identifies contact bounce, FIFO eviction or a Pi
kernel defect. Compare the recorded package/source version, live DT,
controller, IRQ and timer evidence with Pi stable_20261127. A matching
6.18.65 release alone leaves source identity unconfirmed. Optional
read-only commands and files can be unavailable. The ownership check
rejects claimed lines and outputs. Exclusive requests still arbitrate
races. This cannot establish electrical safety or boot mux history.

A uses production acquisition on all 21 BCM inputs. B requests Up alone,
where the reference kernel copies the line number to the request number.
Disappearing gaps cannot establish improved electrical behavior. Missing
inputs in B are fixed at the expected rest for Decoder only. C requests
5 ms native debounce solely on Up, Down and the three room contacts.
BCM software fallback is plausible per 087. Success and line settings
cannot identify the implementation. Worker scheduling, tick rounding and
cached reads can hide taps and reorder events. The 100 ms quiet verification
with repeated samples reduces startup risk without bounding worker delay.

Each request gets new decoders and counters. No interpretation can flush
another’s data. One select loop reads a byte at a time from the terminal
and services GPIO while waiting. A 50 ms reconciliation wake also checks
silent final changes. Earlier pending deadlines and GPIO readiness wake
it immediately. GPIO reads are grouped, with no simultaneity assumption.

* **Control** uses production Sequence, Decoder and opt-in monitor hold
  observations. The synchronous adapter mirrors consume including early
  emissions, frozen levels after rejection, line relearning, quiet
  mismatch and baseline replacement. During recovery the shared reader
  advances counters immediately and accounts for up to 64 drained records
  per 5 ms baseline turn. C also settles before initial decoding. Shared
  scheduling cannot reproduce separate asyncio wake times or batch cuts.
  The equivalence test feeds identical batches to actual consume and the
  shadow. Only A represents the production acquisition configuration.
* **FIFO** retains request-lifetime line counters including startup,
  modulo 2³². Request anomalies remain diagnostic. Delivery order stays
  intact. Pair time regressions or conflicting cross-phase order quarantine
  that pair until a quiet 00. Repeats add no travel. Signed Encoder travel
  cancels reversals. No detent timer or compensating movement.
* **Paired** samples both phases from the grouped reconciliation read
  per uncontested drain. Multiple reported changes before that sample or
  diagonal movement invalidate partial travel locally. This measures
  collapse under this shared reader, not an isolated IRQ driver’s speed.
* Both candidates check the whole drain and sample before emission. A
  racing sample defers commitment. A line gap, future timestamp, stale
  fence or uncontested mismatch cancels simulated demand, drops decoder
  and gesture state and requires a fresh quiet RUN baseline with a unique
  room. Held starts stay inhibited until release. Selector activity vetoes
  concurrent actions. CONFIG deassertion exits immediately in the validated
  drain. Entry and unique room recognition retain 50 ms policy. Raw switch
  quiet periods restart from observation, 30 ms with 10 ms navigation
  release. C candidates use filtered button reports directly after
  agreement. Control still stacks application timers in C, so exclude
  those latencies from filter comparisons. Hold observations never promote.
  Scroll is a local signed delta only.

At 256 undischarged records, eight racing samples, failed I/O or failed
settling the session stops. Five seconds bounds recovery and rest checks,
not human responses. These are conservative engineering limits, not proof
of overflow. The journal budgets 60,000 rows plus edges combined with
shutdown reserve. Unchanged idle checks without deadlines are elided.
Reports use exclusive creation with mode 0600 from the first open.
The same account can retrieve them by SFTP. Existing files stay intact. Formatting follows
GPIO release. Power loss, a killed process or unwritable storage can still
prevent saving.

## Block boundaries and review verdicts

After READY and again after DONE or REPEAT, wait for quiet physical rest
and resolved recovery. Snapshot every shadow’s deadlines, levels, stable
buttons, simulated holds, inhibited buttons, selector state and gesture
progress, phase state, partial travel and quarantine. A dirty end state
counts against that shadow even if the actions look right. Preserve the
snapshot before cancelling stale demand and seeding only affected shadows
from the verified sample. These interventions appear outside the attempt
with the preceding attempt number (zero before measurement), reason and
fence. Request counters continue through every block and retry.

The summary separates collection status, DONE, REPEAT and incomplete
attempts from review counts. Only a completed DONE attempt can match.
The card separates action accuracy from measurement validity and recovery.
Unexpected stationary reports, late records timestamped before GO or
no Up report inside the observed rotary span of a concurrent block veto
all three verdicts. Overlap is a software proxy. A delayed worker may
stamp earlier activity after GO. No quiet check can exclude that case.

## Reading the comparison

Review all attempts, including activity outside GO and repeated blocks.
DONE records the owner's declared target, not independent ground truth.
Require exact separate signed counts, zero wrong or phantom clicks,
no click on partial return, ordered button pairs, stable room visits,
correct CONFIG transitions, no unrelated cancellation or unresolved
loss and immediate completed steps. Review idle activity, missing overlap
and worse worst-case delays even when counts match. No automatic promotion.

Compare A and C at similar declared clicks per observed event span.
Check overlapping Up reports, traffic and batch pressure before inferring
contention. Inspect sample brackets, integrity and recording time, control
batch cost, each candidate’s incremental work and complete drain duration.
These live costs include scheduling and instrumentation. Fixed order
favors earlier shadows. No uninstrumented counterfactual or offline speed
is presented as response latency. Kernel-to-receipt excludes prior
classification and worker delay. For control and FIFO detents the reference is
receipt of the batch containing the completing transition, even if the
FIFO verdict waits for later batches or a racing read. Paired timing starts
at the end of the completing grouped read and excludes acquisition.
Compare all three using drain start to emission, including work before
each emission and any preceding retries in that drain. Switch latency
still uses the latest relevant receipt, approximate for delayed batches. A complete invisible round trip, legal-looking swapped
phases, exact partial travel, electrical timing, maximum human speed and
hand-to-command latency cannot be established.

Open questions include actual installed source provenance, native debounce
support and delay, whether short taps survive, and whether either rotary
strategy remains accurate during concurrency. Consider a separately
authorized isolated pair comparison only if concurrency warrants it.

## Portable verification

```sh
python -m unittest engineering.probes.test_gpio_lab engineering.probes.test_gpio_086 engineering.probes.test_controls
```

47 passed on CPython 3.12.14, including 26 laboratory tests. Pipe fakes,
synthetic edge records and controlled time cover acquisition, equivalence,
loss, recovery, scoring, terminal input, repeats, cleanup and reports.
Review regressions cover dirty boundaries, preserved counters, invalid
attempts, multi-batch attribution across a race and private exclusive files.
No installed Pi binding, real interrupt, physical control or equipment
execution was tested.
