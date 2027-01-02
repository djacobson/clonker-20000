# Chapter 21 · Assignment 120 — Let TCP Be TCP

**Follow-up.** Investigation merged. [Assignment 122](../assignments/122_RELIABLE.md)
supersedes the original pause and deployment instructions. Qualification
and acceptance remain open. The record below describes the investigation
at the time. Use commit 70a88f1 for the original diagnostic assertions.

**Paused pending safety qualification.** During a controlled connection handoff,
the peer received a complete POST even though Session reported cancellation
with **unsent** delivery. Both connect budgets exhibited this discrepancy.
No runtime change, dependency update, merge or deployment in this review.

## Original decision request

Owner approved #129 as an investigation record and authorized
[121](../investigations/121_HTTP_CANCELLATION.md) to answer this question.
The allowance remains pending.

Can the application rely on an unsent result when cancellation races with
stream handoff? Review whether to authorize a separate investigation before
resuming the Roku change. In particular, determine whether the writer can
reach send after retirement starts, where cancellation is consumed, and
how to guarantee that the delivery evidence remains true. A caller relying
on unsent could issue a second command after the first reached equipment.
This experiment did not demonstrate automatic replay.

## Baseline

Main at investigation start was c61d501 (#128). Only engineering files
differed from production. [119](../investigations/119_HTTP_RESILIENCE.md)
preserves the original Capture 18 transcription, ownership analysis and
read-only inspection procedure. The two household connect timeouts remain
unexplained. No evidence connects them to this cancellation race.

Owner's Jan 2, 2027 Termius output, with the service left running:

- Application revision file `574444dc77c257de88f4890bfc9b2a158121890c`,
  household `287adc27`. Both match expectations.
- Debian 13 Trixie, Linux 6.18.65+rpt-rpi-v8, Python 3.13.5.
  tcp_syn_retries 6, tcp_syn_linear_timeouts 4.
- Service venv httpcore 1.0.9, h11 0.16.0, AnyIO 4.14.2,
  certifi 2026.10.19, idna 3.18. typing_extensions and sniffio absent.
- clonker.service active/running, result success, zero restarts, PID 614,
  started 08:09:38 CST. Working directory /opt/clonker/app,
  unit /etc/systemd/system/clonker.service.

This verifies disk metadata and sampled service state. Loaded modules,
Pi handoff behavior and physical delivery were not measured.

## Approved policy awaiting qualification

At [Roku Session construction](../../clonker/devices/roku.py), select
Limits(connect=1.5) instead of the 0.5 s default. The
[router](../../clonker/device_router.py) shares that owner with aliases
at the same endpoint. Preserve independent generic defaults, 2 s absolute
exchange deadline, 500 ms reads, writes and cleanup observation, zero
native retries, 1 s idle retention, ownership, cancellation, diagnostics,
delivery classifications and hold/release policy.

David accepts up to about one extra second waiting on an unavailable
endpoint to give Linux time for a first SYN retransmission. At the new
limit roughly 0.5 s remains for the exchange, possibly less. Queue waiting
can precede the deadline and cleanup can outlast it. Key releases may be
delayed and successive user taps may accumulate.

## Cloud evidence

Linux 6.18.64, CPython 3.12.14, AnyIO 4.14.2, httpcore 1.0.9.
Run from repository root with pinned dependencies on isolated Linux loopback.

```sh
python -B -m engineering.probes.http_119
python -B -m engineering.probes.qualify_025
python -B -m unittest engineering.probes.qualify_038.Integration
python -B -u -Walways::ResourceWarning -m engineering.probes.http_120
```

[119 probe](../probes/http_119.py) rerun with its own filled listen queue.
No network settings changed. Times are seconds from operation start.

|Case|Elapsed|Result|POST heads|
|---|---:|---|---:|
|0.5 s|0.517|ConnectTimeout, unsent|0|
|1.5 s|1.017|200, one open|1|
|Bare socket|1.003|TCP_INFO total_retrans 1|0|
|119 retry control|0.504|200|1|
|119 lost response with retry|0.507|RemoteProtocolError, uncertain|1|
|119 outer deadline with retry|2.003|TimeoutError, unsent|0|
|Pending cancellation at 0.1 s, default|0.102|CancelledError, unsent|0|

Each case had zero net descriptor change. Only the bare socket measured
retransmission directly. The three retry controls belong to 119 alone.
HTTP 025 passed 15/15, descriptors 8 → 8, reported median/max 2.124/6.678 ms.
Roku 038 Integration passed 28/28 in 6.444 s. Both suites ran against
unchanged production code. Initial sandbox binding failures were resolved
by running with loopback access.

### Handoff reproducer

[120 probe](../probes/http_120.py) uses the real asyncio backend and a
numeric loopback endpoint. Its temporary wrapper calls caller.cancel()
immediately after the backend opens the stream, before returning it to
AnyIO. The caller awaits Session.request while a separate writer performs
the exchange. The fixture reads from the peer after Session.aclose().
One sample per budget, with cyclic GC disabled until after measurement.

|Connect|Session.failure suffix|Cleanup at caller return|Peer read|
|---|---|---|---|
|0.5 s|connect_tcp, CancelledError, unsent|pending|complete POST /test HTTP/1.1|
|1.5 s|connect_tcp, CancelledError, unsent|pending|complete POST /test HTTP/1.1|

Both reads included Host, Accept-Encoding identity, Content-Length 0 and
the terminating blank line. Both samples showed zero extra live tasks
and zero descriptor delta after 50 ms, still zero descriptor delta after
collection. No ResourceWarning observed. A single read cannot establish
EOF or exclude later bytes. These samples do not establish leak freedom,
race frequency, precise wire timing relative to caller return, or a send
past the absolute deadline. Inspect printed output, as this diagnostic
does not fail on the reproduced discrepancy.

[Session.request](../../clonker/net/http.py) snapshots possible_send and
emits delivery evidence before calling _retire to cancel the writer.
Review that ordering alongside AnyIO cancellation scopes. The observed
POST contradicts the snapshot. Attribution to AnyIO alone is unproven.
[Issue #1364](https://github.com/agronholm/anyio/issues/1364) concerns
stream ownership on exceptional exit. This run does not establish that
leak. Keep dependency fixes and upgrades, retries and attribution,
retention experiments, GPIO effects and Runtime Reset separate.

## Still required if authorized to resume

Compare healthy latency, refusal, sustained unavailability, near-deadline
opens, delayed replies, peer loss, idle reuse and ordered fresh recovery
under both budgets. Verify recorder evidence, no late or duplicate sends,
pending and handoff cancellation, peer EOF and repeated task/descriptor
counts. Exercise shared aliases, delayed keyup and pending release ownership,
queued commands and rapid Home pairs during an extended open. Use isolated
development Pi loopback if needed. No household fault injection.

Only after safety review, successful qualification, merge and explicit
deployment approval, use the [routine helper](../../docs/APPLIANCE.md#routine-use)
with the reviewed merge SHA. Confirm service and household revision.
At safe volume, try Home after idle, two deliberate rapid Home presses,
then a short volume hold and release followed by navigation. Confirm
prompt stop and order against Flight Recorder. Stop on continued volume,
unexpected repeats or recovery failures, preserve the capture and seek
rollback approval. No physical acceptance has occurred for 120.
