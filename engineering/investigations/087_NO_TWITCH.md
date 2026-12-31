# 087 — Teaching the Monster Not to Twitch

## Decision for review

Keep one libgpiod request and the normalized controls boundary. Test a
change in interpretation in a **shadow decoder only**. A request number
can be allocated without a corresponding queued record. A reported rise
can mean “active when sampled” even if the preceding report also said
active. Neither observation alone locates a lost button or encoder step.

The hard problem is preserving phase order and detecting silent loss on
a line that goes quiet. Keep Volume unfiltered. Compare reconstructed
phase history with paired reads before choosing either. Leave production
checks intact and qualification suspended.

## Owner evidence after [086](086_TWITCHES.md)

Zero 2 W, Debian 13 Trixie ARM64, Linux 6.18.65+rpt-rpi-v8, Python
3.13.5, libgpiod Python 2.6.0. All 21 inputs shared one active-low
pull-up request, both edges, CLOCK_MONOTONIC. Initial logical states
were correct. Up, Down and both Volume phases responded. Settled samples
agreed with operation. No baseline fence violation was observed.

* First Up press, about 79 µs, line numbers 1–8. Request numbers
  4, 5, 11, 12, 13, 14, 15, 17. Logical reports R R R R R F F R.
* Volume B had request 80 twice at line 15 and 16. Later BCM5 request
  97 preceded BCM11 request 94 in one batch.
* Observed line numbers stayed consecutive. Even consecutive counters
  could trip the repeated-level check. Acquisition cancelled much of the
  activity before debounce or phase decoding. Two Up presses and one
  positive Volume detent decoded. Replacement baselines succeeded.

These are delivered records and separate samples. They establish neither
the waveform nor the number of physical transitions. No evidence here
qualifies OLED, battery, wiring quality or maximum rotation rate.

## Which kernel?

