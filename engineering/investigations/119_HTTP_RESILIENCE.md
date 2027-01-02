# Chapter 21 — The Monster Learns to Shake Hands

## Assignment 119 — HTTP Transport Resilience Investigation

**For owner review.** Test a Roku Session with **1.5 s connect, 2 s total,
zero retries** in a subsequent assignment. The current half-second limit
can abandon a recoverable TCP open before the normal first SYN retransmission.
We reproduced that mechanism on Linux. Whether either household command
would have recovered is unknown. No runtime or deployment change here.

## Evidence boundary

GitHub main and the investigation base matched at `f82794f` (#127).
Only engineering records changed since reported production
`574444dc77c257de88f4890bfc9b2a158121890c`.
[118 acceptance](../assignments/118_TIME_SNAPSHOT.md) records household
`287adc27` and Chapter 20 closeout. The reported target is Zero 2 W,
Raspberry Pi OS Trixie under systemd. The [unit](../../deployment/clonker.service)
runs physical input via the application venv. [Deployment checks](../../deployment/appliance.py)
verify applicable pins. Neither proves current live state.

[Requirements](../../requirements.txt) and this Cloud interpreter agree on
httpcore[asyncio] 1.0.9, h11 0.16.0 (HTTP framing), certifi 2026.10.19
(CA bundle, unused for plaintext), AnyIO 4.14.2 and idna 3.18 (no hostname
conversion needed here). typing_extensions 4.16.0 applies below 3.13.
No sniffio installed here. No HTTPX, aiohttp client, TLS, proxy, WebSocket
or separate event loop in this path. aiohttp serves CONFIG.
[026](026_PI_HTTP.md) independently records those five pins and the marker
exclusion on a **development Pi**, Linux 6.18.65+rpt-rpi-v8, Python 3.13.5.
Production versions and kernel settings remain owner-reported or unknown.
For live reconciliation only, one read-only Termius block follows. It
prints revisions and versions without dumping the household or environment.
Disk contents may differ from modules already loaded in a running process.

```sh
(
set -e
uname -r
grep '^PRETTY_NAME=' /etc/os-release
systemctl show clonker.service -p ActiveState -p MainPID -p ExecMainStartTimestamp -p FragmentPath -p WorkingDirectory
sudo cat /opt/clonker/deployment/revision
sysctl net.ipv4.tcp_syn_retries net.ipv4.tcp_syn_linear_timeouts
cd /opt/clonker/app
sudo -u clonker-svc /opt/clonker/.venv/bin/python -B -s - <<'PY'
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from clonker.main import _candidate
print(sys.version)
for name in "httpcore h11 anyio certifi idna typing_extensions sniffio".split():
    try:
        print(name, version(name))
    except PackageNotFoundError:
        print(name, "absent")
print("household", _candidate(Path("/opt/clonker/data/config.json").read_bytes()).revision)
PY
)
```

## Capture 18

Owner transcription of `clonker-capture 18.txt`, Jan 1 2027 around 22:34 CST,
485 records, zero reported loss. No raw record audit or packet trace.

|Invocation|Fresh generation|Observed result|Next independent success|
|---|---|---|---|
|24 NAV RIGHT after 23 Roku successes|16|516.940 ms|25 / 17, 166.697 ms|
|41 HOME after ordinary retirement of 22|23|515.590 ms|42 / 24, 161.333 ms|

Both failed in connect_tcp with ConnectTimeout, unsent, clean retirement.
Neither used a stale stream. Both dispatched within 1 ms. 32/34 HTTP
exchanges succeeded, all ten Denon commands were accepted, peak queue
depth two, none outstanding, maximum sampled lateness ~3.714 ms. Little
support for sustained scheduling overload. Sampling cannot exclude a short
stall. Elapsed exchange time includes work outside the connect clock.

43 was admitted ~140 ms after 42, waited 24.156 ms, reused 24 and got
200 in 41.939 ms. Completions ~43 ms apart explain rapid Home indications.
No evidence of replay of 41. Intent behind the two requests is unknown.
44 got 200 on 25 in 58.979 ms. Recovery required no restart.

**Separate hypothesis.** Selective Custom Action rotary recovery verified
21 acquired events, oldest ~3,754 µs, check ~1,119 µs. No global recovery.
About 26 minutes and numerous successes intervened. No GPIO dependency in
the connect path. Shared scheduling alone establishes no causal link.
Reserve Captures 15–17, button intent and cross-subsystem effects for
separate work. No Runtime Reset.

## Ownership and clocks

[main](../../clonker/main.py) runs asyncio.run. [DeviceRouter](../../clonker/device_router.py)
prepares one persistent Session per numeric IPv4 endpoint, shared by routes
to that endpoint. execute → _execute → [Roku.execute / _execute](../../clonker/devices/roku.py)
serializes taps with holds and due releases, then calls DeviceRouter._request
→ [Session.request](../../clonker/net/http.py) with discard=True. Queue,
adapter lock, prior retirement reobservation and release scheduling can
precede the exchange clock. Discard still drains and validates the response.

1. Limits defaults pass unchanged. After admission, start + 2 s on the loop
   clock covers preparation, stale checkout, connect, send, receive, validation
   and stream exit. Single writer task _exchange uses AsyncHTTPConnection.stream
   directly. No pool, checkout queue or pool timeout. Stale retirement observation
   takes at most the smaller of remaining budget and 500 ms.
2. [httpcore connection](https://github.com/encode/httpcore/blob/1.0.9/httpcore/_async/connection.py)
   takes the connect extension **0.5 s** per attempt in _connect. retries=0.
   [AutoBackend](https://github.com/encode/httpcore/blob/1.0.9/httpcore/_backends/auto.py)
   selects asyncio's [AnyIOBackend](https://github.com/encode/httpcore/blob/1.0.9/httpcore/_backends/anyio.py)
   via sniffio if present or asyncio fallback. [fail_after](https://github.com/agronholm/anyio/blob/4.14.2/src/anyio/_core/_tasks.py)
   wraps the open. Its own caught cancellation at expiry raises TimeoutError,
   mapped to ConnectTimeout. Other OSError or BrokenResourceError maps to
   ConnectError. A timeout class alone cannot identify the underlying wire event.
3. [AnyIO connect_tcp](https://github.com/agronholm/anyio/blob/4.14.2/src/anyio/_core/_sockets.py)
   schedules one numeric target in a task group. The 250 ms Happy Eyeballs
   stagger cannot launch a second address here. [AsyncIOBackend](https://github.com/agronholm/anyio/blob/4.14.2/src/anyio/_backends/_asyncio.py)
   awaits [loop.create_connection → _connect_sock](https://github.com/python/cpython/blob/v3.13.5/Lib/asyncio/base_events.py).
   Linux default [selector loop](https://github.com/python/cpython/blob/v3.13.5/Lib/asyncio/selector_events.py)
   uses nonblocking sock_connect, writable notification and SO_ERROR on
   in-progress connect. Linux owns handshake and retransmission. asyncio
   closes an interrupted pending socket. Once connected, AnyIO wraps the
   transport and httpcore drives [HTTP/1.1](https://github.com/encode/httpcore/blob/1.0.9/httpcore/_async/http11.py)
   with h11. Read and write each get 500 ms per backend I/O call. Progress
   can renew these waits but cannot renew the absolute deadline.
4. asyncio.wait observes remaining time without auto-cancelling. On unfinished
   writer Clonker raises TimeoutError, fences the generation and cancels it.
   Trace checks time before sends and validated_at must precede deadline even
   if the waiter wakes late. External cancellation normally propagates through
   Session. Router interprets the saved result. Send start conservatively marks
   possible delivery. Before that, unsent. Afterwards, uncertain without a
   timely complete response. A completed writer can survive observer cancellation
   as response evidence. HTTP status acceptance is separate. Never replay on
   a missing reply.
5. Retirement detaches synchronously. Independent _finish joins the writer
   then closes the owner. A separate 500 ms observation can extend caller time
   beyond two seconds. Overdue sets evidence, pending cleanup blocks replacement,
   failed close keeps the fence. Cancellation of an observer cannot cancel cleanup.
   These are cooperative deadlines, no hard wall-clock guarantee. Preserve
   HTTP_START, HTTP_RESULT, retirement, 9101/9102 and first native failure.

## TCP and cancellation interpretation

Linux 6.18 [tcp_connect_init and tcp_connect](https://github.com/torvalds/linux/blob/v6.18/net/ipv4/tcp_output.c)
initialize and arm retransmission with [tcp_timeout_init](https://github.com/torvalds/linux/blob/v6.18/include/net/tcp.h),
normally TCP_TIMEOUT_INIT = 1 × HZ, about a second. BPF policy can override
it. [tcp_syn_retries and tcp_syn_linear_timeouts](https://docs.kernel.org/6.18/networking/ip-sysctl.html)
govern retry count and spacing (Cloud 6 and 4). Neither makes a normal first
retry fit 500 ms. Timer rounding, route and neighbor state and actual packet
transmission matter. No Pi packet timings or downstream kernel audit.

* **Supported interpretation.** Correct enforcement of a restrictive application
  timer best fits both durations and trace phases. Cancellation at half a second
  normally deprives Linux of the first retransmission. The extra 16 ms need
  not be network time. There is no evidence of a two-second timer firing early.
* **Genuine network failure remains possible.** A sustained outage could fail
  either budget. A lost SYN or SYN-ACK, neighbor delay, wireless contention
  or busy device could instead resolve in time. Subsequent successes cannot
  discriminate these cases.
* **Software defect remains unproven.** Socket readiness, protocol setup,
  task-group exit and deadline callbacks can race. A handshake can finish
  before userspace receives a stream. Timing out that open can still satisfy
  the library contract. No evidence of a premature cancellation or lost
  readiness notification. The two ordinary timers are far apart on a fresh
  attempt. Coincident external cancellation deserves a separate test.

[AnyIO #1364](https://github.com/agronholm/anyio/issues/1364) specifically
reports 4.14.2 can lose ownership of an already connected stream when outer
cancellation interrupts task-group exit. The pinned source clears the error
list without closing that winner on this path. A clean Session retirement
cannot certify closure of a stream never handed to httpcore. This is a
cleanup hazard, no proof of a spurious timeout or leaked Pi socket.
[4.16.0 release notes](https://github.com/agronholm/anyio/blob/4.17.0/docs/versionhistory.rst)
also address same-turn native Task.cancel being swallowed by CancelScope.
[4.17.0 source](https://github.com/agronholm/anyio/blob/4.17.0/src/anyio/_core/_sockets.py)
force-closes the winner on exceptional exit. These 4.x candidates fit
httpcore's AnyIO range subject to separate Python, pin and behavior checks.
[httpcore 1.0.9](https://github.com/encode/httpcore/releases/tag/1.0.9)
was the latest release checked. Its h11 dependency fix supplies no new
connect recovery. No upgrades tested.

## Controlled evidence

Run `python -B -m engineering.probes.http_119` from the root on isolated
Linux with the pins. [Probe](../probes/http_119.py) fills its own ephemeral
loopback listen(0) queue with one completed connection, then accepts that
filler at 350 ms (outer case 2.5 s). This delays establishment on this kernel.
Merely delaying HTTP response or accept on an empty queue would not.
The probe observes loop.sock_connect and temporarily substitutes retries=1
only in retry, lost and outer cases. One process, no device or network
configuration. Linux backlog semantics vary. Treat unexpected immediate
connects as an unsuitable fixture. Four-second case guard.

Cloud Linux 6.18.64, CPython 3.12.14, versions above. Representative run,
seconds from operation start. Requests count complete POST heads at fixture.

|Case|Open starts|Elapsed|Result|Requests|
|---|---|---:|---|---:|
|Default|.004|.506|ConnectTimeout, unsent|0|
|Connect 1.5|.007|1.038|200|1|
|Bare asyncio sock_connect|.000|1.003|TCP_INFO total_retrans = 1|0|
|One retry, .5 per attempt|.001, .502|.503|200|1|
|Same, peer closes after POST|.001, .502|.503|RemoteProtocolError, uncertain|1|
|One retry, 1.5 per attempt|.004, 1.506|2.004|outer TimeoutError, unsent|0|
|Cancel pending writer via caller at .1|.001|.103|CancelledError, unsent|0|

All HTTP retirements reported closed. Each case had zero net /proc/self/fd
change after 50 ms. This samples pending cancellation, not #1364's narrow
handoff window. Native TCP_INFO measures the bare socket only. Single-open
HTTP timing is consistent with the same recovery. No wire capture, Pi timing
claim or estimated household success rate. Existing focused
`python -B -m engineering.probes.qualify_025` passed 15/15, descriptors 8 → 8.

## Decisions proposed for review, in order

1. **Change one policy value first.** In a separately authorized trial,
   construct Roku's persistent Session with Limits(connect=1.5). Leave
   shared defaults alone pending evidence from other consumers. Include
   generic aliases sharing that owner per [038](038_ROKU.md). No extra
   delay on healthy opens, roughly half a second left for everything else
   at the limit, less after stale cleanup. A black hole can now occupy the
   endpoint a second longer, defer a keyup, accumulate taps or allow an
   old press to execute after a user presses again. Review that tradeoff
   before shipping. Keep delivery, priority and hold policy in the adapter
   and generic deadlines and retirement in Session.
2. **Qualify dependency maintenance independently.** Exercise #1364 and
   overlapping cancellation on pinned and prospective fixed versions before
   selecting an upgrade. Keep read/write limits and total unchanged. No
   evidence of stalled I/O after establishment. Socket options in this
   backend apply after open. TCP_NODELAY is already normal, keepalive probes
   concern established streams, and changing SYN counts cannot rescue a
   socket already cancelled. No backend replacement, sysctl tuning or pings.
3. **Reserve one native retry as an alternative.** _connect catches only
   ConnectError and ConnectTimeout before HTTP transmission, including
   potentially futile immediate refusals. First delay zero, then .5, 1, 2 s
   geometrically. Each gets a fresh connect allowance. No retry of request
   writes, response reads or stale reused sends. Clonker's unchanged writer
   deadline covers attempts and sleeps and guards sends. No independent
   total inside httpcore. Two .5 s attempts can beat the kernel in this
   fixture but create two sockets and neither normally gets a SYN retry.
   The retry preserves send certainty here **but obscures attribution**.
   Operation.primary retains the first connect timeout even on success.
   In lost, 9101 would pair that timeout with uncertain delivery instead
   of identifying the later protocol error. Outer also retained the inner
   failure. Before enabling retries require bounded attempt evidence and
   separate terminal cause in the transport, one invocation and generation,
   no replay or queue re-entry. Do not simply enable retries.
4. **Keep one-second retention.** [017](017_HTTP_LIBRARY_INVESTIGATION.md)
   records variable legacy reuse at 3 s and failures at 4–5 s.
   [025](../assignments/025_ORDINARY_HTTP.md) reconciles [018](018_HTTP_COMPARATIVE_EXPERIMENTS.md)
   and [019](019_HTTP_CONNECTION_OWNERSHIP.md) with direct ownership.
   [028](028_ROKU_HTTP.md) found both Rokus reused at 250–750 ms and,
   under extended retention, 2 s. Both were stale at 5/10/30 s, all six
   detected and replaced successfully. [030](030_ROKU_POST.md) exercised
   POST retirement too. No established firmware threshold. httpcore marks
   expiry after response close and checks idle readability. Session checks
   availability/expiry and actively retires via call_later even without
   another request. More opens mean more exposure, but longer retention
   helps only qualifying gaps and risks a peer close between check and send,
   turning an unsent failure into uncertainty. Count gaps and stale outcomes
   before a separate retention comparison.

## Focused qualification gate

After approval, reconcile the running baseline, then compare unchanged and
candidate on development Linux and Pi loopback. Repeat current/long/native,
immediate success and refusal, sustained full queue, release near timeout,
caller cancellation before and during handoff, delayed headers/body, lost
response, peer close and idle reuse. Use barriers around successful stream
handoff to exercise cancellation, observe peer EOF, tasks, descriptors and
ResourceWarnings before garbage collection. Run 025 and targeted Roku router
cases from [038](../probes/qualify_038.py). Require one POST at most per tap,
no send after deadline, correct classifications and recorder cause, no
replacement before retirement, ordered next-command recovery and no drift
in healthy latency. Measure delayed releases, queue age and rapid Home pairs.
Reject or revert the single value on ordering, release or cleanup regression.

If ambiguity remains, seek approval for a disposable development network
namespace pair only. Capture timestamped handshake metadata on the isolated
link, suppress just the first SYN in one trial, then all SYNs in a control,
correlate with monotonic trace phases and destroy the test namespaces.
No household capture or production network changes. Only then consider a
short owner-approved ordinary Roku check. Leave Denon and GPIO work separate.
