# 078 — Opening the Black Box

Based on merged 077 at `c58f28d`. See the [capture policy and loss
windows](../../docs/ARCHITECTURE.md#diagnostic-capture-and-retention)
and [operator instructions](../../docs/PLATFORM.md#diagnostic-downloads).
Please review the proposed burst, staging and write limits before Pi trials.

## Review map

* `system/diagnostics.py` adds explicit incident emission alongside ordinary
  catalog emission. `system/reports.py` freezes the current evidence, attaches
  a bounded follow-up, renders and rotates. `main.py` arms capture for one
  run and disarms at shutdown. Administrative startup, save, preparation,
  loop and cleanup faults can trigger. Diagnostic storage and download
  errors never recursively trigger or request shutdown.
* `net/tcp.py`, `net/http.py` and `net/websocket.py` notify at native failure
  and failed retirement, including aborted or unresolved WS cleanup.
  Normal WS closure, successful retirement and cancellation with known
  non-delivery or completion stay ordinary. `devices/denon_async.py`,
  `devices/lg_webos.py`, `devices/roku.py` and `device_router.py` cover
  command, reader, registration, release and retirement failures. Uncertain
  sends qualify even on cancellation.
* `actions.py` covers failed and uncertain operations before cleanup, cleanup
  failure and otherwise unexplained Custom Action cancellation. Intentional
  stops, exclusions, noops and routine shutdown do not initiate capture.
  Explicit notifications from multiple layers count as repeats. No severity
  scan, catalog change, physical gesture or OLED work.
* `admin_web.py` and `www/index.html` add an empty same-origin POST to
  `/api/diagnostics/capture` and GET suffixes `latest`, `1`, `2`, `3`
  under the same prefix. Existing peer, Host, Origin and active visit checks
  apply, including recheck after worker completion. No query, request body
  or content encoding. One download per visit through response completion,
  five seconds for report work and the existing five-second response bound.
  No-store text attachments use fixed filenames.

## Offline evidence

[Manual report](078-manual.txt) and [retained incident](078-incident.txt)
are rendered from the simulated seven-step LG fixture with synthetic run
and boot labels. The second send injects BrokenPipeError 32. Follow invocation
1 from one accepted step to uncertain delivery and five unattempted steps.
The fixture shortens follow-up to 50 ms. Linux measurements belong to the
cloud worker environment. Empty owner lists reflect the LG-only graph.

Initial CPython 3.12.14 run, 89/89 passed including 12 [capture tests](../probes/test_reports.py).

```sh
python -m unittest engineering.probes.{test_reports,test_diagnostics,test_action_history,test_fingerprints,qualify_033.Schema,qualify_033.Snapshot,qualify_034,qualify_035}
```

Checked a partial Denon send with distinct reset and close errors and
recovery, recorder wrap, suppression, independent manual capture, limits,
private rotation, interrupted replacement, stale staging, failed persistence,
bad provider and render failures, canary exclusion, CONFIG restrictions,
visit invalidation and cancellation while a worker stalls. A complete recipe
ran during the stall. Used mocked requests and transports plus temporary
files. The sandbox stalled even a minimal repeated asyncio thread handoff.
The suite passed outside that sandbox. No device, deployment, live networking,
browser, physical power-cut or Pi testing. Provider code remains trusted to
obey the short snapshot contract.

## Shutdown review

On 26afdfe, an injected indefinitely blocked archive read reached the
100 ms request timeout and returned from the main coroutine. A two-second
subprocess watchdog still had to terminate it (124). Cancelling the await
cannot stop an already running thread. `asyncio.run` shuts down its default
executor after the application deadline. The same reproduction exited
normally (0) with dedicated daemon jobs. Only diagnostic jobs changed.
The two admission gates stay occupied while their respective workers run.
A blocked worker can still prevent further work in its slot during that run.

The original follow-up sleep could outlive an orderly fatal exit.
Shutdown now wakes the existing writer and allows up to 500 ms of unused
deadline after required cleanup. No retry or rate-limit bypass. A failure
escaping the active application lifecycle now pins an incident before
shutdown. Startup without a graph and ordinary cancellation remain outside
this trigger. The [loss window](../../docs/ARCHITECTURE.md#diagnostic-capture-and-retention)
still includes abrupt death and interrupted staging.

Focused rerun on CPython 3.12.14 passed 46/46 including five new tests.

```sh
python -m unittest engineering.probes.{test_reports,test_diagnostics,test_action_history,test_fingerprints}
```

The fatal run preserved the primary and shutdown marker with a simulated
60-second follow-up and retained exit status 1. Checked exhausted time,
rate suppression and subprocess exit with retrieval and persistence both
blocked. Compared all six provider samples across two offline graphs,
including active progress, readiness, LG cleanup and sanitized HTTP errno.
No required field was omitted in these samples. Checked credential, address,
payload and exception canaries. Keep excluding sensitive facts at source.
No additional transport trials or deployment.

## Consolidated Pi plan for owner authorization

Follow [074](074_VISIBILITY.md#measure-before-acceptance). Use the same
Pi, pins, power and thermal conditions, input schedule, controlled adapters
and sample clocks. Warm up, then alternate at least three runs per condition.
Replay timed volume reversals and mixed recipes with waits. Compare a
pre-recorder baseline, ring and counters with console off, normal console,
DEBUG with a stalled reader, then normal output with repeated downloads,
a slow client and injected fault bursts. Keep one long run through multiple
ring wraps and archive rotations. Avoid repeating protocol or device trials.

Measure input to admission and write, dispatch lateness, send duration,
recipe elapsed minus programmed waits and loop gaps (p50/p99/max).
Check missing, duplicate and reordered steps, terminal outcomes, provider
coverage, retention seconds, truncation, drops, suppression and recovery.
Measure sampler cost, snapshot pause at empty and full ring, worker backlog,
CPU, RSS plateau, allocations, actual SD bytes and sync latency. Check zero
routine writes. Separate profiling runs to assess measurement overhead.
Investigate p99 lateness above 20 ms or gaps above 100 ms, including worker
GIL and queue contention. Present deltas and outliers for owner acceptance
before integrated physical Picture Cycles. Keep visual verification separate.