I compared Raspberry Pi [stable_20261127](https://github.com/raspberrypi/linux/blob/stable_20261127/Makefile)
(6.18.65) with [stable v6.18.65](https://github.com/gregkh/linux/tree/v6.18.65).
The cdev, generic IRQ chip/handle/manage and two input driver files below
matched byte for byte. BCM pinctrl differed materially. This is a
version-matched downstream reference. Confirm the installed package
revision, matching source, live chip/DT, IRQ threading and CONFIG_HZ
before attributing an individual event to this path. The release string
alone cannot establish that match.

### Before the character device

The [Zero 2 W tree](https://github.com/raspberrypi/linux/blob/stable_20261127/arch/arm/boot/dts/broadcom/bcm2710-rpi-zero-2-w.dts)
uses the BCM2710 family. In the [Pi controller](https://github.com/raspberrypi/linux/blob/stable_20261127/drivers/pinctrl/bcm/pinctrl-bcm2835.c#L426-L490)
both edges enable GPREN and GPFEN. GPEDS holds a pending bit per pin,
without polarity, timestamp or multiplicity. Close edges can collapse.
The chained parent scans masked enabled bits by bank and bit position.
Simultaneous pending phases can therefore be dispatched in pin order.

[Stable Linux](https://github.com/gregkh/linux/blob/v6.18.65/drivers/pinctrl/bcm/pinctrl-bcm2835.c#L427-L441)
acks per child. Pi [d33892d63a8e](https://github.com/raspberrypi/linux/commit/d33892d63a8e)
moves acknowledgement into the parent, samples GPLEV, dispatches,
then retries on new status **or** enabled changes inferred between level
reads. This can add a dispatch without a fresh status bit. The author
reports close-edge loss and suspects hardware without identifying a
mechanism ([discussion](https://forums.raspberrypi.com/viewtopic.php?t=350295)).
A change between status and level reads might also be seen on successive
passes. That is a hypothesis. The workaround cannot recover an arbitrary
round trip between samples. [Pi #5214](https://github.com/raspberrypi/linux/issues/5214)
concerns duplicate interrupts on ARM64 and a reported merged fix involving
[parent dispatch](https://github.com/raspberrypi/linux/pull/1794).
Different test and kernel, no demonstration of duplicate cdev numbers.

### From IRQ to FIFO

Follow [struct line and linereq_put_event](https://github.com/raspberrypi/linux/blob/stable_20261127/drivers/gpio/gpiolib-cdev.c#L450-L618)
and [edge_irq_thread through setup](https://github.com/raspberrypi/linux/blob/stable_20261127/drivers/gpio/gpiolib-cdev.c#L755-L1084)
on the ordinary non-HTE path.

1. Hard IRQ stores monotonic time in one slot per line and, for multiple
   lines, stores an atomic request increment in another. It wakes a
   thread. There is no queue of timestamp/number pairs here.
2. The thread takes the timestamp, synthesizing time and a grouped
   increment if absent (nested IRQ fallback), clears the timestamp,
   then reads the **current logical level** for both-edge classification.
   Active means rising even on an electrical fall. Single-edge mode uses
   the requested direction. It increments the line counter, copies the
   grouped slot (single-line uses the line counter), then queues.
3. The wait-queue lock serializes FIFO insertion and eviction. Full means
   discard oldest, insert newest, rate-limited debug. The [ABI](https://github.com/gregkh/linux/blob/v6.18.65/Documentation/userspace-api/gpio/gpio-v2-line-event-read.rst)
   describes detection order and overflow detection by sequence numbers.
   Default requested capacity is 16 × 21 = 336 before allocation rounding.
   A 64-record userspace read is a batch limit. FIFO order preserves
   insertion, without sorting by earlier atomic increments or timestamps.

The subtlety is IRQF_ONESHOT. The cdev comment assumes mutual exclusion.
BCM selects [handle_edge_irq](https://github.com/gregkh/linux/blob/v6.18.65/kernel/irq/chip.c#L823-L859).
Unlike the level flow, the ordinary edge path acks and dispatches without
unconditionally masking through thread completion. Descriptor locking
and a pending bit serialize hard dispatch. [Wakeup](https://github.com/gregkh/linux/blob/v6.18.65/kernel/irq/handle.c#L60-L130)
coalesces when RUNTHREAD is already set. The [thread loop](https://github.com/gregkh/linux/blob/v6.18.65/kernel/irq/manage.c#L1050-L1150)
clears that bit before running the callback. One action's thread runs
serially, but another primary invocation can intervene. Different lines
also have independently scheduled threads.

| Observation | Plausible interleaving, not a target trace |
|---|---|
| Gaps, consecutive line numbers | Two primary calls before one pending wake runs overwrite the slot. Only one thread record increments the line number. Other lines may also consume numbers. |
| 80 twice | Thread takes and clears time for 79. Another primary stores time and 80 and wakes it again before the first copies the number. Both iterations can copy 80 with different line numbers. The atomic allocator need never return 80 twice. |
| 97 before 94 | The earlier thread queues later. No same-line race required. |
| R after R | Contact reversal and return before classification, coalescence or redundant dispatch can leave both reads active. Time and polarity describe different instants. |

These are source-supported possibilities, not a documented promise that
duplicates are normal. Overflow alone removes records and cannot duplicate
or permute survivors. I found no confirmed fix for this exact combination
in the [Pi history](https://github.com/raspberrypi/linux/commits/stable_20261127/drivers/gpio/gpiolib-cdev.c).
[Upstream dcd5d2c2da6e](https://github.com/torvalds/linux/commit/dcd5d2c2da6e)
and its [mailing-list patch](https://patch.msgid.link/20261124-gpiolib-chip-removal-v8-6-aambrozewicz@nvidia.com)
address failed reads becoming edges, a separate failure mode. The
[upstream implementation](https://github.com/torvalds/linux/blob/master/drivers/gpio/gpiolib-cdev.c)
still uses per-line scratch storage. Neither a Pi-only bug nor actual
FIFO overflow is established.

## Debounce and established practice

[Python LineSettings](https://github.com/brgl/libgpiod/blob/master/bindings/python/gpiod/line_settings.py)
converts a timedelta to microseconds. [gpiomon](https://github.com/brgl/libgpiod/blob/master/tools/gpiomon.c)
passes the period to the kernel. These are upstream API references,
not a verification of the installed wheel. [GPIO v2 attributes](https://github.com/gregkh/linux/blob/v6.18.65/include/uapi/linux/gpio.h)
use line masks, so distinct periods and untreated phases can coexist
within the ten configuration attributes, including flag overrides.

BCM pin configuration lacks INPUT_DEBOUNCE. Expect ENOTSUPP and cdev
software fallback, subject to request verification. Other errors can
fail setup. In debounce_setup the initial raw level is cached. Both-edge
IRQs reschedule delayed work in jiffies. The worker samples raw, ignores
unchanged values, updates the cache, applies active-low and edge selection,
then timestamps and numbers qualifying changes at work time. Filtered IRQs
spend neither number. [Value reads](https://github.com/raspberrypi/linux/blob/stable_20261127/drivers/gpio/gpiolib-cdev.c#L1325-L1345)
return the logical cached value, so agreement during settling is weak
evidence. Tick rounding, scheduler delay and work already running preclude
an exact quiet interval. Short taps can disappear, different workers can
finish out of order and raw phases can overtake delayed switches.

* Symmetric buttons could replace a quiet timer after measured equivalence.
  A symmetric 30 ms cannot also deliver 10 ms navigation release.
* Independent room contact filtering cannot decide unique room. Delayed
  CONFIG exit could leave privileges active. Keep selector policy above GPIO.
* Even short independent phase filters can erase or exchange Gray states.
  At R detents/s the mean interval is 1/(4R) seconds, with no lower bound
  from that average. No positive phase period is justified yet.

### Input subsystem

[GPIO keys](https://github.com/raspberrypi/linux/blob/stable_20261127/drivers/input/keyboard/gpio_keys.c)
tries controller debounce then retriggers a high-resolution timer for
non-sleeping GPIOs or delayed work otherwise (firmware default 5 ms).
It reads state on expiry, reports down or up and syncs. Input core
suppresses unchanged key states. Opening samples current keys. The
IRQ-only simulated release path is inappropriate here. Separate key
timers do not arbitrate selectors or order unrelated gestures.

[Rotary encoder](https://github.com/raspberrypi/linux/blob/stable_20261127/drivers/input/misc/rotary_encoder.c)
serializes both threaded handlers with one mutex and reads both pins
sequentially, converting Gray to cyclic position. Full-period arms at
2, learns direction at 1 or 3 and reports at 0. A partial trip before
arming can return silently. Reversing after arming can change the report
direction even on return to the original stop. Half-period compares
stable even positions via intermediate direction. Quarter-period reports
adjacent moves and updates its reference even on a jump. Full-period
does not validate every intermediate step. No fixed bounce delay or
guarantee of an atomic pair, electrical order or recovery of skipped
states. Relative reports suit knobs, but a lost delta cannot be queried
back after [SYN_DROPPED](https://docs.kernel.org/input/event-codes.html#ev-syn).

### Userspace and transfer

[GPIO Zero](https://github.com/gpiozero/gpiozero/blob/master/gpiozero/input_devices.py#L1074-L1105)
uses explicit clockwise and reverse substates with wiggle paths to a
completed step. Button separates bounce suppression from hold behavior.
Backend timing varies. [gpioctl](https://github.com/nettings/gpioctl/blob/bbc27c9/gpiod_process.c)
uses libgpiod contextless callbacks, per-pin time gates and a cached
phase state machine for audio controls. Its 2021 snapshot and 10 µs
rotary gate are historical evidence only. I found no maintained v2
detent implementation demonstrating loss handling on this Pi. Borrow
state validation and independent timing, not constants.

The [10000 poller](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/controls/encoders.py),
[button code](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/controls/buttons.py)
and [rotary exercise](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/tests/hardware/test_rotary_encoder.py)
provide the behavioral reference. Keep [Linux signed travel](../../clonker/controls/encoders.py)
over 00→01→11→10→00. Reversals subtract, repeats add nothing, diagonals
discard partial travel, four net transitions give one immediate step.
Keep Custom Action scrolling local with no command queue traffic.

Preserve [buttons](../../clonker/controls/buttons.py) at 30 ms except
10 ms navigation release. Normalized Controls alone promotes native
holds. Preserve [selectors](../../clonker/controls/selectors.py) at
50 ms, retaining the last unique room through travel, physical CONFIG
priority, stable entry and immediate RUN on deassertion. Only while in
CONFIG accept 2–3–2–3–2–3 within ten seconds. Clear progress on exit
or loss. Never infer permission from a rotary or timed gesture.

## Architecture comparison

All options need initial state without synthetic actions and cancellation
before closing. Resource estimates are qualitative.

| Option | Volume, concurrency and reliability | Lifecycle, cost and integration |
|---|---|---|
| Grouped raw with revised interpretation (first trial) | Immediate phases, one drain, shared overflow risk. Per-line checks plus reconciliation needed. Fast phase order remains unproven. | One fd and FIFO, high burst wake load, small replay changes. Existing baseline and close, portable v2. |
| Grouped mixed debounce | Less button traffic competing with Volume. Worker timing changes switch order and hides short activity. Raw rotary risk unchanged. | More kernel work and cache state, fewer userspace records. Settle before baseline, release request on exit. Moderate timer redesign and controller dependence. |
| Separate by domain, keep each pair together | Isolates FIFO pressure, no intrinsic phase speed gain. Smaller defaults need sizing. No common sequence, readiness order cannot settle CONFIG priority. | More buffers, callbacks and coordinated fences, unwind partial opens and close all. Portable but higher maintenance. Single line useful as diagnostic. |
| gpio-keys plus rotary via evdev | Fewer userspace wakeups, nearby pair sampling may help speed. Different reversal semantics, independent devices and irrecoverable relative loss. | Kernel timers, IRQ threads and input queues. Board bindings, pin ownership, permissions, discovery, key snapshot, suppress repeat, resync and close. Largest Pi integration and maintenance change. |
| Kernel keys, raw grouped knobs and selectors | Isolates button storms while keeping fast path. Split clock/order and asymmetric release problems remain. | Both stacks and buffers, coordinated startup, disconnect and rollback. Board-specific, little gain over mixed v2 without measured contention. |
| Pair reads on wake in existing request | Avoids invented intermediate states from reversed records. Can skip a complete fast cycle before scheduling. | Additional GPIO reads and bounded sampling cost, same ownership and portability. Use as comparator first. |

No demonstrated benefit yet pays for a second ownership model.

## Proposed loss contract for shadow replay

[Acquisition](../../clonker/controls/gpio.py) currently clears line history
on a global jump and can emit earlier actions in a batch before discovering
loss. Keep that behavior as the control. In the candidate:

1. Validate the whole batch before committing. Track each line from 1
   modulo 2³² through baseline drains for the request lifetime. Never
   clear evidence on a grouped anomaly. Record jumps, duplicates,
   inversions, timestamps, batch pressure and read latency separately.
   A line discontinuity in this fixed configuration strongly implicates
   missing or corrupt records, without identifying FIFO as the cause.
2. Drain before advancing deadlines. Treat repeated logical reports as
   activity, never another press or phase step. Restart unsettled switch
   quiet time conservatively, never a committed hold. Require settled
   agreement before acting. Inhibit commands during uncertain CONFIG
   or room history and prioritize physical exit over batch actions.
3. Compare phase reports in FIFO order with observed pair states. Never
   sort blindly by number or time. A reversed pair can form legal
   wrong-way steps. On ambiguous ordering, timestamp regression within
   a pair or diagonal, quarantine that knob, drop partial travel and
   re-anchor at a verified stop. Do not guess compensation. Escalate
   beyond the pair if evidence suggests shared loss.
4. Reconcile at quiet drains, before deadlines and periodically even
   without new events while actions or modes are live. Recheck readiness
   around samples. A racing read warrants another bounded drain. Persistent
   mismatch, line gap, stale pre-fence record, suspected overflow under
   sustained backlog, failed read or unresolved shared uncertainty means
   stop output, cancel holds and gestures, release active actions, invalidate
   CONFIG and discard partial steps globally. Require a fresh quiet fenced
   baseline, inhibit held starts until release and fail closed if unsettled.
   Reopen on broken streams with new counters. Never replay across epochs.
5. A lost final release has no next counter until further activity.
   A lost out-and-back can evade even reconciliation. A delayed worker
   can timestamp pre-baseline activity after the fence. Require a settling
   interval covering pending debounce plus verification. No snapshot
   proves complete history. Until backlog detection and these hazards
   pass adversarial replay, do not relax production cancellation.

## Proposed 088 — one bounded comparison, approval required

First extend [086](../probes/gpio_086.py) only. Replay synthetic wrap,
gaps including first and last records, repeated levels, swapped phases,
stale delivery, stuck backlog, CONFIG exit during a hold and shutdown.
Require zero unsafe actions, one cancellation per failed epoch, no
cross-epoch gesture, and successful quiet recovery or explicit stop.
Keep raw records, current verdict and candidate verdict separately.
Record request identity, batch boundaries, monotonic receipt and pair
read brackets, quiet snapshots, queue pressure proxies and stop reason.
Bound memory and avoid printing on the hot path. A limit hit invalidates
the run. No commands or production services.

**Future owner script, only after separate approval.** Keep the existing
wiring, production stopped and battery disconnected. One probe invocation
would prompt through three sequential requests, closing between them.
Wait for each baseline, check resting levels, pause one second between
blocks and leave controls still at each end. Stop on unexpected state,
limit, read error or failed recovery. Save one private trace.

1. Grouped raw as 086. Press and release Up three times and Down once,
   then make two quick distinct Up taps. Move room to the next stop and
   back. Turn Volume two slow clicks each way, reverse a partial click
   back to rest, then ten counted fast clicks each way. Repeat the fast
   block while pressing and releasing Up once. Scroll Custom two each way.
2. Up alone raw, same button pattern for Up. Compare repeats and line
   continuity. Equality of both counters is structural. Disappearing
   global gaps here cannot prove cleaner electricity or rule out coalescing.
3. Grouped with 5 ms kernel filtering on Up, Down and room contacts only.
   Repeat block 1. This diagnostic period follows gpio-keys' default,
   comfortably exceeds the observed 79 µs cluster and probes tick effects
   below the intended 10 ms release target. Measure actual delay. Leave
   CONFIG and both pairs raw. Compare worker reports separately without
   stacking full application timers or claiming equivalent semantics.

Score both FIFO reconstruction and paired samples on the same grouped
runs. Expect fewer repeated switch reports in block 3 and possible
collapsed fast pair reads. Compare per-block signed counts, reversals,
wrong-way steps, lost taps, cancellations, repeated levels, line gaps,
global anomalies, peak batch and median/max receipt-to-step time.
Require exact counts **in each direction**, zero phantom steps, zero
partial-return steps, one down/up per intended tap, correct settled rooms,
no false CONFIG, no unrelated cancellation and no unresolved loss.
Require emission in the completing drain without an added timer. Flag
any increase in worst receipt-to-step delay versus raw replay for review.
Report achieved detents/s. Human counts and software times cannot certify
electrical speed or hand-to-command latency. Repeat only an ambiguous
block before drawing conclusions.

If neither strategy counts correctly, investigate phase capture next.
Only test isolated pair requests if concurrency uniquely degrades results.
If filtering masks taps or changes policy timing, retain userspace switch
timers. Even a clean run warrants review before implementation. No
hardware execution, deployment, boot changes or wider qualification
authorized here.
