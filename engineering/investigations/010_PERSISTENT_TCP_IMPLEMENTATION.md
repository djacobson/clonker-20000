# 010 — Persistent TCP implementation

[Session](../../clonker/net/tcp.py) and [standalone qualification](../probes/qualify_010.py). Production loopback passed in the cloud and on the Pi.

## Knowledge transferred

Reviewed [008](008_LINUX_TRANSPORT_LIBRARY_EVALUATION.md), both 009 probes and [Clonker 10000 dfeb911](https://github.com/djacobson/clonker-10000/tree/dfeb911). See 009 for historical measurements. Under firmware/clonker, net/tcp.py supplied the one-owner connector, deadline, handoff and native call timing precedent. devices/denon.py separates successful transmission timing from later receive maintenance. Preserve that distinction and readiness-driven idle service (docs/FIRMWARE_NETWORK.md §9.4 and docs/DEVELOPMENT_HISTORY.md DEN-17C/E, TCP-18B.1). Regression sources under firmware/tests include test_tcp_transport.py, test_denon_switching.py, test_denon_rx_maintenance.py, test_denon_tcp.py and test_denon_adaptive_pacing.py.

Linux poll and SO_ERROR replace repeated connection probes. No historical guard codes, throttle, forced collection or early imports. The separate failures in 008 remain unexplained. Its lost-response GET duplication illustrates why the session has no implicit retries. Higher protocols can own their connections independently.

## Contract for one owner

1. From empty, begin((numeric IPv4, port), deadline) returns a connection record. Absolute times use time.monotonic() seconds. A pending connect needs service through writable completion and SO_ERROR. Identical destination reuses the attempt or connection without extending its budget or checking peer health. Invalid or already expired new requests are rejected before replacement. A valid change retires the old owner first, even during a write.
2. Connected permits one start_write(bytes, deadline) at a time. Keep the returned operation for completion, acceptance and elapsed time (ended minus started). Carry the same end through setup and write for a shared budget. Session.pending identifies unfinished setup or write. A completed write leaves connected true. Admission, local completion and remote effect remain separate.
3. Call service() cooperatively or service(absolute_wake) synchronously, even with no commands. Each turn uses a fresh single-descriptor poll, avoiding persistent registration cleanup or stale events. Read up to 4096 bytes first and offer at most 65536 outbound bytes. These are work limits without rate pacing. Consume returned chunks immediately. None can mean no input or setup progress. A terminal write error can preclude returning input read in that turn. A protocol requiring guaranteed delivery of that input needs interface review.
4. An idle wake simply returns. An expired pending operation raises TimeoutError and retires when serviced. FIN raises EOFError, native errors retain their type and errno. No background timer or cross-thread cancellation. Bound waits by the next owner task and call retire() between turns to cancel. Millisecond rounding, scheduling and syscall delay can overrun deadlines. No hard real-time guarantee.
5. Retirement drops the suffix, releases ownership before one default close without positive linger and leaves the latest records inspectable. Kernel delivery can continue. Never infer rollback or replay on replacement. Only an idle established socket can be taken. The recipient owns mode and cleanup immediately. No DNS, TLS or library handoff policy.

**Evidence.** Diagnostic is the permanent TCP error catalog. 9001 TCP_OPERATION_FAILED annotates the original exception before retirement with phase, time, endpoint, progress and receive context. 9002 TCP_CLOSE_FAILED records secondary errno separately or accompanies a standalone close error. Keep endpoint notes private. Operation records retain the longest send call and counts even for late full acceptance. snapshot() explicitly samples TCP_INFO state byte, FIONREAD and TIOCOUTQ without consuming SO_ERROR. Queue depth cannot confirm command execution. No routine sampling, payload logging or global history.

**Mode decision.** Reused qualify_009.modes for identical M/K exchange controls. Native blocking (timeout None) can wait indefinitely, so only the external process guard bounds that control. Positive timeout uses CPython readiness waits over a nonblocking descriptor and raised TimeoutError on a 20 ms idle receive. Both hold the caller inside synchronous APIs and would require isolation or recomputed budgets and separate receive coordination. Production uses setblocking(False) throughout. The same exchange passed with synchronous service waits and an idle wake returning None. Cooperative polling uses the same native path. No production mode switch or scheduler decision.

## Cloud run

Linux 6.18.64 x86_64 glibc 2.41 CPython 3.12.14, authorized loopback after sandbox socket denial. Eight tests passed in 0.705 s. Reused 009 listener, exact reads, spawned peer, samples and mode controls. Observed reuse, unsolicited input, replacement EOF, refusal, SYN_SENT cancellation and expiry, invalid ordering, handoff, reset with injected cleanup error and fresh N only after lost reply. Injected 60 ms return delay after real one-byte send exceeded 40 ms budget with 1/1 accepted and peer receipt.

Constrained buffers yielded 6144 bytes on first send and no further progress in a 20 ms poll. Reverse traffic arrived with 12288 accepted by turn end and 8192 outstanding. Unlike 009 this measures readiness pauses rather than sending until EAGAIN. Resuming reads reproduced all 1,028,096 bytes exactly. Other trials replaced without suffix replay or expired under continuing reverse traffic (150 ms budget, about 0.008 ms overrun in one run).

1,000 separate-process exchanges reused one Session across fresh connections. Sampled directory counts stayed 7 client and 9 peer. PSS at cycles 250 through 1000 held at 17160 and 16541 KiB respectively. Namespace TIME_WAIT rose 1009 to 2009. No long idle, sustained stability or leak conclusion.

## Recommended owner gates

On the naked Zero 2 W from the reviewed checkout root with project venv active, assertions enabled and Linux procfs available:

```sh
git rev-parse HEAD
uname -a
python3 -V
for run in 1 2 3; do
  cat /proc/net/sockstat
  free -m
  PYTHONPATH=. timeout 60 python3 -B engineering/probes/qualify_010.py || break
  ss -tan | awk 'NR>1 {n[$1]++} END {for (s in n) print s,n[s]}'
  sleep 65
  cat /proc/net/sockstat
  free -m
done
```

Require three eight-test OK results, stable descriptor samples, no sustained warm PSS growth, no accumulating CLOSE_WAIT or orphan sockets and idle recovery. Inspect pressure and timer observations separately. Backlog-zero behavior and buffer sizes depend on kernel. Investigate a missed fault trigger before changing assertions.

**Denon readiness.** No known blocker for numeric IPv4 port 23 and disposable status. Hostname resolution, multiple-session wake integration and acceptable service gaps remain open. No external selector registration API yet. Adapter must retain destination identity, drain while idle, use write.ended for successful pacing and reset on retirement. First script a recording peer with exact CR bytes for MVUP/MVDOWN, MUON/MUOFF, MSQUICK1–3 and MSMOVIE, matching Custom Action reuse and unknown HTTP fallback. Check one step per detent, 50 ms baseline, same-direction acceleration below 80 ms input spacing toward 25 ms, reversal and 200 ms inactivity reset. Measure early sends and idle drain under bursts.

After separate equipment authorization use a naked Pi script, safe initial level and one receiver at a time. Query MV?, observe unsolicited status over 30 s idle, send a paired down/up with conservative spacing, verify restored level independently and repeat through a matching Custom Action. Switch to a second approved receiver and back using queries. Record input, local completion, status, observed effect and destination separately. Stop on ambiguity without replay. Keep failure injection local. No need to repeat broad device characterization. Wi-Fi, equipment, adapter pacing and integrated responsiveness await their own trials.

## Owner qualification on December 24, 2026

David ran LINUX-TCP-04 independently three times on Raspberry Pi Zero 2 W at cdebd99, Linux 6.18.65+rpt-rpi-v8 aarch64, glibc 2.41, CPython 3.13.5. Each execution of engineering/probes/qualify_010.py completed 1,000 connection lifecycle exchanges.

| Measurement | Run 1 | Run 2 | Run 3 |
|---|---:|---:|---:|
| Tests passed | 8/8 | 8/8 | 8/8 |
| Execution seconds | 1.832 | 1.828 | 1.830 |
| Warm client PSS KiB | 16870 | 16866 | 16868 |
| Warm peer PSS KiB | 16033 | 16039 | 16038 |
| Client descriptors | 7 | 7 | 7 |
| Peer descriptors | 9 | 9 | 9 |
| Deadline overrun µs | 55.4 | 45.1 | 38.9 |

Both processes had flat PSS from cycle 250 through 1000 in every run. All runs passed resume, expire and replace. Each first partial write accepted 6,144 bytes. Acceptance stayed at 6,144 at the pressure pause and reached 12,288 after reverse traffic service, with 8,192 bytes outstanding.

After 65 seconds idle following runs 2 and 3, both samples showed 151 total sockets, 2 TCP in use, 3 TCP allocated, zero orphans, zero TIME_WAIT and 11 MiB swap used. TCP memory was 0 and 237 pages respectively, with 281 and 279 MiB RAM available.

Including [009](009_LINUX_NATIVE_TCP.md#owner-qualification-on-december-24-2026), 16 successful suites completed 16,000 exchanges without observed progressive resource accumulation. Qualification required no reboot, kernel tuning or platform-specific code corrections. Production loopback passed. Real-device Wi-Fi, sustained operation and integrated application qualification remain pending.
