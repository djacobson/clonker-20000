# 018 — Linux HTTP comparison and execution boundaries

**Keep both candidates open.** Both associated a surplus reply with a later command. Both also lost immediate pool usability during a cancellation race. These findings matter more than small loopback timing differences. Test response association and cleanup independently before promoting persistent operation. No production HTTP or execution changes.

## Consumer constraints

Read with [017](017_HTTP_LIBRARY_INVESTIGATION.md) for historical tests, throughput, braking and server evidence. Rechecked current Clonker 10000 firmware/clonker actions.py (blob adbf74f9), devices/roku.py, net/http_transport.py and net/web.py. Use actions.py alone for dispatch. A busy device blocks its type across adapters, including Denon TCP and HTTP. Continuation preserves ownership and the original enqueue time. Toggle history advances on acceptance. See [DE-001](../DEFERRED_ENHANCEMENTS.md).

Carry [003](003_DEVICE_PROTOCOLS.md) release responsibility through cancellation. The [014](014_DENON_TCP_ADAPTER.md) and [015](015_REAL_DEVICE_DENON_QUALIFICATION.md) pacing and receive obligations continue between commands. A transport timeout cannot decide whether to compensate a hold. Even a GET can change equipment. Keep [008](008_LINUX_TRANSPORT_LIBRARY_EVALUATION.md) WS/WSS questions separate and retain 017's aiohttp and urllib3 replay counterexamples as reference controls.

## Reproduction

Cloud Linux 6.18.64 x86_64 glibc 2.41, CPython 3.12.14. Preinstalled packages, imported only by disposable probes. To reproduce in a temporary venv from the root (loopback permission required here) use the following.

```sh
python -m venv /tmp/http018-env
. /tmp/http018-env/bin/activate
python -m pip install httpx==0.28.1 httpcore==1.0.9 h11==0.16.0 anyio==4.14.2 certifi==2026.10.19 idna==3.18
python engineering/probes/http_018.py
python engineering/probes/http_018.py --verbose pool simultaneous natural surplus
PYTHONPATH=. python -B engineering/probes/pipeline_018.py
PYTHONPATH=. python -B engineering/probes/pipeline_018.py --poll .005 ok
PYTHONPATH=.:engineering/probes timeout 90 python -B -m unittest -v qualify_010 qualify_011 qualify_014
```

[HTTP fixture](../probes/http_018.py) runs HTTPX AsyncClient with explicit AsyncHTTPTransport and direct AsyncConnectionPool. Plain numeric IPv4 loopback, HTTP/1.1, retries zero, no proxies, redirects or auth. One connection, one idle, five-second lease unless specified. Raw streamed bodies, 100 ms each connect/pool/write/read, asyncio timeout_at two seconds around stream entry through exit. Prebuilt body allocation excluded. One event loop hosts both ends. Adjust --upload bytes, --step seconds or --repeat. Rows give status if exposed, body bytes, outcome, elapsed ms, recovery GET and peer totals with last four records (connection, verb, path key, body read, declared). Only equal byte counts denote complete requests. No evidence of device execution. Verbose traces include the holder when contended.

### Observations

One full run, 95 rows including method variants and a separate direct connection. Same qualitative results for both pools below. Timing pairs are HTTPX / core. Timing-sensitive outcomes can vary with scheduling, segmentation and load.

