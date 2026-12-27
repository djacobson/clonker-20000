# 042 — HTTP completion at cancellation and qualification resumption

Based on merged PR #47 (`f92b642`) and owner approval of D1–D8.
[041](041_CANCELLATION.md) preserves the original reproduction. The Pi
report remains **200 / UNCERTAIN**. Nothing in the old row establishes
whether framing and stream exit finished before interruption. The confirmed
probe defect was cancellation at a fixed offset from press. The lost
writer result was demonstrated separately on loopback. Physical movement
and the exact response boundary on the Pi remain unknown.

## Decision and limits

[Ordinary HTTP](../../clonker/net/http.py) now checks the absolute deadline
inside the writer as its last synchronous step after validation and stream
exit. There is no intervening await before return. A successful task proves
timeliness even when the waiter runs late. This also removes a possible
false timeout for an ordinary late waiter. No phase limit or total budget
changed. See the [API](../../docs/NETWORKING_API.md#ordinary-asynchronous-http).

|Evidence at cancellation handling|Result|
|---|---|
|No possible send|CANCELLED|
|Possible send, writer pending, cancelled or failed|UNCERTAIN, including status 200 and incomplete framing|
|Validation at or beyond deadline|Writer fails. Possible send stays UNCERTAIN. Cancellation still propagates if delivered to the waiter|
|Successful writer strictly before deadline|Complete. Router accepts 2xx and fails other statuses, even if the waiter was cancelled|
|Subsequent retirement pending or failed|Delivery classification survives. Keep the fence and report cleanup independently|

Cancellation records event 9102 in the waiter race and retires even a
reusable connection. The handler snapshots task state before yielding.
Joining a writer during cleanup cannot upgrade an interrupted attempt.
Dispatcher cancellation still prevents promotion and recipe continuation.
There is no replay. Uncertain down may require original-target stop
compensation. A failed close may prevent that stop. Verify independently.

The [040 probe](../probes/qualify_040.py) observes successful queue drain,
armed gesture identity and due time in one loop turn. If late it fails
coverage and unwinds through release and owner shutdown. For held keys it
awaits promotion feedback and retirement, then checks the active ticket
and key. Right must be released before the next input. Left remains held
until shutdown. Exact accepted HTTP paths and target, final debt, cleanup
and queue state are gates. The operator entry point also compares process
resource counts, excluding RSS which can change with retained evidence.
The existing stage budget bounds observation. HTTP rows capture validation,
trace, possible transmission and return-time cleanup. The closed row records
settled retirement. Observation timestamps include scheduling delay.

## Offline qualification

[041](../probes/qualify_041.py) now requires the complete 200 to survive
the original callback race. Its partial-body control still fails drain.
[042](../probes/qualify_042.py) gates pre-send, peer receipt, parser reads,
stream exit, task return and retirement. The parser-read test uses the
pinned httpcore AnyIO backend privately in tests only. Deadline tests
move the operation cutoff at known boundaries without sleeping. Controls
cover incomplete head and chunk termination, 503, delayed and failed close,
fresh generation Home, a cancelled two-step recipe, original-owner release
after selection and missed coverage with and without existing hold debt. Existing 038–040 cases retain retry,
abandonment, selective cancellation, shared routes and mixed workloads.

Cloud CPython 3.12.14 and httpcore 1.0.9. First offline runs passed
264 tests through 039, 15 in 040 and 13 initial 041/042 tests. Further
recipe and ownership checks passed. The combined [regression](040_RUNBOOK.md#pi-regression-first)
passed 295/295 in 178.549 s with loopback permission and ResourceWarning
promoted to error. No warnings or asyncio slow-task lines. Both 023
cancel_wait cases and POLL decline_restore passed. Two further controls
for a late ordinary waiter and missed coverage with debt were added after
suite discovery. The final 041/042 run passed 18/18 in 0.844 s, bringing
coverage to 297 distinct passes. No internal deadlines changed.

A separate local HTTP/1.1 process on 127.0.0.1 returned empty 200 replies
to exercise the operator resource gates without in-process peer tasks.
Cancel recorded five requests and shutdown seven. Both finished with zero
pending/outstanding, no debt or fence, closed transport, 8→8 descriptors,
2→2 sockets and 1→1 tasks. No equipment access or deployment.

## Owner sequence and future orchestration

Owner reports 21/25 passes on 53d8f9b including Fidget, Denon, idle, four
arrows, both skips, Play, mute, overlap, eight volume comparisons and mixed.
Those results and the failed `040-cancel-9891.json` were preserved.
The approved resumption sequence was the [runbook](040_RUNBOOK.md) regression, cancel, shutdown,
sustain and both rooms last. Cancel and shutdown already exercise ordinary
Right, Left, Home and held-key retirement. Sustain covers repeated HTTP
with independent Denon traffic. No prior stage needs a separate repeat
absent a discrepancy. Keep deliberate in-flight interruption offline.
Neither volume strategy, ordinary edges, routing, dispatcher nor Dumb Queue
changed. The [owner qualification](040_INTEGRATED.md#owner-qualification)
passed on resumption. The original interruption boundary remains unknown.

For planned shutdown or changed configuration, prefer stopping new input
and admission, releasing demand and allowing bounded orderly drain where
safe. Retain original routes through dispatcher then router close. Escalate
unresolved fences or release debt. Keep ordinary recovery local to the
affected endpoint. One failure does not establish a network outage.
Application lifecycle orchestration remains future work.
