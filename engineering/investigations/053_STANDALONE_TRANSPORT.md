# 053 — Standalone TLS and WebSocket qualification

Cloud experiment for owner review under [052 Stage A](052_LG_WEBOS.md#a--controlled-transport).
Only synthetic data on IPv4 loopback. No Clonker runtime imports, credentials,
LG protocol implementation, household traffic, Pi installation or deployment.

## Reproduce

Linux 6.18.64 x86_64, glibc 2.41, CPython 3.12.14, OpenSSL 3.5.8,
websockets 16.0 asyncio client and cryptography 50.0.0 for temporary
test CAs and leaves. Packages were available on this host. Use an isolated
engineering environment with these two Python packages. Keep them out of
production requirements. Assertions must be enabled. From the checkout root
run the [driver](../probes/qualify_053.py) with its [peer](../probes/peer_053.py).

```bash
for scheme in tls ws wss; do
  python -Bu -W always::ResourceWarning -m engineering.probes.qualify_053 --scheme "$scheme" >"/tmp/full53$scheme" 2>&1 &
done
wait
python -Bu -W always::ResourceWarning -m engineering.probes.qualify_053 --scheme wss --growth
```

Inspect **each** log for final counters, percentiles and exceptions. Shell
wait alone can hide a failed child. Omit --scheme for sequential operation.
--quick does one of each. --growth is a separate pairs-only GC diagnostic.
The three processes shared the host. Timing includes peer scheduling.
Each scheme has one event loop. Fault injection runs on new connections.
No queue, real ticket, equipment result, boot revision or firmware applies.

The installed distribution declares Python >=3.10 and no required packages.
The probe uses Python 3.11+ asyncio APIs. This command retrieved the cp313
manylinux2014_aarch64 wheel for the [recorded target](../../docs/PLATFORM.md)
(Pi OS Lite Trixie, 64-bit ARM, CPython 3.13.5).

```bash
python -m pip download --no-deps --only-binary=:all: --platform manylinux2014_aarch64 --python-version 313 --dest /tmp/wheels53 websockets==16.0
```

## Workload and interpretation

- Per scheme run **100 pairs** of simultaneous connections representing
  control and pointer, each with its own listener and reader. Reuse prepared
  contexts across trials. Secure roles use different trust domains concurrently.
  Raw TLS uses a four-byte length and split echo with exact UTF-8 bytes,
  then orderly EOF. No upgrade or frame code runs in that exchange.
- **20 each** per applicable scheme, each followed by one fresh healthy
  exchange. All three cover pre-expiry, refusal, stalled TCP (filled Linux
  accept queue), TCP cancellation, cancellation before socket transfer,
  after open, in read, send and close, blocked send, mid-send RST, drop
  after complete receipt, idle disconnect, trickle, stalled close, injected
  EINVAL 22 at write entry and simulated second allocation failure at
  handoff after the first role sent. That extra first role must still
  finish. Neither injection reproduces a native platform failure.
- TLS and WSS add stalled and cancelled negotiation, rejected cross-trust,
  wrong name, expired leaf and successful replacement with the second
  CA and leaf. Explicit CERT_REQUIRED and hostname checking through
  create_default_context with dedicated roots. Failed verification precedes
  application exchange. TLS also truncates a six-byte application body
  after two bytes. Require IncompleteReadError with that prefix even if
  SSL gives no separate truncation error.
- WS and WSS add invalid accept, redirect to a recording sink, stalled
  and cancelled upgrade, unrelated ID flood, masked server frame, invalid
  high length bit, 8193-byte message, invalid UTF-8, fragmented PING and
  reserved opcode. WSS adds downgrade. The high length bit hits the
  8192-byte limit first (1009 like oversize). Invalid text gives 1007,
  the other malformed frames 1002. These are peer-observed client CLOSE
  codes. The length test cannot establish independent canonical encoding
  enforcement. A preconnected socket prevents redirect following (ValueError).
  No ambient proxy, compression or periodic client heartbeat.
- Each WS pair splits the 101 and coalesces its tail with a fragmented
  message split inside a UTF-8 character. The peer requires masked frames
  and distinct masks within each healthy exchange. It checks automatic
  PONG after 25 ms application idle, **inside** a fragmented outbound send
  before allowing continuation, and before the reply. Healthy close echoes
  1000. Short controlled idle isolates control handling. It says nothing
  about minutes of retention or equipment heartbeat requirements.
- One synthetic request carries id=1. The reader ignores id=0, awaits
  id=1 after a 45 ms delay and checks its body. An independent absolute
  20 ms timer must advance during every healthy wait. A flood or trickle
  cannot renew the deadline. No JSON or SSAP inference. The same timer
  samples stalls, failed opens, teardown and recovery.

## Results

Every case produced its expected primary outcome. No diverted sink
connections, observed replay, missing recoveries or ResourceWarnings.
Counts include extra control exchanges during allocation failure.
TCP counts successful client connects excluding the queue filler.
Upgrades count requests including rejected ones. Messages count complete
application requests read by the peer, independent of client completion.

| Scheme | Cases × 20 | TCP | Upgrades | Messages | PONGs checked | Fresh successes | Wall / process CPU s |
|---|---:|---:|---:|---:|---:|---:|---:|
| TLS | 24 | 1100 | 0 | 800 | 0 | 480 | 43.514 / 5.284 |
| WS | 28 | 1260 | 1220 | 860 | 1220 | 560 | 70.870 / 4.103 |
| WSS | 35 | 1540 | 1400 | 1020 | 1380 | 700 | 83.481 / 8.879 |

TLS 1.3 with TLS_AES_256_GCM_SHA384 on every completed secure open.
SSLCertVerificationError codes 20 (issuer), 62 (name), 10 (expiry).
Stalled negotiation uses a plain peer that consumes the first byte
and stops. TCP and protocol setup share an outer two-second guard.
The fault budget is deliberately short at 60 ms, with one second for
the internal SSL handshake and 400 ms for SSL shutdown. Wall-clock
figures below are monotonic milliseconds. Setup combines TCP and TLS
where applicable plus WS upgrade when present. Overrun includes the
already-expired case, timed faults and abnormal WS close. Cleanup starts
at finalization after the primary result and includes peer settlement.
Timer gap measures consecutive callbacks, lateness measures drift from
an absolute schedule. Percentiles use floor((N−1) × fraction).

| Scheme / metric | N | Median | p95 | p99 | Max |
|---|---:|---:|---:|---:|---:|
| TLS setup | 960 | 2.710 | 6.047 | 9.520 | 82.719 |
| TLS overrun | 120 | 0.836 | 2.179 | 4.140 | 5.625 |
| TLS cleanup | 1180 | 0.231 | 1.037 | 66.374 | 130.164 |
| TLS gap | 2175 | 20.140 | 21.637 | 24.280 | 90.258 |
| TLS late | 2175 | 0.803 | 2.447 | 7.145 | 72.693 |
| WS setup | 1140 | 2.188 | 4.152 | 8.527 | 51.814 |
| WS overrun | 140 | 0.929 | 2.684 | 4.325 | 5.290 |
| WS cleanup | 1340 | 0.354 | 61.490 | 121.499 | 125.295 |
| WS gap | 3543 | 20.149 | 21.437 | 24.814 | 92.107 |
| WS late | 3543 | 0.780 | 2.068 | 6.561 | 73.007 |
| WSS setup | 1300 | 4.674 | 9.844 | 14.998 | 37.354 |
| WSS overrun | 160 | 0.745 | 1.917 | 2.691 | 5.880 |
| WSS cleanup | 1620 | 0.500 | 61.300 | 121.028 | 166.898 |
| WSS gap | 4174 | 20.149 | 21.351 | 24.016 | **110.390** |
| WSS late | 4174 | 0.719 | 2.077 | 6.964 | 91.555 |

The 100 ms overrun and 1 s cleanup limits held. The separate loop
responsiveness screen flagged WSS despite p99 lateness below 20 ms.
The original samples lack phase attribution. Added case and iteration
reporting for future gaps above 100 ms and reran the entire WSS matrix
alone with resource checks once per case.

```bash
python -Bu -W always::ResourceWarning -m engineering.probes.qualify_053 --scheme wss --light
```

All outcomes and 700 fresh exchanges repeated. Across 4180 ticks the
p99 lateness was 7.936 ms, maximum 105.708 ms. A 124.698 ms gap occurred
during healthy pair 97. Maximum overrun was 22.632 ms and cleanup
125.779 ms. Reducing sampling and removing competing probes did not
clear the excursion. Scheduling, collection and native work remain
possible contributors. No cause established.

### Flow control and retirement

During development a single 4 MiB TLS submission could drain before
the stalled receiver caught up. Even chunked writes with one final drain
could move backlog below the visible SSL buffer. The retained test uses
64 KiB chunks with drain per chunk or one fragmented WS send, 8192-byte
socket buffer requests and write high water. On each timeout and send
cancellation the visible buffer exceeded 8192 bytes. Each such peer and
each RST peer consumed exactly 1024 verified payload bytes before stopping.
This measures application reads only. The post-receipt drop instead
consumed a full request without delivering a reply. RST during send
produced ConnectionResetError on TLS and ConnectionClosedError on WS/WSS.
The TLS wait_closed path also reported 20 resets, counted separately.

**Close requires an independent budget.** In development a backpressured
WS close was still waiting in send_context → drain at the three-second
watchdog despite close_timeout=60 ms. A silent close peer without backlog
gave abnormal closure 1006. The retained finalizer bounds close at 120 ms,
aborts the asyncio transport on expiry and joins wait_closed. This required
40 WS and 20 WSS explicit aborts. Revalidate access to the connection's
transport on upgrades. Cancellation of fragmented send is destructive.
Never resume the fragmented message or reuse that channel. Treat the
outer three-second watchdog as a probe failure, never as successful cleanup.

The probe owns each raw socket until handoff, then closes via the returned
writer or connection. It checks remaining raw descriptors on failed opens,
aborts failed streams, releases peer gates, joins peer tasks and closes
listeners. An independent sink stays live. After every primary iteration
and recovery the counts returned to 8 fd directory entries (including
the transient listing fd), three socket links including loop machinery
and sink, and two tasks (driver and timer). No outstanding peer owners
detected. Socket links exclude unowned kernel TIME_WAIT. The probe stores
timing samples, so RSS includes growing diagnostic lists and both endpoints.

| Drained RSS KiB | Start | Pair 10 | 40 | 70 | 100 | End |
|---|---:|---:|---:|---:|---:|---:|
| TLS | 33300 | 35852 | 35916 | 35960 | 35972 | 39124 |
| WS | 33300 | 33668 | 33880 | 34000 | 34060 | 34804 |
| WSS | 33304 | 39480 | 42460 | 45764 | 45788 | 46320 |

No process swap observed. All three increased across equal blocks.
WSS grew most, flattening in the last block. In the additional WSS
100-pair diagnostic, full GC at 10/40/70/100 reduced tracked client
connections and SSLObjects from 3/15/13/12 **each** to zero each time.
After collection RSS was 39260/41372/42220/42276 KiB. This supports
collectible cycles as one contributor. Allocator retention, warm-up and
long-term growth remain open. Do not add production forced collection.

## Recommendation and next gate

Keep [052's historical distinctions](052_LG_WEBOS.md#what-failed).
The G1 WS record was excellent. Den C6H WSS saw roughly ten-second
native sends even for PONG, fast EINVAL sensitive to execution context
and second-wrap MemoryError. CircuitPython shared TLS trials also had
a 1537.8 ms native call despite successful upgrades. Linux let independent
timers run during stalls here. Public asyncio timings cannot isolate
native send duration, offsets or remote effect. Simulated entry faults
test containment only. These peers omit the real scheduler, Wi-Fi, TV,
credential exchange and pressure history. **The Gremlin remains unresolved.**

1. Keep standard TLS streams. Shared, scoped context preparation,
   sanitized verification codes, absolute budgets and reliable disposal
   have value if repeated consumers emerge. Reuse only within one identity
   and trust policy, replace on rotation. Defer a thin module until those
   obligations justify maintaining an API. WSS should receive the context
   and expected identity directly. Avoid double wrapping, readiness loops
   and a global mutable trust cache.
2. Retain websockets 16.0 as a candidate subject to independent abort,
   bounded message and queue sizes, one reader and serialized writes per
   role, explicit socket destination, disabled proxies and no automatic
   retry. Shared transport should expose phase, local handoff time,
   primary exception class/code, deadline, cleanup and unresolved ownership.
   Keep URLs, payloads and credentials private. LG should validate child
   destinations against the original endpoint, reject downgrade and own
   authorization, generation, idle and recovery policy.
3. Keep response-aware completion inside LG where practical. Register
   one generation/ID waiter before send, record local completion, then
   await the matched result while unrelated work runs. Preserve the
   wait origin at transmission, prediction separate from confirmation,
   and pointer local-only acceptance. A negative reply stops continuation.
   Missing reply or interrupted send means uncertain effect. Never replay
   or silently restart. Review any necessary neutral timing contract
   separately. Keep Denon, Roku and generic HTTP lean and the Dumb Queue
   protocol agnostic. Honor global cancellation including protected
   releases, settle each waiter once, retire child then parent, fence
   unsettled owners and recover progressively with fresh work.
4. Before equipment, seek separate authorization for an isolated Pi
   environment. Verify exact OS, Python, wheel, OpenSSL, verification
   flags and clock. Repeat full Stage A with normal and light sampling,
   compare idle and loaded controls, longer idle PINGs, three equal
   churn blocks and ten-minute drains. Correlate gaps with GC, per-thread
   CPU, scheduling and memory pressure. Capture system available memory,
   swap, socket states and descriptor ownership using [052 D](052_LG_WEBOS.md#d--measure-throughout).
   Resolve excursions before promotion. Keep credential-free TV trust
   inspection, simulated adapter, G1 and C6H trials and integrated RUN
   and CONFIG qualification under distinct later approvals.

## Existing regression

390 tests passed in 200.537 s, including lifecycle, persistence,
CONFIG HTTP and Test Remote. No browser or equipment tests run.

```bash
PYTHONPATH=.:engineering/probes timeout -k 5 480 python -B -W error::ResourceWarning -m unittest -v qualify_{010,011,014,015,022,023,025,028,030,031,033,034,035,036,037,038,039,040,041,042} engineering.probes.qualify_{046,047,048,049}
```
