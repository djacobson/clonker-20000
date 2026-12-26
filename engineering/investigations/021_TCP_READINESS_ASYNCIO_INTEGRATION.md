# 021 — TCP readiness and asyncio integration

**Recommend EVENT for target trials with POLL as the reference.** One extra observation and a small separate wait helper suffice under exclusive ownership. EVENT removed periodic idle service and reduced command latency here. Keep the existing native readiness check. Seek approval before adding an observation API, maintaining both modes as production options or choosing a default.

## Contract review before prototyping

Reviewed merged db66946 against the [supported API](../../docs/NETWORKING_API.md), [010](010_PERSISTENT_TCP_IMPLEMENTATION.md), 011–012 and 014–015. No conflicting TCP behavior found. Two important qualifications to the wording and one architecture update were needed.

- “Readiness-driven” Denon maintenance in 015 means the owner calls service with waits capped at 20 ms in denon_015.py and TCP polls internally. There is no supported descriptor observer or external callback. The poll target is neither a reply deadline nor an interrupt for native calls.
- [Session](../../clonker/net/tcp.py) may count received bytes then raise on send in the same turn without returning that chunk, as 010 notes. A None result alone says nothing about write or connect progress. Do not promise lossless delivery through terminal failure.
- Execution was still open in the checkpoint and decisions, with broad cancellation the baseline. Updated these for the owner's subsequent direction. Keep [020](020_APPLICATION_EXECUTION_ARCHITECTURE.md) as historical evidence. Its execution probe services public Session on scheduled turns. Its recovery probe distinguishes writer termination from cleanup supervision. Neither licenses concurrent replacement during cleanup.

[Historical c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware) under clonker/ shows bounded connector polls and next-poll gating in net/tcp.py, separate input, action and adapter turns in main.py, ordered slot scanning with at most one completion per pass in actions.poll, gated idle reads in devices/denon.poll_rx and independent hold and idle maintenance in devices/roku.poll. See also tests/test_tcp_poll.py, test_denon_rx_maintenance.py and the historical transfer in 010. Retain bounded turns and independent maintenance. CircuitPython retry intervals and device-type barriers need no Linux equivalent here.

### What remains authoritative

Session owns one numeric IPv4 socket. begin validates first, reuses identical endpoints without liveness proof or extension, and retires before valid replacement. Immediate connect_ex success completes directly. EINPROGRESS/EINTR require subsequent service, SO_ERROR and writable completion. start_write holds immutable data for one operation. Keep original record references across replacement.

service(0) checks monotonic expiry around a fresh poll, reads up to 4096 bytes before one send of at most 65536, handles FIN as EOF and propagates reset. Would-block yields with no fabricated acceptance. Sends retain offset, attempt count and longest call. Even full acceptance can precede failure. Expiry fails pending work. Explicit retirement cancels pending records, drops suffixes, detaches and closes once. Preserve 9001 phase, endpoint and operation evidence and separate 9002 cleanup notes. Pass the primary exception into retirement during unwinding. Neither cancellation nor local completion determines device state.

[NativeSession](../../clonker/net/tcp_native.py) independently selects native policies including per-write overrides. Positive timeouts clip to remaining pending budget, blocking may stall indefinitely. Reusable exits restore nonblocking mode, including stale reads. A restoration failure after acceptance can retain a completed record. Use plain Session on this loop. Never infer native safety from a wakeup.

## Three integration choices

**A — POLL.** Public API only. Immediately try service on admission, then use active intervals for connection, transmission or expected reply and longer intervals for idle. Clip every wait to the earliest deadline. Cancellation wakes the waiter directly. Each session yields between pending turns. Longer intervals save calls at the cost of waiting to notice activity, including FIN.

**B — EVENT.** [Experimental Driver](../probes/readiness_021.py) replaces only the wait. It currently reads private _sock.fileno() to test feasibility. No take(), socket copy, ownership transfer or core asyncio dependency. Proposed sole public addition for review is `Session.fileno() -> int`, raising RuntimeError without an owned socket. Borrow for exclusive readiness registration only. Never close, wrap, change flags or perform I/O through it. Existing connect record identity is a connection generation. No numeric counter needed for correctness. Assign a separate sequence for diagnostics if promoted.

