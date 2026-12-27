# 040 — Integrated Pi Zero Denon/Roku qualification

**Initial Cloud preparation only.** Base 13ff662 (PR #45). No deployment,
Pi run or live observations. Chapter 9 remains open.

## Design and limits

[Operator stages and regression](../probes/qualify_040.py) reuse 033's
mixed v5 fixture, 036's real loopback listeners and 039's gesture map.
The probe replaces starter recipes and endpoints before immutable preparation.
Only the rooms stage enables Den. The Sunroom binding uses Denon's volume
and mute fundamentals except in the Roku audio experiments. No endpoint
discovery or saved household configuration. Keep the terminal private.

Follow [031](031_DENON.md), [037](037_SYNTHETIC_CONTROLS.md),
[038](038_ROKU.md) and [039](039_GESTURES.md) for historical transfer.
No new subsystem or production changes. Configuration and queue evidence
for 033/034 lives in their probes and architecture decisions. All input
uses Controls, Dispatcher, Dumb Queue and the production router, adapters
and transports. A probe subclass records execution and HTTP boundaries.
No diagnostic polling task. During final drain only, inspect holds every
50 ms. Close dispatcher before router even on interruption.

* Denon has no automatic idle timeout. Verify persistence, then after
  draining and joining its reader explicitly retire the local idle stream
  via the adapter. Fresh demand must establish a new stream. Peer FIN,
  failed selector cleanup and uncertain writes remain synthetic in 036.
* The new local failure test drops the Home reply on loopback, permits
  independent AVR progress and issues a distinct Left after recovery.
  Retain 038/039 lost-down, release retry, abandonment and capacity tests.
  Do not manufacture these faults with equipment. The live cancel and
  shutdown cases use normal demand only.
* Keep Denon unpaced, Roku native braking fixed at 100 ms and the existing
  dormant adaptive options unchanged. Compare matched individual patterns
  after manual reset. No synthetic result selects a rotary policy.

## Reading evidence

Use [the runbook](040_RUNBOOK.md) for exact Bash commands, safety and
observations. JSON times are monotonic seconds within a run. Match input
and operation by action, room, order and step. Subtract input t from
execute.admitted, then admitted from execute.t. Recipe age includes its
configured wait. For promotion compare admitted with press t + 0.250
(approximate, includes input instrumentation). Compare result.t with
execute.t for application completion. A local extension may have no HTTP.
TCP written is local completion, connect identifies an attempt by start.
HTTP started through event t includes return overhead. Count attempts by
path and destination, check generation/reused and status. For keyup the
release tuple is key, attempt, due and scheduling lateness. Compare due
and completion with the released input or final detent separately.

Queue peak is lifetime outstanding. Oldest age samples include active
work and can miss between-event peaks. Summary seconds include shutdown
and drain sampling. CPU is process time over elapsed, RSS bytes from
Linux statm. Sampling and bounded in-memory events cost memory. Compare
mid-run descriptors, sockets, tasks and connection generations at similar
points. Completion does not guarantee every intended promotion occurred.
Inspect paths and record skipped or delayed actions.

## Cloud evidence

CPython 3.12.14, httpcore 1.0.9, h11 0.16.0, anyio 4.14.2,
certifi 2026.10.19, idna 3.18 and typing_extensions 4.16.0.
Loopback required socket permission. The combined command in the runbook
passed **274/274 in 171.910 s**. During development a separate Fidget
report smoke check found a KeyError reading CPU from a selection event.
Moved baseline sampling ahead of selection and added JSON round-trip
coverage. The combined run had already loaded the earlier probe.
Repeated the revised module with
`python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_040`,
**10/10 in 65.089 s**. Runs overlapped. Neither suite logged a failure,
Python warning, ResourceWarning or asyncio slow task. Existing tests and
deadlines unchanged.

Both 023 cancel_wait variants and Poll.test_decline_restore passed.
Preserve [023's peer synchronization finding](023_PI_QUALIFICATION_DENON_ASYNCIO.md)
and [037's unresolved 120 ms numeric MV miss](037_SYNTHETIC_CONTROLS.md).
A passing run cannot resolve the latter. If repeated, retain the original
failure and compare isolated and loaded timing, peer receipt and scheduling
before attributing it to platform, fixture or production.

Additional Cloud measurement using Integrated.trial("sustain"), run()
and write_report under IsolatedAsyncioTestCase, including in-process peers
and debug instrumentation. 45.306 s, 0.57% CPU, 60 HTTP attempts and
60 TCP results, one HTTP generation and one TCP connect, peak two,
oldest sampled 1.52 ms, zero outstanding. Six workload samples stayed at
12 descriptors, eight sockets and four tasks. RSS grew from 27,455,488
to 27,738,112 bytes across those samples. This short run with retained
events cannot establish long-term memory stability. Immediately after
router close counts were 9/5/2 versus 8/4/1 before. A separate mixed
trial reproduced that difference and returned to 8/4/1 after joining
the fixture peers. Check the Pi without in-process peers.

## Pending owner evidence

Record Pi revision, versions, command output and timing differences,
then Sunroom stages, paired volume results and finally both rooms.
Separate observed motion, mute reconciliation and physical stopping
from software timing. No material production defect established.
Physical encoder usability and Chapter 9 closeout remain deferred.
