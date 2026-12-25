# 011 — Native TCP I/O flexibility

**Historical recommendation.** The original [ExperimentalSession](https://github.com/djacobson/clonker-20000/blob/6724022/engineering/probes/tcp_011.py) was proposed for engineering use. The owner subsequently approved [optional support](012_SUPPORTED_NATIVE_TCP_EXTENSION.md) without requiring a current consumer. Session remains preferred. No command category has demonstrated a benefit from blocking the owner.

## Historical evidence

Paths refer to [Clonker 10000 dfeb911](https://github.com/djacobson/clonker-10000/tree/dfeb911), with production under firmware/clonker and standalone files under firmware/tests. Reviewed commit subjects, diffs and Denon history including changes matching settimeout, send_with_timeout and blocking.

- **Establishment.** test_tcp_blocking.py (8299d05), test_nonblocking_tcp.py, test_tcp_poll.py and test_tcp_send.py explored positive timeouts, zero timeout, readiness and immediate send as a completion probe. docs/DEVELOPMENT_HISTORY.md around line 1104 records CircuitPython error 119, unreliable repeated connect and immediate sends, and an early preference for timeout HTTP. Later test_tcp_establishment.py compares positive and zero timeouts for LG 3001 in the room called Den and Roku 8060. “Den TCP” there means LG. Shared net/tcp.py later used cooperative establishment. net/http_transport.py shows why caller behavior is a separate axis. Its synchronous compatibility send drives pollable HTTP with a zero-timeout socket.
- **Denon.** devices/denon.py (64366c7, cd474b7, a5fb80f, a47b011) evolved toward cooperative setup, a 1 s established socket, sendall and temporary zero-timeout receive maintenance with restoration. The receiver sends status on the command stream, including delayed traffic. docs/DEVELOPMENT_HISTORY.md “The Denon was talking back” reports 2,569 bytes in 354 reads across three drain cycles. That traffic justifies idle service. Memory pressure and the specific drain workaround reflect the old environment. No evidence that a receiver requires a particular local socket flag.
- **Command categories.** test_denon_tcp.py exercises volume repetition with a timeout. test_denon_memory_drain.py and test_denon_rx_maintenance.py change receive mode. test_denon_adaptive_pacing.py checks timing without network traffic. Commits 51fab6f and 88cc4cc and docs/ARCHITECTURE.md chapter 20 describe expanded TCP coverage. Recognized Custom Actions and fundamental commands converge on the same sendall, with adaptive volume versus ordinary pacing after success. Generic HTTP fallback changes protocol. I found no recorded volume versus discrete native write comparison in those sources. An undocumented bench experiment remains possible.
- **Configurable writes.** net/tcp.py send_with_timeout temporarily applies positive seconds and restores zero. net/tls.py and devices/lg_webos.py select 1 s for WSS versus zero for plain WS (0c26c81). net/web.py enabled 1 s configuration response writes (fdb91e7, daf6183). docs/TCP_GREMLIN_INVESTIGATION.md §19 records promising LG Picture Cycles followed by FR82, a 35-byte native send returning after 10003.940 ms despite the option. Background PONG was suspected. Neither a manufacturer requirement nor a proven stall fix follows. e9d_tcp_pressure.py and e10a_tcp_pressure.py exercise zero-timeout pressure. True indefinite operation appears in host/e10a_tcp_receiver.py via settimeout(None). Historical “blocking” often meant a positive timeout.

**Transfer judgment.** Keep independent receive service, exact accounting, successful-send pacing inputs and reproducible pressure controls. Linux poll plus SO_ERROR handles establishment. The old memory constraints and native stalls give no reason to import throttles or repeat receiver characterization. Original net/tcp.py and devices/denon.py pair identity, module path and attribution with useful ownership docstrings. The latter already lists three chapters. Stable headers and Git history fit the current workflow.

## Candidate and limits

The experiment subclasses the real transport. One mode scope around each of three boundaries avoids six or nine parallel implementations. Binding functions at construction would still need write overrides, remaining budgets and restoration. A session default selects setup, inbound calls and ordinary sends. For example, use ExperimentalSession() and pass mode="blocking" or mode=0.2 to start_write for one discrete operation. The next ordinary write uses the default. Only admission changes the selection, so a rejected second write cannot redirect a partial one. No command interpretation or prescribed Denon mapping.

| Choice | Native call state | Consequence |
|---|---|---|
| nonblocking | setblocking(False), timeout 0, O_NONBLOCK | connect_ex and service-driven completion, EAGAIN yields control |
| blocking | setblocking(True), timeout None, blocking descriptor | connect, recv or send can hold the sole owner indefinitely |
| positive float seconds | settimeout, O_NONBLOCK under CPython | synchronous internal readiness wait, possible short send or TimeoutError |

Service still polls before established I/O. service() requests zero poll wait and service(until) permits a synchronous wait. Neither protects against a subsequent blocking call. Blocking setup can also hold begin. Timeout mode uses connect so a timeout raises directly. Each timed call uses the lesser of its cap and remaining pending operation budget, including reads during writes. Without pending work only the cap applies. The cap excludes outer polling. Caller wake time is no native deadline. Expiry, rounding and scheduling can produce late returns. A timeout fails and retires even if the absolute budget was longer.

Single owner only. No aliases, reentry or cross-thread cancellation. Each reusable exit restores nonblocking before another turn or take. Fatal errors discard the descriptor. Cancellation between turns closes it and discards the suffix. Nothing interrupts an in-flight blocking call cooperatively. A completed send can precede a restoration failure. Preserve accepted bytes and the completion record, report the service failure and retire. Never infer remote execution or replay.

## Controlled evidence

Linux 6.18.64 x86_64 glibc 2.41 CPython 3.12.14. Cloud loopback only. Unmodified 010 passed 8/8 in 0.940 s including 1,000 exchanges and pressure resume, expiry and replacement. [011](../probes/qualify_011.py) passed 5/5 three times (0.658, 0.618, 0.699 s).

- Each default handled unsolicited input, 100 unpaced three-byte writes and 30 alternating discrete request/reply exchanges on one socket. Observed Python timeout and kernel blocking flag at native boundaries and nonblocking handoff. These are synthetic byte streams without equipment timing claims.
- With 4096-byte buffer requests and a 200,000-byte operation, nonblocking and 0.5 s timeout sends accepted 6,144 of 65,536 offered immediately. Blocking accepted the whole slice in 60.9–63.0 ms with a separate reader delayed 60 ms. Cancellation dropped pending work. Fresh peers saw only the new byte. FIN retired each session.
- Forced stale readable notification with real recv and a pending 50 ms write. Nonblocking yielded for cancellation. Blocking returned only after peer release at 151–155 ms, then detected expiry. A 0.5 s timeout compressed to the remaining budget returned in 51–52 ms. Injected restoration failure after a real send left one accepted byte, confirmed receipt and a closed descriptor.
- Idle median ns per call from five batches of 20,000 per run, same idle established socket. Fresh includes construction and registration. Differences include measurement noise and wrapper costs.

| Run | Reused poll(0) | Fresh poll(0) | Fresh minus reused | Full production service() |
|---|---:|---:|---:|---:|
| 1 | 456 | 1031 | 575 | 1652 |
| 2 | 354 | 610 | 256 | 2043 |
| 3 | 642 | 767 | 125 | 2349 |

Keep fresh registration pending Pi measurements. Caching introduces replacement and ownership bookkeeping for a small observed absolute saving. These tight loops measure elapsed cost, not battery impact.

## Cost against cdebd99

git diff --numstat cdebd99 -- clonker reports +12 / −2. Two call sites changed, six lines added for two private methods and four for the header. Net +10. Production adds two Python calls on setup and ready receive respectively (one each), zero new fields, branches or imports. Idle and send paths unchanged. The 81-line probe subclass adds two mode fields, validation, override selection, mode dispatch, budget clipping, restoration and synchronous setup. Only standard library contextlib, math and time are needed. The 178-line comparison harness stays separate. Private method coupling requires rerunning both suites if service sequencing, error handling or ownership changes. Promoting the probe would expose that additional contract to every adapter.

## LINUX-TCP-05 — owner qualification on December 24, 2026

David ran both suites three consecutive times on Raspberry Pi Zero 2 W at 6724022, Linux 6.18.65+rpt-rpi-v8 aarch64, glibc 2.41, CPython 3.13.5. The guarded shell loop reached idle recovery and Run 3, supporting the inference that Run 2 passed. Screenshots did not retain individual Run 2 suite measurements.

### Default regression

| Measurement | Run 1 | Run 3 |
|---|---:|---:|
| Tests passed | 8/8 | 8/8 |
| Suite seconds | 1.840 | 1.830 |
| Warm client PSS KiB | 16867 | 16870 |
| Warm peer PSS KiB | 16029 | 16030 |
| Client descriptors | 7 | 7 |
| Peer descriptors | 9 | 9 |
| Deadline overrun µs | 26.7 | 44.6 |

Each visible execution included 1,000 lifecycle exchanges. Visible runs showed flat client and peer PSS from cycle 250 through 1000. Resume, expiry and replacement reproduced 6144 / 6144 / 12288 accepted bytes and 8192 bytes outstanding.

### Native comparison and idle overhead

| Measurement | Run 1 | Run 3 |
|---|---:|---:|
| Tests passed | 5/5 | 5/5 |
| Suite seconds | 3.399 | 3.366 |
| Nonblocking send ms | 0.119 | 0.119 |
| Positive-timeout send ms | 0.136 | 0.120 |
| Blocking send ms | 61.441 | 61.346 |
| Blocking stale-readiness receive ms | 151.258 | 151.241 |
| Positive-timeout stale-readiness receive ms | 50.295 | 50.229 |
| Reused poll ns/call | 3513 | 3476 |
| Fresh poll ns/call | 7211 | 7052 |
| Complete production service ns/call | 19302 | 19198 |

First sends accepted 6144 nonblocking, 6144 positive-timeout and 65536 blocking bytes in both visible runs. Stale readiness used a 50 ms pending deadline. Blocking receive deliberately waited for peer release. Keep fresh registration. The absolute saving does not justify tracking registration across ownership changes. These elapsed times measure neither application CPU utilization nor battery consumption.

### Kernel recovery after 65 seconds idle

| Measurement | Run 2 | Run 3 |
|---|---:|---:|
| Total sockets | 151 | 151 |
| TCP in use | 2 | 2 |
| TCP allocated | 3 | 3 |
| Orphans | 0 | 0 |
| TIME_WAIT | 0 | 0 |
| TCP memory pages | 237 | 0 |
| Available RAM MiB | 278 | 277 |
| Swap used MiB | 11 | 11 |

Runs 1 and 3 directly document 2,000 additional lifecycle exchanges (18,000 through 011). Including inferred Run 2 gives 19,000 and an inferred total of 39 individual test passes for 011. Native behavior closely matched cloud observations. No progressive resource accumulation observed. No platform corrections, kernel tuning or reboots required. Real-device Wi-Fi, sustained single-process operation and integrated responsiveness remain separate objectives.
