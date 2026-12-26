# 036 — Device Router

Compared Linux c5a993f with [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/clonker).
Original paths below start there. No new equipment decision required.

## Transfer and disposition

- Restore devices/device_types.py in selector order. device_config.py,
  net/web.py and www/index.html use capabilities, extra attributes,
  suggested ports and pairing independently of runtime support. Preserve
  disabled entries outside v5 validation. net/http_transport.py uses 80
  for a bare address even though the editor suggests 8080 for Denon.
  A main slot is a room-local target, not a type or fixed role. actions.py
  and device_config.json assign Fundamentals (including toggle branches)
  by target. Each Custom Action step has its own target and wait.
  /docs/DEVELOPMENT_HISTORY.md proposed stable Custom Device identities
  beyond three slots. Defer that expansion.
- Retain devices/device_adapters.py resolve (the coordinator lives under
  devices), devices/denon.py TCP_COMMANDS and both Fundamental and recipe
  GET recognition. The old ../tests/system/test_typed_adapters.py
  “Denon custom volume remains HTTP” expectation conflicts with final
  source and [owner evidence](003_DEVICE_PROTOCOLS.md#denon-avr).
  Follow [031](031_DENON.md) for all eight exact translations, discrete
  writes and optional pacing. No power translation or diagnostic passthrough.
  Preserve literal empty-body GET/POST elsewhere for supported routes.
  Keep net/wake_on_lan.py packet and independent destination. Retire
  socketpool, radio checks and cooperative connect polling.
- Replace actions.py type barriers and global clear on ordinary errors
  with [035](035_ACTION_DISPATCHER.md) group ordering and selective
  cancellation. Preserve the original owner across room changes. Follow
  [019](019_HTTP_CONNECTION_OWNERSHIP.md) and [026](026_PI_HTTP.md)
  for endpoint reuse, bounded complete replies and retirement. Never
  replay after possible transmission. Direct MUOFF and indirect CEC
  observations in 031 and [030](030_ROKU_POST.md) justify DE-001 only
  on acceptance, without physical-state inference.
- Defer Roku HTTP as a unit pending [029](029_ROKU_TRANSFER.md).
  devices/roku.py and ../tests/system/test_roku_keyup_retry.py require
  owner-aware taps, native holds, release recovery and empty-queue
  maintenance. Preserve literal recipe semantics and native VolumeMute
  then. Defer devices/lg_webos.py and lg_webos_pairing.py registration,
  asynchronous rejection and separate pointer lifetime. Repeat
  test_lg_dispatcher_lifecycle and test_lg_failure_recovery with WS/WSS.
  Historical TLS stalls do not establish a Linux cause.

## Linux decisions

- Keep a strong snapshot reference and a small table keyed by command
  identity. A frozen Command contains unhashable mappings. This avoids
  hashing nested data, rebuilding commands or depending on slot order.
  Prepare both toggle alternatives, HTTP target bytes, native translation,
  policy and owner references once. Normalize padded v5 IPv4 octets as
  decimal. Keep transport safety checks in the public APIs.
- Fixed v5 slots bound owners. One single-destination Denon per IP avoids
  switching a live session or serializing unrelated receivers. Separate
  HTTP endpoints share its conflict group when declared for that receiver.
  Identical endpoints share one persistent HTTP Session even through a
  Generic HTTP alias. Independent generic ports can progress separately.
  No inferred association across IPs, CEC chains or MACs.
- The new Denon asyncio driver cancels and joins idle receive observation
  before taking command ownership. Preserve admission time for experimental
  pacing. Default EVENT, no pacing, one second for connect through write.
  No changes to Denon, TCP, readiness, queue or dispatcher internals.
  Treat selector cleanup failure as unresolved until external recovery.
- The only HTTP transport change is an optional successful-retirement
  notification. An idle timer or a late close can finish without any queue
  activity. Rechecking recovery_required on wake avoids polling and keeps
  a failed close fenced. Complete 2xx remains accepted even during cleanup
  cancellation. Preserve separate cleanup errors. See the
  [lifecycle](../../docs/ARCHITECTURE.md#device-router).
- No Linux wake sender existed. Use one nonblocking UDP send and fail
  immediately on backpressure. No background retry or persistent owner.

## Qualification

[036 probes](../probes/qualify_036.py) run on cloud Linux with ephemeral
loopback peers. Registry tests pin editor order and both starter revisions.
Wire assertions cover literal HTTP, exact and unmatched Denon paths,
toggle and delayed recipe routing, DE-001, reuse, idle reports, reconnection,
aliases, independent receivers, cancellation, negative responses, loss,
UDP power and recipe packets, shutdown, no-ops and deferred adapters.
Fault injection supplies TCP byte counts, an eligibility delay and two
slow HTTP closes. These check history, no replay, retained acceptance,
secondary errors and wake after queue retirement. The combined suite
retains both 023 cancellation modes.

No physical equipment, delivery over LAN broadcast, actual wake, sustained
mixed loads, control feel, pairing, release lifecycle or activation tested.
No owner decision blocks this scope.

```sh
python -B -m unittest -v engineering.probes.qualify_036
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v qualify_010 qualify_011 qualify_014 qualify_015 qualify_022 qualify_023 qualify_025 qualify_028 qualify_030 qualify_031 qualify_033 qualify_034 qualify_035 qualify_036
```

Cloud Python 3.12.14 with loopback permission. Focused **15/15 passed
in 1.044 s**, combined **184/184 passed in 90.535 s**. No warnings,
ResourceWarnings, failures or errors in either final run. During development
11/11 passed in 0.981 s, then 11/13 passed in 0.998 s with two KeyErrors
in new fault probes after receiver indexing changed from host to group.
Corrected both injection lookups. No earlier suite or assertion weakened.

## PR #42 review

**Demonstrated defect.** The router mapped every interrupted Denon write
with positive byte progress to UNCERTAIN. Injecting OSError immediately
after a real MVUP write reproduced this and left the next mute at MUOFF.
The new test failed before the fix (one test, two subtest failures in
0.029 s, the second from that stale history). Reproduce with
`python -B -m unittest -v engineering.probes.qualify_036.Routing.test_completed_write_survives_service_error_and_cancellation`.

Inspect the retained TCP write before classifying interruption. As in
[014](../probes/qualify_014.py) test_uncertain, the outer command can
fail after the write is complete. That write satisfies local acceptance
and DE-001 even through cancellation. Bytes alone do not prove successful
completion under the transport deadline (010 test_late_full_send).
No write or zero progress allows cancellation or ordinary failure.
A prefix is uncertain. Never replay. No transport or adapter edits.

**HTTP policy review.** Retain sequential persistence for Generic HTTP
and unmatched Denon. Historical devices/device_adapters.py execute used
net/http_transport.py send (one-shot) for ordinary generic requests.
Roku used separate persistent ownership. [028](028_ROKU_HTTP.md) and
[030](030_ROKU_POST.md) establish Roku evidence only. Linux uses a
single bounded Session per HTTP endpoint and consumes the full framed
response. A compliant peer can decline reuse. The new loopback tests
show fresh connections after Connection: close, EOF delimitation and
one-second idle expiry, uncertainty after truncation, then reuse for
healthy replies. [025](../probes/qualify_025.py) also covers stale FIN,
framing errors and surplus replies. One-shot would isolate later requests
from buffered surplus but costs setup every time and cannot authenticate
the current response. Assume conforming HTTP/1.1 equipment. Unexpected
disconnects can race stale checks. No retry, JSON change or claim of
arbitrary equipment compatibility.

**Lifecycle review.** No duplicate reader or ownership escape reproduced.
The dispatcher serializes by receiver. Receiver cancels and joins idle
observation before start. Cancellation during that join leaves the old
reader done before cleanup restarts observation. Injected selector
removal failure (after real removal for test isolation) keeps the whole
receiver group fenced across queue retirement while another IP proceeds.
This requires external recovery. Ordinary idle FIN permits reconnection
on fresh demand. New tests also cover connect interruption, simulated
partial cancellation, post-write errors, secondary cleanup failure and
dispatcher then router shutdown. Existing pacing, idle report and failure
recovery tests remain intact. See the [candidate reference pattern](../../docs/ARCHITECTURE.md#candidate-pattern-for-asynchronous-adapters).

**Review qualification.** Repeated both exact commands under Qualification
above. Focused **22/22 passed in 2.192 s**. Combined **191/191 passed in
91.407 s**, including 023 EVENT and POLL cancellation. No warnings,
ResourceWarnings, failures or errors in either final run. Cloud loopback
and targeted injection only. No live equipment tests.
