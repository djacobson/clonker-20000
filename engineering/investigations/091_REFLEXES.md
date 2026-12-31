# 091 — The Monster Fine-Tunes Its Reflexes

**Keep grouped acquisition as the candidate. Withhold production approval.**
The second run demonstrates useful slow decoding, partial cancellation and
concurrent Up handling. Fast physical fidelity remains open. One observed
phase jump is ambiguous even with continuous line counters. There is no
evidence for changing the clicks-per-cycle ratio or adding commands.

Compared the private 2026-12-31 rhythm JSON captures A (023051.867670Z)
and B (024235.376523Z) against [090](090_RHYTHM.md) at a132e8b.
Both completed with review, no skips and successful GPIO release.
ACCEPT retains a result regardless of correctness.

## Replay of accepted windows

Each digit is a changed AB sample, A high bit, logical active low,
0/1/2/3 representing 00/01/10/11. Start at 0 unless specified.
C = 1320, D = 2310. Powers repeat the entire word. Travel counts
signed adjacent transitions around 0132, before threshold subtraction.
Each ±4 emits one signed detent and clears travel. All final residuals
are zero except A2. All moving paths are Volume unless marked Custom.
Counts below preserve direction even where net displacement hides outputs.

| Exercise and target | A path, travel and emissions | B path, travel and emissions |
|---|---|---|
| 1 quiet | Volume rests at 3, no changes or outputs | Both at 0, no changes or outputs |
| 2 slow +2 | From 3, (2013)^3 20, +14 → +3 with +2 remaining | C², +8 → +2 |
| 3 slow −2 | D² 20, −8 → −2 | D², −8 → −2 |
| 4 partial, none | C D, +4 then −4 → +1 then −1 | 10, +1 then −1 → none |
| 5 rapid nominal +24 | C^26 D, +104 then −4 → +26 then −1 | C^20 10 C³, +92 → +23 |
| 6 rapid nominal −24 with Up | D^13 20 D^12, −100 → −25, Up omitted | D⁹ 23 0 D^13, −38 then reset then −52 → −22, Up pair |
| 7 Custom +1 | C, +4 → Volume +1 | Custom 10 C 10, +4 → +1 |
| 8 Custom −1 | D, −4 → Volume −1 | Custom D, −4 → −1 |

A2 exceeds the entered count by one. Its first six changes end at 0,
then 11.536 s elapse before change seven. Motion within the window
cannot be attributed more precisely. Arming A3 clears the +2 remainder.
A4 would fail a genuine partial test but the owner cannot attest to
one. A6 tests rotation alone. A7 (including its earlier retry) and A8
used the wrong knob. These procedural discrepancies establish no software
failure. B1–4 and B7–8 match the owner's account. A full out-and-back
cycle in A4 is materially different from B4's single phase excursion.

## What fast motion shows

| Window | First to last changed sample, ms | Median / longest interval, ms | Backlogs / races |
|---|---:|---:|---:|
| A5 | 2936 | 15.404 / 234.534 | 4 / 0 |
| A6 | 2497 | 13.800 / 513.399 | 7 / 1 |
| B5 | 2758 | 12.329 / 605.663 | 0 / 2 |
| B6 | 2988 | 18.014 / 341.408 | 5 / 2 |

A5 has two extra positive outputs and one opposite relative to nominal.
A6 has one extra negative. B5 changes 81–82 go 0→1→0
(79.091 ms between changes), then pause 605.663 ms before the next 1.
No diagonal, remainder or recovery explains a missing click. B6 changes
37–39 go 0→2→3→0. The last jump spans 14.293 ms, ending at
10094470264317 monotonic ns. [Encoder.sample](../../clonker/controls/encoders.py)
drops the pending −2 on a diagonal when eligible. A selector veto also
zeros travel, so the actual reset branch cannot be localized from these
aggregates. There are 90 negative adjacent transitions, one ambiguous
jump and 88 transitions represented by outputs. Even interpreting that
jump as two negative steps would give only 92, one cycle short of 96.
That arithmetic is a sensitivity check, never a correction.

Seven BCM17 notifications yielded 11 negative detents, Up press, one
negative detent, Up release, ten more negative detents in output order.
Press and release were 282.668 ms apart, starting about 239 ms after
the diagonal. Validation turns took 595 and 616 µs to emit. This
demonstrates interleaving, without proving uninterrupted rotation.

A diagonal establishes that no intermediate state was sampled into the
path. Two transitions between reads are plausible, as are contact
irregularities. A whole cycle can return to the same level invisibly.
Even three steps could look like one opposite step. Short retraces fit
bounce or hand reversal. A5's final opposite cycle warrants attention
but cannot establish an invented command. The reports lack an independent
shaft trace, raw edge chronology, unchanged read times and scheduler
trace. Pauses, intervening reads, drain retries and descheduling cannot
be separated by changed-sample spacing. Backlog also occurs on successful
slow trials. Neither a missed whole cycle nor scheduling as its cause is
proved. The marked revolution counts are nominal, including in B.

