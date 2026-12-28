# 052 — LG webOS history and Linux qualification

**For owner review.** Start with an isolated two-socket experiment using
`websockets.asyncio` and Python `ssl`. The first decision is whether Linux
can bound a stalled write, protect the credential destination and still
service other work. No implementation, installation, deployment or new
test results here. Even a clean integrated run leaves residual risk.

## Evidence boundary

Reviewed [20000 main f9e5dcd](https://github.com/djacobson/clonker-20000/tree/f9e5dcd411a371ec7d81839039586db253c020eb)
and [10000 main c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67f390159556c0a7476a84d5857f9ce0511).
Historical paths below use the latter tree, with Python paths relative
to `firmware/clonker/` unless specified. See [003](003_DEVICE_PROTOCOLS.md#lg-webos)
for the line-level wire inventory, [004](004_PLATFORM_WORKAROUNDS.md)
for experimental controls and [008](008_LINUX_TRANSPORT_LIBRARY_EVALUATION.md)
for library evidence. Owner observations, historical experiments and code
inspection have different evidentiary weight. All Linux LG choices and
thresholds below are proposals under the [roadmap](../decisions/CHAPTER_ROADMAP.md)
and [application decisions](../decisions/APPLICATION_ARCHITECTURE.md)
§§5.1.01–07, 09–12 and progressive recovery.

## What failed

Sunroom **G1, WS 3000** was exceptionally reliable with no reported
Gremlin. Den **C6H, WSS 3001** intermittently abandoned real operations.
Different TVs, UI sequences and transports confound comparison. Pairing
was historically very reliable, though even its upgrade could stall.
Successful approval exercises neither sustained dual sockets nor navigation.

| Fingerprint | Historical observation | Linux discriminator |
|---|---|---|
| Long native TCP send under TLS | `docs/TCP_GREMLIN_INVESTIGATION.md` §§43, 45.9. FR125 stalled sending PONG during CONFIG refreshes, FR126 pairing upgrade and FR127 pointer upgrade returned 151/151 after ~10 s before receive timeout. FR142 launcher returned 156/156 in 9997.804 ms before TLS failure despite apparent writability. FR124 took 5.2 s, below the 9 s detector. | Separate raw call duration where observable, local buffering, peer receipt, post-call deadline and native timeout. Exercise background protocol traffic too. Never require 9 s before reporting a stall. |
| GH22C | `docs/PYTHON_EXECUTION_CONTEXT_INVESTIGATION.md` lines 18–168. After launch, discovery write failed with EINVAL 22 in ~1.6 ms inside budget. Wrapper changes affected reproduction. PYSTACK 2048 → 4096 → 2048 gave fail → pass → fail. | Record stage, errno, elapsed and call context. Stack sensitivity supports mitigation in that build. Exact native cause unknown. Larger stack still allowed classic stalls. |
| GH23A | Same investigation lines 319–351 and TCP history lines 2961–3002. Second TLS wrap raised MemoryError in ~47 ms with 108064 bytes reported free after control worked. | Inject second-open allocation failure. Check no pointer send, preserve prior launch evidence and reclaim both roles. Free heap does not identify the failed allocator. |

`firmware/tests/test_lg_gremlin_hunt.py` varied idle and setup interventions
using registration and discovery without application commands. Standalone
trials rarely reproduced production trouble. Compare
`test_lg_dispatcher_lifecycle.py` and `test_lg_subsystem_isolation.py`
(scheduler, service substitution and wrapper context) with
`system/test_app_driver.py` in that test tree. Restoring production execution
and scheduling improved reproduction. In `docs/CURRENT_INVESTIGATION.md`
lines 105–214 the selected G1D workload **on Den** yielded four stalls
and five GH23A in nine runs. This is no household incidence estimate.
Removing exploratory selection, DOWN and HOME still allowed failures.
An earlier selection (2 vs 50.010 s) passed in G2D around failing G2C runs.
Long idle also passed elsewhere.

Lines 319–504 separate blocking-connect trials from import timing. Early
TCP alone passed four times, adding TLS gave two GH23A, adding WebSocket
gave one of each failure. TCP plus select passed twice. Retaining another
3520 bytes then gave two ~10 s stalls ending differently (timeout and
certificate verification error). Releasing it and collecting passed once.
Timing, memory layout, fragmentation, native network state and TLS lifetime
remain plausible. Neither import order nor resource exhaustion is a
diagnosis. Repeated failures reportedly survived supervisor reload and
usually cleared with power cycling (TCP history lines 3111–3155, 3552–3651).
Standalone work did not establish that persistence. Capture successive
failures before reset. No single root cause or Linux cure established.

## Production trace and transfer decisions

### From intent to transmission

- **Preserve** v5. `main.py:272–290,391–472` loads through
  `device_config.py`, services one eligible action per turn in either mode
  and polls adapters independently. `devices/device_adapters.py:208–216`
  prepares and publishes routes and LG fragments. `actions.py:118–201,284–548`
  resolves Fundamental Actions or a Custom Action cursor against the room.
  Blank assignments stay inert. Busy types cannot overtake, an unfinished
  LG operation keeps its owner across polls. Adapter ready/execute
  (275–367) reaches `devices/lg_webos.py` (LG below) 1522–1750.
  Complete local transmission advances the step. Wait from that point,
  return continuations to the tail and let independent work run.
  Regress toggle prediction, blank branches, zero waits, same-target order
  and captured destinations. Keep Wake-on-LAN independent of registration.
- **Simplify** historical failure scope. LG poll handles later SSAP errors.
  `actions.fail_async` (569–598) discarded remaining tasks globally without
  undoing predictions. Preserve interruption and the transmitted prefix.
  Stop affected sequences, protect unrelated work and owed Roku releases.
  Never automatically replay an uncertain operation or restart a recipe.

### Opening, authorization and wire behavior

- **Replace** socketpool TCPConnector, TCPProxy, TLSStream and cooperative
  WebSocketConnector (`net/{tcp,tls,websocket}.py`, LG 543–704).
  Port-driven WSS arrived in `e8fa64d`. Control uses IPv4 at /, default
  WS 3000, only 3001 selects WSS. Runtime shared context (`29c3a6f`)
  avoids repeated CA setup. Historical code loaded LG CA, disabled name
  checks and supplied `LGE TV SSG`. Verify both roles independently below.
- **Replace** custom framing (`net/websocket.py:99–251,329–462,600–713`).
  Upgrade preserved trailing bytes but a 101 check alone missed bad
  Sec-WebSocket-Accept. Random client masks, fixed 8192-byte buffers/limits,
  four 256-byte reads and eight LG frames per pass bounded memory and work.
  Resume one partially written frame with the same mask and ID. Preserve
  backpressure and PING/PONG. Test split/coalesced input, fresh masks,
  malformed controls and CLOSE. Allow valid bounded fragmentation through
  the library despite historical rejection.
- **Preserve** tested registration combinations (LG 116–151,938–1000,
  static preparation `3c5f5b3`). PROMPT register with forcePairing false
  and private client-key, short WS manifest, extended signed section with
  media input permission for WSS and all forced pairing. Minimum permission
  rationale unresolved. Reject blank/placeholder credentials at execution.
  Historical registered detection used type alone. Check echoed IDs on both
  sets before insisting on them. Isolate registration to one fresh socket,
  reject mismatches and never interpret an interim prompt as success.
- **Preserve** assisted entry (`bcfe238`, `devices/lg_webos_pairing.py:124–282`,
  `net/web.py:260–456`, `docs/CONFIGURATION.md` §12.4). Generic CONFIG POST
  /api/pair/{begin,status,take,cancel}, current unsaved endpoint, one
  management session with matching ID, 512-byte requests, 250 ms polling,
  60 s expiry. Busy setup/pending work excludes pairing. Quiesce LG runtime,
  close its connections, block LG execution and saves during pairing.
  Force pairing without key, allow 45 s after send for TV approval, require
  registered with nonempty key. Take once to editable field or enter
  manually. Only explicit Save persists and activates. Test cancel,
  abandoned tab, expiry, CONFIG exit and late replies without changing the
  old field. Keep temporary responses private and bounded (four × 512
  characters historically). Previous keys survived on both TVs once paired
  again, with no guarantee of future coexistence.
- **Preserve** SSAP association (LG 857–936,1664–1806). JSON text request,
  fresh clonker-N ID, uri and optional object payload. Match response/error
  by ID, fail error or explicit returnValue false, tolerate absent flag.
  Test unrelated events, duplicate, missing and late IDs. Historical cap
  eight pending. Drain before first pointer discovery, though warm pointer
  could proceed alongside pending control work.
- **Preserve** LG 1003–1036. Match
  `ssap://com.webos.service.networkinput/getPointerInputSocket`, validate
  payload.socketPath (ws/wss, same normalized IPv4, valid port or 80/443,
  slash path), open separately without another register. Reject userinfo,
  fragments, host changes, redirects and WSS downgrade. Confirm returned
  ports/path on equipment before tightening further. Preserve opaque path
  and query privately. Reuse within parent generation. Send UTF-8
  `type:button\nname:<BUTTON>\n\n`. No button acknowledgement.

### Lifetime and platform workarounds

- **Investigate further** retention. `210d335` separated WSS expiry,
  `b0d8c82` refined selective retirement. Final LG 1436–1465,1809–1924
  expires idle WS at 10 s, disables timed 25 s WSS retirement, refreshes
  parent on WSS pointer use and can reclaim quiet WSS on room departure
  or CONFIG entry. This balances handshake cost and scarce resources.
  Clean retirement still preceded FR134 failure. Compare warm, retired and
  cold at matched uptime. No evidence for mandatory room teardown on Linux.
- **Simplify** recovery (LG 770–824,1042–1263). Historical WS/WSS setup
  1.5/10 s per role, WSS TCP 4 s. Eligible control connect errors 116/119
  allowed one retry after 500 ms with clean retirement and ≥4 s left.
  Pointer connect could rebuild both once with fresh 10 s, no pending IDs
  or nested retry. Two replacements also failed (`docs/FIRMWARE_NETWORK.md`
  4276–4279). Test fresh setup after refusal and failed cleanup. Retire
  numeric guards, preliminary TCP and settle experiments.
- **Retire** blocking write experiment (`0c26c81`, 1 s), shared WSS 50 ms
  throttle and scheduled reads as defaults. They explored stalls and idle
  overhead. `45bf9f2` moved idle WSS reads from 100 to 500 ms, active
  control stayed 20 ms. FR140 exercised Picture Cycle and PING/PONG
  (network history 5850–5876). FR142 still failed. Compare burst spacing,
  CPU, pong latency and fairness before adding pacing. Keep recipe waits.
- **Retire** import tricks, PYSTACK tuning, forced collections around WSS,
  preallocated frame plumbing and 32-entry pointer encoding cache
  (LG 89–100,667–681,1407–1422,1560–1579, `system/memory_monitor.py`).
  Static fragments reduced repeated allocation (TCP history §42).
  Validate once per revision, encode simply and measure churn first.
- **Preserve** bounded evidence (`net/failure_diagnostics.py:capture`,
  `system/flight_recorder.py`, LG 1308–1435,1928ff). Capture primary before
  cleanup, distinguish initial/recovery failures, count losses. Replace
  packed storage and proxy instrumentation with available Linux evidence.
  Test provider failure, overflow and redaction independently of rendering.

## Shared TLS beyond WebSockets

**Recommendation for review.** Use Python TLS facilities directly in 053.
Include a standalone encrypted byte-stream comparison so that a future
adapter need not speak HTTP or WebSocket to benefit from this work.
Defer a production `clonker/net/tls.py` until the trial identifies a
repeatable lifecycle or evidence gap. A useful, independently qualified
optional capability can justify that file even without owned equipment.

### Why the original boundary mattered

In the pinned 10000 tree, [TLSStream](https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker/net/tls.py)
solved a problem below framing. On CircuitPython 10.3.1, wrapping could
leave handshake work for encrypted reads and writes. A retryable result
needed cooperative servicing while the original operation retained its
buffer. A native call could still occupy the interpreter. See
`docs/DEVELOPMENT_HISTORY.md` §18H and `docs/DEVICE_ADAPTER_DESIGN.md`
§16.2. Separating TLS made progress, timing and cleanup independently
testable without moving equipment policy into TCP or duplicating those
mechanisms in each encrypted protocol. Evidence of reuse potential is
stronger than evidence of deployment across protocols.

| Historical contract | Evidence and limits |
|---|---|
| Establish | `net/tcp.py` TCPConnector owns the incomplete connection. After take_socket(), TLSStream(raw, context, server_hostname, …) takes the connected socket, wraps inline, sets timeout zero and optionally registers a poller. Caller supplies trust and deadlines. Constructor has no handshake deadline argument. Wrap time alone cannot measure negotiation. |
| Transfer | `begin_write(buffer, deadline)` retains an unchanged buffer through partial writes. `begin_read(buffer, deadline)` fills a writable buffer once, zero means EOF. One outstanding operation, no queue. Reject empty, expired or busy starts. `poll()` attempts at most one encrypted I/O call, returning false while pending and true with a count in `result`. Failure during polling poisons the stream. |
| Observe | `operation_snapshot()` supplies stage, elapsed, calls, retryable returns, last/max native duration, offset and error type/code to `net/failure_diagnostics.py:319`. Separate counters cover wrap, partial writes, slow calls over 25 ms and readiness misses. Offset tracks writes only. A post-I/O deadline can fire before offset advances. Zero recorded progress cannot authorize replay. |
| Retire | `close(on_error=None)` drops pending state, attempts unregister, TLS close and raw close independently, reports resource errors and caches aggregate success for repeated close. Initialization catches wrap/setup errors and closes. `net/websocket.py:851–922` defensively retains raw ownership through construction because allocation can fail before that guard. |

History clarifies which machinery to retire. `a745546` introduced the
stream and harness together. `9e47556` integrated it into WebSocket
upgrade. That layer still owns HTTP and frames. Runtime deadline reads
use TLSStream while opportunistic reads can call the wrapped socket
directly (`net/websocket.py:462–473`). Snapshot coverage therefore varies.
`bbafd69` labeled deadline sites and `5ade34c` added per-operation timing
to distinguish one prolonged native call from many short attempts.

`4793bdf` made native polling optional. The diagnostic TCPProxy could
observe raw send/receive counts and stalls beneath SSL but lacked the
native stream interface required for polling. Interval retries (default
10 ms) let LG use the proxy. `a6eb9f0` added throttle admission and
`22a7056` introduced timed writes via TCP's send_with_timeout. These
experiments did not guarantee bounded calls. Retire numeric retry codes,
manual poll masks, offset loops, proxy callbacks and temporary blocking
mode on Linux. Preserve absolute budgets, terminal failure isolation,
backpressure, explicit handoff and separate cleanup evidence.
See `docs/FIRMWARE_NETWORK.md:4607–4728` and
`docs/TCP_GREMLIN_INVESTIGATION.md` §19.

### What standalone tests established

- `firmware/tests/test_tls_transport.py` (18H.2) rotated blocking, timer,
  raw and wrapped readiness variants including small chunks. §18H reports
  15 successful upgrades plus cancellation and expiry passes.
- `firmware/tests/test_tls_shared.py` (18H.3) drove TCPConnector and
  TLSStream directly, sharing a context within each batch. Single and
  interleaved pairs ran at baseline and two heap pressure levels. It
  checked upgrade headers and accept value, cancellation on retry and
  expiration before send. The historical report records 15/15 upgrades,
  17/17 retirements, −32 bytes collected heap change and **1537.8 ms**
  longest native TLS call. A retirement count alone cannot prove a
  cancellation point was reached. The harness distinguishes WANT_NOT_OBSERVED.
- `firmware/tests/e9b_lg_tls_polling.py` compared native polling, interval
  retries and proxied interval retries. The network history records WSS
  success in all three configurations. These tests used LG trust and a
  WebSocket upgrade as the exchange, without pairing. They leave generic
  application framing, independent trust domains and hard latency bounds
  open. FR42 later recorded another roughly ten-second upgrade stall.

### Linux alternatives and division of responsibility

1. **Direct standard library first.** For an ordinary encrypted stream use
   [asyncio.open_connection](https://docs.python.org/3.13/library/asyncio-stream.html)
   with a prepared verifying SSLContext, explicit server_hostname and
   handshake/shutdown timeouts. Include resolution, TCP and TLS in one
   outer timeout_at deadline. Check remaining time before starting.
   Python ssl/OpenSSL performs validation and negotiation. Asyncio drives
   readiness, buffering and flow control. The protocol bounds reads,
   serializes conflicting writes, awaits drain and closes the writer with
   bounded wait_closed. Drain gives no peer acknowledgement. Abort the
   owned transport if graceful close stalls and verify task settlement.
   This keeps native APIs visible but repeated consumers could diverge
   on timeout attribution, cancellation and disposal.
2. **Thin shared module if justified.** Promote only demonstrated common
   work. For example, a scoped context builder could consistently load
   explicit trust roots and optional client credentials before serving
   commands. Reuse unchanged contexts only within one trust and identity
   policy. Replace on rotation, without a global mutable cache. A separate
   raw-stream opener could accept a context, identity and absolute deadline,
   clean up failed handoffs and return standard reader/writer objects with
   documented caller close obligations. Share sanitized failure extraction
   if useful independently. Balance fewer missed cleanup paths against an
   extra supported API, tests and version maintenance. A pass-through
   wrapper around create_default_context or open_connection adds little.
3. **Avoid a replacement TLS engine.** Driving SSLObject/MemoryBIO over
   Clonker TCP would reintroduce handshake, buffer, readiness and shutdown
   coordination. Revisit only for a measured requirement standard streams
   cannot satisfy. No such need established here.

**WebSocket interaction.** WSS can consume the same prepared SSLContext,
expected identity and error reporting conventions. Pass them through the
library's supported connection options or inspect the resulting exception
at the caller. The WebSocket library and asyncio own TLS negotiation,
encrypted I/O and close. Never feed an already encrypted stream to a
second TLS wrapper. The optional preconnected socket below is plain,
used to test destination control. It requires neither Clonker TCP nor
the proposed raw TLS opener. WS skips TLS entirely. LG selects endpoint,
anchor, any approved identity exception, reuse, registration, pairing
and recovery. Never propagate LG trust exceptions to another consumer.

### Standalone TLS gate proposed for 053

Add a controlled length-prefixed echo peer independent of LG and HTTP to
stage A. Use direct streams as the reference. Compare a thin helper only
if separately authorized and a gap emerges. Apply A's repetition, cleanup
and overrun criteria and D's resource observations to both paths.

- Test trusted identity, wrong name/issuer, expired and rotated chains,
  distinct simultaneous trust contexts and rejected cross-trust. Record
  negotiated version/cipher when available and verification code on failure.
  Require no application data on validation failure.
- Exercise stalled TCP and handshake, expired-before-open, cancellation
  during setup and immediately after handoff, interleaved streams, split
  reads, blocked drain, orderly EOF, truncated records, reset and stalled
  shutdown. Verify exact payloads with independent peer counts. Reject
  incomplete application messages even if EOF lacks a TLS-specific error.
- Require one accountable owner, no leaked tasks or sockets, no replay,
  preserved first error and successful independent recovery. Compare loop
  gaps and resource costs with WSS under matched load. Report combined
  establishment time when TCP and TLS cannot be separated through public
  APIs. Never infer raw byte counts from drain or send completion.
  Document any promoted default or supported optional API with validated
  examples in the Networking Library API Guide at implementation time.

## Proposed Linux design

**Library decision.** [aiohttp 3.14.5](https://docs.aiohttp.org/en/stable/client_reference.html)
is already pinned for CONFIG. Its ClientSession.ws_connect, message limits,
heartbeat controls and TraceConfig would save a dependency. However the
upgrade uses HTTP GET. [008](008_LINUX_TRANSPORT_LIBRARY_EVALUATION.md)
observed two ordinary GETs after one lost reply. That result does not
demonstrate duplicate WS commands. Proving single-destination upgrade,
redirect/retry control and session/connector teardown costs more than
the dependency saving appears worth. Keep administration independent.

Trial [websockets 16.0](https://websockets.readthedocs.io/en/16.0/reference/asyncio/client.html)
(one new direct package, Python ≥3.10, no required transitive packages)
on the recorded Pi Python 3.13.5 after checking actual versions and ARM
availability. Use one awaited connect per role, proxy=None, compression=None,
ping_interval=None, bounded queue/write watermarks and 8 KiB message
limit initially. Keep automatic pong. Supply a preconnected nonblocking
socket via loop.sock_connect to measure TCP and prevent redirect following
as inspected in 008. Test ownership transfer and redirect sinks on every
upgrade of the library. Reject the candidate if destination or cancellation
cannot be bounded. Reconsider aiohttp against the same gates before
custom framing. No second production stack, polling shim or extra loop.

**Trust gate.** Python [ssl](https://docs.python.org/3/library/ssl.html)
with OpenSSL, CERT_REQUIRED and hostname verification by default. Inspect
clock, leaf SAN, chain, dates, SNI sensitivity, TLS version and verification
codes without credentials first. The archived PEM is an intermediate
(LGE SSG Intermediate CA, March 2018–August 2034). Test an LG-only context
with that anchor and inspect STRICT and PARTIAL_CHAIN flags on target.
A common name or shared issuer cannot uniquely identify this TV.
If IP verification fails, stop before registration. Seek approval for
independently authenticated leaf pin enrollment and replacement per Den
endpoint, retaining chain and validity checks. Any name exception only
inside that pinned LG context for control, pairing and validated child,
with pin checked before application data. Changed pins fail closed.
No global bypass, automatic first-use trust or plaintext fallback.
Pin storage outside v5 and rotation require a decision. Explicitly accept
plaintext G1 and HTTP editor key exposure only on the trusted isolated LAN.

**Ownership.** Shared transport owns explicit destination, upgrade,
framing, limits, flow control, timed open/send/receive/close, classification
and cleanup. LG supplies trust, registration, command mapping, association,
idle and recovery policy. Consolidate pairing initially as private LG
routines using the same manifest, registration parser and session guard.
The historical adapter argument and deferred imports addressed dependency
constraints. Split internally only if temporary state becomes clearer.
Keep the editor generic. `clonker/admin_web.py:257–265` currently returns
501/409 and `device_router.py:_prepare/execute` has no LG runtime beyond
wake. Activating these paths requires later authorization.

- One LG adapter per active graph, lazy session per normalized endpoint
  and credential generation. Group aliases by endpoint using existing
  Dispatcher Policy, serialize conflicting operations, never log the key
  or share authenticated sockets across keys. One reader per open role,
  one writer at a time, no extra command queue. Associate by generation
  and ID before writing to avoid fast-reply races. Start with one pending
  SSAP per endpoint. Compare throughput against historical bursts.
- Trial 60 s idle from last application use (covers repeated menu visits),
  no expiry during work. Invalidate child on parent loss. Rediscover a
  lost child on fresh work. Generation-check callbacks. Room changes
  leave existing targets intact. Unchanged saves preserve sessions.
  Follow [publication](../../docs/ARCHITECTURE.md) on change, gate admissions,
  settle durable write, cancel/drain old Dispatcher including protected
  releases, retire old router before publication. Never migrate a suffix.
- Use loop monotonic absolute deadlines across awaits, including trickle
  traffic. Trial one combined 3 s WS or 10 s WSS setup budget, TCP ≤4 s,
  1.5 s send and 1.5 s reply as historical starting points. Allow at most
  one clean transient TCP retry before registration within budget.
  No retry for trust, auth or possible command delivery. On rejected key
  close, report re-pair needed, preserve stored key and suppress prompt
  loops until explicit intervention. Distinguish permission denial from
  expired credentials. Pairing has its own human budget.
- Stop new use on cancellation. Before send report cancelled/failed.
  Once send starts conservatively report UNCERTAIN if interrupted without
  completion evidence, including cancellation caught inside execute.
  Initiate bounded close instead of resuming a blocked send, retire child
  then control, observe writer and reader termination, fail pending waiters
  once. Verify forced transport abort on close timeout or reject design.
  Join under remaining application shutdown budget. Report unresolved
  owners separately and fence reuse. No routine global reset.

**Acceptance decision.** Remote admission only places work in the Dumb
Queue. Library send completion indicates local handoff, possibly buffered.
SSAP success requires a correlated positive result. TV effect needs
independent observation. Pointer acceptance can only use local completion.
For SSAP, trial recording transmission time and awaiting the matched reply
before allowing continuation. Preserve due time = local completion + wait,
even if the reply consumes part of that wait. A delayed reply can thus
delay continuation. Missing reply leaves effect uncertain. Explicit error
stops the sequence. Preserve historical transmission-based toggle prediction
as distinct from confirmed state.

`clonker/actions.py:245–302` currently times waits and prediction from
ACCEPTED, then runs protected cleanup before requeue. That interval could
gate continuations, but treating a protocol error as cleanup would obscure
the primary failure and already-issued feedback. Prefer owner review of
a narrow Result timing/evidence extension if needed. Compare with keeping
transmit acceptance plus explicit late-failure cancellation by ticket
(which can race the next step). Reject silent wait shifts, double feedback
and unreported late failures. No contract change approved here.

## Qualification gates

Run in order, retain independent WS/WSS and per-model ledgers at each
gate. Record build, platform, firmware, boot/run/revision/activation,
mode, workload, elapsed idle, generation, cold/reused roles, ticket/step,
request ID, phase durations, deadlines/overrun, exception class/code,
local outcome, reply, observation and cleanup. Use permanent numeric
events and bounded counters before Flight Recorder. Mark hidden TLS/TCP
timings unknown. Never export keys, payloads, private paths or raw errors.

### A — Controlled transport

Reuse scenarios from historical `firmware/tests/host/websocket{,_tls}_fault_server.py`,
`test_websocket_{native,tls_native,failures,retirement}.py` and
`test_lg_failure_recovery.py`. Same scripted peer with and without TLS
isolates stack differences. Run 20 repetitions per applicable fault and
scheme to vary scheduling and catch inconsistent cleanup, plus 100
open/exchange/close pairs to expose small leaks.

1. Count TCP opens, upgrades and messages independently. Exercise two
   concurrent roles, split upgrade plus first frame, valid fragmentation,
   UTF-8, ping during idle and busy sends, close, invalid accept, masked
   server, bad length, oversized and malformed input. Test wrong issuer,
   name, expiry, rotation, downgrade and redirect to a recording sink.
2. Refuse, stall handshake, trickle replies, disconnect idle, reset mid-send,
   drop after receipt, flood unrelated IDs and stall close. Constrain
   buffers and prove backpressure occurred. Cancel at each await including
   ownership transfer. Inject fast write error and second-wrap failure.
3. Require one classified outcome, zero diverted connections, replay,
   orphan descriptors/tasks or lost primary errors. Verify partial vs
   complete peer counts and successful fresh work after each fault.
   Investigate deadline overshoot >100 ms or cleanup >1 s separately
   (initial 008 tolerances). Recheck on Pi before equipment.

### B — Adapter then authorized televisions

First simulate malformed discovery, auth rejection, stale IDs, expiry,
cancel and late results with controlled peers. Then run the following
matrix **separately on each set** with production LG code. Record observed
screen and protocol independently. Each number is wait-after in ms.
Sources are both historical starter JSON files and
`docs/CONFIGURATION.md:514–562`.

| Target | Required navigation and observation |
|---|---|
| Sunroom G1 WS 3000 | Short runtime manifest. Start closed. MENU 500 → RIGHT 250 → ENTER 250 → RIGHT 500 → MENU 0. Confirm correct focus, one mode advance and dismissal. |
| Den C6H WSS 3001 | Extended runtime manifest. From Home and HDMI launch `ssap://system.launcher/launch` with `{"id":"com.webos.app.quicksettings"}` 750 → DOWN 250 → DOWN 250 → ENTER 500 → RIGHT 750 → BACK 250 → BACK 0. Verify launch, first child establishment, advance and exit. Explicit launch historically gave a more consistent start. |

- Back up privately, try known key first, restart and register again.
  Test one approved initial forced pairing per set only with permission
  to issue credentials. Verify rejection/cancel, take once, explicit save,
  reload and manual entry. Use a disposable invalid key without overwriting
  the good one only if prompts/re-pairing are authorized. Otherwise mark
  physical negatives open. Never revoke working keys as routine setup.
- Per set do five cold registrations and ten warm exchanges to distinguish
  setup from reuse. Exercise reversible mute/restore with safe audio,
  matched SSAP, first discovery, repeated pointer and three complete cycles
  (FR124 failed on the third). Compare 2, 10, 25, 50, 65, 300 and 1800 s
  gaps across historical boundaries and proposed expiry. Check actual
  generations. Interrupt before discovery and after one navigation step
  under supervision. Require stopped suffix, no replay and clean new work.
- Record starting input, firmware, menu focus, audio and picture settings.
  Commands can change equipment state. Restore manually after interruption
  and at finish. Power off/wake need separate consent. Unexpected prompt,
  wrong target, double action or uncertain effect stops that run for
  inspection. A protocol pass alone cannot pass a screen case.

### C — Integrated application

Use the real loop, Dispatcher, Dumb Queue, router, editor, Test Remote
and current synthetic input path. No replacement scheduler. Repeat
[051 evidence and gaps](050_PI_SAFARI.md) as applicable. Preserve its
changed saves, import, restart, live control during waits, mode transition
and SIGTERM evidence. No 050.01–14 verdicts inferred. Complete preflight,
isolation, Safari, held-release, stale revision, bind/drain, SIGINT,
final listener and timing checks listed there before claiming coverage.

1. In RUN approximate frozen G1D first. Idle 40 s, eight Roku DOWN taps,
   selection activity, Roku HOME, final Den Picture Cycle selection and
   press around 50 s. Verify actual recipe mapping, nine Roku requests
   and one cycle. No Denon or room change initially. Compare early 2 s
   start and matched warm/retired sessions. Record differences from the
   historical 76 GPIO edges. Repeat ten times across fresh and continuing
   processes to span the nine-run historical series.
2. Run three one-hour mixed blocks across RUN and CONFIG, including
   ten supervised Den cycles per block spaced through the hour, alternating
   G1 activity, interleaved Denon volume and Roku taps/holds during waits,
   concurrent Custom Actions and room changes. Include a 30-minute idle
   then immediate activity and a separate overnight idle. Compare first
   and last bursts. Supervise state changes and restore between trials.
3. In CONFIG refresh pages during waits, use Test Remote in both rooms,
   compare unchanged save with changed endpoint/key replacement during
   active work using controlled destinations. Verify admission vs effect,
   stale tab rejection, preserved old release destination, reset on
   publication and new routing. Repeat five RUN/CONFIG round trips,
   check listener and identity each time, cancel pairing on exit.
4. With controlled peers in the real graph stall LG during Roku release,
   Denon activity and browser reads. Require no starvation, leaked owners,
   cross-room delivery or duplicate steps. Confirm scoped recovery and
   orderly shutdown during setup, send, wait and idle, exit status and
   listener removal. Repeat gesture boundaries, saturation, scroll feedback
   and holds with physical controls later. Repeat mixed runs with Flight
   Recorder off/on, overflow, retrieval and failed persistence later.

### D — Measure throughout

[050.25–26](050_PI_SAFARI.md#pre-lg-baseline) on Pi Zero 2 W, December 28,
2026, PID 11643 after 1:00:36 integrated Denon/Roku use back in CONFIG:
RSS and VmHWM 43,028 KiB, available system memory 244 MiB of 415 MiB,
application swap zero despite 18 MiB system swap, rounded lifetime CPU
0.0%, two OS threads and eight descriptors. One snapshot cannot establish
load CPU, latency or leak freedom. VmPeak is virtual. Repeat linked commands
with current PID at comparable age plus matched no-LG controls.

- Sample every 5 s during ten-minute idle and drain, every second during
  bursts/recovery. Use /proc/PID/status, fd socket inode links and ss -tanp
  locally. Separate kernel TIME_WAIT from owned sockets. Compute one-core
  CPU from successive utime+stime deltas divided by CLK_TCK and elapsed
  monotonic seconds. Record system available memory and swap alongside RSS.
- With approved instrumentation count asyncio tasks by role, pending IDs,
  queue pending/in-flight/high water and oldest age, admission-to-send,
  release lateness and drift of a 20 ms absolute loop timer. Report median,
  p95, p99, max and sample counts per phase. Compare instrumentation off/on.
- Separate first TLS/library cost and documented healthy retained sockets
  from continuing growth. After expiry and drain require zero outstanding
  commands, orphan tasks or unexplained descriptors and restored idle CPU
  within control variation. Peak RSS need never fall. Investigate any
  process swap, increasing drained RSS across three equal blocks, declining
  available memory, queue rejection at normal load, repeated CPU doubling
  above measurable control noise, p99 drift >20 ms or any gap >100 ms
  (one timer period and Roku braking interval). Repeat outliers with lighter
  sampling. Hold progression for unexplained regressions, missed deadlines,
  unexpected equipment effects or lost evidence. Publish counts, failures
  and exclusions even on a clean run. Finite exposure cannot prove eradication.

## Owner gates and handoff

1. **Recommend 053 only after approval** for standalone controlled-peer
   experiments in an isolated environment, including dependency/version
   review, the standalone TLS gate and stage A. No production promotion
   or household traffic.
2. Review results before authorizing shared API, limits, abort guarantees,
   package pin and validated Networking API guide examples. Separately
   approve LG implementation with simulated peers, pairing route activation,
   transmission/late-error semantics, retention and any public Result change.
3. Obtain separate Pi installation and credential-free trust inspection
   authorization, then trust exceptions, credential use and stage B.
   Authorize integrated deployment and C/D separately. Keep
   [DE-001–006](../DEFERRED_ENHANCEMENTS.md) deferred, including mute history,
   OLED, Denon pacing, Roku selection, imported ID collisions and recipe site.
   Check fixtures for collisions without changing resolution rules.

**Interactive runbook gate.** No LG runner exists at this revision.
Before issuing any future command verify its prompts against the approved
build. Publish every literal token in order and per-prompt deadline above
the exact invocation. Proposed equipment runner prompts in order:

- Sunroom pair — `SUNROOM-G1` (30 s), `PAIR` (30 s), `START` (15 s).
- Den cycle — `DEN-C6H` (30 s), `CONTROL` (30 s), `START` (15 s).

Abort on mismatch or timeout. TV approval is separate within 45 s of registration send.
Proposed future commands from the activated checkout, **unimplemented**:

```sh
python -m engineering.probes.qualify_lg --target sunroom --case pair
python -m engineering.probes.qualify_lg --target den --case picture-cycle
```

For existing production console startup there are no confirmation tokens
or prompt deadlines. Example only after approved isolated copy and LAN
verification, using the [platform example](../../docs/PLATFORM.md)
address, not a deployment instruction:

```sh
cd ~/clonker-20000/app && source ../venv/bin/activate
python -m clonker.main --config "$HOME/clonker-20000/runtime/lg-test.json" --mode config --admin-address 192.168.1.40 --admin-subnet 192.168.1.0/24
```

Reissue exact site-specific commands, browser actions, restoration steps
and any changed prompts before execution. No live work authorized by 052.
