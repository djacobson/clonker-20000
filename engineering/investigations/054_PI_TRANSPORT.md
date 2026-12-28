# 054 — Pi Zero 2 W transport investigation and owner runbook

**Prepared for review. No Pi execution or deployment.** Repeat
[052 A and D](052_LG_WEBOS.md#a--controlled-transport) with the
[053 driver, scripted peer and acceptance record](053_STANDALONE_TRANSPORT.md).
The [054 driver](../probes/qualify_054.py) imports only engineering probes
and test dependencies. Both endpoints use 127.0.0.1 and temporary identities.
No production imports, TV, pairing, dispatcher, credentials or LAN listeners.
Keep the historical Den native stalls, EINVAL and allocation failures open.
A simulated failure or a responsive Linux echo does not explain those events.

## Owner procedure after review

Use Termius in a fresh SSH shell. Allow about 5–15 minutes for preparation.
Use a separate tmux session and disposable checkout with the documented
[read-only Git alias](../../docs/DEVELOPMENT.md). Leave app, dev, runtime,
production venv and the existing console alone. Prefer an otherwise quiet Pi.
Note any concurrent workload, power or thermal concerns and interruptions.
No sudo, changes to boot, swap, clock, services or system Python.

```bash
tmux new-session -A -s qual054
```

Inside tmux, once only. Stop on any error, unexpected SSH prompt or
unreviewed commit. Compare HEAD with the reviewed branch tip before install.
This assumes the PR branch still exists. If retired, clone main with the
same command replacing assignment-054 with main and check the reviewed
probe revisions before proceeding.

```bash
umask 077
Q="$HOME/clonker-20000/qual054"
mkdir "$Q" && mkdir "$Q/logs" &&
git clone --depth 1 --branch assignment-054 git@github-clonker20000:djacobson/clonker-20000.git "$Q/src" &&
git -C "$Q/src" log -1 --oneline
```

```bash
(
  set -e
  git -C "$Q/src" rev-parse HEAD
  cat /etc/os-release
  uname -rm
  dpkg --print-architecture
  getconf GNU_LIBC_VERSION
  date -u
  timedatectl show -p NTPSynchronized
  df -h "$Q"
  free -m
  ulimit -n
  /usr/bin/python3 -I -c 'import sys,ssl,struct; print(sys.version,struct.calcsize("P")*8,ssl.OPENSSL_VERSION)'
) >"$Q/logs/target.log" 2>&1 && cat "$Q/logs/target.log"
```

Compare with [platform](../../docs/PLATFORM.md) before continuing.
Pi OS Lite Debian 13.8 Trixie, kernel 6.18.65+rpt-rpi-v8, aarch64/arm64,
64-bit CPython 3.13.5, Python ssl OpenSSL 3.5.10, synchronized time.
Review differences, low space or missing prerequisites first. The probes
need Linux procfs and Python 3.11+ TaskGroup and timeout APIs. Cloud pip
resolved CPython 313 ARM64 binaries for websockets and cffi (manylinux2014),
cryptography (cp311 stable ABI, glibc >=2.34) and universal pycparser.
Require compatible glibc and binary install on the actual Pi. Python ssl
handles transport TLS. Cryptography signs disposable certificates.

```bash
(
  set -e
  /usr/bin/python3 -I -m venv "$Q/env"
  "$Q/env/bin/python" -I -m pip --isolated install --no-cache-dir --only-binary=:all: websockets==16.0 cryptography==50.0.0 cffi==2.1.1 pycparser==3.12
  "$Q/env/bin/python" -I -m pip check
  "$Q/env/bin/python" -I -m pip freeze
  "$Q/env/bin/python" -I -c 'import ssl,websockets,cryptography; print(ssl.OPENSSL_VERSION,websockets.__version__,cryptography.__version__)'
) >"$Q/logs/install.log" 2>&1 && cat "$Q/logs/install.log"
```

Expect successful imports, exact pins and no broken requirements. Keep
target.log and install.log. If pip fails, preserve its log and stop.
Do not fall back to source builds or install into the app environment.

### Checkpoints

Define this Bash function inside tmux, also after any shell restart.
Each row below is a separate foreground command. Run one at a time.
All tests are **non-interactive, no input tokens or prompt deadlines**.
The second argument bounds total runtime. The first names the required
log prefix under logs, with a unique suffix for retries. Output goes
directly to disk to reduce terminal effects.

```bash
Q="$HOME/clonker-20000/qual054"
run054() (
  cd "$Q/src" || exit 1
  local label=$1 limit=$2 module=qualify_054 log rc
  shift 2
  if [[ $1 == original ]]; then module=qualify_053; shift; fi
  log=$(mktemp "$Q/logs/$label.XXXXXX") || exit 1
  echo "$log"
  { date -u; git rev-parse HEAD; echo "$module $*"; } >"$log"
  env -u PYTHONPATH -u PYTHONHOME -u PYTHONOPTIMIZE -u SSLKEYLOGFILE \
    timeout -k 10s "$limit" "$Q/env/bin/python" -sBu -W always::ResourceWarning \
    -m "engineering.probes.$module" "$@" >>"$log" 2>&1
  rc=$?
  echo "exit=$rc" >>"$log"
  tail -n 8 "$log"
  return "$rc"
)
```

| Command | Purpose | Estimated wall time |
|---|---|---|
| `run054 smoke 5m original --quick` | One pair and one of every fault for all schemes, certificate and loopback check | 15–90 s |
| `run054 idle 13m idle wss` | No sockets under test, same contexts and timer, normal observer | 10 min |
| `run054 idleL 13m idle wss --light` | Idle sampling control | 10 min |
| `run054 raw 15m matrix tls` | Raw TLS isolation | 1–5 min |
| `run054 rawL 15m matrix tls --light` | Raw lighter repeat | 1–5 min |
| `run054 plain 15m matrix ws` | Framed non-TLS control | 2–6 min |
| `run054 plainL 15m matrix ws --light` | Lighter WS | 2–6 min |
| `run054 secure 15m matrix wss` | Combined, phase and scheduler evidence | 2–8 min |
| `run054 secureL 15m matrix wss --light` | Lighter WSS repeat | 2–8 min |
| `run054 off 15m original --scheme wss` | WSS without 054 observer | 2–8 min |
| `run054 reuseWS 18m performance ws` | Cold, reused, dual and idle control | 10–13 min |
| `run054 reuseWSS 18m performance wss` | Same with TLS | 10–13 min |
| `run054 churnWS 60m churn ws` | Equal blocks and drains without TLS | 33–45 min |
| `run054 churnTLS 60m churn tls` | Raw TLS retention | 32–45 min |
| `run054 churnWSS 60m churn wss` | Combined retention | 33–50 min |

All rows require exit=0, plus COMPLETE for 054. Original runs end with
scheme counts and timing rows including cleanup and overrun. Look for the
expected counts below, two idle results and ten PONGs per performance run,
three drained snapshots and final growth diagnostic per churn. Silence
for five minutes during retention is expected. No COMPLETE or exit code,
timeout (usually 124), warnings, traceback or failed checks require review.
Keep partial logs. Stop on failures or resource pressure. For a timer
excursion retain the paired control and light repeat if safe, then review
before progressing. Never relax thresholds to finish a stage.

Detach with Ctrl-B then D and reattach with the same tmux command.
Optional second Termius shell, run once or occasionally during a test
(external monitoring adds load, avoid polling during comparisons).

```bash
Q="$HOME/clonker-20000/qual054"
tail -n 6 "$(ls -t "$Q"/logs/* | head -1)"
ps -C python -o pid,etime,%cpu,%mem,rss,vsz,nlwp
free -m
ss -tanH | awk '{print $1}' | sort | uniq -c
grep -nE 'excursion|long gap|Warning|Traceback|exit=' "$Q"/logs/*
```

For any row press Ctrl-C in its foreground pane, wait for the shell and
verify the probe has exited with `pgrep -af '[e]ngineering.probes.qualify_05[34]'`
(no matching probe expected). No listener daemon persists. A hard kill may
leave temporary certificate files. Do not kill unrelated Python processes.
Restart that entire row in a fresh process. Preserve all logs privately,
including failures. Archive before removing the disposable files.

```bash
cd "$HOME/clonker-20000" && tar -czf "qual054-$(date -u +%Y%m%dT%H%M%S).tgz" qual054/logs
ls -lh qual054-*.tgz
```

After confirming the archive and that only this experiment occupies the
directory, remove it and exit the dedicated shell.

```bash
rm -rf -- "$HOME/clonker-20000/qual054"
exit
```

## Reading the evidence

### Matrix and responsiveness

The [053 workload](053_STANDALONE_TRANSPORT.md#workload-and-interpretation)
is authoritative. Reuse its exact fault list, 100 concurrent pairs per
scheme, 20 of each applicable case and one fresh success after each.
Check the following counters for **each** full matrix.

| Scheme | Cases | TCP | Upgrades | Messages | PONGs | Fresh |
|---|---:|---:|---:|---:|---:|---:|
| TLS | 24 | 1100 | 0 | 800 | 0 | 480 |
| WS | 28 | 1260 | 1220 | 860 | 1220 | 560 |
| WSS | 35 | 1540 | 1400 | 1020 | 1380 | 700 |

Keep 053's per-case primary outcome, partial receipt, no replay/diversion
and ownership assertions, 2 s setup, 60 ms injected fault budget, independent
120 ms final close with abort and join, 3 s watchdog, <=100 ms overrun
and <=1 s cleanup. A watchdog is failure. Compare verification flags
(3.13 may include STRICT and PARTIAL_CHAIN), codes 20/62/10 and TLS
version/cipher with 053. The timer must still progress during healthy
waits. Matrix timing rows are N, median, p95, p99, max in ms using
floor((N−1)q). **Exit zero alone does not clear responsiveness.**
Investigate p99 lateness >20 ms or any consecutive gap >100 ms.

Differences from 053 and controls for interpretation

- Run sequentially on Pi to reduce contention and isolate scheme effects.
  Keep 053's absolute 20 ms clock, add optional phase marks for both roles
  and fresh work, propagate ticker failures. An excursion lists the case,
  iteration, phases touched or still active, main thread CPU, GC wall
  time and generation counts, sampling cost and memory. Open includes
  TLS and upgrade where applicable. Established includes waiting on the
  peer before send. A phase set can span multiple operations. It cannot
  identify one blocking call or measure native SSL time.
- Normal mode keeps every iteration's ownership check, reads Linux
  thread schedstat each tick and samples process and system every second.
  Runnable wait is the delta of field two in ns converted to ms. Large
  wait with little thread CPU supports preemption or contention. Zero
  can mean accounting disabled. Missing data prints None. Sleep, blocking
  syscalls and virtualization can also consume wall time. High thread CPU
  with little GC during secure opens warrants comparison with raw TLS,
  WS and idle. GC durations can include descheduling. These signals overlap.
- Light keeps 053's once-per-case resource check and per-trial cleanup,
  omits schedstat and samples every five seconds. Both modes keep GC
  callbacks, phase history, thread CPU and the same timer. Idle has no
  matrix checks. Process CPU is successive process_time deltas / monotonic
  elapsed × 100 (one core). Compare distributions and CPU to idle and
  observer-off WSS. Tick observer seconds includes inline proc reads and
  sample output. Excursion sampling_ms includes prior tick work plus
  iteration resource checks. Neither accounts for all hooks, timer lists,
  stdout or peer work. A slow log write can create a subsequent gap.
  Repeat in reverse order to check warm-up or changing host load.

### Churn and memory

Run three blocks in one process per scheme, each **500 simultaneous-role
pairs sequentially** (1,000 connections), prepared contexts reused, then
ten minutes without clients, listeners or peer tasks. Each block uses the
053 pair path without faults and drops its metrics before drain. Require
block counters for 1,000 TCP and messages, plus 1,000 upgrades and 3,000
PONGs for framed schemes. Compare closed and drained against baseline.
Drain retains the monitored idle timer with five-second samples. Its lists
grow during those ten minutes and are released before the drained snapshot.
Equal exposure helps control diagnostic allocations. Very brief spikes
can escape periodic sampling.

- Resource tuples give fd directory entries (includes transient listing
  fd), socket links including loop internals, all unfinished asyncio tasks,
  then VmHWM, VmRSS and VmSwap in KiB. The running matrix includes a sink
  and ticker. Closed and drained must restore original counts. Aggregate
  Linux TCP4 hex states include unrelated processes, 01 established,
  0A listen, 06 TIME_WAIT. TIME_WAIT after close need not own a descriptor.
  Equal counts alone cannot exclude replacement of one owner by another.
- Review GC per-generation stats, available memory, system swap used
  (SwapTotal minus SwapFree) and process swap separately. Only **after**
  all natural drains, compare tracked ClientConnection and SSLObject
  counts before and after one diagnostic collection, total collected
  and RSS. This postpones 053 growth collections to avoid perturbing later
  blocks. Falling object counts with stable RSS can reflect allocator
  caching or fragmentation. Unexplained live tasks, socket links or fds
  demand ownership investigation regardless of RSS. A high-water mark
  need never fall. No production GC intervention proposed.
- Hold for unexplained monotonic drained growth, declining available
  memory, process swap, failure to recover idle CPU, repeated CPU doubling
  above control noise or missing evidence. Compare with the
  [pre-LG application](050_PI_SAFARI.md#pre-lg-baseline) only for scale.
  At 1:00:36 CONFIG after integrated use it had RSS/HWM 43,028 KiB,
  244 of 415 MiB available, zero process swap, 18 MiB system swap, eight
  fds and two threads. Here one process includes two endpoints, signer
  imports and diagnostics. Do not subtract these snapshots to estimate
  production cost.

### Establishment versus reuse

Performance is a separate, healthy websockets 16 echo peer. No deliberate
response delay. Do not pool with 053's 45 ms reply wait, split upgrade,
25 ms idle and fragmentation exercises. The first ever setup is reported
as initial after identity preparation. Cold uses 100 new TCP connections
with prepared contexts. No forced cache flush. TCP is sock_connect.
Transport is TCP completion to entry into the library's WS handshake,
including asyncio setup and TLS negotiation for WSS. Compare plain WS
for overhead. No pure cryptographic interval is exposed here. Upgrade
times that handshake separately. Setup spans TCP start to connect return.
These are monotonic client observations including local peer scheduling.

Local is send return from send start. Matched is receipt of the exact
unique ID echo from the same start. Total includes establishment through
the first echo, excluding close. Compare cold.first.total to 500 warm
matched exchanges and 100 alternating matched exchanges **per role** on
two retained sockets with separate secure identities. The synthetic pointer
also echoes for comparison. No implication of real pointer acknowledgement
or physical effect. Neither local completion nor echo proves equipment action.

After pointer retirement, control stays silent for 300 s then exchanges
once. The same connection enables library keepalive every 30 s for ten
automatic PINGs with automatic peer PONGs (2 s timeout), then exchanges
once again. Check actual elapsed time, ten RTTs and both first replies.
No reconnection. The keepalive start and handshake hooks depend on the
pinned candidate. Review on upgrades. Timer observer omitted here to
reduce measurement interference. Report N and ms, p95 from 20 and p99
from 100 samples. Singletons are observations only. Retention duration,
including any 60 s cutoff, remains undecided pending Pi and later separately
authorized equipment evidence.

## Cloud evidence only

Linux x86-64 CPython 3.13.5, Python ssl OpenSSL 3.5.7 in disposable
environment with the four pins above. ARM wheel resolution only. No Pi
ABI execution, Pi OpenSSL verification or long-duration Pi evidence.
The [053 regression command](053_STANDALONE_TRANSPORT.md#existing-regression)
passed 390/390 in 202.268 s under cloud CPython 3.12.14 with loopback
enabled. Initial sandbox denied socket operations. No household tests.

### Cost of a new connection

Cloud performance --quick keeps the full active sample counts and shortens
only the two idle phases to about one second each. Both schemes returned
ten automatic PONGs and a matched reply after each short idle. The
following ms timings include both endpoints on a shared host. These
runs overlapped other tests. Use them to verify measurement boundaries,
not to set Pi budgets.

| Metric | N | WS median | WSS median | WSS p95 | WSS p99 | WSS max |
|---|---:|---:|---:|---:|---:|---:|
| TCP | 100 | 0.195 | 0.341 | 1.806 | 2.475 | 2.581 |
| Transport including TLS for WSS | 100 | 0.134 | 2.061 | 4.895 | 5.849 | 6.030 |
| Upgrade | 100 | 0.253 | 0.591 | 1.703 | 3.002 | 3.478 |
| Setup | 100 | 0.620 | 3.509 | 7.810 | 8.042 | 8.288 |
| First local | 100 | 0.021 | 0.034 | 0.089 | 0.195 | 0.347 |
| First matched | 100 | 0.094 | 0.146 | 0.455 | 1.025 | 1.182 |
| Setup through first match | 100 | 0.747 | 3.689 | 7.966 | 8.282 | 8.444 |
| Warm local | 500 | 0.011 | 0.016 | 0.046 | 0.196 | 2.294 |
| Warm matched | 500 | 0.062 | 0.090 | 0.352 | 1.457 | 2.578 |
| Alternating control local | 100 | 0.011 | 0.016 | 0.033 | 0.059 | 0.061 |
| Alternating control matched | 100 | 0.061 | 0.086 | 0.161 | 0.229 | 0.568 |
| Alternating pointer local | 100 | 0.011 | 0.016 | 0.029 | 0.048 | 0.927 |
| Alternating pointer matched | 100 | 0.061 | 0.085 | 0.214 | 0.753 | 1.051 |

In this run the median WSS request including setup took about 41 times
the elapsed time of a warm matched exchange. Local handoff alone would
understate even warm completion. No inference about TV response time.

Shortened churn on each scheme exercised three two-pair blocks and
one-second drains. In a WSS smoke run the final diagnostic found 12
tracked clients and 12 SSLObjects before collection, zero of either after.
Owners returned to baseline. This checks the diagnostic path only.
The full ten-minute drains, 500-pair blocks and long heartbeat trials
remain owner work after review.

After short silent idle, WSS local/matched took 0.328/0.644 ms and WS
0.106/0.266 ms. After short heartbeat idle the figures were 0.055/0.251 ms
and 0.024/0.152 ms respectively. One observation per condition.

### Timer investigation

Full runs called the 053 matrix with the observer, 20 repetitions and
100 pairs, one scheme at a time. Other cloud regression, diagnostics
and the observer-off run overlapped portions of these tests. The first
normal matrix series preceded a small observer refinement separating
established waits from open and postponing the initial system sample.
The runbook launcher was also exercised with original smoke, full normal
WSS again, quick WSS churn and quick WSS performance. All four returned
zero. In the WSS repeat, tick observer work totaled 0.546 s over ~84 s.
Times below in ms. These are separate runs, not paired causal estimates.

| Scheme / observer | Max gap | p99 late | Max overrun | Max cleanup |
|---|---:|---:|---:|---:|
| TLS normal | 86.441 | 4.708 | 9.963 | 75.758 |
| WS normal | **119.816** | 3.550 | 5.521 | 123.201 |
| WSS normal | 92.847 | 3.532 | 6.321 | 122.817 |
| WSS repeat | 97.806 | 3.953 | 6.517 | 124.140 |
| WSS off | **118.000** | 4.530 | 5.757 | 123.349 |
| WSS light | **100.772** | 4.655 | 50.963 | 122.620 |
| WS light | 68.675 | 3.575 | 8.865 | 124.278 |
| TLS light | 77.935 | 5.190 | 17.982 | 70.683 |

- WS cancel_read iteration 4 crossed open, send, receive and cleanup.
  The 119.816 ms gap included 92.091 ms runnable wait, 1.035 ms thread
  CPU, zero reported GC and 0.069 ms sampling. Scheduling contributed
  materially to this non-TLS event.
- WSS light during stalled upgrade 19 spent 3.041 ms on thread CPU,
  zero reported GC and 0.007 ms sampling. No scheduler counter in that
  mode. WSS without observer crossed 100 ms during healthy pair 14.
  The additional observer is unnecessary for a gap to occur. Neither
  event isolates the original 053 cause. Keep the responsiveness gate open.
- Two 40 s idle controls on the shared host yielded 1,999 ticks each.
  Normal/light max gaps were 79.800/86.924 ms, p99 lateness
  3.718/3.494 ms and total measured tick work 319/27 ms. The added
  reads have visible cost. These short samples do not establish the
  long-run tail or exclude host scheduling effects.

All six full matrices returned zero with the expected counters above,
40 WS and 20 WSS explicit aborts per run, no ResourceWarnings or
tracebacks. Raw TLS emitted “SSL connection is closed” during deliberately
continued trickle writes after expiry (20 normal, 18 light). Preserve
these diagnostics and review occurrences outside that fault separately.
Deadline and ownership checks held. Responsiveness remains unresolved.