## Boundaries and recovery

See [guide and score](../probes/gpio_090.py) and
[Reader and acquire_loop](../probes/rhythm.py).

* A7 RETRY was another Volume C (+1). Its realignment was a separate
  Volume C (+1). A outside contained just the startup seed.
* B outside includes startup and Volume D² (−2). The first B5 arm
  checked zero activity. Reader.service saw changed outside activity
  after quiet verification and returned unexpected, with both phases
  00, only BCM19 active and no pending work. No GO or scored duration.
  The next check acknowledged 17 notifications. This refusal is distinct
  from the subsequently routed realignment.
* B5 realignment recorded C^18 320 C^6, 99 changes and 24 positive
  outputs. The apparent 0→3 across the break cannot be replayed as
  contiguous travel. One overflow and one seed occurred, with no logged
  diagonal. Seed levels and recovery time are absent from the path.
  Pre-arm travel was +3 at 00, cleared to zero before GO. The scored
  +23 does not include those realignment outputs.
* Reader.drain permits four passes per turn, each reading at most 64
  queued events. More waiting after a batch increments backlog and
  retries. Readiness after snapshot increments race and retries. First
  prediction disagreement can also retry, persistent disagreement records
  loss and reseeds. Exhausting passes increments overflow and invalidates
  the decoder, cancelling live presses. A clean snapshot seeds afresh,
  inhibits held buttons and revalidates room. Four consecutive turns
  without a decoder abort. No mismatch occurred here. The exact retry
  mix in the exhausted turn is unknown. This is a user-space bound,
  with no demonstrated kernel FIFO loss. Continuous line counters cannot
  certify capture of every physical edge.
* B6 selector increments only in Reader.inspect for a delivered event
  on ROOMS or CONFIG. Neither the diagonal nor invalidation synthesizes
  it. With one such event, identical initial and final selector levels
  (only 19 active), no mismatch and no reseed, the predicted level must
  have ended unchanged. The report lacks pin, polarity and timestamp.
  Reader.sample still vetoes on touch, cancels live actions, resets
  encoder travel and requires renewed stability (50 ms room or RUN
  guard, with eligibility checked before advancement). This temporary
  software inhibition can suppress motion. No room/config output or
  cancellation was recorded. No physical switch movement, stable
  eligibility change, wiring fault or specific count cost is established.

## Comparable costs

Summed stats by bucket. E/G/R are notifications, non-successive global
numbers and event levels repeating the predicted line value. B/R/D
are backlog, snapshot race and diagonal counts. Pooled raw latency_ns
by emission, ordinary median, nearest-rank p95 and maximum in µs.
Maximum turn covers drain through decoding in ms.

| Bucket | E/G/R | B/R/D | Outputs timed | Median / p95 / max µs | Max turn ms |
|---|---|---|---:|---|---:|
| A ACCEPT |593/294/291|13/1/0|61|692.706 / 929.112 / 1119.580|2.119|
| B ACCEPT |643/299/361|12/7/1|51|698.123 / 1189.372 / 1262.601|2.172|
| A7 RETRY |15/6/7|0/0/0|1|692.914 all|1.209|
| A realign |13/5/9|0/0/0|1|743.070 all|1.100|
| B realign |263/110/133|7/2/0|24|703.749 / 1112.758 / 1226.872|1.775|
| A outside |0/0/0|0/0/0|0|—|0.892|
| B outside |17/10/9|0/0/0|2|765.884 / 787.811 / 787.811|1.063|

All buckets have zero line gaps, timestamp violations, before-GO flags,
mismatches and loss flags. Seeds, overflow and selector exceptions are
enumerated above. Rejected arm has empty counters. Timings start at the
completing reader turn, exclude prior waiting and missed outputs, and
cannot measure physical actuation-to-command latency.

Process CPU seconds summed over GO through finish divided by summed
GO-to-finish elapsed seconds (including human waits, excluding count
entry and review, CPU bracket slightly wider) give A 0.463474/94.396168
= 0.491% and B 0.436859/76.086965 = 0.574% of one core. A7 retry
0.010459/7.684001 = 0.136%. Quiet A1/B1 about 0.022/0.024%,
A5/A6 1.771/1.573%, B5/B6 1.299/1.070%. No separate outside,
realignment or refusal CPU measurement. Process peak RSS A/B 23092/23084
KiB spans the session and cannot be allocated by exercise.

## Mechanical model and architecture decision

The [donor hardware record](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/HARDWARE_DESIGN.md)
identifies both PEC11R-4215F-S0024 units. The donor
[physical loop](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/controls/physical.py)
uses the [polling decoder](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/controls/encoders.py)
defaults for each pair. Pull-ups, actual initial AB, signed Gray
transitions, diagonal discard and four steps per detent also inform the
[standalone test](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/tests/hardware/test_rotary_encoder.py).
Donor development history records one and five detent volume checks.
Polling cadence does not transfer to Linux.