| Fixture | Peer and client evidence |
|---|---|
| fresh, origin, expire, retire | Zero idle allowance used three sockets for three requests. Port change replaced. After 40 ms with 20 ms lease the peer still saw no EOF until another checkout triggered replacement. Explicit close delivered EOF before reopening. Direct AsyncHTTPConnection rejected another port with RuntimeError before transmission and reused the original for check. |
| stale and race FIN/RST | After warm success, close with 40 ms client delay or close after one peer yield with immediate next call. Next action arrived once on socket 2, check reused it. These races resolved before send here. No claim of detecting every stale socket. |
| loss, warm-loss, reset | Fresh and retained GET and POST each arrived completely once before response loss. FIN produced RemoteProtocolError, fresh reset ReadError. Check used another socket. No resubmission observed. |
| stall, mid-reset, mid-fin | 16 MiB POST, fault after reading 4096 bytes. Stall yielded WriteTimeout at 102.31 / 105.49 ms. Reset yielded ReadError. Neither peer application read a complete body. Half-closing output then draining input received **all 16 MiB** despite RemoteProtocolError. Each saw one header set. |
| connect, read, pool, queued, cancel | Filled listen backlog zero induced ConnectTimeout. One byte then silence gave ReadTimeout. Held slot (500 ms read) gave PoolTimeout to waiter. Cancellation after 10 ms queued also saw no waiter arrival. Cancellation signalled by peer after first response byte saw one complete request even though caller lacked status. Checks recovered. |
| simultaneous, natural | With both timers at 100 ms, waiter expired. Immediately cancelling holder returned CancelledError and the next check also hit PoolTimeout without arriving. Letting holder finish with ReadTimeout instead recovered on a new socket. Reproduced overlapping failure in focused runs. Root cause and persistence unknown. |
| drip, deadline | Five bytes with four 40 ms gaps succeeded in 162.58 / 163.40 ms. Absolute 90 ms cap expired after three bytes at 92.54 / 92.60 ms. Check used a fresh socket. |
| fragment, info, empty, duplicate, chunk | Split status/header writes, 103 then 200, 204, identical duplicate lengths and chunk with trailer all completed and reused. Interim and trailer details absent from ordinary final/body iteration. |
| conflict, bad, upgrade, short, eof | Conflicting or negative lengths and unsolicited 101 failed before status exposure. Declared two bytes then one and EOF failed after 200 and one byte. Close-delimited one byte succeeded. All replaced. |
| both, extra, surplus | Chunked plus Content-Length accepted and reused. Junk after length zero surfaced only as a protocol error on check. A complete extra 403 after length zero became the check result **despite a recorded check GET and peer-generated 200**. |

