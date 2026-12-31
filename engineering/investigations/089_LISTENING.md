# 089 — Listening to the Monster

## Decision for David

Keep one active-low libgpiod v2 request on the asyncio loop. Seek approval
to prototype **event-triggered grouped level reads for both encoders**,
with the existing signed four-transition accumulator. Use edges to wake
the loop. Decode the observed levels once per uncontested drain. Keep
raw switch timers as the conservative starting point, with 5 ms kernel
filtering a promising button option. Retain separate room and CONFIG
rules below. None of the three live shadows is ready to ship.

The strongest result is the contrast on the **same fast Volume drains**.
The production shadow emitted zero steps. FIFO emitted 39, paired 29,
and successive grouped samples contain 44 complete signed cycles.
David cautions that the fast counts may be approximate. The nominal 40
is a task target. Even FIFO's near match hides lost observed travel.
We need one short, independently counted check before promotion.

No runtime change, deployment, equipment access or new physical test.
[085 qualification](085_SURGERY.md#owner-results) stays suspended.

## Evidence and replay

Private owner files, unchanged and excluded from Git. SHA-256 in order

* `gpio-lab-20261231T013138.848995Z.txt`
  `959f62ef8fdaa12d3adc0866b48ac2a268fddfff4030479333b8cd070669cb50`
* `gpio-lab-20261231T014255.536798Z.txt`
  `b3926f4103bf392c6683c40e0c0739a6188d0dc4fb354c2aee5a7999af3506db`

Active run at `2887829`, Zero 2 W, pinctrl-bcm2835, Debian
6.18.65+rpt-rpi-v8 (1:6.18.65-1+rpt1), SMP PREEMPT, HZ 250,
forced threading available, no threadirqs flag, Python 3.13.5,
gpiod 2.6.0. Consistent with [087](087_NO_TWITCH.md), exact kernel
source and interrupt interleavings unverified.

Run locally with the private paths in place of FIRST and SECOND.

```sh
python -m engineering.probes.replay_089 FIRST SECOND
python -m unittest engineering.probes.test_replay_089 engineering.probes.test_gpio_lab engineering.probes.test_gpio_086 engineering.probes.test_controls
```

Both reports replayed without action divergence. 50 portable tests passed
on Python 3.12.14. [Replay](../probes/replay_089.py) parses the raw
journal, keeps request history across attempts, recomputes integrity,
feeds the actual Control adapter and both Candidates in delivery order,
and compares per-shadow outputs including loss, cancellation and local
quarantine. It uses the recorded baseline times and latest uncontested
levels, boundary interventions and batch cuts. Shutdown is excluded.
This tests decoding conditional on the recorded schedule. It cannot
independently verify reseed timing, reproduce asyncio scheduling, or
recover omitted idle reads. The lab tests also compare actual consume
against Control on synthetic inputs.

**S** below is a fourth, rotary-only experiment. Seed Encoder from the
first uncontested sample, then sample on every uncontested read, including
recorded timer reads. No ordering veto, inferred edges or intentional
delay. Track diagonals and reset travel on them. This isolates the cost
in counts of the lab's extra vetoes. Every changed phase sample in this run followed a batch, as also
checked by comparing each endpoint to the last reported levels.
S does not implement command gates
or establish that every future event-only reader sees every phase.
The burst regression shows a whole cycle can vanish between reads.

## Laboratory audit

[088 procedure](088_GPIO_LAB.md) and [implementation](../probes/gpio_lab/session.py)
separate safety confirmation, READY, settling, GO, DONE or REPEAT,
settling again and boundary inspection. The terminal consumes one byte
at a time alongside GPIO. GO is journaled before printing, end after
settling. Neither is the exact instant of a hand movement. STOP and EOF
abort. No human deadline. Activity during prompts is outside the block.
Both reports show zero outside edges in every mode.

The **first** file completed all 30 DONE windows with zero batches.
All three requests opened and released. Idle and both nominal zero-step
excursions can match vacuously. The other 27 REVIEWs per shadow are
uninformative for decoding. No evidence distinguishes misunderstanding,
no motion, or an acquisition problem in that run. The second file
demonstrates the setup can deliver activity. The UI prints expectations
but accepts DONE without evidence and defers feedback to file formatting.
Show one numbered instruction at GO, report activity and final AB after
each block, flag no target activity immediately, allow retry or skip,
and require witnessed departure and return for a reversal. Keep operator
acceptance distinct from validity. Give the two directions separate
counts and allow recording actual counts. Avoid printing per edge.

The **second** file has 22 DONE, no retries, one incomplete. Idle lasted
57.24 s with no reports. No late pre-GO veto. A10/A11 had 2/5 Up reports
inside the rotary span and two sampled phase changes each between first
and last Up reports. This supports overlap, without proving continuous
rotation. A7 is a completed out-and-back observation, unsuitable as a
sub-click sensitivity test. C23 has no end or boundary. C fast,
concurrent, Custom and room blocks never ran. CONFIG is A only.

[Scoring](../probes/gpio_lab/report.py) checks ordered button edges,
selector sequence and separate signed steps. It ignores held feedback
for accuracy, and does not check ordering between different action
classes. Its “correct” includes same-sign excess. We cap credit per
block. A match additionally requires DONE, valid window, clean state
and no loss, baseline, cancel or local ambiguity. Raw numbering warnings
alone do not veto. Live clean matches across the 22 DONE cards were
**4 control, 13 FIFO, 10 paired**. Action agreement alone was 5, 13,
10 respectively. Control's extra agreement was silence during A7
despite 23 losses. The header's review totals and latency pools include
the incomplete attempt. A zero net sum is also insufficient.

## Comparable results

A is grouped raw on all 21 lines. B requests only Up raw, filling
unobserved inputs at REST. C groups all lines with a requested 5 ms
filter on Up, Down and three room lines only. Both phase pairs and
CONFIG stay raw. Only A matches production acquisition. P below is the
production decoder under the shared reader, F is FIFO, D is paired
with its multi-change veto. Each column sees the same input within a
row. Different modes are different performances.

### Rotary

Signed outputs. Rate is target divided by first-to-last rotary event
span in seconds, an approximate pace. Last column gives P losses and
F/D local warnings, including multiple warnings within one quarantine.

| Block | Task | Target | Rate | P | F | D | S | P/F/D incidents |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A5 | Volume slow | +2 | 2.08 | 0 | +1 | 0 | +2 | 9/1/3 |
| A6 | Volume slow | −2 | 2.36 | 0 | −2 | 0 | −2 | 6/0/2 |
| A7 | Volume reverse | 0 | — | 0 | +4 −3 | +3 −1 | +4 −4 | 23/1/5 |
| A8 | Volume fast | +10 | 4.53 | 0 | +10 | +7 | +10 | 25/0/4 |
| A9 | Volume fast | −10 | 5.13 | 0 | −8 | −6 | −9 | 24/1/4 |
| A10 | fast + Up | +10 | 3.53 | 0 | +12 | +9 | +14 | 35/3/10 |
| A11 | fast + Up | −10 | 6.11 | 0 | −9 | −7 | −11 | 24/2/7 |
| A12 | Custom slow | +2 | 1.64 | 0 | +1 | 0 | +2 | 8/1/4 |
| A13 | Custom slow | −2 | 2.72 | 0 | −1 | −1 | −2 | 6/1/1 |
| C21 | Volume slow | +2 | 2.37 | 0 | +1 | +1 | +2 | 5/1/1 |
| C22 | Volume slow | −2 | 1.99 | 0 | −2 | −1 | −2 | 5/0/1 |

Correct / missed / excess against declarations, **zero opposite-sign
outputs** in every unidirectional row. No unrelated knob outputs.
Keep A7 and C23 outside these totals.

| Target group | P | F | D | S |
|---|---|---|---|---|
| Slow Volume A+C, 8 | 0/8/0 | 6/2/0 | 2/6/0 | 8/0/0 |
| Fast alone, nominal 20 | 0/20/0 | 18/2/0 | 13/7/0 | 19/1/0 |
| Fast with Up, nominal 20 | 0/20/0 | 19/1/2 | 16/4/0 | 20/0/5 |
| Custom, 4 | 0/4/0 | 2/2/0 | 1/3/0 | 4/0/0 |
| All, nominal 52 | 0/52/0 | 45/7/2 | 32/20/0 | 51/1/5 |

The slow rows consistently support four transitions per click. S shows
no diagonal anywhere, including the two reversal traces. A5 includes
01→00 between full cycles, A12 ends with 01→00, and A8 includes the
same small excursion. Signed travel cancels them. A7 contains **34**
changed samples in 3.805 s, four full positive cycles, four negative
and a small excursion. Sending eight actions could matter even with
zero net movement. Neither the seven F nor four D actions can be called
verified phantoms. A9 has nine sampled reverse cycles, A10 fourteen
forward and A11 eleven reverse. No evidence resolves hand count versus
missed or extra electrical cycles. Do not tune a multiplier to ten.

### Switches

P and R inside cells mean press and release on the specified key.
Parentheses indicate repetition. F and D agree on these outputs.
Loss counts include rotary activity in the two concurrent rows.

| Block | Target | Production | F and D each | Production losses |
|---|---|---|---|---:|
| A2 | Up spaced ×3 | PRP | (PR)×3 | 3 |
| A3 | Down ×1 | R | PR | 1 |
| A4 | Up quick ×2 | PP | (PR)×2 | 2 |
| A10 | Up ×1 | PR | PR | 35 |
| A11 | Up ×1 | — | PR | 24 |
| A14 | room 2 then 1 | — | 2 then 1 | 2 |
| A15 | CONFIG then RUN | CONFIG | CONFIG then RUN | 2 |
| B16 | Up spaced ×3 | PP | (PR)×3 | 4 |
| B17 | Up quick ×2 | PR | P cancel PR | 2 |
| C18 | Up spaced ×3 | (PR)×3 | (PR)×3 | 0 |
| C19 | Down ×1 | PR | PR | 0 |
| C20 | Up quick ×2 | (PR)×2 | (PR)×2 | 0 |

Across 19 requested pairs, production emitted 14 presses and 10
releases, including an orphan Down release. Each candidate emitted
19 presses and 18 releases, with one explicit cancellation. A had
8/8 intact candidate pairs, B 4/5, C 6/6. No extra selector events.
Held feedback appears for F and D on A10 and C18 only. A2 press to
release receipts were roughly 155–253 ms despite the one-second
instruction. Hold promotion was never exercised. A15's missing RUN
event matters even though a replacement baseline shows RUN.

## Where activity went

| Window | Edges | Global gaps / duplicate / inversion | Line discontinuities | Repeats | Raced reads |
|---|---:|---|---:|---:|---:|
| A1–15 | 1105 | 424 / 14 / 10 | 0 | 691 | 11 |
| B16–17 | 65 | 1 / 0 / 0 | 1 | 37 | 0 |
| C18–22 | 47 | 19 / 1 / 1 | 0 | 17 | 0 |
| C23 separate | 191 | 75 / 4 / 3 | 0 | 109 | 0 |

Gaps count adjacent forward jumps, not missing records. Every inversion
also regressed in timestamp across lines. All C18–20 reports were
singletons, 12 total with no flags. All C18–22 anomalies came from
unfiltered rotation. No future times, stale-fence losses or final
predicted-level disagreements at uncontested samples. Races deferred
both candidates across reads. No full 64-record batch (peak 32).
Endpoint agreement cannot exclude a lost round trip.

* A2 starts BCM17 rising, global 2, line 1, then active sample. Production
  rejects immediately, just as [085](085_SURGERY.md) and
  [086](086_TWITCHES.md) led us to suspect. A5 BCM11 global 96 appears
  falling then rising at line 32/33 only 12.761 µs apart. Rapid reversals
  and repeated directions fit bounce plus delayed classification.
  Neither the contacts nor the IRQ waveform were measured.
* [087 IRQ analysis](087_NO_TWITCH.md#from-irq-to-fifo) explains how
  primary IRQ scratch slots, coalesced wakes, current-level reads in
  threaded handlers and independently scheduled FIFO insertion could
  give consecutive line numbers with jumps, repeated global numbers
  and reordered phases. Eviction alone cannot duplicate or reorder.
  Sorting by time or global number cannot restore a sampled waveform.
* B removes the independent global counter by construction. B17 jumps
  **31→53** on both counters, 21 absent numbers, followed by a 16-event
  batch. Single-line default capacity of 16 makes eviction plausible.
  Even without a full 64-row read this is real delivery discontinuity.
  Both candidates cancel Up, seed released about 108 ms later and catch
  the second tap. Splitting into individual requests offers no remedy.
* Production rejects on sequence, stale time or repeated level before
  ordinary debounce. It freezes the rest of that batch and drains while
  relearning. Across DONE, 170/6/10 losses and equal replacement seeds
  in A/B/C. **498** records arrived while its decoder was absent, in
  addition to rejected tails. These include chatter. They cannot be
  equated with 498 lost actions. A9, A10 and C21 ended at state 00 with
  residual travel −1, +2, +2 and required explicit production reanchors.
  No other dirty DONE boundaries. Candidate global loss and reseed
  occurred only in B17.
* A5 delivers BCM5 rise global 52 then BCM11 rise 48 timestamped
  11.510 µs earlier. BCM11 was already active. Samples move 01→11.
  FIFO quarantines even this repeated report. Across DONE both candidates
  see 11 phase-order warnings. D adds 31 multi-change warnings even
  when reports toggle one contact and settle to a legal neighbor.
  F/D log 10/30 returns to anchor. Neither sees a sampled diagonal.
  On A6 the sampled path is two clean 00→10→11→01→00 cycles. F gets
  both, D vetoes both. This directly implicates veto policy.

## What stopped mode C

[Donor inventory](005_HARDWARE_REUSE.md) identifies both Bourns
[PEC11R-4215F-S0024](https://www.bourns.com/docs/product-datasheets/pec11r.pdf)
encoders, nominally 24 detents and 24 pulses per revolution. One full
electrical cycle per click is consistent with the donor
[decoder](https://github.com/djacobson/clonker-10000/blob/main/firmware/clonker/controls/encoders.py)
and [test](https://github.com/djacobson/clonker-10000/blob/main/firmware/tests/hardware/test_rotary_encoder.py)
and the observed slow cycles. The manufacturer PDF could not be retrieved
here to verify precise detent registration or tolerance. The donor
seeds actual AB. Inverting both inputs preserves direction.

00 (both open) is a good **observed reference** on these particular
pull-up, active-low controls, including startup and completed returns.
The lab requires it to accept those returns, so accepted blocks alone
cannot prove universality. One cycle per detent suggests a repeatable
phase at successive clicks. It does not justify requiring both inputs
open whenever stationary. 11 (both grounded) is a legal phase halfway
around the observed cycle. There is no basis here to certify 11 as a
second mechanical detent, require both knobs to be 00 for operation,
or diagnose a short. A quiet contact can be between clicks.

C23, intended partial clockwise reversal, includes 70 changed Volume
samples in 2.951 s. S sees eight positive and nine negative complete
cycles then two more negative transitions. F emitted +7/−7, D +4/−6,
production none with 43 recoveries. **Exclude all from scoring.**
The final sequence in kernel monotonic ns follows.

| Record | Evidence | Uncontested logical AB |
|---|---|---|
| 6857062498468 | BCM11 fall, global 404 line 98 | 00, both candidates finish −1 |
| 6857187051176–6857187115082 | BCM5 fall then three rises, globals 407–410 lines 124–127 | 10 twice, active 5 and 19 |
| 6857204901793 | BCM11 rise, global 413 line 99 | 11 twice, active 5, 11 and 19 |

The initial repeated fall at 00 and numbering gaps preclude a literal
waveform interpretation. Last sample end 6857210639187 also seeded
control at 11. No further edges before shutdown about 2.98 s later.
Unchanged idle reads are elided. The exception itself requires an
uncontested non-REST sample after at least 100 ms quiet. The journal
does not continuously observe the shaft. The tail supports an unfinished
reverse excursion or a knob parked between stops. Mechanical intent,
contact alignment and unseen motion are unresolved. A stale decoder
alone cannot explain the grouped levels.

The lab turns a **protocol mismatch** into a session-ending error before
saving boundary state. Even REPEAT goes through this check. Record AB,
residual travel and the failed boundary first, inhibit output, allow
guided realignment or skip, and re-seed from observed stable levels
without crediting movement. Retain independent safety checks for
buttons, room and RUN. Keep the original baseline for a return test.

A/B logged release. C logged opened and both shutdown losses. The
[session](../probes/gpio_lab/session.py) finally cancels candidates
inside the request context. Exception unwinding calls request exit
before [main](../probes/gpio_lab/__main__.py) catches and formats.
The later released row is skipped. The new pipe test reproduces the
exact exception and verifies all three contexts closed. Normal
libgpiod context exit releases the lines. No independent post-exit Pi
ownership observation exists. Log successful exit on both paths and
record any release error separately. Shutdown losses are bookkeeping.

## Responsiveness

A8–11 pooled only, in milliseconds, nearest-rank p95. Same physical
drains for the paired comparison. A missing step has no latency sample.

| Measurement | n | median | p95 | max |
|---|---:|---:|---:|---:|
| Kernel timestamp to receipt, all lines | 549 | .304 | .853 | 1.630 |
| Group read including timer samples | 348 | .347 | .391 | .560 |
| Integrity and recording per batch | 216 | .136 | .357 | 2.284 |
| Production work per batch | 216 | .053 | .115 | .172 |
| FIFO work per active drain | 186 | .143 | .330 | 2.498 |
| Paired work per active drain | 186 | .144 | .299 | .540 |
| Entire active turn | 186 | 1.132 | 2.438 | 3.888 |
| Drain start to FIFO emission, all | 39 | .864 | 1.514 | 3.195 |
| Same, FIFO on common drains | 29 | .870 | 1.047 | 3.195 |
| Same, paired on common drains | 29 | 1.032 | 1.204 | 3.383 |
| Drain start to S completing sample end | 44 | .665 | .966 | 1.491 |

Last row measures when data became available, **no live S emission**.
Production's low work often means rejection or draining. It gave no
Volume latency to compare. The lab always runs control, F, D in that
order. FIFO receipt starts at the completing batch, paired's reference
after the read. Comparing those local references would hide acquisition.
Journal allocation, integrity checks, multiple decoders, terminal I/O,
50 ms idle reconciliation and extra grouped reads change scheduling
and batch cuts. CPU was 1.38% of one core in A1 and 2.39–2.67% over
A8–11 including human waits. No isolated decoder CPU or speed ceiling.
The shortest changed-sample interval in those fast blocks was 1.88 ms.
Long turns could hide travel. Preserve immediate per-cycle emission.

FIFO latest receipt to press/release medians on standalone buttons
were A 31.29/11.26 ms (6/6), B 30.71/10.80 (5/4), C .819/.786
(6/6). C removes the second application delay in candidates only.
Production still stacks timers. Room references use the last room edge.
Batch reconstruction can attribute an earlier action to later evidence.
Kernel software fallback could cache levels and delay/coalesce reports
through jiffy-based work (4 ms ticks). Neither filtered receipts nor
kernel timestamps measure contact-to-action or device latency.

## Implementation proposal for approval only

1. **Acquisition.** Keep one request, one asyncio reader, bounded drains
   with a fairness yield, monotonic timers and a grouped read after
   activity and at pending deadlines. Recheck readiness before commit.
   Retry a racing read within a bound. No periodic lab wake, logging per
   edge, threads or new dependency. Preserve per-line unsigned continuity
   through recovery. Treat global numbering and repeated levels as
   bounded diagnostics on this platform. A real line gap, stale fence,
   impossible time, persistent endpoint mismatch, I/O failure or sustained
   backlog must inhibit demand, invalidate CONFIG, cancel holds against
   original targets and rebaseline safely. Keep unresolved inputs inhibited.
   A last lost release with no later event remains possible. Verify active
   holds at their deadlines and provide bounded release supervision while
   demand is live. Keep startup-held keys muted through release.
2. **Pushes.** Start with raw grouped levels and current 30 ms quiet
   validation, 10 ms navigation release. Restart on relevant activity,
   verify at expiry. This covers concurrent Up without extra configuration.
   C is a credible lower-latency alternative for Up/Down if short-tap
   retention and actual onset delay are confirmed. Do not stack filters
   or extrapolate six pairs to every button. Preserve one tap, native
   hold only after successful tap and continued eligibility, release or
   cancel even across room changes. Monitor held is observational only.
3. **Both rotaries.** Keep phases raw. Sample both bits together on
   uncontested drains, ignore identical states, add ±1 for adjacent
   movement, emit immediately at ±4 and keep fractional reversals.
   A diagonal discards partial travel locally, seeds from the new sample
   and requires fresh complete travel. Never synthesize direction. Do
   not quarantine solely on global order or chatter within a drain.
   Keep Volume signed and Custom scroll local, with its push a separate
   run action. Preserve selector veto across the whole drain. Compare
   against FIFO only offline. If verified fast cycles collapse between
   reads, evaluate Linux rotary-encoder via evdev before adding polling
   or threads. Kernel sampling may help, but arming/reversal semantics,
   relative-event loss, ownership and board configuration need separate
   review. gpio-keys adds little for the successful grouped button cases.
4. **Room.** Raw grouped contacts. Block new actions during transitions,
   require 50 ms stable one-hot selection and configured membership.
   Preserve the previous assignment for cleanup through zero or multiple
   contacts. Only 1→2→1 was exercised. No C room evidence.
5. **CONFIG.** Raw independent safety rule on the same request. Veto
   commands immediately on activity, require 50 ms verified assertion,
   revoke on deassertion or uncertainty, reset gesture progress. Never
   restore privilege from stale state. Keep the room gesture decorative.

**One future check, separate authorization.** Use a short standalone
reader with the proposed raw policy, no dispatch and buffered timestamps.
Use an existing knob landmark and independent observation to count a
single marked revolution each way at normal fast speed (nominal 24
clicks each), with one Up press and release during the return. Include
one visibly sub-click excursion and return, then one slow Custom click
each way. Record actual clicks, start/end AB, sampled path, diagonal
and race counts, cancellations, drain-to-emit distribution and peak
turn time. Require exact signed counts, no sub-click action, one intact
Up pair, no unexplained losses or residual travel and immediate output
on each completing read. If counts cannot be independently confirmed,
leave accuracy open. This targets sampling headroom and reversal,
without rerunning A/B/C. Wider physical qualification remains separate.