[089](089_LISTENING.md) gives nominal 24 mechanical detents and 24
electrical pulses per channel per revolution. The [Bourns sheet](https://www.bourns.com/docs/product-datasheets/pec11r.pdf)
was inaccessible here (HTTP 403). Treat both ratings as nominal.
Exact manufacturer detent angle relative to contact edges, tolerance
and installed registration remain unverified. Equal counts imply one
period per evenly spaced click, hence a recurring phase at equivalent
stops, ideally away from transitions. B's observed logical 00 (both
open) fits. A's stable 11 warns against enforcing 00 or assuming every
quiet sample is mechanically centered.

Four signed transitions per period fit both the model and B's slow
counts. Rotating the starting index of a complete cycle changes no
signed sum. Starting between stops or clearing a partial at an arm,
veto or fault can shift an emission relative to a click. A2 traverses
an extra half cycle modulo four, but initial phase alone cannot create
14 changes from eight. Both B fast trials start and end at 00 with zero
travel. Arbitrary registration gives no explanation for their deficits.

**Preferred design if qualified.** One event-driven GPIO owner with
bounded drains, grouped level verification and the existing signed
accumulator. Keep button deadlines independent, preserve selector
inhibition, cancel live actions against their original room on uncertainty,
suppress held inputs through reseed and release ownership on shutdown.
Keep Volume direction, Custom Action scrolling, separate pushes and
downstream hold policy outside acquisition. The probe's Room 1 restriction
and absence of dispatch are test boundaries. Low quiet CPU and short
internal turns support this choice. Reliability still limits promotion.

Use notifications to wake, detect per-line discontinuity, mark touched
inputs and challenge snapshots. As [086](086_TWITCHES.md) through 089
show, global numbering and repeated polarity cannot certify ordered AB.
Even consecutive per-line counters cannot order two channels or prove
each notification represents a distinct transition. Extra events can flag
ambiguity for diagnosis. Never interpolate, fill a diagonal, count edges
as missing clicks or override a selector veto. Avoid fixed encoder
debounce, pacing and count compensation. Faster polling costs idle CPU
and still permits gaps. A useful diagnostic refinement under separate
approval would timestamp drain retries, seed phases and selector pin,
level and veto intervals alongside samples.

**Fallback if independently counted motion fails.** Compare Linux
[rotary-encoder](https://github.com/torvalds/linux/blob/master/drivers/input/misc/rotary_encoder.c)
in full-period relative mode for the affected pair. IRQ-side sampling
reduces exposure to userspace wake delays. The upstream handler arms
at converted state 2, updates direction at 1 or 3 while armed and reports
on return to 0. A half excursion followed by reversal can therefore
report despite zero net travel. Skipping a direction update can leave
stale direction. Verify rest mapping, reversals and IRQ capture on the
actual kernel before considering adoption. Requires platform description,
exclusive kernel ownership of those pins, evdev consumption and ordering
against separate selector/button inputs. On SYN_DROPPED discard through
SYN_REPORT, cancel and revalidate eligibility. Lost relative motion cannot
be recovered. These costs and unverified semantics argue against switching
now. No boot or driver work authorized.

## One proposed follow-up after separate approval

Use the existing [090 preflight and safety procedure](090_RHYTHM.md#owner-procedure-after-review-merge-and-deployment-approval).
One paired fast Volume check only. Keep Custom Action and both knob
pushes untouched. Independently count mechanical clicks from a separate
observer or recording that resolves individual detents, including any
reverse correction. A returning landmark alone is insufficient.

No human response deadlines. Enter each token with Return.

1. Preflight **READY**, then **SKIP** four times for 1–4.
2. For 5 enter **READY**, wait for **GO**, turn **Volume clockwise**
   one marked revolution at comfortable fast speed. No buttons. Rest
   one second, **DONE**, enter the actual signed count (e.g. **+24**
   only if counted), then **ACCEPT** even for a discrepancy.
3. For 6 enter **READY**, wait for **GO**, turn **Volume counterclockwise**
   one marked revolution at comparable speed. Press and release **Up**
   once mid-turn while still rotating to reproduce the flagged condition.
   Rest one second, **DONE**, actual signed count (e.g. **-24**),
   **ACCEPT**. Then **SKIP** twice for 7–8. Wait for release and report.

Use **SKIP** at count entry if uncertain or direction was mixed (no
ACCEPT then). **STOP** aborts at any prompt. Stop on refused arming.
Skips imply review. Judge each direction separately against witnessed
clicks, requiring exact outputs, no opposites, correct Up interleaving,
no residual, diagonal, selector veto or recovery. A clean pair would
support the candidate at that speed only. A verified deficit warrants
the fallback comparison. No physical work or next assignment started.

## Portable verification

The [090 five-module command](090_RHYTHM.md#portable-verification)
passed all 72 tests. Offline analysis only. No raw reports committed.