```
owner admits or wakes -> disarm -> one service(0) -> consume result
    connecting       wait writable
    established      wait readable, also writable iff pending
    all waits        race earliest applicable timer or owner signal
```

Choose once at initialization. One owner, one outstanding wait. A fresh Future per arm is the registration generation. Reader, writer and timer callbacks only resolve that exact current unfinished ticket. Invalidate first, cancel timer and remove installed interests in finally before **any** service, mutation, retirement, transfer or replacement, even on cancellation. Thus internal failure can safely close. A stale callback cannot remove a new registration. Shutdown must cancel and join the waiter before retiring and closing the loop. A new command during idle needs an explicit owner wake using the same ticket, followed by admission on the owning turn. The benchmark separates idle and active phases. It does not implement a dispatcher. With independent out-of-band mutation this design is unsafe and would need a synchronous pre-detach hook or stricter encapsulation. Reject shared descriptor watchers since asyncio can replace them.

One fresh poll per service costs work but reconstructs joint readiness and error masks after a possibly stale callback. Skipping it would require reconciling partial notifications, connect errors and read priority. No evidence justifies that fork. Level-triggered rearming yields between chunks. Bound higher-level parsing and immediate continuations separately, returning buffered work to the loop tail. Never wait for another packet to process buffered frames.

**C — native asyncio.** sock_connect and sock_recv simplify individual waits but split progress and error ownership. sock_sendall cannot report the accepted prefix on cancellation. Streams and transports own buffering and socket lifecycle, and drain reports flow control. They cannot reproduce Session's native call evidence, retirement semantics or standalone qualification without substantial additional work. Reject replacement for this contract.

## Timers and consumers

Use the earliest pending deadline, caller reply limit, inactivity limit derived from last_receive or a policy baseline, and any retention or eligibility time. Recheck monotonic time after wake including early timers. Expire a pending TCP operation through service. After acceptance the caller owns silence and reconciliation. Idle EVENT needs no periodic timer absent policy. Keep Custom Action delays anchored to acceptance in dispatch.

Drive Denon.service, preserving CR framing, captured input times and adaptive spacing. After connect completion schedule a new adapter turn immediately if eligible, otherwise at eligibility or earlier command expiry, even with no pending TCP operation. Maintain read interest throughout. Do not bypass adapter bookkeeping.

017 exposed retries, 018 surplus association and cancellation risks, and [019](019_HTTP_CONNECTION_OWNERSHIP.md) refined ownership. Readiness solves none of those. Session plus h11 could drive small fixed batches with a shared deadline and bounded parsing. Ordinary HTTP stays independent. Let mature HTTP, TLS and WebSocket libraries integrate with the loop themselves.

## Reproduction and results

Linux x86-64 cloud, CPython 3.12.14, standard library only. From repository root with loopback permitted and assertions enabled:

```sh
export PYTHONPATH=.
python engineering/probes/readiness_021.py
python engineering/probes/readiness_021.py --trace --idle 1
for i in 010 011 014 015; do python engineering/probes/qualify_$i.py || exit 1; done
```

Repeat --poll ACTIVE_MS IDLE_MS to replace defaults. Adjust --clients, --commands and --idle (seconds) within the 180 s guard. One independent blocking listener thread per benchmark client records connection address, arrival times and bytes. Four established streams idle ten seconds then each run 100 sequential unique short echoes including the first single exchange. A 2 ms synthetic timer does a small sum during bursts. One default run, fixed order. Times in ms, triples median / sample p95 / maximum.

