# 019 — HTTP connection ownership, response integrity and recovery

**Prefer an explicitly owned httpcore connection for the next async comparison.** One sequential owner already knows when it may send. A pool buys useful stale checks and replacement but adds a second admission path that can strand capacity. Direct ownership removes that path while retaining the same parser and interruptible cleanup. Discard suspect owners. One-shot operation is a useful isolation policy. Keep Session + h11 available if finer evidence or cooperative control justifies the additional work. No production selection.

## Consumers and scope

Read with [017](017_HTTP_LIBRARY_INVESTIGATION.md), [018](018_HTTP_COMPARATIVE_EXPERIMENTS.md) and the [approved direction](../decisions/APPLICATION_ARCHITECTURE.md#http-ownership-and-scope). Historical [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/clonker) net/http_transport.py begin detaches a matching idle socket into exclusive use, poll ages idle sockets separately. devices/roku.py release retains a target and bounded compensation attempts. net/web.py _build_response and poll serve editor and remote pages with cooperative progress. Preserve those responsibilities and responsiveness. Neither CircuitPython send pacing nor a single-client browser loop is a Linux requirement. See firmware/tests/test_http_transport_recovery.py, test_roku_hold_recovery.py and test_http_pipelining.py for historical controls. No historical hardware tests run.

## Reproduce

Cloud Linux 6.18.64 x86_64 glibc 2.41 CPython 3.12.14, preinstalled httpcore 1.0.9, h11 0.16.0, AnyIO 4.14.2, certifi 2026.10.19, idna 3.18 and HTTPX 0.28.1 for the 018 control. Use [018's disposable environment](018_HTTP_COMPARATIVE_EXPERIMENTS.md#reproduction) and run from root with loopback permission.

```sh
export PYTHONPATH=.:engineering/probes
python -B engineering/probes/http_019.py --repeat 5
python -B engineering/probes/http_019.py body-overlap --offsets .0555 .0565 .057 --repeat 10
for i in 1 2 3 4 5; do python -B engineering/probes/http_018.py simultaneous natural; done
python -B engineering/probes/pipeline_018.py
timeout 90 python -B -m unittest qualify_010 qualify_011 qualify_014
```

[019 probe](../probes/http_019.py) also accepts integrity, cancel or life separately. Plain numeric IPv4 HTTP/1.1. A child process logs connection serial and request key after reading headers (upload also requires 4096 body bytes). Parent samples after 10 ms, reports distinct connections, arrival count and first ten entries. Late arrivals could cross sampling windows. Only synthetic paths, no payload logs. Each retry check is a **different** GET. The probe deliberately revisits broken owners to measure persistence. Never do that with real commands.

## Response integrity

One run per cell. Each peer normally returns 200 to check. Both requests recorded in every cell. Core streams were consumed through termination or error. Direct checks has_expired and is_closed before reuse. Pool limit one active and one retained. One-shot always closes. Strict uses Session, fresh h11 state per GET, complete EndOfMessage, trailing_data and idle polling. It is a narrow fixture for known replies, without general persistence negotiation.

| Peer stimulus | One-shot | Pool and direct | Strict |
|---|---|---|---|
| 200 + 403 together | 200 then fresh 200 | check returned 403 | rejected 38 buffered bytes, kernel queue 0, fresh 200 |
| 200 + junk | fresh 200 | protocol error only on check | rejected 8 buffered bytes, queue 0, fresh 200 |
| extra 403 after 20 ms, wait 50 ms | fresh 200 | expired, fresh 200 | 38 queued, retired, fresh 200 |
| same delayed 403, check immediately | fresh 200 | check returned 403 | queue 0 before check, check returned 403 |
| 103 then 200 | final 200 | final 200, reused | saw both, reused |
| chunked plus Content-Length | accepted | accepted and reused | explicitly rejected, replaced |
| conflicting lengths | protocol error | protocol error, replaced | parser rejection, replaced |

The delayed peer writes the extra final before reading check. In the race the later legitimate 200 can already be queued by the time the false final is consumed. Timing and segmentation vary. These are deliberate protocol violations, with no evidence of such equipment behavior.

Core HTTP/1.1 cycles h11 after both directions finish. Its public status, headers, raw stream, trace, network stream and expiry checks cannot certify an empty parser. Socket readability may miss bytes in either backend or parser buffers. The strict fixture measured both parser and kernel directly. Private h11 state inspection through core would couple correctness to library version and still lose the delayed race.

Require terminal framing even on disposable exchanges. Reject conflicting framing including TE + CL, unsupported upgrades or encodings, truncation and over-budget replies. Honor close and version semantics. On reuse check idle age and readability, reject visible unsolicited data, validate expected reply shape where the adapter can. Separate non-success status from malformed transport. Choose isolation for known unreliable peers or high consequences. Neither sleeping nor parsing proves association with an arbitrary peer. One-shot isolates the next exchange but cannot authenticate the current final.

## Why cancellation can exhaust a pool

The original shared-loop control reproduced on **5/5 each** HTTPX and core. The simultaneous waiter timed out, the holder was cancelled and check timed out. All ten natural checks succeeded. The separate-process trials show two distinct signatures. References below are to [httpcore 1.0.9](https://github.com/encode/httpcore/tree/1.0.9/httpcore).

1. **Interrupted release.** In _async/http11.py, a header failure calls _response_closed under AsyncShieldCancellation. On a body failure HTTP11ConnectionByteStream closes itself, then PoolByteStream in _async/connection_pool.py releases the request. Both stream wrappers set their closed flags before awaited cleanup. _response_closed acquires the state lock before returning to IDLE or calling aclose. _synchronization.py shields with an AnyIO cancel scope. Native asyncio Task.cancel can still interrupt the checkpoint in AnyIO's asyncio Lock.acquire. Injecting cancellation at response_closed.started produced response_closed.failed and ACTIVE even with direct ownership. If interrupted later, aclose may already have set CLOSED before awaiting the network close. A failed trace alone does not establish a stranded slot.
2. **Reservation race.** Pool _assign_requests_to_connections can replace the closed holder by appending a new AsyncHTTPConnection and signalling a waiting request. If waiting times out at handoff, handle_async_request removes the request and reassigns, without explicitly releasing its unstarted reservation. In _async/connection.py an unstarted HTTP/1 connection with no connect failure reports CONNECTING, unavailable, neither idle, closed nor expired. It still counts toward max_connections. This source path explains the observed CONNECTING with zero requests and completed holder cleanup. Exact interleaving inferred from public state and trace, without instrumenting private scheduling. CONNECTING alone does not prove a socket opened.

Upstream [#1093](https://github.com/encode/httpcore/issues/1093) reports lost pool capacity and [#1115](https://github.com/encode/httpcore/issues/1115) describes interrupted stream close. Both appeared open at review. Related evidence, no claim that every reproduction has identical cause or that other versions behave identically.

### Recovery evidence

Core timeouts in ms were 500 connect/write, 60 read, 25 ordinary pool, 1000 outer. Output includes primary outcome, ms, body count, last trace events, waiter, owner state before checks, three old results, explicit close ms and three replacement (status, ms) pairs. Connection repr added for the final body run only, never used for control.

- Five rounds, 125 trials. Cancel before first task turn (both) and after 10 ms waiting behind a holder (pool) yielded no corresponding peer entry. Stalled 16 MiB upload cancelled around 30 ms showed body send failure with a peer prefix. Body cancellation around 25 ms saw one of two response bytes. Natural read timeout and these in-flight cancellations left direct closed and pool able to replace. Peer recorded the original headers. A missing final never means unsent.
- Header cancellation at 55/60/61/65 ms stranded ACTIVE in 1/20 direct and 3/20 pool, all at 61 ms. The separate waiter variant (start after 5 ms, pool budget offset minus 5 ms, cancel holder after waiter returns) recovered 20/20 on the original pool. Some waiters actually arrived. Timing outcomes are observations, not probabilities.
- Trace-triggered cancellation during timeout cleanup and separately during complete-response release each stranded both models 5/5. In the latter the pool also reported one active request. Direct returned ConnectionNotAvailable on all three old checks for both closed and stranded states. Stranded pools returned three PoolTimeouts. Owner aclose followed by fresh construction succeeded **375/375** checks. Explicit close p95/max 0.202/0.439 ms, first replacement request 1.789/3.736 ms. Excludes prior stream unwind and separate owner construction.
- Body overlap starts a waiter after 5 ms. An initial 54/55/56 ms sweep had no stranded slots in 24 trials. Final 55.5/56.5/57 ms sweep left **8 ACTIVE and 6 CONNECTING in 30 trials**. The other 16 recovered including three with failed close traces. An additional ten body cleanup injections left ten ACTIVE. After 150 ms rest each of the 24 stranded pools failed three more checks without peer arrivals. All 120 replacement checks succeeded. Idle expiration applies to idle state only. Persistence demonstrated over this window, no infinite wait test.

**Recovery rule to test next.** Bound admission outside the library. Mark the generation unusable on ambiguous cancellation or cleanup failure. Stop the writer, observe task termination, close the whole owner in separately supervised cleanup, then replace for new work. Pool aclose detaches connections but does not reconstruct bookkeeping or make a damaged response close retryable. Drop the instance. Retain cleanup tasks through shutdown, report overruns and prevent concurrent old/new sends if teardown stalls. Repeated cancellation of the supervisor and stuck close remain unqualified. No timing workaround or automatic replay.

## Lifecycle cost and ownership

Ownership determines who admits, orders and closes. Reuse keeps a healthy stream between operations. Pooling allocates streams among requests. Lifecycle mechanisms implement adapter policy independently of routing.

Three ports, A A B C A repeated 100 times per row, 50 ms pause every five rounds. Only completed work eligible for retirement. Switch closes on destination change, idle sweeps all owners aged at least 30 ms before each admission, long leaves them open across pauses (five-second library expiry, direct without explicit age check here). No proactive timer. 500 recorded pings and 500 successes per row. Latency includes stream entry to exit and connect, excludes owner construction, external retirement and sampling. Fixed order, warm imports.

| Owner / policy | New / reused | Request median / p95 ms | Peak client fd | RSS start / peak during / settled KiB |
|---|---:|---:|---:|---:|
| direct switch | 301 / 199 | .766 / 1.024 | 14 | 38152 / 38220 / 38228 |
| direct idle | 60 / 440 | .250 / 1.055 | 16 | 38248 / 38308 / 38320 |
| direct long | 3 / 497 | .242 / .560 | 16 | 38332 / 38356 / 38364 |
| pool switch | 301 / 199 | .863 / 1.274 | 14 | 38368 / 38368 / 38368 |
| pool idle | 60 / 440 | .563 / 1.155 | 16 | 38368 / 38376 / 38376 |
| pool long | 3 / 497 | .502 / .911 | 16 | 38376 / 38376 / 38376 |

/proc/self/fd baseline and settled after 10 ms both 13 throughout. Samples between requests miss transient peaks. statm RSS includes earlier uploads, caches and fixture bookkeeping. Small process changes cannot price a connection or establish leak freedom. See 018 for tracemalloc. Idle reuse captures most quick returns here without selector logic. Long retention buys fewer opens during gaps at the cost of occupied sockets. Equipment limits, actual gaps, latency, memory and power determine value.

| Candidate | What comes with it | What Clonker must own |
|---|---|---|
| Direct AsyncHTTPConnection | Single origin, trace, TLS context, raw streaming, idle age and readable-socket test via has_expired. Same core/h11/AnyIO environment as pool. | Smallest async ownership policy here. One caller, check before reuse, explicitly close and reconstruct on expiry or failure. No admission queue. |
| AsyncConnectionPool per endpoint | Same TLS and parser. Lazy expiry, closed/stale removal, replacement, waiting and pool timeout. HTTPX adds URL, cookie and policy machinery described in 018. | Restrict origin externally, bound tasks before checkout, retire whole pool on suspect state. Extra queue and reservation failure mode buy little with one caller. |
| Session + h11 | Existing numeric IPv4 nonblocking TCP, accepted byte records, snapshot, explicit retirement, public parser events and leftovers. Only h11 added for framing. | Most glue. Drive reads/writes, idle maintenance, EOF, parser cycles, persistence, budgets, expiry and cleanup. No built-in TLS or DNS. TLS would need separate handshake, buffering and shutdown work or socket handoff ending Session ownership. |

One-shot closes after every exchange for all three. Proactive expiry needs a serviced timer even without checkout. Recheck idle identity and generation before closing. On changed configuration stop new admissions to the old owner, preserve original operation and cleanup targets, reconcile before replacement and suppress stale state updates. On shutdown stop producers, service necessary releases and await retirement. Keep endpoint and operation counts bounded. Room switches alone invalidate none of these resources.

Cooperative execution favors Session turns. Both async core choices fit an application loop or a dedicated network loop with bounded cross-thread handoff and acknowledged shutdown. Session polling there adds wakeups and latency (018). Blocking workers could own sync core equivalents or drive Session with bounded waits, but cancelling a future cannot stop a call. No sync cancellation equivalence assumed. Defer mixed controls, server and networking comparisons.

## Evidence and limits

Bound source fields and encoded requests before admission. Reserve endpoint, operation and batch capacity before task creation. Limit read increments and streamed accumulation, reject excessive declared sizes early, count actual bytes before retaining, prefer identity encoding. A chunk, parsed head or normalized field already exists when checked. Neither core nor h11 incomplete-event guards guarantee preventive aggregate limits (018). Session receives up to 4096 per service. Its strict fixture checks cumulative input between turns, so a chunk can overshoot. Limit interim replies, trailers and processing time too. Avoid duplicate grammar unless a consumer requires preventive bounds.

For a bounded outcome ring use logical operation, generation, endpoint and connection serials, deadline, phase, attempt, send-start or accepted interval, status and consumed bytes, completion, uncertainty and retirement reason. Keep primary cause and separate cleanup error class/errno, truncate text, count drops, omit secrets and traceback graphs. Preserve cancellation even if cleanup fails. Flight Recorder can consume summaries optionally. Session 9001/9002 and saved writes provide local progress. Core trace cannot give exact accepted bytes, parser occupancy, native call duration or remote execution. Peer IDs here are independent lab evidence. No supported diagnostic change needed.

## Bounded command batches

[Extended 018 fixture](../probes/pipeline_018.py) retains the old before/after controls for comparison only. Prebuild at most two independent bodyless GETs, 512 aggregate request bytes, one Session write and absolute 100 ms budget, one h11 client per slot. Feed only the head, carry trailing bytes forward. Test 103, chunk with trailer and 204. Trial 4096 aggregate received bytes checked after read and before parser feed. Reject excessive declared length, ambiguous or unsupported framing and early finals before aggregate write completion. Retire on every exit. This is deliberately narrower than general HTTP.

All ten cases ran. Ordered 200/204 completed. Injected batch cancellation immediately after first final, ambiguous second framing, excessive second length, truncation and malformed second each preserved 200 with second uncertain. Both GETs arrived in each. Silence left both uncertain. No unresolved slot was replayed. The cancellation is a between-turn injection. Small loopback writes did not force partial acceptance.

For accepted prefix k after stopping the writer, an unresolved slot starting at offset b is uncertain if k > b, otherwise unsent with reliable Session accounting. At the first boundary only slot one is uncertain, one byte farther both are. Unknown progress requires conservative uncertainty. Keep per-slot offsets, final and failure evidence under batch ID. A plausible surplus can still masquerade as a later final.

Start with small known lengths and no-body finals, consider bounded chunking only for demonstrated need. Exclude upgrades, EOF framing, streaming and dependent work. One deadline, cancellation point per turn and retirement eliminate per-slot clocks, queue insertion, cancelled-slot draining and cross-batch resynchronization. Keep safety releases independent. Require explicit adapter eligibility and ordering review even for navigation, volume or queries. No generic assumption of idempotence or benefit.

## Review boundary

26/26 qualify_010, qualify_011 and qualify_014 regressions passed. No production, API, dependency manifest or deferred changes. Required sources and packages available. No target, equipment, browser, TLS or full workload qualification. Seek owner approval for the next application loop versus networking thread comparison, acceptable response isolation and allocation limits, cleanup supervision tests and whether batch qualification merits further work. Leave library, execution, numeric limits, framing and interfaces open.
