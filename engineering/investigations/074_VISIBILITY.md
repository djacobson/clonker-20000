# 074 — Visibility Without Interference

Static review of Linux `7678d24` and [Clonker 10000 `c908b67`](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/clonker).
Proposal for ChatGPT and owner review under [§5.1.11](../decisions/APPLICATION_ARCHITECTURE.md#5111--application-diagnostics-and-metrics).
Keep [073’s evidence requirements and qualification cases](073_BLACK_BOX.md).
Simplify the first implementation by making capture independent of console
verbosity and letting CONFIG request a report directly.

## What an engineer can see today

In a fresh foreground [SSH/tmux console](../../docs/DEVELOPMENT.md#persistent-application-console),
[main.py](../../clonker/main.py) calls `basicConfig(level=INFO)`. The root
StreamHandler writes synchronously to stderr as `LEVEL:logger:message`
without timestamps. No application print trace, file handler or history.
A second SSH shell sees none of this automatically. A preconfigured host
can change the defaults. CLI argument errors go separately to stderr.

`--log-level DEBUG` lowers only the main module and `clonker.device_router`
logger thresholds. Their records propagate to the handler (NOTSET) without
another root logger level check. Other inheriting loggers stay at INFO.
This does not enable asyncio debug or packet traces.

| Production calls under clonker/ | Default INFO and above | Additional DEBUG |
|---|---|---|
| main.py · Requests, run, _serve and helpers | INFO startup/publication/shutdown with boot, run, revision and activation, requested/actual mode, admin status and shutdown request. WARNING missing boot ID and save outcome/phase. ERROR configuration limits, preparation/save/storage, admin lifecycle, idle/retirement, late writer, shutdown and unhandled loop faults. | Controls feedback phase only |
| device_router.py · LG execution and retirement | WARNING nonaccepted LG result with room, destination, ticket address, step, stage, generation, request, delivery, result, cause and cleanup. ERROR failed retirement. | Accepted LG results with same fields and successful retirement detail |
| system/storage.py | WARNING rejected candidate or temporary cleanup failure | None |
| admin_web.py | ERROR unresolved LG pairing cleanup. Access logging off and private parser logger disabled. | None |
| net/websocket.py | WARNING unresolved or aborted close. Library connection logger disabled. | None |

These are application call sites. Dependencies can emit their own messages.
[Dance](../probes/dance.py) separately configures timestamped private logs,
router DEBUG, feedback, timings and printed summaries. The 053/054 monitors
and 072 visual results in [073](073_BLACK_BOX.md#existing-evidence-to-discriminate)
are qualification evidence. Starting main with DEBUG supplies none of those probes.

## Two representative reconstructions

These are source paths, not new runs. The Pico report joined a bounded
event tail with registered providers sampled at flush, including application
and transport statistics and specialized Failure Fingerprinter buckets.
A later snapshot may describe a different operation. See historical
`main.py`, `actions.py`, `controls/physical.py`, `devices/{lg_webos,denon}.py`
and [073’s history and tests](073_BLACK_BOX.md#what-the-pico-taught-us).

* **LG Picture Cycle, Quick Settings then DOWN.** Pico could show queue
  admission/depth, first attempt, result detail/elapsed, next step/wait,
  completion or failure and pending discards. LG providers added control
  and pointer activity, idle ages and TCP/TLS state. Native stage, errno,
  deadline and recovery could explain a failed second open even with zero
  pending discards. Linux can be silent on success at INFO. DEBUG can show
  each accepted routed LG operation. A warning may locate a failed send.
  Neither level joins selection, queue delay, planned wait, parent/pointer
  reuse, cleanup and skipped suffix. Preserve the accepted prefix and first
  unattempted step even if the failing step has uncertain delivery. A local
  pointer write cannot establish what appeared on the TV.
* **Denon volume, several up detents then down.** Pico mapped encoder
  steps to actions. Queue events showed direction and execution, physical
  counters summarized dispatch, and Denon supplied connects/reuses, sends,
  receive service and pacing state. Aggregate counters cannot attribute
  every detent. Linux has no physical encoder yet. Normalized Controls can
  show phases at DEBUG. Test Remote goes straight to Dispatcher and returns
  admission/depth to the browser. Neither level traces Denon writes.
  Count observed directions/reversals, admission/full, writes/partials,
  reconnects, reports and max send duration. Separate observed intervals
  from queue spacing. Keep unpaced operation and treat unsolicited CR
  reports as observations. Avoid a new gesture timeout or per-poll trace.

Reuse the [Linux source inventory](073_BLACK_BOX.md#linux-production-inventory).
Dumb Queue has peak, age and admission time. Dispatcher knows due time,
step, result, last failure and cleanup error. Main leaves its result
feedback unset and that hook precedes cleanup. TCP snapshots and operation
notes, HTTP possible-send and retirement evidence, LG receipts and WebSocket
failure/cleanup objects already hold detail lost in generic results.
Numeric transport notes alone do not emit Python logs.

## Minimum build, in order

1. **One event per fact.** Give components a small catalog-based emit call.
   Keep permanent numbers (including TCP 9001/9002 and HTTP 9101/9102),
   symbolic names, owner, severity, description, field units and rendering
   template in one searchable index. Test uniqueness and meaning stability.
   Convert overlapping log sites once. Keep unrelated library logs separate.
   Append sequence, monotonic time, ID and bounded immutable scalar fields
   to a process-owned `deque(maxlen=N)` across RUN, CONFIG and graph swaps.
   Count wraps and drops. No object graphs, formatting or policy in the ring.
2. **Optional live view.** Use standard logging levels, formatter and
   StreamHandler on a dedicated nonpropagating logger. For enabled events
   only, offer the same tuple to a bounded queue without waiting. A worker
   renders and logs it. Count console drops separately. Preserve the original
   event time. Keep lifecycle/warnings visible by default and detailed
   successes opt-in. A logger-first ring handler is possible but requires
   LogRecord construction for every retained event and a permissive logger
   threshold. Standard QueueHandler.prepare normally formats on the caller.
   Prefer the tuple first and measure before adding more machinery.
3. **Components explain outcomes.** Carry a run-local invocation number
   with the ticket from attempt to retirement, including source, captured
   room/action alias, revision and step/total. Record admission, due,
   dispatch, send/result and terminal progress including rejection, pending
   removal and cancellation. Derive queue wait and lateness at render time.
   Transport owners copy bounded primary evidence before cleanup or exception
   translation. Link later cleanup/recovery separately. Retain native
   structures independently. No retry or scheduling change.
4. **Combine on demand.** Register named snapshot functions for active
   progress, queue, controls, adapter counters, native faults and loop gaps.
   Copy bounded state on its owning loop, timestamp each sample and isolate
   provider errors. Include boot/run, build, clock anchor, reason, loss
   counts and ordered history in a capped text attachment. Label later
   samples explicitly. Render off-loop from immutable copies. Keep slow
   console output independent of report delivery.
5. **Preserve selectively.** On explicit unexpected failure, uncertain
   delivery or unexpected abandonment, pin the first incident’s tail and
   progress in a separate bounded RAM slot before wrap. Count repeats,
   keep manual capture separate and attach final disposition. Exclude routine
   shutdown and intentional noops. No central failure inference. RAM dies
   on restart. Retain 073’s rate-limited atomic private rotation as a second
   step for incidents that must survive restart, with one bounded writer
   and no routine SD stream.

## Access and decisions

Reuse [Visit.allowed/handle/route](../../clonker/admin_web.py) during an
active CONFIG visit. A same-origin POST can capture and return the current
attachment in one request. GET can download an existing manual or automatic
slot without changing it. Bound concurrent work, recheck the visit before
delivery, retain write deadlines and disable caching. Allowlist fields
before retention. Exclude credentials, payloads, raw errors, addresses,
URLs and private configuration. Peer subnet and Host checks plus Origin
(GET allows missing Origin) provide no user authentication or encryption.

For a trusted LAN accepting that exposure, drop 073’s proposed mandatory
physical unlock and code exchange. Otherwise require protected access before
enabling download. Keep physical activation per §5.1.11. The historical
2→3→2→3→2→3 sequence is an optional way to freeze evidence immediately
before browser access, without reload or delaying controls. SSH complements
this with tmux, mode signals, OS inspection and tunneling. Defer a new signal,
listener or service. A stalled loop can delay capture.

**Owner choices** include LAN trust and protection, physical trigger and
OLED feedback, default console coverage, catalog and export conventions,
Denon counters, retention horizon, burst reset and persistence limits,
and acceptable latency, CPU and memory deltas. These recommendations
supersede no approved decision.

## Measure before acceptance

On an authorized Pi later, replay identical timed synthetic reversals and
mixed recipes against controlled adapters. Compare repeated baseline,
ring plus counters, normal console, DEBUG with stalled reader, and concurrent
capture/download and fault bursts. Track input-to-admission and input-to-write
p50/p99/max, missing/reordered steps, dispatch minus due, send duration,
recipe elapsed less scheduled waits, loop gaps and CPU. Measure allocation
and RSS plateau, retained seconds, drops, snapshot pause versus N, worker
backlog and SD bytes. Include clock/sampler cost, queue contention and
worker GIL competition. Verify slow consumers and failed providers leave
outcomes unchanged. Use 073’s 20 ms p99 lateness and 100 ms gap flags for
investigation only. No overhead claim yet. Keep the owner acceptance gate
before integrated physical Picture Cycles and separate visual verification.
