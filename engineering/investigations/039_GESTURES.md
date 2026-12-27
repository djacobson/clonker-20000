# 039 — Application gesture integration

Baseline 56317ba (PR #44). [Controls](../../clonker/controls/__init__.py) ·
[contract](../../docs/ARCHITECTURE.md#normalized-button-gestures) ·
[loopback qualification](../probes/qualify_039.py).

## Transfer

Rechecked Clonker 10000 c908b67
[physical.py](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/controls/physical.py)
(dispatch_hold_button, retry_pending_releases, poll_pending_holds and poll order),
[system DQ8/11](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/tests/system/test_dumb_queue.py)
and [hold recovery](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/tests/test_roku_hold_recovery.py).
Use [029](029_ROKU_TRANSFER.md) for the historical device inventory,
[035](035_ACTION_DISPATCHER.md) for scheduling,
[036](036_DEVICE_ROUTER.md) for prepared routes,
[037](037_SYNTHETIC_CONTROLS.md) for local feedback and
[038](038_ROKU.md) for compensation and transmission evidence.

Keep all six press-first actions, possible extra step, original target,
250 ms threshold, release precedence, overload deferral and re-press gate.
Keep unsupported mappings as single activations and blank assignments
as local no-ops. Leave release-first classification dormant. Replace scan
timing with loop deadlines. Future GPIO owns edge normalization.

## Lifetime and recovery

- A pressed-ID latch suppresses duplicate edges even after rejection or
  global cancellation. Only an admitted supported tap creates a gesture.
  Its captured room and ID index one immutable command and prepared route
  containing the key and endpoint owner. Selection changes cannot retarget it.
- Require accepted tap, successful cleanup and uncancelled retirement.
  This conservative choice avoids extra movement after failure and lets a
  slow tap finish without consuming a second slot. Preserve acceptance in
  dispatcher feedback even if retirement fails. Never replay uncertain work.
- Eligibility schedules admission next turn so an observed release can
  cancel the callback. Recheck elapsed time against early timer wakes.
  A full queue leaves a flag on the gesture. Retirement wakes deferred
  admissions once per turn. No polling or fairness guarantee under
  continuously replenished load. Release cancels the timer or withdraws a
  waiting down by ticket. A released tap can still complete normally.
- The owner installs the down ticket before awaiting HTTP. Its synchronous
  release notification marks that exact record due, including during down.
  If absent, cancel pending dispatch instead. These checks run on one loop.
  No up competes for queue capacity, creates a writer or interrupts an
  exchange. Existing lock, retirement fence, 30 s cap, defensive retries
  and unknown-state inhibition apply. A busy second promotion fails without
  sharing or stopping the first. Volume retains independent demand.
- A retained ticket gates the same physical control across rooms until
  the owner forgets the record. A blocked press needs another release and
  fresh press. Abandonment reports unknown state and inhibits managed
  starts on that endpoint. Healthy taps remain possible. Confirm equipment
  safety independently before process replacement.
- Global cancellation clears gesture callbacks before clearing the queue
  and requesting owner compensation. Selective cancellation covers matched
  outstanding work. A failed down keeps compensation if possibly sent.
  Stop sources, await dispatcher close, then router close. Queue join alone
  excludes pending timers and adapter maintenance.

## Synthetic evidence

Python 3.12.14 in Cloud. Real prepared MIXED configuration, Dispatcher,
Dumb Queue, Router, Roku Session and Denon TCP with local peers. Tests
gate replies, drop connections, reject requests and delay httpcore close.
The timing test brackets normalized entry, reads the press-based deadline,
compares monotonic admission stamps to peer header receipt and dispatcher
acceptance, and checks the down admission against both threshold and tap
acceptance. Peer receipt witnesses transmission, without measuring the
instant bytes left the host. Up completion uses adapter evidence.

Observed HTTP POST paths in order, with each row a separate run within the suite.

| Scenario | Paths |
| --- | --- |
| Six short presses | /keypress/Up /keypress/Down /keypress/Left /keypress/Right /keypress/Rev /keypress/Fwd |
| Boundary release or release before deferred admission | /keypress/Up |
| Slow accepted tap, sustained across selection, resumed promotion, or full-queue up | /keypress/Up /keydown/Up /keyup/Up |
| Withdraw queued down behind Home | /keypress/Up /keypress/Home |
| Unsupported mapping then remapped hold | /keypress/Home /keypress/Fwd /keydown/Fwd /keyup/Fwd |
| Competing same key and rotary | /keypress/Up /keydown/Up /keypress/Up /keydown/VolumeUp /keyup/Up /keyup/VolumeUp |
| Lost down reply or delayed retirement after acceptance | /keypress/Up /keydown/Up /keyup/Up |
| Abandon then new press | /keypress/Up /keydown/Up /keyup/Up /keyup/Up /keyup/Up /keypress/Up |

With the tap reply withheld, a separate Denon destination received
`MVUP\r` and local scrolling progressed. Repeated Fidget Mode edges
produced zero admissions. No production timing changes or relaxed deadlines.

```sh
python -B -m unittest -v engineering.probes.qualify_039
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v qualify_010 qualify_011 qualify_014 qualify_015 qualify_022 qualify_023 qualify_025 qualify_028 qualify_030 qualify_031 qualify_033 qualify_034 qualify_035 qualify_036 qualify_037 qualify_038 qualify_039
```

Initial sandbox run failed all 25 fixture binds in 0.103 s (socket permission).
With loopback access all 25 passed in 10.353 s. Expanded coverage of
selective and global cancellation, competition, retry timing, cleanup
failure and deferred release. Final focused run passed 31/31 in 13.647 s.

One combined run passed **263/263 in 115.231 s**. No Python warnings
or ResourceWarnings observed in either suite. One combined asyncio
slow-task diagnostic (155 ms in test_distinct_competitor_cannot_stop_first,
cause undetermined). No isolated repetitions. The intermittent Denon
qualify_023.Poll.test_decline_restore passed this run. Retain the
[037 failure and repetitions](037_SYNTHETIC_CONTROLS.md#qualification)
as unresolved evidence. No previous assertion or deadline changed.

## Handoff to 040

Four production files (+180/−23 lines), 470 lines of qualification.
No new configuration, queue, transport or gesture worker. No additional
owner decision needed for synthetic integration. No deployment or live
equipment contact. Establish safe fixtures and independent stop procedures
before equipment trials. Measure Pi scheduling lateness, combined endpoint
progress, perceived extra steps, reversal, overshoot, retry and stop timing.
Repeat with physical controls after GPIO integration. Synthetic edges
cannot qualify electrical behavior, user feel or actual equipment state.

## PR #45 defensive follow-up

Reviewed a026871. Both eligibility and promotion now check that the
captured gesture is still the current object for that button before
doing any work. This guards against obsolete callbacks without changing
timer cancellation, release precedence or deadlines. No production race
was reproduced.

The new regression directly invokes both callbacks after release, global
cancellation, failed tap retirement and replacement under the same ID.
It makes only the obsolete gesture immediately due and watches scheduling,
queue occupancy and feedback. The replacement keeps its own timer and
down ticket. The peer recorded four /keypress/Up requests (including
one rejected tap), then exactly one /keydown/Up and one /keyup/Up.

Repeated the two commands above on Cloud loopback. Focused qualification
passed 32/32 in 13.600 s with no failures or warnings.
Combined regression passed 264/264 in 116.322 s with no failures, Python
warnings or ResourceWarnings. Two asyncio slow-task diagnostics occurred
in qualify_022.Qualification.test_owner_shutdown (104 ms and 101 ms).
Each suite ran once for this follow-up. The intermittent 037 Denon case
passed again and its earlier evidence remains unresolved. Cloud loopback
only. Next is 040 — Integrated Pi Zero Denon/Roku Qualification.
