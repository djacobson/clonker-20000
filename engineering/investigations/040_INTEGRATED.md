# 040 — Integrated Pi Zero Denon/Roku qualification

**Chapter 9 closed.** See [owner qualification](#owner-qualification) for the
combined Pi results. Initial Cloud preparation used 13ff662 (PR #45).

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
release tuple is key, attempt number, eligibility time (due) and scheduling
lateness. Due plus lateness estimates maintenance entry. HTTP started
and HTTP t bracket the attempt including return overhead. Retry due times
belong to individual attempts.

Use t on input/control=release for the normalized edge, even on an error
path. Controls emits released feedback afterward in the selected room.
Use the original keydown destination to match keyup across room changes.
Short presses have no native release. Global cancellation or dispatcher
close can make an up eligible before the edge clears the input latch.
For rotary demand compare the final detent with release eligibility.
None of these timestamps establishes physical stopping time.

The dispatcher can record last_cleanup_error after result feedback.
The summary preserves the accepted result in events and identifies the
last cleanup failure by room, action, step and exception class in
failures.cleanup. Dispatcher and router shutdown exceptions have separate
entries. Abandoned keys are grouped by room. Any such failure makes
completed false, including when the queue is empty.

Queue peak is lifetime outstanding. Oldest age samples include active
work and can miss between-event peaks. Summary seconds include shutdown
and drain sampling. CPU is process time over elapsed, RSS bytes from
Linux statm. Sampling and bounded in-memory events cost memory. Compare
mid-run descriptors, sockets, tasks and connection generations at similar
points. Completion does not guarantee every intended promotion occurred.
Inspect paths and record skipped or delayed actions.

## Initial Cloud evidence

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

## PR #46 review follow-up

Kept all 25 owner stages and the existing safety gates. A dedicated
release helper records the edge without consulting command health.
Exception unwinding releases any remaining pressed input. Normal shutdown
still exercises dispatcher cancellation while Left is held, then clears
the latch before router shutdown. No production change.

The new tests drop a tap reply, inject cleanup failure after accepted
promotion and after the last ordinary command, and reject all three
defensive ups on loopback. The accepted promotion still receives its up.
The failed cleanup remains distinct from both accepted results. Repeated
rejections surface the abandoned key and router exception. Existing gesture,
room, overlap and cancellation tests also check release evidence.

Fidget exercises every ordinary activation, two passes over the six
press-first controls and local selection in both directions. Check while
pressed, after release and after yielding. No gesture or promotion timer,
queue admission, adapter work, managed hold, peer connection or failure
was observed.

Final Cloud commands (non-interactive loopback only, no confirmation):

```bash
python -B -W error::ResourceWarning -m unittest -v engineering.probes.qualify_040
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v qualify_010 qualify_011 qualify_014 qualify_015 qualify_022 qualify_023 qualify_025 qualify_028 qualify_030 qualify_031 qualify_033 qualify_034 qualify_035 qualify_036 qualify_037 qualify_038 qualify_039 qualify_040
```

Both ran on the same final probe, with overlapping execution. Focused
**15/15 in 69.386 s** and combined **279/279 in 176.082 s**. Both exited
zero with no failures, errors, warnings, ResourceWarnings or asyncio
slow-task diagnostics. EVENT and POLL cancel_wait and POLL decline_restore
passed. The earlier intermittent Denon evidence remains unresolved.
These Cloud runs involved no Pi deployment or equipment contact.

## Owner qualification

David completed all **25 distinct stages** with synthetic inputs and actual
Den and Sunroom equipment. The Raspberry Pi Zero 2 W ran Python 3.13.5 on
Linux 6.18.65+rpt-rpi-v8 (aarch64), glibc 2.41. David supplied these results.
The private archive at `~/clonker-20000/qualification/` is outside the Git
working tree. Its 27 JSON reports and both logs were unavailable for
independent inspection in Cloud.

| Pi regression | Log | Passed | Seconds |
|---|---|---:|---:|
| Initial (`53d8f9b`) | `040-regression-9503.log` | 279/279 | 240.292 |
| Final after 041 and 042 (`fa6de6e`) | `042-regression-5j4AYA.log` | 297/297 | 242.465 |

Final exit status was zero, with no ResourceWarnings or tracebacks.
The previously intermittent Denon cancellation and decline-restore cases
passed. One roughly 101 ms asyncio slow-task diagnostic during owner
shutdown did not block qualification.

The first 21 stages stood after the narrow HTTP correction. At final
application revision `fa6de6e`, regression and the revised event-driven
cancel and shutdown stages passed, followed by sustain and both rooms.
The original failed `040-cancel-9891.json` remains separate. Cancellation
intersected a fresh Right keypress. HTTP 200 alone left completion unknown.
[041](041_CANCELLATION.md) could reproduce that signature at different
boundaries. [042](042_CANCELLATION.md) preserves acceptance of a validated,
timely complete 2xx through later cancellation or cleanup. Possible sends
interrupted without sufficient evidence remain uncertain. No uncertain
ordinary command is automatically replayed.

### Aggregate workload

The 26 successes include one extra discrete-volume trial and exclude the
failed cancellation. Of 213 results, 74 were TCP and all 139 HTTP attempts
were ACCEPTED. HTTP reused a connection 115 times (82.7%).

| Interval (ms) | Samples | Minimum | Median | Maximum |
|---|---:|---:|---:|---:|
| Fresh HTTP exchange | 24 | 46.33 | 92.66 | 101.78 |
| Reused HTTP exchange | 115 | 8.51 | 39.53 | 84.68 |
| TCP connection to first observed write | 7 | 4.05 | 7.62 | 46.63 |
| Adapter release due to exchange start | 20 | 0.18 | 0.54 | 2.68 |

Observed median HTTP latency was about 57.3% lower with reuse. Workload
and equipment varied, so this comparison is descriptive only. An initial
TCP calculation counted persistent connection age on successive writes.
The correction selects only the first observed write for each distinct
connection timestamp within each report. Reused command latency cannot
be inferred. Release delay measures scheduling only, ending when the
exchange starts. Neither interval measures physical response.

| Peak outstanding entries | 0 | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| Successful reports | 1 | 17 | 5 | 2 | 1 |

Of 26 reports, 23 (88.5%) peaked at two or fewer entries. Maximum occupancy
was four of 128. All 26 returned to their starting file descriptor, socket
and asyncio task counts. This supports orderly retirement over these runs.
Long-term leak behavior remains unproven.

### Mixed equipment

| Report | Seconds | HTTP exchanges | TCP results | Peak outstanding | Maximum sampled oldest age |
|---|---:|---:|---:|---:|---:|
| `040-sustain-10070.json` | 47.8102 | 60 | 60 | 2 | 2.62 ms |
| `040-rooms-10075.json` | 0.5109 | 4 | 2 | 3 | 2.6 ms |

Sustain averaged 1.68% process CPU and finished without reported failures
or outstanding work. Pacing left maximum throughput untested.

In rooms, an intentional 450 ms interval established the Sunroom Roku
Right hold. After selection changed to Den, the dispatcher progressed
Sunroom and Den Denon volume down and Den Roku Home independently.
Sunroom Roku maintenance released Right at its original destination.
These four exchanges overlapped within about 49 ms.

The Sunroom fresh Right keypress took 96.85 ms. Reused keydown and keyup
took 9.68 and 15.63 ms respectively, with 2.68 ms release scheduling delay.
Den's fresh Roku Home took 46.33 ms. All recorded outcomes were accepted.
Execution was too fast for David to distinguish every physical action.

### Volume observations

David found default unpaced Denon volume fast and smooth. Successful
recognized adjustment reset simulated mute history to unmuted on live
equipment. Retain adaptive pacing as a dormant reference.

| Original Roku trial | Native completion (ms) | Discrete completion (ms) |
|---|---:|---:|
| Single | 228.8 | 104.1 |
| Slow | 874.0 | 750.0 |
| Fast | 335.9 | 255.0 |
| Reversal | 340.6 | 213.7 |

Across these four pairs alone, discrete finished sooner each time with
13 HTTP exchanges versus 16 native. Completion duration differs from initial response latency. It includes managed release
for native holds. Both single
detents produced an observed 0.5 dB decrease. Exact movement was not
measured throughout. Discrete operation looks promising for simplicity.
[Physical encoder evaluation](../DEFERRED_ENHANCEMENTS.md#de-004--roku-volume-selection)
remains necessary before selection.
