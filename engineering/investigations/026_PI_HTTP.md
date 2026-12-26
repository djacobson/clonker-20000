# 026 — Pi Zero 2 W ordinary HTTP loopback

**Assignment 026 closed — standalone Pi loopback passed December 26, 2026.**
Runbook base c75b349
(PR #31). [025 report](../assignments/025_ORDINARY_HTTP.md),
[ownership decision](../decisions/APPLICATION_ARCHITECTURE.md#http-ownership-and-scope),
[contract](../../docs/NETWORKING_API.md#ordinary-asynchronous-http),
[Pi TCP precedent](023_PI_QUALIFICATION_DENON_ASYNCIO.md).

## Owner qualification

The owner ran the checks on a dedicated Raspberry Pi Zero 2 W development
test bed without attached Clonker controls. The established Clonker deployment
checkout was clean on `main`, synchronized with `origin/main` at
`16a4177519ad0c54f95b42f82eccd2071285d37a`. With owner approval, setup
used this checkout and the existing development virtual environment in place
of the separate checkout and temporary environment below.

Linux 6.18.65+rpt-rpi-v8 (aarch64), CPython 3.13.5, 278 MiB RAM initially
available. All pins installed from wheels (httpcore 1.0.9, h11 0.16.0,
anyio 4.14.2, certifi 2026.10.19 and idna 3.18). The Python version marker
correctly excluded `typing_extensions`. Both `pip check` and required imports
passed. This verifies compatibility in the existing environment. Independent
reproduction on a pristine ARM environment remains unverified.

### First-run results

- HTTP passed 15/15 in 10.410 s, including timeout, cancellation, retirement,
  integrity, resource limit and recovery assertions. Churn latency was
  20.601 ms median and 55.628 ms maximum. FD counts were 8 before and 8
  after, with no resource warnings. The surplus-response follow-up returned
  200 one-shot and 403 persistent, reproducing the documented risk of
  associating an earlier extra response with a later request.
- TCP passed 78/78 in 21.318 s, including EVENT and POLL cancellation.
  Across 1,000 churn cycles, client FDs stayed at 7 and peer FDs at 9
  from start to finish. Samples showed no orphaned TCP sockets. The
  [intermittent cloud assertion](#cloud-verification-only) did not recur.
  The fixture timing hypothesis remains unproven.

No timing adjustments, production changes or assertion relaxations were needed.

### Loopback measurements

Both commands reported PASS for loopback checks.

```bash
timeout 45 python -Bu -m engineering.probes.http_026 --count 25 --cycles 1 --idle 2
timeout 180 python -Bu -m engineering.probes.http_026 --count 500 --cycles 10 --idle 10
```

| Measurement | Short one-shot | Short persistent | Extended one-shot | Extended persistent |
|---|---:|---:|---:|---:|
| Requests | 25 | 25 | 500 | 500 |
| Connections | 25 | 1 | 500 | 1 |
| Reuses | 0 | 24 | 0 | 499 |
| Median latency (ms) | 11.654 | 4.447 | 11.624 | 4.439 |
| p95 latency (ms) | 13.226 | 4.767 | 11.841 | 4.608 |
| Maximum latency (ms) | 44.293 | 10.487 | 44.141 | 10.957 |
| Maximum loop delay (ms) | 21.866 | 0.875 | 21.630 | 1.157 |
| Wall time (s) | — | — | 5.892 | 2.259 |
| CPU (% of one core) | — | — | 99.948 | 99.965 |

Short recovery used four requests on three connections. Read timeout took
512.495 ms, cancellation 2.982 ms and retirement at most 2.602 ms.
Process RSS rose from 25,856 to 26,556 KiB. Idle CPU was approximately
0.749% of one core.

Extended recovery induced ten read timeouts and ten cancellations with
twenty successful recovery exchanges. The peer saw 40 requests on 21
connections with 19 reuses. Maximum recovery loop delay was 2.016 ms.

| Extended recovery (ms) | Median | p95 | Maximum |
|---|---:|---:|---:|
| Read timeout | 505.719 | 512.533 | 512.533 |
| Cancellation | 2.915 | 3.062 | 3.062 |
| Retirement | 0.899 | 2.748 | 2.774 |

Extended process RSS started at 25,844 KiB and reached 26,532 after
one-shot, 26,544 after persistent, 26,676 after recovery and 26,680 after
idle (+836 KiB overall). Idle CPU was 1.109% of one core with maximum
loop delay of 0.337 ms.

Neither run showed unexpected peer requests or automatic replay. Every
phase returned to seven FD entries and zero other live tasks.

### Conclusion

Ordinary asynchronous HTTP passed standalone Pi Zero 2 W loopback
qualification. Extended latency was consistent with the short run.
Connection ownership and recovery behaved as expected with no observed
accumulation of descriptors or outstanding tasks. Persistent surplus-response
association remains a protocol limitation.

CPU, RSS and scheduling observations include the simulated peer and
instrumentation. RSS samples cannot establish indefinite leak freedom.
No physical home theater equipment was contacted, so equipment latency
and reliability remain unknown. No production adapter integration took place.
Mixed device traffic, GPIO/OLED responsiveness, representative battery
consumption and application-level recovery remain deferred.

## Original owner runbook (historical)

Use one Bash SSH session on the Pi. Run one block at a time through stage 4.
Keep both output streams and the revision for review. All tests are
non-interactive with ephemeral IPv4 loopback sockets only, including simulated
Denon approvals. No tokens or response deadlines. Only setup needs Internet.
Times are estimates. Outer timeouts guard against hangs.
Stop on any error, hang, warning about leaked resources, unexpected prompt,
unexpected endpoint or missing output. Keep the first failure and traceback.
Seek guidance on suspected transport defects before changing code or limits.

### 1. Non-interactive setup and environment check (about 1–5 minutes)

Use the [existing SSH alias and system Python](../../docs/DEVELOPMENT.md).
A fresh sibling directory leaves app, dev and the existing venv untouched.
Expect a clean checkout matching the reviewed PR head, Linux ARM, CPython
3.13 (platform baseline 3.13.5), readable procfs, pinned versions and
"No broken requirements found." Stop on mismatch, missing venv support,
memory pressure or install failure. Do not upgrade system packages.

```bash
q=$(mktemp -d "$HOME/clonker-20000/http026.XXXXXXXX") &&
echo "$q" &&
GIT_TERMINAL_PROMPT=0 GIT_SSH_COMMAND='ssh -o BatchMode=yes -o StrictHostKeyChecking=yes' \
  git clone --depth 1 --branch assignment-026-http-pi \
  git@github-clonker20000:djacobson/clonker-20000.git "$q/src" &&
cd "$q/src" && git status --short --branch && git rev-parse HEAD &&
uname -srm && python3 -VV && free -h &&
ls /proc/self/fd && grep VmRSS /proc/self/status &&
cat /proc/sys/net/ipv4/tcp_{r,w}mem &&
python3 -m venv "$q/env" && py="$q/env/bin/python" &&
"$py" -m pip install --no-input --only-binary=:all: -r requirements.txt &&
"$py" -m pip check && "$py" -m pip freeze &&
export PYTHONPATH=.:engineering/probes &&
"$py" -B -c 'import anyio, httpcore, h11, qualify_025; print(httpcore.__version__)'
```

The [pins](../../requirements.txt) use portable Python packages. Expect
httpcore 1.0.9, h11 0.16.0, anyio 4.14.2, certifi 2026.10.19 and idna
3.18. Only Python 3.12 needs the additional typing_extensions pin here.

### 2. Non-interactive HTTP qualification (roughly 3–30 seconds)

```bash
timeout 60 "$py" -B -W error::ResourceWarning -m unittest -v qualify_025
```

Expect 15 tests, OK, churn FD/latency and surplus diagnostics. Stop on
failure or resource warnings even with OK. Persistent surplus 403 is a
known association risk dependent on segmentation. See 025 for interpretation.

[Fixture review](../probes/qualify_025.py) found no ARM native layout
dependency. Linux listen(0) plus one filler assumes the next connect stalls
for 50 ms. The 16 MiB upload needs memory for copies and enough backpressure
after a 4096-byte prefix for a 100 ms write timeout during a 350 ms pause.
Larger kernel queues or slow allocation can change the fault reached.
The 10 ms drip, 120 ms total, 50 ms read, 80 ms expiry, 30 ms injected
cleanup and two-second polling guard are sensitive to scheduling and asyncio
debug overhead. Capture exact phase, memory and buffer settings on failure.
Do not tune Linux or relax assertions.

### 3. Non-interactive TCP and simulated Denon regression (about 15–90 seconds)

```bash
timeout 180 "$py" -B -m unittest -v qualify_010 qualify_011 qualify_014 qualify_015 qualify_022 qualify_023
```

Expect diagnostic traffic, 78 tests and OK. Stop on any failure including
a missing simulated command. Preserve the mode and command list.

### 4. Non-interactive short measurement (about 3–10 seconds)

```bash
timeout 45 "$py" -Bu -m engineering.probes.http_026 --count 25 --cycles 1 --idle 2
```

Expect four JSON lines and PASS loopback checks. Stop before extending for
owner review, especially on unexplained FD growth, sustained RSS growth,
missing cleanup, unexpected arrivals or long scheduling delays.

### 5. Non-interactive extension only after owner review (about 15–60 seconds)

```bash
timeout 180 "$py" -Bu -m engineering.probes.http_026 --count 500 --cycles 10 --idle 10
```

Expect the same four rows and PASS. Adjust count per success mode, recovery
cycles and idle seconds independently. Allow at least idle plus 0.5 seconds
per cycle plus exchange and startup time. Review resource trends against
stage 4. Stop on the same anomalies or declining available memory. Large
one-shot runs can accumulate TIME_WAIT sockets and exhaust ephemeral ports.

## Reading the [probe](../probes/http_026.py)

- Checks require N one-shot connections, one persistent connection with
  N−1 reuses and matching generation evidence for uninterrupted bursts.
  Each of C recovery cycles stalls a POST until read timeout, succeeds on
  a new generation, cancels another stalled POST after arrival and succeeds
  fresh again. Expect 4C requests and 2C+1 connections. Ordered unique paths
  and peer serials check for automatic replay. Require closed retirements and
  no other live tasks after drain. A scheduling pause reaching the one-second
  idle lease can invalidate the uninterrupted setup. Inspect before diagnosing.
- All performance numbers are observations. Successful calls include any
  connection setup and one-shot cleanup. Timeout starts at invocation,
  cancellation at cancel(), both through exception delivery. Retirement uses
  cleanup_elapsed including writer termination and close, pooled across
  retirements in each row. Times in ms show sample size, median, nearest-rank
  p95 and maximum. Small samples give little tail evidence.
- Process CPU seconds and percent of one core include the peer, sampling
  and cleanup. Idle measures the drained loop with a 10 ms timer still
  running. Lag is timer lateness, rescheduled from each callback. Missed
  intervals are not counted individually. n=0 means no sample.
- Current VmRSS, FD directory entries (including enumeration) and live tasks
  excluding the driver are sampled before setup, first/middle/last iterations
  and after shutdown. Active counts include fixture resources. Cold imports,
  allocator retention, sample arrays and sorting between phases influence RSS.
  Snapshots miss peaks. No power, independent client CPU, leak freedom or
  device latency conclusions.

## Cloud verification only

Linux x86_64 CPython 3.12.14, fresh venv, pins installed and pip check clean.
Sandbox needed external package and local bind permissions. HTTP 15/15 in
2.459 s. TCP diagnostic rerun 77/78 in 15.591 s. In
qualify_023.Event.test_cancel_wait the list held only MV? when MV? followed
by MVDOWN was expected. The fixture joins the peer thread at cleanup after
the assertion, so observation timing is plausible but unproven. Unchanged
full repeat 78/78 in 15.072 s. Preserve this intermittent result for review.

Short defaults passed. One-shot and persistent median/p95/max ms were
1.045/3.471/9.472 and 0.358/0.886/1.311. Peer counts 25/25/4 on 25/1/3
connections. Recovery timeout 503.02 ms, cancellation 0.37 ms. All phases
returned to seven FD entries and zero other tasks. RSS 20540 to 21204 KiB.
Five successes per mode with three recovery cycles and 0.2 s idle also passed.
