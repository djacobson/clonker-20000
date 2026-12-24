# 009 — Persistent native TCP on Linux

**Recommendation for review.** Trial one non-blocking socket per persistent session with small operations that return progress. A synchronous caller can wait for readiness around those same operations. This preserves byte counts and predictable cancellation points without a second transport. True blocking sockets remain useful controls. No production stack or scheduler selected.

## What the original experiments settled

Source snapshot [Clonker 10000 dfeb911](https://github.com/djacobson/clonker-10000/tree/dfeb911). Paths below are relative to that repository.

- docs/DEVELOPMENT_HISTORY.md chapters 6 and 10 and docs/FIRMWARE_NETWORK.md §9.4 explain why persistent volume replaced repeated HTTP and why unsolicited receiver traffic matters. Compare firmware/tests/test_denon_memory.py and test_denon_memory_drain.py. Keep reading during idle periods. Unread traffic was implicated in freezes. This evidence cannot diagnose every later stall.
- DEN-17C compared five strategies on equipment in test_denon_rx_maintenance.py. Across 30 idle seconds direct reads caused 9,201 empty exceptions and 18,402 timeout changes. Readiness every 50 ms eliminated both and reduced maintenance from 1328.16 to 380.80 ms. Active reads fell from 936 to 22 with 20 transmissions in both cases. Preserve readiness and limited work per turn. Linux can sleep until readiness without reproducing that polling interval. The original eight reads of 256 bytes are a fairness reference.
- DEN-17E test_denon_switching.py passed 12/12 including Den to Sunroom and back, injected failures and repeated retirement. TCP-18B.1 test_tcp_transport.py passed 12/12 including concurrent attempts, cancellation and transfer with a longest observed connect call of 1.404 ms. Neither figure predicts Pi performance.
- firmware/clonker/net/tcp.py already separates TCPConnector from TCPProxy and throttle experiments. Preserve the attempt deadline and take_socket ownership rule. Replace repeated connect probes, guard 127 and 10 ms cadence with native readiness. Exclude fixed and adaptive send throttles. docs/TCP_GREMLIN_INVESTIGATION.md §20 describes expanding Denon TCP coverage. The nearly ten-second full sends, EINVAL and TLS allocation failures tracked in [008](008_LINUX_TRANSPORT_LIBRARY_EVALUATION.md) remain distinct unresolved observations.
- firmware/clonker/devices/denon.py currently handles same-host reuse, replacement, cancellation, poll registration, retirement and fault capture alongside command mapping and input timing. The former responsibilities can move behind a byte interface. Preserve the latter and adapter session policy under [owner decisions 5.1.07 and 5.1.11–12](../decisions/APPLICATION_ARCHITECTURE.md).

## Demonstrated on Codex cloud only

Run from repository root with assertions enabled, Linux procfs and CPython 3.11+ standard library. [Driver](../probes/qualify_009.py) imports [experimental session](../probes/tcp_009.py). IPv4 loopback only, ephemeral listeners. The external guard covers even unbounded blocking controls.

```sh
timeout 30 python3 -B engineering/probes/qualify_009.py
```

Final run passed on Linux 6.18.64 x86_64 glibc 2.41, CPython 3.12.14, EpollSelector. Sandbox initially prohibited socket creation. Measurements used authorized local execution.

| Probe | Observed result |
|---|---|
| Native controls | Blocking and positive-timeout connect/sendall/recv exchanged one byte each way. Idle receive expired with a 20 ms timeout setting. |
| Persistent session | Two writes reused the same socket. Unsolicited byte woke read interest with TCP_INFO state 1 (ESTABLISHED), one queued input byte and zero output. Switching ports gave EOF at the first peer. |
| Uncertain effect | Second peer saw ? then closed without replying. Client read EOF in state 8 (CLOSE_WAIT), retired twice and opened fresh. Peer received only N through EOF on replacement. No claim about device effect. |
| Setup | Bound non-listener yielded ECONNREFUSED 111. Filling a backlog-zero listener held another client in SYN_SENT (2). Cancellation closed its descriptor. A separate attempt expired under a 50 ms budget. Backlog behavior is kernel dependent. |
| Pressure | Requested 4096-byte send and peer receive buffers, peer withheld reads. First send accepted 6144 of 1 MiB, would-block after 10240 total. Reverse byte arrived while stalled. Output queue 6144 bytes. Write readiness expired in 100.218 ms for 100 ms. Discarded remaining bytes. |
| Handoff | asyncio.open_connection(sock=...) accepted the connected socket. Old owner retirement was harmless. write/drain and readexactly exchanged bytes and wait_closed released the descriptor. |
| Failure precedence | Injected close error left TimeoutError primary with both diagnostic notes in order. |

**Ownership finding.** First separate-process run failed with EAGAIN in accept and reset in the client. The spawned listener wrapper lacked the original Python timeout while the descriptor remained non-blocking. Explicit settimeout(3) in the receiving process fixed the run. Reestablish mode at boundaries and avoid shared wrappers. See [CPython timeout semantics](https://docs.python.org/3/library/socket.html#notes-on-socket-timeouts).

**Resources.** 1,000 sequential fresh exchanges with a spawned peer. Directory entry counts include sampling overhead. Client stayed at 7 and peer at 9 at baseline and every 250 cycles. Initial proportional set size was 15,890 and 12,879 KiB respectively. All four subsequent samples were 13,721 and 12,904 KiB. Startup and shared page accounting limit inference. Namespace sockstat TCP tw grew 1019 to 2019, consistent with active closes. Inuse ended at 11, orphan 0, mem fluctuated between 0 and 231 pages. These are aggregate counters with background activity. No long idle decay or leak exclusion demonstrated.

**Diagnostics.** 10,000 snapshots took 32.716 ms total (~3.27 µs each, one run, no rendering). Read only the Linux tcp_info state byte and FIONREAD/TIOCOUTQ. Queues measure pending bytes, never execution. Avoid consuming SO_ERROR in telemetry. Sample on faults or explicit request. Keep bounded counts, requested/accepted lengths, maximum native call duration and deadline overrun even on complete sends. Record phase, monotonic time, endpoint identity, errno and progress before cleanup without payloads. Stable probe catalog follows. Production catalog integration remains open.

| ID | Symbol | Meaning |
|---|---|---|
| 9001 | TCP_OPERATION_FAILED | Primary exception escaping the session scope |
| 9002 | TCP_CLOSE_FAILED | Secondary close error during unwinding |

## Proposed interface and limits

1. One owner calls begin(address, absolute_end). Reuse the exact endpoint, retire on change. For EINPROGRESS wait for write readiness then finish via SO_ERROR. Preserve the original end across calls and cancellation. Numeric addresses avoid synchronous DNS. Budget resolution separately if names enter scope.
2. Drive read_step and send_step independently, one bounded chunk per turn. Retain the unsent suffix only on this connection. Register writes only while pending or carrying bytes. Always service read interest while idle or blocked. Would-block means yield. FIN, reset, deadline and cancellation end the relevant operation. Stop admission and retire on ambiguous delivery. Never replay automatically, even after a complete local send.
3. The probe's connect/read/send convenience calls block the caller using remaining monotonic time. They share native operations but a waiting send alone cannot maintain receive traffic. For production trial a persistent selector with both interests and the earliest timer, unregister before close or transfer, discard stale events and wake it for cancellation. The probe uses short-lived selectors and caller-managed deadlines. Let errors escape the context or retire explicitly before further use. It does not enforce every call order, schedule fairness or interrupt an in-progress wait. Default close without positive linger bounds application work to one close attempt. Kernel cleanup continues independently.
4. Native blocking can stall indefinitely. Positive timeout mode bounds individual calls but repeated calls require recomputing the remainder. sendall obscures partial progress on error. Prefer selectable caller waiting over flipping socket modes. Asyncio streams are credible if later composition warrants them. Bound buffering, supervise a reader and time drain and close separately. Drain reports buffer flow control without exposing exact send offsets.
5. take() transfers once after establishment. Verify each library's ownership on setup failure, TLS hostname/identity and redirect handling before reuse. Keep library-native connection management by default. Preserve 008 HTTPX comparison, aiohttp GET duplicate exclusion and websockets WS/WSS fault and memory gates. No TLS or WebSocket handoff demonstrated here.
6. SO_SNDBUF and SO_RCVBUF constrained the experiment only. Linux may double requests. Leave defaults initially. TCP_NODELAY might reduce small-write latency under delayed ACKs. Compare on target before changing. SO_KEEPALIVE probes idle paths and TCP_USER_TIMEOUT limits unacknowledged or zero-window stalls on Linux. Neither replaces operation deadlines. No tuning trial performed.

## Proposed qualification sequence requiring authorization

- On the naked Zero 2 W record commit, uname, venv Python version, limits and idle memory. Run the command above with the project interpreter three times, spacing runs by 65 seconds. Capture output and compare sockstat and ss -tan before, immediately after and after idle. Require PASS, stable sampled descriptors, no accumulating CLOSE_WAIT, no replay and no sustained warmed PSS rise. Investigate backlog or buffer differences before interpreting a fault that failed to trigger. Repeat with longer pressure, resumed reads and exact suffix verification, reset, cancellation during wait, simultaneous status floods and measured timer overshoot before setting budgets. No GPIO or dispatcher required.
- Then build a Denon-shaped local peer using test_denon_tcp.py, test_denon_rx_maintenance.py, test_denon_switching.py and test_denon_adaptive_pacing.py scenarios. Check exact CR termination for MVUP/MVDOWN, MUON/MUOFF, MSQUICK1–3 and MSMOVIE, matching Custom Action reuse and unknown HTTP fallback. Count one change per detent. Verify 50 ms baseline, same-direction acceleration below 80 ms input spacing down to 25 ms, reversal and 200 ms reset. Check no early sends, missed idle drains, stale destinations or replay after lost replies.
- Only later with separate equipment authorization compare representative safe paired volume steps, unsolicited status, reuse and switching against the working remote. Record input, send and observed effects separately. Avoid repeating full characterization. Pi, Wi-Fi, actual equipment, long-run resource stability and integrated responsiveness remain unqualified. Owner review needed for production boundaries, scheduling, budgets and diagnostic integration.

## Owner qualification on December 24, 2026

David ran the experimental suite at 26b53b2 on a Raspberry Pi Zero 2 W without physical controls or OLED. Linux 6.18.65+rpt-rpi-v8 aarch64, CPython 3.13.5, glibc 2.41, native EpollSelector, 415 MiB total RAM.

**LINUX-TCP-01.** Three independent passes of 1,000 lifecycle exchanges each. In each run both sampled process PSS values stayed unchanged from cycle 250 through 1000. First partial write 6144 bytes, blocked after accepting 10240 bytes, matching cloud observations.

| Measurement | Run 1 | Run 2 | Run 3 |
|---|---:|---:|---:|
| Write wait, 100 ms target (ms) | 100.302 | 100.326 | 100.319 |
| Native snapshot (µs) | 36.87 | 36.79 | 36.95 |
| Warm client PSS (KiB) | 14634 | 14647 | 14642 |
| Warm peer PSS (KiB) | 13996 | 13985 | 14000 |
| Client descriptors | 7 | 7 | 7 |
| Peer descriptors | 9 | 9 | 9 |

**LINUX-TCP-02.** Extended idle retired all test connections, expired TIME_WAIT and restored baseline socket counts. TCP memory accounting remained at 493 pages (4096 bytes/page). Socket inspection showed only SSH listeners and the active SSH connection.

**LINUX-TCP-03.** Completion of a stop-on-failure shell loop established ten further consecutive passes. TCP memory fluctuated among observed values 0, 237 and 493 pages without progressive accumulation. TIME_WAIT stabilized at an observed 1024 during churn and reached zero after 65 seconds idle. The apparent ceiling remains unexplained.

| Resource | Original baseline | Final idle |
|---|---:|---:|
| Total sockets | 151 | 151 |
| TCP in use | 2 | 2 |
| TCP allocated | 3 | 3 |
| TCP orphan sockets | 0 | 0 |
| TIME_WAIT | 1 | 0 |
| TCP memory pages | 0 | 237 |
| Available RAM (MiB) | 287 | 281 |
| Swap used (MiB) | 12 | 11 |

Across 13 successful suites, 13,000 exchanges and 130,000 snapshots, no progressive process memory growth within sampled runs, descriptor accumulation or orphan sockets was observed. No platform changes, kernel tuning or reboot required. This supports implementation. Universal leak freedom, sustained production stability, Wi-Fi and the [010 module](010_PERSISTENT_TCP_IMPLEMENTATION.md) remain outside this evidence.