The surplus fixture sends two finals in one peer write before reading check. A first pass tore down the peer too early to count check reliably. Allowing 10 ms before stopping handlers confirmed both arrivals. Full consumption alone cannot establish clean reuse. In httpcore 1.0.9 [_async/http11.py](https://github.com/encode/httpcore/blob/1.0.9/httpcore/_async/http11.py), h11 cycles retain buffered input. Kernel readability tests cannot detect bytes already inside a parser. Reject TE plus CL on headers and retire the owner. Neither ordinary API exposes a reliable empty-parser check. A one-shot connection isolates subsequent actions. A stricter h11 owner can reject co-read surplus, though delayed traffic can still race a new request. Decide how much peer trust is acceptable.

Core also catches WriteError to allow an early response. Terminal read errors alone cannot locate a failed send. Pool reassignment on ConnectionNotAvailable before HTTP/1.1 send differs from repeating an attempted action. Trace send starts conservatively as possible transmission. Never infer safety from exception name, method or lack of a final status.

### Cost and limits

HTTPX adds convenient URL, headers, typed errors and hooks but brings URL normalization, default headers, cookies and decoding policy. Verify exact prepared target and disable ambient state or isolate clients. Core removes cookie/redirect machinery, exposes explicit origin ownership and requires more validation, timeout extensions and exception handling. Both use core, h11, certifi and here AnyIO with idna. Direct use did not buy a different parser or cancellation path. Keep blocking http.client as a worker baseline. Handwritten HTTP framing is hard to justify.

All 95 descriptor deltas zero via /proc/self/fd after owner shutdown, handler cleanup and two 10 ms settles. Final owner context exit at most 2.34 ms in this run, excluding earlier stream cleanup and explicit retirement. No bound implied. For 100 sequential exchanges per client on one socket, tracemalloc current delta / peak bytes were 134837 / 419088 (HTTPX) and 47973 / 318154 (core). Includes peer records, tracing and Python caches, excludes native buffers and preceding allocations. Fixed order, no sustained leak or speed inference.

Trial budgets below are starting points for measurement. Keep per-device tuning in adapters.

| Candidate budget | Enforcement and residual risk |
|---|---|
| 64 KiB request including 16 KiB headers, 64 fields, 4 KiB line | Bound source lengths before encoding, count actual encoded target, generated headers and body before admission. Precompute fixed commands per configuration revision. A final prepared-request check cannot prevent builder allocations. Streaming needs cumulative checks before each send and makes late rejection uncertain. |
| Same header limits inbound | Both accepted 2000 fields and a 110000-byte value sent together. Withhold last 50 bytes for 30 ms and both reject the same head. Core reads up to 64 KiB. h11 checks 100 KiB **incomplete** events after trying to parse. Post-parse count and length reject excess only after allocation and normalization. Repeated informational heads need separate limits. For hard bounds investigate bounded input scanning or isolated parsing, accounting for duplicate grammar and trailer handling. |
| 1 MiB raw body, identity encoding initially | Reject oversized declared body when applicable. Count chunks through terminal framing including unknown lengths. A trial 4096-byte check first saw 8192 bytes and retired. Streaming bounds retained application data only if checked before appending. Raw gzip yielded 1051 bytes for 1 MiB of zeros. Reject unexpected encodings or separately bound incremental decoder output, flush and aggregate members before buffering. |
| Four origins, one active and at most one idle per origin, four admitted operations total | Reserve before creating tasks. Pool limits alone permit waiting work. Reject excess or leave intent in the Dumb Queue. Bind scheme, host and port plus configuration generation. Invalidate explicitly on target change, since origin matching cannot pin DNS results. Trial one-second proactive idle timer with ownership generation check. |
| 1.5 s absolute, 500 ms phase inactivity, 100 ms cleanup observation | Historical starting scale. Start at admission, carry remaining budget through queue, consumption and validation, check clock after return. Async cancellation can run late. Give cleanup a separately supervised owner, stop reuse immediately and report overruns. A timer cannot forcibly interrupt synchronous work or guarantee descriptor release. |
| 64 compact outcomes, eight failure summaries | Cap field lengths and chain depth, count drops, omit payloads and secrets. Avoid retaining traceback object graphs in rings. Trace only selected operations. |

## Execution and ownership

Follow the [application decisions](../decisions/APPLICATION_ARCHITECTURE.md). Preserve original target, enqueue time, operation ID and generation across handoff. Serialize same-device work across HTTP and TCP. Allow independent devices during recipe waits. Maintain idle reads, pacing and defensive releases outside disposable queue cancellation. A 100 ms volume idle rule needs prompt service even when another endpoint stalls.

| Model | Integration and failure tradeoffs |
|---|---|
| Explicit cooperative | Single owner can service Session, controls, OLED expiry, dispatcher and a bounded pipeline in rotating turns. Compute next wake from deadlines and cap bytes/turn. Blocking NativeSession, storage or display calls delay everyone. Driving async HTTP, TLS handshakes, WS pings and CONFIG server via manual loop slices adds scheduling and cancellation machinery. |
| Application asyncio | Per-adapter task can own sequential requests or a separate pipeline, TLS and WSS. Timers and CONFIG tasks coexist with GPIO events. Session.service() with no wait works on periodic turns. No public live descriptor registration, and take transfers ownership. Avoid private socket access. Hot tasks need explicit yields. Isolate measured blocking OLED, saves and recorder exports. Cancel and await tasks before closing loop. |
| Dedicated asyncio networking thread | Keep encoder sampling and display on main. Own adapters, sockets, TLS/WS and release timers on network loop. Use bounded immutable intent/completion mailboxes, thread-safe wakeups and generation checks. CONFIG mutations return to authoritative main owner. Reserve cleanup capacity, acknowledge cancellation, close and join. Extra queue latency, races and GIL contention require measurement. |
| Blocking workers | Affine per-device workers can own sync HTTP or NativeSession and preserve FIFO. Idle reads, WSS heartbeat and pipeline multiplexing require dedicated turns or more threads. Stuck calls occupy capacity and cancelling a future cannot retract I/O. Limit waits, report unjoined owners and prevent replacement work racing old commands. Keep controls and CONFIG off blocked lanes. |

For every model measure encoder-to-admission, admission-to-attempt, network wait, application processing and completion-to-OLED separately. Bound recorder handoff without blocking input. During changed saves freeze new admissions, reconcile releases against old targets and discard stale completions without losing failure evidence. Stop producers before draining cleanup and joining owners.

## Pipeline and scheduling experiment

[Fixture](../probes/pipeline_018.py) uses nonblocking Session exclusively on asyncio, two synthetic GETs at most, 512 aggregate request bytes, one h11 client state per request. Serialize once and retain byte offsets against local acceptance. Peer waits for the batch. Feed only the FIFO head, ignore 103 for association, commit on EndOfMessage after chunk trailers and pass trailing bytes to the next parser. Always retire at batch end. No replay.

- At 1 ms poll, 200 then 204 completed in 3.23 ms, maximum 1 ms heartbeat interval 1.63 ms. At 5 ms poll completion took 14.12 ms. Injecting 30 ms synchronous work on the shared loop produced a 30.44 ms heartbeat interval. One sample each. Polling works without a TCP API change but adds latency and idle wakeups.
- Malformed and truncated second replies preserved first 200 and left only slot two uncertain. Withheld responses left both uncertain at 100.23 ms. Peer recorded both in order. Cancellation simulations omitted slot two before serialization (one arrival) or drained cancelled first through its final before accepting second 204 (two arrivals).
- This fixed batch demonstrates feasibility, not a general scheduler. For partial writes classify any slot intersecting accepted bytes as possibly sent. Drop untouched suffix only after stopping its writer. Track earliest live deadline even behind the head. Drain a cancelled sent slot within budget or retire all unresolved transmissions. Reject upgrades, ambiguous lengths, unbounded interim replies and unexpected trailing input. Close-delimited replies consume the remaining stream and defeat later association. A plausible surplus final can impersonate a later reply.

Keep experimental. Mature framing helps but independent parser memory, full-duplex progress, per-slot deadlines and lost synchronization add maintenance. Require explicit adapter eligibility and [RFC 9112 §9.3.2](https://www.rfc-editor.org/rfc/rfc9112#section-9.3.2) review. Keep safety releases out of a blocked batch. Historical 017 throughput gains do not establish physical responsiveness.

## Diagnostics and narrow production changes

- Routine records should correlate logical ID, attempt, owner generation, phase, creation/reuse/retirement, deadlines, known byte counts, cancellation and outcome. Keep unknown counts explicit. Record policy deferral separately from backpressure and observed wire status separately from parser failure.
- On failure preserve primary chain, native errno when present, progress, deadline state, uncertain delivery and secondary cleanup evidence. Library trace start/complete/failed events help distinguish connection and body phases. They cannot establish native accepted bytes, exact scheduling delay or command execution. Investigate with loop lag, selected TCP_INFO snapshots and descriptor/memory peaks. Keep Flight Recorder an optional consumer.
- [012](012_SUPPORTED_NATIVE_TCP_EXTENSION.md) restoration injection sends A successfully then raises. Cleared pending state previously left 9001 without the write. Session now includes the completed write on send-phase failure without calling finish again. The original exception identifies restoration via traceback. Secondary close 9002 previously recorded only time and errno alongside a primary. It now adds class and up to 160 OS message characters without storing the secondary traceback. Primary exception, outcomes, one close attempt and replay rules unchanged. Updated supported API notes.
- qualify_011 verifies the associated record alongside accepted byte, complete outcome and closed descriptor. qualify_010 verifies injected cleanup detail alongside the primary reset. All 26 tests across 010/011/014 passed. No extra equipment qualification indicated for these notes. Admission rejects and snapshot failures deliberately remain separate from operational retirement. Record caller context there. Avoid mandatory pre-close sampling that can fail, race or obscure the primary.

## Next owner review

1. Approve a focused association pass comparing disposable connections, persistent pools and strict h11 ownership. Decide acceptable peer trust and which allocation ceilings must be preventive.
2. Stress cancellation offsets during headers, body and close with separate peer processes, repeat recovery beyond one check and measure sustained RSS, descriptors and cleanup tails. Compare explicit single connection ownership against pools. Do not reuse suspect owners or replay failed actions.
3. Compare application loop and dedicated thread under synthetic encoder, OLED, CONFIG and recorder load alongside idle TCP, TLS and WSS. Measure tail latency, idle CPU and shutdown before approving any execution change. Decide separately whether deeper pipeline trials merit maintenance.
4. Later authorize Pi CPython/ARM installation, memory, scheduling, power and physical responsiveness validation. No Pi, equipment, TLS or production integration trials here. All exploratory dependencies were available. No final library, architecture, limits or new supported capability approved.
