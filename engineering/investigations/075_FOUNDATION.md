# 075 — Building the Black Box

[§5.1.11](../decisions/APPLICATION_ARCHITECTURE.md#black-box-decisions)
records the owner-confirmed D36–D47 mapping.

## Implementation

* [diagnostic_catalog.py](../../clonker/system/diagnostic_catalog.py)
  is the entry point. Descriptive templates double as plain descriptions.
  The first application IDs start at 20001. Transport numbers describe
  existing native notes without adding transport emissions.
* [diagnostics.py](../../clonker/system/diagnostics.py) owns one loop-written
  deque. Sequence counts successful appends. Snapshots copy references.
  Reject whole events on unknown definition, wrong arity, unsafe type,
  more than eight fields, integers exceeding 64 magnitude bits or text
  exceeding 128 UTF-8 bytes per field. Invalid Unicode also counts as
  rejected. Field names document positional meaning. Owners must supply
  safe values. Bounds alone cannot redact sensitive data.
* The CLI worker receives the same records through a 256-entry queue.
  Full queues discard new console copies and increment `dropped`.
  Output failures increment `errors`. The worker displays
  original monotonic time, independent of worker scheduling. Shutdown
  allows 250 ms for drain. Pending lines may be lost. A blocked shared
  stderr can still stall unrelated legacy logging or interpreter shutdown.
* [main.py](../../clonker/main.py) converts only requested and actual mode,
  shutdown request and control phase. The CLI owns the console. Embedded
  callers get RAM capture alone unless they install a console. Existing
  identity, save, router and other logs remain on their original paths.
* Register short process-lifetime functions with `providers.register(name,
  snapshot)`. Iterating `providers.sample()` yields name, monotonic ns,
  value and error class name. Resolve current graph state at sample time
  to avoid retaining retired graphs. No automatic sampling or report yet.

## Local evidence

CPython 3.12.14 cloud, 11/11 passed with the following command. The two
existing application tests use local loopback fixtures and subprocesses.

```sh
python -m unittest engineering.probes.test_diagnostics \
  engineering.probes.qualify_046.Lifecycle.test_signals \
  engineering.probes.qualify_047.Saves.test_process_identity
```

[Focused cases](../probes/test_diagnostics.py) cover catalog compatibility,
wrap and immutable snapshots, bounds, clock failure, rendering fallbacks,
filtering and timestamp, stalled and broken output, provider isolation
and mode transitions across two simulated graph publications.

Cloud sizing observation only. After 8,192 emits into a fresh ring with
one shared string argument (mode run or control press), tracemalloc reported
724,384–820,048 current traced bytes with tracing started after construction.
With tracing stopped, three timeit batches of 100,000 calls per case using
`lambda: d.emit(event, *args)` took 0.112–0.126 s per batch. Console off.
These figures exclude unique strings, realistic traffic, queue contention,
worker GIL costs and snapshot pauses. They establish neither Pi overhead
nor retained seconds. Keep both capacities provisional.

## Review follow-up on console shutdown

A local CPython 3.12 child with a full, unread stderr pipe returned from
the 250 ms join but failed to exit within three seconds. A traceback
showed the worker in StreamHandler.emit and the main thread waiting in
logging.shutdown for the same handler lock. Daemon status alone cannot
prevent this wait.

The CLI worker now uses standard logging levels and writes each UTF-8
line directly to file descriptor 2. This avoids both handler and buffered
stderr locks without changing descriptor flags or global logging. A short
write counts as an error. Blocked output may be lost at exit. This applies
only to migrated events. Existing synchronous logging can still block the
application or shutdown when stderr stalls.

The focused suite now includes a full-pipe subprocess regression that
checks the worker remains alive after the join and the interpreter exits
successfully while the pipe stays full. Run with
`python -m unittest engineering.probes.test_diagnostics`.
The two original application regressions above were not repeated for review.

## Remaining work

Add invocation and terminal evidence, transport-owned fingerprints,
Denon aggregates, provider coverage and loop observations. Then address
incident pinning, safe CONFIG retrieval, physical activation and selective
persistence. Use [074's measurement plan](074_VISIBILITY.md#measure-before-acceptance)
once instrumentation is representative. No networking requalification,
equipment access, deployment or changes to command behavior in this work.
