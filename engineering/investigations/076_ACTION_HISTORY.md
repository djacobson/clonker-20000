# 076 — Connecting the Nervous System

[Architecture](../../docs/ARCHITECTURE.md#application-and-feedback) ·
[Decisions D36–D47](../decisions/APPLICATION_ARCHITECTURE.md#black-box-decisions) ·
[Catalog](../../clonker/system/diagnostic_catalog.py)

## What changed

* `main.py` identifies each published graph by activation sequence and
  revision. One weakly referenced application provider samples the current
  graph on demand. `controls/__init__.py` records selection, movement,
  release and deferral. `admin_web.py` identifies Test Remote requests and
  records early rejection without copying query data.
* `actions.py` numbers attempts across graph changes, including noops and
  rejected admissions. A frozen ticket preserves original room, action,
  graph and size. Promotion links to the tap. Operation carries the same
  ticket through policy, execution and cleanup. Existing object identity
  comparisons remain local scheduling details. `dumb_queue.py` exposes
  outstanding items for sampling and detaches pending work for bulk
  cancellation without changing active ownership.
* Dispatcher records results before feedback and cleanup. A separate
  terminal observer sees one summary per admitted ticket even on paths
  without step feedback. `device_router.py` records entry, LG delivery
  receipts and safe owner aliases, cleanup snapshots and the Denon case
  where a complete write survives a service interruption.
* `system/diagnostic_catalog.py` adds 20005–20025 for lifecycle and
  persistence, 20101–20110 for action and control events, 20111–20116
  for routing and pairing, 20117–20118 for storage and 20119–20122 for
  early gates, complete-write evidence and terminal observer failure.
  Earlier IDs retain their meanings. Richer events replace phase-only
  20004 in production. `system/diagnostics.py` derives dispatch age and
  lateness at render time. File workers in main and `system/storage.py`
  forward rare warnings to the loop. The CLI uses the existing bounded
  console. Embedded consumers using Python log handlers for application
  messages must now use catalog history or install the console.

## Synthetic Picture Cycle

Actual rendered history from [History.test_picture](../probes/test_action_history.py)
with relative milliseconds and event number prepended. The seven-step
starter recipe uses compressed 5 ms waits, controlled LG receipts and a
separately injected cleanup error. No sockets or equipment. Timings include
the cloud unittest loop and illustrate interpretation only.

```text
  0.000  20101  Request i=1 source=selected graph=1 revision=f8d70e1e room=room-1 action=ca-mx3kxdiq-64lfr0jg kind=CustomAction parent=None
  0.068  20102  Admission i=1 decision=queued depth=1 steps=7
  1.761  20103  Dispatch i=1 step=0 admitted_s=411.245924414 due_s=411.245905446 depth=1 device=device-1 adapter=lg-webos direction=None age_ms=1.733 late_ms=1.752
  1.920  20111  Router entry i=1 step=0
  2.069  20112  LG i=1 step=0 owner=1 stage=SSAP response generation=clonker-1 request=clonker-1-2 delivery=accepted cause=None
  2.086  20104  Result i=1 step=0 room=room-1 device=device-1 outcome=ACCEPTED cause=None scheduled_ms=5
  2.186  20107  Requeued i=1 step=1 due_s=411.252969277
  7.596  20103  Dispatch i=1 step=1 admitted_s=411.245924414 due_s=411.252969277 depth=1 device=device-1 adapter=lg-webos direction=None age_ms=7.568 late_ms=0.523
  7.706  20111  Router entry i=1 step=1
  7.826  20112  LG i=1 step=1 owner=1 stage=button send generation=clonker-1 request=None delivery=local cause=None
  7.841  20104  Result i=1 step=1 room=room-1 device=device-1 outcome=ACCEPTED cause=None scheduled_ms=5
  7.898  20107  Requeued i=1 step=2 due_s=411.258725094
 13.315  20103  Dispatch i=1 step=2 admitted_s=411.245924414 due_s=411.258725094 depth=1 device=device-1 adapter=lg-webos direction=None age_ms=13.287 late_ms=0.486
 13.425  20111  Router entry i=1 step=2
 13.505  20113  LG i=1 step=2 owner=1 stage=button send generation=clonker-1 request=None delivery=uncertain cause=TimeoutError
 13.522  20105  Interrupted i=1 step=2 room=room-1 device=device-1 outcome=UNCERTAIN cause=SessionError phase=execute
 13.531  20106  Cleanup failed i=1 step=2 cause=OSError
 13.579  20108  End i=1 reason=uncertain accepted=2 interrupted=2 outcome=UNCERTAIN unattempted=4 cleanup_failed=True depth=0
```

The first dispatch came 1.733 ms after admission. SSAP accepted step 0.
Step 1 completed a local pointer write. The two continuations dispatched
0.523 and 0.486 ms after their due times. The 13.287 ms age at step 2
includes both programmed waits. A button-send timeout left delivery
uncertain. The translated SessionError and subsequent cleanup OSError
explain different facts. Two steps were accepted, the third was interrupted
and positions 3–6 were never attempted. Queue depth reached zero. The
record establishes no visible TV result and supplies no basis for replay.

## Local validation

118 distinct tests passed across focused runs in CPython 3.12.14.
The first sandbox run could not bind loopback. Local fixtures ran with
loopback enabled. A migrated save-deadline assertion initially read the
capture before context exit. Moving the read after capture fixed the test.
No live networking qualification, deployment or equipment interaction.

```bash
python -m unittest engineering.probes.{test_action_history,test_diagnostics,qualify_033,qualify_034,qualify_035}
python -m unittest engineering.probes.qualify_046 \
  engineering.probes.qualify_037.Synthetic.test_full_and_global_cancel \
  engineering.probes.qualify_039.Gestures.test_{threshold_and_original_selection,resume_on_capacity} \
  engineering.probes.qualify_047.Saves.test_{identity_publications,boot_unavailable,startup_failure_identity,process_identity,failed_write_preserves_session,partial_preparation,failed_activation,primary_sync_failure_with_credentials,unsettled_save_deadline} \
  engineering.probes.qualify_049.Remote.test_{envelope,full_and_shutdown} \
  engineering.probes.test_lg_application.Application.test_feedback_and_unresolved_pair
```

The offline cases exercise accepted progression across room movement,
overflow, malformed requests, pre-entry and active cancellation, pending
removal, stop-after exclusion, failure then independent success, uncertainty,
cleanup after acceptance, redaction, broken recorder and observer.
Lifecycle coverage includes provider sampling through shutdown.

## Cost and limits

One ticket per admitted attempt and a few scalar progress fields per work
item. No poll events, periodic sampling, extra execution tasks, invocation
table, command serialization or recorder writes to disk. A successful
seven-step LG recipe uses 37 records in isolation (request, admission,
four per step, six continuations and terminal). Wrap can separate an old
request from its terminal record. Active progress remains available on
demand. The 4,096-record capacity and console budget remain provisional.

Dispatch lateness includes eligibility and scheduling delays. The trace
cannot isolate their causes or kernel send time. LG primary evidence begins
at the router boundary after any adapter-internal cleanup. Native transport
fingerprints, HTTP recovery, background hold and release work, Denon
aggregates and transport logging migration remain open. An LG cleanup
snapshot describes known role state when sampled. It can include earlier
work. No incident pinning, durable retention, download, physical trigger
or OLED driver. Defer Pi timing, coverage, CPU, memory and stalled-output
qualification to [the combined measurement plan](074_VISIBILITY.md#measure-before-acceptance).
