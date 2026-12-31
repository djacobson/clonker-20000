# 098 — Nerves of Steel

Baseline verified at #101, `fe21c8ea3e4cfe3483c86be5a4fd214f8ea34a3c`.
[Production contract](../../docs/ARCHITECTURE.md#production-resilience) ·
[096 analysis](096_ANATOMY.md#persistent-acquisition-faults) ·
[Reproduction](../../docs/DEVELOPMENT.md#physical-application-regression)

## Application boundary review

097 stopped after request failure. It also counted only consecutive
exhaustions, so repeated invalidation followed by immediate reseeding could
avoid escalation forever. Physical now owns one retry history beyond the
life of each request, reads current graph membership on each open and
detaches the old reader before sleeping. Repeated loss while RUN is already
desired no longer generates redundant mode requests. Loss still cancels
physical ownership and clears targeting even before a new baseline.
Callback I/O and source-shaped exceptions at command and selection
boundaries propagate as application failures. A close error during
shutdown cannot restart acquisition. No adapter or execution changes.

## Automated evidence

CPython 3.12.14 on Linux, 200/200 passed in 31.821 s. Includes the 17 new
[098 cases](../probes/qualify_098.py), 17 [097 cases](../probes/qualify_097.py),
standalone decoding and grouped acquisition, Controls, lifecycle, saves,
administrative HTTP, Test Remote and the diagnostic catalog. The source
failure case in 097 now checks closed request and continuing supervisor.
Pipe events and controlled nanosecond input time drive the same reader.
Real asyncio cancellation, fd readiness, disposable files and loopback
peers exercise application ownership.

| Injection | Required and observed outcome |
|---|---|
| Diagonal, partial detent, single choice | No false lock. Actual Custom phase disagreement clears travel and locks Run through rejoin until a fresh wrap. |
| Pending and live buttons, long hold | No timeout. Remove pending work, release once. Both Volume directions admitted in order. Held probe backs off. |
| Volume pair disagreement | Rotation withheld, independent mute push works. |
| Ambiguous mismatch, gap on masked line, late guard edge | Global veto, no stale target, no held baseline press or replay. |
| Room or CONFIG disagreement | Visit revoked immediately, handshake history discarded. |
| Repeated immediate reseeds, drain pressure | Fourth loss in two seconds or sixteenth fourth-pass completion in one second escalates. |
| 1,025 queued notifications | Test coroutine regained service after 256, with 769 outstanding. Three 30 ms retry waits, release with one unread after four turns. |
| Open, grouped read, empty stream | Application stays alive, request replaced, fresh room guard. Previously admitted Up tap survives exactly once. |
| Retry budget | Simulated delays 0.25, 0.5, 1, 2, 5, 5, 5 seconds. Nine seconds healthy insufficient, ten resets to 0.25. |
| Save during quarantine and read failure | Interlock survives publication. Removed room stays ineligible on reopen. |
| Shutdown and callback failure | Cancellation during local guard and reopen waits closes ownership. Callback OSError produces application failure with zero source retries. |

Zero unsafe admissions or replay observed in these cases. The drain and
recurrence thresholds are initial engineering choices. The scheduler
observation is a work bound in this fixture, with no Pi latency claim.

## Pi-only proposal — separate authorization required

Keep selective v2 reconfiguration disabled. Software masking cannot unload
a shared FIFO. Even a single visible offender may be the only surviving
history after overflow. Neither the pipe nor a successful ioctl establishes
whether the installed kernel keeps monitoring unchanged selectors, queues
pre-change events or resets counters. No reconfiguration candidate or split
request ships. A continuing flood can keep all physical commands inhibited.

1. Use an isolated monitor on the target Pi, production service absent,
   with no dispatch, LAN administration or household traffic. Record kernel,
   gpiochip and libgpiod versions. Use a controlled, independently observed
   nonselector stimulus with known offset and a reproducible drain overrun.
   Do not evaluate rotary feel or change the installed encoder.
2. With admission closed, record grouped levels, per-line sequences and
   monotonic event timestamps. Trial `reconfigure_lines` on the same
   request with **all** offsets explicitly input, pull-up, active-low,
   monotonic, both edges except the proven nonselector group set to NONE.
   Keep both selectors and independent pushes enabled. Check actual line
   settings. Repeat on restoration with both edges everywhere.
3. Compare externally witnessed selector changes before, during and after
   each ioctl, including out-and-back changes. Measure stale queue depth,
   readiness, surviving Volume history and per-line continuity or reset.
   Drain with the existing cap. Discard all guard samples. Require fresh
   counters, agreement on unaffected levels, neutral buttons, zero travel
   and full room and CONFIG guards in both directions.
4. Reject on unknown attribution, ioctl failure, settings drift, unexplained
   reset, missing selector activity, starvation or ambiguous ordering.
   Release and reopen the complete request with capped backoff. Even a
   clean run requires review of kernel guarantees before enabling a path
   that could skip notifications. Escalate any need for split ownership to
   the owner. This proposal has not been performed.