| Measurement | EVENT | POLL 1/50 | POLL 5/250 |
|---|---:|---:|---:|
| Idle timer wins = service calls, all empty | 4 | 800 | 160 |
| Idle process CPU | 0.54 | 33.71 | 9.16 |
| Burst process CPU | 37.99 | 24.40 | 46.41 |
| Admission to start_write record | .0006/.0008/.0037 | .0005/.0008/.0030 | .0005/.0010/.0026 |
| Complete echo | .284/.403/2.470 | 1.236/1.327/2.696 | 5.506/5.897/6.978 |
| Winning callback to resumed owner | .070/.162/.837 | .066/.145/.312 | .076/.187/.353 |
| Tick delay (14/51/250 samples) | .273/.386/1.605 | .465/.578/.859 | .128/.445/1.982 |
| Pending expiry overshoot (10) | .403/.495/.500 | .689/.915/.932 | .904/1.012/1.032 |
| Cancel idle wait through retirement (30) | .055/.102/.168 | .047/.071/.085 | .049/.066/.069 |

Each burst needed 800 service calls and therefore 800 internal polls, zero empty turns. EVENT saw 400 winning read callbacks and no writer or timer wins. POLL had 400 timer wins each. Immediate writes succeeded. EVENT's four idle timers only mark observation end. These are application counts, excluding redundant callbacks and ticker, not OS wakeups. The wake metric excludes kernel-ready to callback delay. Admission excludes dispatcher delay. Sparse tails are descriptive only. No fairness guarantee follows from four completed streams.

At idle about 26.6 MB resident, five threads and 19 descriptors including fixtures and proc sampling. Returned to one thread and seven descriptors after every mode. Separate one-second idle tracing trial peaked at 129693/127589/131813 Python bytes across each benchmark including fixtures. EVENT median echo rose to .752 ms under that run. Clock reads, counters, lists, sender threads sharing the GIL and tracing perturb results. CPU includes peers and different ticker counts. Registration churn is plausible overhead and active CPU did not consistently improve. No battery estimate or long-term memory conclusion.

### Common regression gates

- Thirty connects per mode with cancelled idle waits, then unsent admission and retirement. Zero peer bytes. All 29 adjacent replacements reused the descriptor in each mode this run. Explicitly invoked the old callback while the new wait was armed. No interference. Checked removal via asyncio remove_reader/remove_writer after cancellation including a pending partial write. Reuse frequency is OS-dependent.
- Refused local port produced failed connect and 9001. Split unsolicited input totaling 5001 bytes survived idle turns before FIN or reset. Joint readiness with injected receive would-block still accepted one write and later delivered greeting and echo exactly once.
- Constrained send buffer, 4 MB request, peer delayed 60 ms. Cancel after partial acceptance, ten 30 ms write expiries and one resumed transfer per mode. Recorded stream equaled accepted prefix including full successful resume. Silent sink accepted one command. Caller limit elapsed without input and retirement retained the completed record. No replay observed.
- Existing suites passed 8 + 8 + 10 + 16 = **42** tests. Includes churn, replacement, late acceptance, primary and secondary failures, stale readiness, mode restoration, Denon pacing and simulated equipment guards. These standalone tests do not exercise an integrated asyncio Denon adapter.

A first fixture timeout was shorter than idle observation and was extended beyond the run guard. The sandbox denied sockets so tests used permitted cloud loopback outside it. Required repositories available. No routed black hole, forced connect timeout, selector failure injection, overloaded owner, real device, Pi or deployment. The stale callback is deterministic injection rather than evidence of a kernel race.

## Owner gate and next qualification

The wait logic is roughly 40 lines plus owner coordination. The proposed additive observer requires no migration for standalone users but exposes a borrowed descriptor whose misuse cannot be prevented by Python. Keep POLL alone if that obligation is unacceptable. If approved, document and validate examples before support. Test admission racing idle wake, cancellation and shutdown, partial registration failure, blocked connect, generation fencing and long-running churn on the target selector.

On Pi compare both modes with Wi-Fi loss and recovery, idle CPU and measured power, RSS and descriptors, GPIO gaps, display work, release timing and CONFIG saves. Then independently repeat controlled Denon tests and owner-authorized equipment checks for unsolicited reports, matching reuse, pacing, volume bursts, endpoint changes and uncertain disconnects before mixed stress. Earlier equipment success qualifies only its original path.
