# 073 — Anatomy of the Black Box

Chapter 13 · Static inventory for owner review · Linux `9616475` (PR #77)
and [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67).
[§5.1.11](../decisions/APPLICATION_ARCHITECTURE.md#5111--application-diagnostics-and-metrics)
sets the requirements. All implementation choices below remain proposals.

**The missing evidence is continuity.** Today a pointer failure can leave
a router warning and a last failed operation. Neither tells the owner which
push started the recipe, how long it waited, what already ran or what never
ran. Join the evidence already available at each boundary. Freeze the cause
where first known and record the final disposition separately.

## What the Pico taught us

Paths below start in [firmware/clonker](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/clonker).
History progressed from RAM history (`9e42433`) through remote retrieval
(`4e09634`) to native failure capture (`b8150cc`, `6fe23c5`) and preservation
of failed TLS statistics (`1249418`). A recent narrative answered “what led
up to this?” Native evidence answered “which operation failed?”

* **Capture and decoding.** [Diagnostic history §§2–6, 14–17](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/DIAGNOSTIC_ARCHITECTURE.md)
  reports GH23A v9 MemoryError with rolling formatted strings even with serial
  off. Three capture-off runs passed 540 Den cycles and 360 Roku commands
  combined. This implicated retention without proving fragmentation.
  `system/logger.py:event` defaults to INFO, recorder on, serial off.
  `system/diagnostic_catalog.py` groups permanent append-only IDs by owner,
  with module/subsystem/severity symbols, schemas and templates.
  `system/flight_recorder.py` bounds 64 slots, eight arguments and 160 text
  bytes per slot, counts rejected records and retains raw-message support.
  `system/diagnostic_renderer.py:render` uses captured UTC or relative time,
  with unknown-ID and formatting fallbacks. D3E sustained 1,024 events with
  stable post-GC heap after round two. D6 still failed in production.
* **Fingerprint.** `net/failure_diagnostics.py:capture` publishes per-transport
  sequence, initial failure or recovery, role/stage, exception identity,
  errno, heap and deadline timing before optional TLS calls/wants/polls,
  radio and socket evidence. Recovery outcome/time stays distinct. Later
  incidents can replace these buckets. Diagnostics must never mask the error.
  `../tests/system/test_failure_diagnostics.py` covers errno mapping and
  non-OS errors. `../tests/test_failure_diagnostics_integration.py` exercises
  wrap, upgrade, broken diagnostics, capture before retirement, independent
  close and recovery retention. See also `../tests/system/test_flight_recorder.py`
  for wrap/providers and `../tests/test_diagnostic_{storage,allocation}.py`
  for the allocation experiments.
* **Exact gesture.** `controls/selectors.py:init,poll` seeds the current
  position and reports only changes stable for 50 ms with one grounded
  contact. In `controls/physical.py` physical CONFIG ON is required on every
  poll. Losing it resets both recognizers. Move **2 → 3 → 2 → 3 → 2 → 3**.
  Starting on 2 does not count. A wrong change resets without reconsidering
  that event. More than ten monotonic seconds from the first change resets
  before evaluating the new change. Ordinary selection continues during
  entry. **1 → 2 → 1 → 2 → 1 → 2** toggles sleep separately.
  Completion logs acceptance, shows and polls REBOOTING!, sleeps one second,
  calls `flush_now("manual_reboot")`, warns on failure and proceeds to
  `supervisor.reload()` (alternate MCU reset). This triggers persistence.
  Recording was already active.
* **Retrieval.** `main.py` registers performance, memory, RUN exit, queue,
  physical, Roku, Denon, LG and native providers evaluated at flush.
  `flush_now` writes reason, boot ID, uptime, stats, diagnostics, rendered
  history and end marker to a temporary file, rotates three backups and
  publishes `/clonker/flight_recorder.txt`. Only deliberate reboot flushes.
  DEVICE permits writes, SERVICE fails safely. CONFIG `net/web.py` serves
  the saved attachment via `GET /api/flight-recorder` or `?backup=1` through
  `3` (400 invalid, 404 absent). See [Operating Modes](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/OPERATING_MODES.md).
  D5 verified a complete download. A delayed gesture risks overwriting the
  lead-up, and reload interrupts operation without guaranteeing recovery.

## Linux production inventory

Source paths relative to [clonker](../../clonker/). Partial means useful
local evidence exists but no continuous production record connects it.

| Boundary and source | Implemented | Missing or partial |
|---|---|---|
| Input · `main.py:Requests.control,_build`, `controls/__init__.py:Controls` | Normalized select, wrapped scroll, run_selected, press/release, promotion, local noop/full/admission feedback. Only admission supplies a ticket. Main logs phase at DEBUG. | GPIO, physical CONFIG provenance, encoder and OLED absent. No source, stable transition time or selection-to-push history. |
| Test Remote · `admin_web.py:Visit.action` | Explicit room directly to Dispatcher, returns admission/depth. | Bypasses Controls. Browser success cannot report completion. Capture requested and resolved action kind given Fundamental precedence ([DE-005](../DEFERRED_ENHANCEMENTS.md)). |
| Admission · `actions.py:submit,_dispatch`, `dumb_queue.py` | Captured room, object ticket, original monotonic admission, capacity including active, peak, oldest age, eligible take and tail requeue. | No durable invocation ID, delay breakdown, blocking reason or history. Original age spans all steps. |
| Execution · `actions.py:_run,_finish,_retire,exclude,cancel` | Zero-based step, accepted/failed/uncertain/cancelled, last failure and separate cleanup error. Accepted step sets due before cleanup. Successful continuation reuses ticket. | Main leaves Dispatcher feedback unset. Even wired, it precedes cleanup. stop_after, pending clear, cancellation before task entry or cleanup failure can end work without a failed step callback. No terminal recipe summary or suffix indication. |
| Router · `device_router.py:execute,_interrupted,_request,_execute_lg` | Complete Denon write or completed HTTP response retains its evidence across interruption. Partial write or possible send can mean uncertain. LG DEBUG/warning includes object address, step, stage, generation, request, delivery and cleanup. | Addresses recycle. LG sanitizes exception to type and receipt is transient. Copy safe details before translation. Generic Result loses transport detail. |
| TCP/Denon · `net/tcp.py:Diagnostic,Operation,Session.snapshot`, `devices/denon{,_async}.py` | 9001 operation and 9002 close notes, deadlines, bytes, calls, longest send, command eligibility and outcome. CR reports are unsolicited. | Latest state only. No cumulative gesture/transport view. |
| HTTP/Roku · `net/http.py:Operation`, `devices/roku.py` | 9101 failure, 9102 cancellation, phase, generation/reuse, possible send, validation/status, elapsed and later retirement. Roku manages hold, extension and release. | Link late cleanup and release debt to original gesture. Preserve [041](041_CANCELLATION.md) uncertainty and [042](042_CANCELLATION.md) correction. |
| LG · `devices/lg_webos.py:Transmission,_Session,Commands`, `net/websocket.py:Failure,Cleanup` | Registration, generation, correlated SSAP response, pointer preparation and local send, stage/kind/code and close evidence. Wire logging suppressed. | Need parent/child open, reuse, invalidation, idle loss, retirement and next recovery timeline. Router duration cannot isolate kernel send. `net/wake_on_lan.py:send` also provides no device confirmation. |
| Lifecycle · `main.py:Requests,_log_identity`, `admin_web.py:Visit` | Boot/run/revision/activation, mode, save, shutdown and loop errors, CONFIG visit gates. | No common catalog, ring, automatic incident storage, physical trigger, resource history or download route. |

## Existing evidence to discriminate

* [052](052_LG_WEBOS.md) and historical `docs/TCP_GREMLIN_INVESTIGATION.md`
  §§43, 45.9 distinguish FR124's 5.2 s stall and roughly ten-second TLS
  sends (including PONG and upgrades) sometimes returning full counts
  before timeout. GH22C discovery EINVAL 22 took ~1.6 ms inside budget and
  varied with stack size. GH23A D6 failed the second TLS wrap in 47 ms
  with 108064 bytes free after Quick Settings opened, before DOWN.
  No Uh-Oh appeared despite queue failure. Zero pending discards did
  not mean zero skipped steps. Symptoms could persist across reload.
  Neither common cause nor transfer of Pico stack tuning is established.
* **Probe only.** [dance.py](../probes/dance.py) installs feedback and
  times router execution. `qualify_053.py:ticker,resources` and
  `qualify_054.py:Monitor` supply absolute 20 ms scheduling, phase, CPU,
  schedstat, GC and sampling costs. [055](055_TRANSPORT_CLOSEOUT.md)
  recorded a Pi 105.47 ms gap. [071](071_APPLICATION.md) separately saw
  112.845 ms in cloud CONFIG Sunroom, 94.079 ms late, 0.939 ms thread CPU,
  zero measured run-queue and GC deltas, prior sample 0.537 ms. Both
  unexplained. [037](037_SYNTHETIC_CONTROLS.md) also records a standalone
  Denon 120 ms observation miss, clean repeats and a separate 102 ms
  asyncio warning. No demonstrated causal link.
* [072](072_DANCE.md#owner-qualification) recorded 60/60 accepted steps
  and separately ten visually verified cycles. Mixed maximum gap 51.620 ms
  over 2,118 s. Isolated cold Den overhead 965 ms remains unexplained.
  Private trends unavailable here. Preserve this acceptance within its
  exposure. Local LG pointer transmission, application completion and
  owner-observed TV behavior remain three separate facts.

## Proposed assignments and qualification

1. **Recorder and catalog.** One process-owned `collections.deque(maxlen=N)`
   across graph changes, always active in RUN and CONFIG. Append immutable
   scalar tuples on the loop with monotonic time, sequence, event ID and
   bounded fields. Count overwrites, drops and diagnostic errors. Size by
   measured peak events during a long recipe plus preceding traffic. Keep
   an active action summary so a wrap cannot erase its identity or progress.
   Index module-owned definitions from one readable catalog with symbol,
   severity, field units and plain description. Reserve existing 9001/2
   and 9101/2, tombstone retired numbers and allocate new IDs for changed
   meanings. Test uniqueness, compatibility against prior catalog, unknown
   rendering, wrap and byte bounds. Render only on demand. Python logging
   and journald suit lifecycle and rare summaries. MemoryHandler flushes
   LogRecords to a target and lacks recipe semantics. Skip packed Pico
   slots, per-event disk logs, a database and a tracing service unless
   measurements justify complexity.

2. **Action and failure evidence.** Carry a run-local increasing invocation
   number alongside the existing ticket from input attempt through retirement.
   Include source, selection, captured room/action aliases, graph revision,
   step/total, target alias and transport attempt/generation. Link holds,
   releases and background cleanup explicitly. Keep independent activity
   identifiable. Record noop, rejection and overflow without treating
   intentional Fidget Mode as failure.
   Timestamp input, admission, each ready/due boundary, dispatch, adapter
   entry, observable transport phases, result, cleanup and retirement.
   Show first queue delay, later dispatch minus due, blocking reason when
   known, configured waits actually scheduled, wall elapsed and elapsed less
   scheduled waits for completed runs. Cleanup can overlap waits. Report
   interrupted waits separately and never subtract an unexecuted suffix.
   Residual time includes scheduling and setup.

   At the first fault copy bounded stage, role, error class/errno/code,
   elapsed/budget, bytes or possible-send, request and delivery evidence
   before teardown. Freeze recent history by reference to immutable events
   plus a copy of active progress. Attach later outcome, cleanup and recovery
   by incident ID without replacing the primary. Preserve transport-native
   records even when collection fails. No replay, new retries, timing policy
   or queue-wide cancellation. Emit one terminal summary on every exit,
   including pending removal. Give accepted prefix, interrupted step and
   certainty, first unattempted step/count and reason. Distinguish an
   accepted final send with cleanup failure from skipped commands.
   Feed a short nonblocking OLED notice from this summary, e.g. “Den ·
   Picture stopped 3/7 · delivery unknown”. Use original room after selector
   movement ([DE-002](../DEFERRED_ENHANCEMENTS.md)). Never advise blind retry.

   Revisit [031](031_DENON.md) and historical `devices/denon.py:transport_snapshot`.
   Count detents, direction changes, admissions/rejections, intervals,
   writes, partials, reconnects, reports and close failures with last TCP
   snapshot and maximum send time. Keep physical intervals distinct from
   admission spacing. Show pacing samples only if enabled. Preserve unpaced
   default, mute history and Roku braking choices (DE-001/003/004).

3. **Shared capture and retention.** Use one bounded request path for
   automatic faults, gesture and optional SSH-triggered loop signal.
   Keep first incident per burst plus suppression counts and a separate
   latest manual RAM slot. Reserve automatic capacity under manual load.
   Capture failures, uncertainty and unexpected abandonment immediately.
   Classify planned shutdown separately. Record lightweight loop gap and
   lateness maxima with active phase, wall-clock anchor and observer cost.
   Compare cheap periodic CPU deltas with opt-in GC/scheduler detail.
   On demand add timestamped `resource.getrusage`, /proc status RSS/HWM,
   swap, thread/FD/task counts and loop TID schedstat where available.
   A later sample cannot reconstruct prior starvation. Mark unavailable
   fields and avoid synchronous proc scans on the control path.

   Freeze promptly, cap pending work and serialize rendering and filesystem
   work off-loop using immutable copies. Generate bounded plain text in RAM
   with schema/build, boot/run, reason, completeness and loss counters.
   Persist only rate-limited automatic incidents to a private fixed-size
   rotation outside configuration. Write mode 0600 same-directory temp,
   flush/fsync, replace one slot and sync directory. Ignore torn temps,
   validate length/version at startup. Keep previous good slot on error.
   Completed commits should survive restart/reboot subject to media guarantees.
   Sudden power loss or crash can lose in-flight, suppressed and RAM evidence.
   No continuous SD writes. Disk full, read-only media or a slow worker
   must leave control and RAM download usable.

4. **Live operator access.** Observe the historical sequence on physical
   events independently of configured room assignments. Preserve normal
   selection and captured work. Replace delay/reload with OLED capture
   status. Do not let software CONFIG synthesize physical presence.
   SSH can request the same manual snapshot via an audited unused signal
   using `loop.add_signal_handler` (USR1/2 already switch modes, INT/TERM
   stop). Register before use. A stalled loop can delay all these triggers.

   Reuse [Visit.allowed/handle/route](../../clonker/admin_web.py) only.
   Offer the familiar read-only `/api/flight-recorder` attachment and
   explicit bounded automatic slots, never arbitrary paths or capture on GET.
   Require active CONFIG, trusted peer network, Host/Origin checks and a
   short physical unlock for both types. Current GET permits absent Origin.
   A gesture alone cannot identify the browser. Propose an OLED one-time
   code exchanged by same-origin POST with attempt limits for a short
   visit-bound HttpOnly SameSite=Strict session. No secrets in URLs.
   Recheck visit before sending, revoke on exit, bound size/concurrency
   and slow writes, disable caching. Allowlist fields before storage.
   Exclude keys, payloads, URLs, private addresses, raw exceptions and
   configuration. Plain HTTP still exposes traffic to LAN observers.
   Restrict to trusted private LAN or require protected access such as an
   SSH tunnel for sensitive use. No RUN endpoint or additional listener.

5. **Consolidated readiness gate.** Add focused deterministic cases with
   each change, then one combined simulated regression using existing
   Dispatcher, router and [Dance fixtures](../probes/test_dance.py).
   Inject via test doubles only. Cover wrap during concurrent recipes,
   room change, saturation, wait cancellation, pairing exclusion, failed
   cleanup after acceptance, partial TCP, HTTP possible-send, late full
   send, EINVAL, second-open MemoryError, pointer loss and recovery.
   Assert exact order, uncertainty, suffix, independent work, OLED model,
   redaction and primary survival even with a failing provider. Exercise
   capture storms, manual/automatic races, failed writes, interrupted
   replacement, restart, stale or unauthorized visits and slow downloads.
   Verify no diagnostic side effects on commands, holds, cleanup or mode.

   With separate authorization compare matched simulated Pi workloads
   with collection off as a test control, normal, then capturing/downloading.
   Measure CPU, RSS plateau, descriptors/tasks after drain, input latency,
   timer p99 lateness, gaps, sample cost, bytes written and retained horizon.
   Review p99 above 20 ms or gaps above 100 ms using 055 as investigation
   thresholds. Verify real selector and display separately. Require owner
   acceptance of evidence and overhead before integrated GPIO/encoder
   Picture Cycles. Keep visual confirmation separate. No repeat of settled
   networking trials.

## Owner decisions before implementation

* Approve catalog allocation, text export and correlation fields, Denon
  aggregates, required history interval and acceptable CPU/latency/RAM costs.
* Choose automatic triggers including cancellations, gap-only alerts and
  overflow, burst window, durable slot/byte/write limits and acceptable
  loss window. Is manual persistence ever required?
* Confirm gesture reuse, normal room changes during entry, OLED priority
  and duration, and whether engineering signal activation is worthwhile.
* Confirm the LAN trust boundary, unlock/session policy and whether
  encrypted retrieval is required. Physical controls and display availability,
  Pi overhead and achievable persistence latency remain unverified.

Static source and prior reports only. No implementation, equipment access,
deployment or qualification run in 073.
