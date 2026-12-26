# 023 — Pi qualification and guarded Denon asyncio trials

[Assignment](../assignments/023_PI_QUALIFICATION_DENON_ASYNCIO.md) · [022 cloud baseline](022_TCP_READINESS_IMPLEMENTATION_QUALIFICATION.md) · [Owner procedure](#owner-procedure)

## Assignment 022 owner evidence · December 25, 2026

David deployed merged Assignment 022 (#28) via Termius and ran these tests.
ChatGPT transcribed his Termius screenshots. Codex did not run these Pi tests.
Raspberry Pi Zero 2 W, clonker-pizero, Linux 6.18.65+rpt-rpi-v8 aarch64,
glibc 2.41, Python 3.13.5 in the existing application virtual environment.
Governor, thermal state, detailed background activity and system power unknown.

### Regression

Recorded non-interactive loopback command, no prompts or equipment effects.
All suites reported OK (90 s limit each, break on error).

```sh
for i in 010 011 014 015 022; do PYTHONPATH=. timeout 90 python -B engineering/probes/qualify_$i.py || break; done
```

| Suite | Passed | Seconds |
|---|---:|---:|
|010|8/8|1.837|
|011|8/8|3.467|
|014|10/10|1.278|
|015|16/16|5.906|
|022|6/6|0.614|
|Total|48/48|13.102|

Original 1,000-connection churn descriptors and PSS stabilized after settling.
Sampled TCP orphans stayed zero. Asyncio owner shutdown passed with a 0.101 s
slow-task diagnostic. That alone warrants no correction.

### Readiness comparisons

Recorded non-interactive loopback runs, no prompts or equipment effects.
Four established connections per mode. Short ran 45 s idle, 100 churn
iterations and 400 exchanges per mode. Extended ran 600 s idle, 1,000 churn
iterations and 4,000 exchanges per mode. Allow twice the idle interval plus
active work per comparison. Both modes completed both runs with no reported
assertion failures, unintended replay or failed resource settlement.

```sh
PYTHONPATH=. python -Bu engineering/probes/readiness_021.py --idle 45 --poll 2 50 --churn 100
PYTHONPATH=. python -Bu engineering/probes/readiness_021.py --idle 600 --poll 2 50 --churn 1000 --commands 1000
```

| Measurement | Short EVENT | Short POLL | Extended EVENT | Extended POLL |
|---|---:|---:|---:|---:|
|Idle process CPU (ms)|2.97|1024.41|3.48|13806.95|
|Idle scheduling callbacks|—|—|4|46832|
|Idle service calls|4|3516|4|46832|
|Empty idle calls|4|3516|4|46832|
|Burst process CPU (ms)|427.23|342.14|3828.45|2934.94|
|Pressure CPU (ms)|199.26|351.63|209.41|346.63|
|Active service calls|800|810|8000|8004|
|Empty active calls|0|10|0|4|
|Active callbacks|400|410|4000|4004|
|Descriptor reuse|97|76|977|620|
|Synthetic timer samples|68|106|646|1004|
|Idle threads / descriptors|5 / 19|5 / 19|5 / 19|5 / 19|
|Final threads / descriptors|1 / 7|1 / 7|1 / 7|1 / 7|
|RSS bytes at entry|22941696|28585984|22953984|30171136|
|RSS at idle start|28467200|28684288|28950528|30244864|
|RSS at idle end|28467200|28688384|28958720|30244864|
|RSS after|28585984|28729344|30171136|30588928|

| Milliseconds, median / sample p95 / maximum | Short EVENT | Short POLL | Extended EVENT | Extended POLL |
|---|---:|---:|---:|---:|
|Admission/start|.0077/.0136/.031|.0074/.0124/.0515|.0074/.0088/.064|.0071/.0082/.0548|
|Echo completion|2.996/4.8189/5.823|3.2101/3.738/9.1602|2.9143/3.2361/20.7897|3.1831/3.3251/7.1085|
|Wake to owner|.4252/1.9051/2.3985|.1704/.6123/1.167|.309/1.419/18.5295|.1822/.7366/4.2862|
|Synthetic timer delay|2.2662/4.552/5.7409|1.0271/1.3802/1.654|2.2266/3.4094/20.0816|1.0053/1.1569/4.9238|
|Deadline overshoot|.8263/.8647/1.3746|.4098/.7314/1.1642|.8361/1.0064/1.2401|.3557/.3963/.5328|
|Cancel and retire|.4311/.5597/.7138|.4273/.4922/.5229|.4359/.547/3.3242|.4314/.4848/4.5292|

[Probe](../probes/readiness_021.py) `exchange` runs from immediately before
`start_write` through verification of the full echo and local write outcome.
The table gives the median, sorted sample at zero-based index
`floor(0.95 × (n − 1))` and maximum across all clients. Wake delay and
admission-to-start time are separate distributions.

### Interpretation

EVENT eliminated periodic idle service. Its four empty turns marked observation
completion. Just 3.48 versus 13806.95 ms process CPU over 600 s strongly favors
EVENT at idle. Callback counts cannot measure OS wakeups. Process CPU cannot
establish system power or battery savings. Defer SparkFun measurements until
representative application workloads exist.

EVENT's median echo advantage was small compared with cloud results. Burst CPU
was about 25% higher short and 30% higher extended, while pressure CPU was lower.
**POLL gave better synthetic timer responsiveness during active traffic in both
runs.** Extended EVENT maxima for timer delay (20.0816 ms), wake to owner
(18.5295 ms) and echo (20.7897 ms) substantially exceeded POLL's. No common
cause established. Revisit overhead, tails and scheduling preference with GPIO,
OLED updates, dispatcher work and mixed transports together. The owner subsequently selected EVENT as the Linux default
and retained POLL at initialization for engineering and troubleshooting.

Extended idle RSS was essentially stable. Active growth might reflect allocator
retention or stored measurements. Cause unknown. Baseline threads and descriptors
returned in both modes. Long-term leak freedom remains unproven.

## Stage A · Codex simulation

Cloud Linux x86-64 Python 3.12.14, loopback sockets outside the restricted
sandbox. 010/011/014/015/022 passed 8/8/10/16/6 including all standalone
guards. [023](../probes/qualify_023.py) passed 30/30, 15 per mode, in 7.431 s.
No Pi deployment or equipment access by Codex.

[015 harness](../probes/denon_015.py) retains standalone behavior when mode
is omitted. With a mode, one asyncio Runner per trial drives sequential turns
under the same safety workflow. Only plain Session is eligible. Each wait ends
before Denon.service(0), replacement or retirement. Pending connect/write,
command deadline, adapter eligibility, query and idle limits bound waits.
TTY readiness wakes the helper during connected prompts. The adapter still
owns framing, command order, input stamps, spacing, stream reuse and delivery
evidence. Turn gaps include deliberate waits. This harness cannot benchmark
a continuously running application loop.

Loopback verified CR bytes, fragmented and unsolicited reports through idle,
three queries on one stream, A/B/A replacement, bounded pair and burst ordering,
20 ms captured input gaps and 50/25 ms eligibility. Cancellation during pacing
retired the pending step without sending it. Peer FIN stopped the trial.
Missing or ambiguous candidates, out-of-range baseline, unexpected level during
approval or following a step, declined restoration, incorrect token, missing TTY
and native mode combinations stopped safely. Simulated prompts include a pipe
standing in for a terminal. See the separate live results below.

## Owner qualification on 314dd27

David deployed `314dd27` on Raspberry Pi Zero 2 W `clonker-pizero`.
All **78/78 automated tests** passed with simulated peers on the Pi.
These totals include the earlier suites rerun alongside 023.

| Suite | qualify_010 | qualify_011 | qualify_014 | qualify_015 | qualify_022 | qualify_023 |
|---|---:|---:|---:|---:|---:|---:|
| Passed | 8 | 8 | 10 | 16 | 6 | 30 |

### Actual Denon receivers

Both modes passed read-only qualification on each receiver, including
persistent connection reuse after ten seconds idle. Representative scheduling
callback counts come from the readiness helper. The roughly ten-second EVENT
maximum service-turn gap includes the deliberate idle wait and gives no
evidence of event-loop blockage.

| Room | Receiver | Address suffix | Baseline | EVENT callbacks | POLL callbacks |
|---|---|---|---:|---:|---:|
| Den | Denon AVR-X3700H | .44 | −14.0 dB | 14 | 2582 |
| Sunroom | Denon AVR-X1800H | .40 | −26.0 dB | 14 | 2573 |

Both passed Den → Sunroom → Den with matching volume observations and
three connections each. EVENT recorded 15 callbacks and POLL 2402.
The probe explicitly replaces endpoints. A production room change alone
does not require retiring healthy connections.

### Sunroom volume trials

Both modes ended each trial with **PASS owner verified**.
The pair followed −26.0 → −26.5 → −26.0 dB. The burst followed
−26.0 → −26.5 → −27.0 → −27.5 → −27.0 → −26.5 → −26.0 dB.
The owner observed all six changes in each burst. Each of the nine burst
transmissions per mode took one native send call.

[Denon probe](../probes/denon_015.py) completion latency runs from just before
adapter command start to local write completion. Spacing measures successive
local completions against 50 then 25 ms targets in each direction.
Neither measures receiver execution time. Manual confirmation times differed,
so total elapsed times cannot compare transport performance.

| Measurement | Pair EVENT | Pair POLL | Burst EVENT | Burst POLL |
|---|---:|---:|---:|---:|
| Complete transmissions | 5 | 5 | 9 | 9 |
| Connection reuses | 4 | 4 | 8 | 8 |
| Connection establishment (ms) | — | — | 3.006 | 4.270 |
| First MVDOWN completion latency (ms) | 1.362 | 1.133 | 1.468 | 1.129 |
| First MVUP completion latency (ms) | 1.231 | 0.897 | 1.360 | 0.899 |
| MVDOWN first spacing (ms) | — | — | 51.382 | 50.787 |
| MVDOWN second spacing (ms) | — | — | 25.945 | 26.221 |
| MVUP first spacing (ms) | — | — | 51.412 | 50.838 |
| MVUP second spacing (ms) | — | — | 26.176 | 25.675 |
| Maximum native send duration (ms) | 0.133 | 0.173 | 0.161 | 0.177 |
| Scheduling callbacks | 21 | 2418 | 34 | 2466 |
| Total elapsed (s) | — | — | 20.902 | 18.201 |

### Interruptions

- EVENT interrupted during intentional idle reported retirement and `INCONCLUSIVE KeyboardInterrupt`.
- POLL interrupted under `timeout -k 2 400` reported retirement followed by `Killed`.
- Repeating POLL without the wrapper reported retirement and `INCONCLUSIVE KeyboardInterrupt`.

The precise cause of the wrapped termination remains unknown. Subsequent
normal equipment tests passed. [024](../assignments/024_TCP_ENGINEERING_CLOSEOUT.md)
closes this scope without a runtime correction.

## Owner procedure

After owner review and merge to main, use **Clonker - Deploy** (check deployed
revision), **Clonker - App Shell**, then one chosen command below. No additional
activation. Replace A_IP and B_IP inside quotes with verified distinct numeric
IPv4 addresses of powered receivers with TCP 23 available. Keep logs private.
Run one line at a time. Compare modes on the same setup after reviewing each
result. Never paste confirmations. No automatic progression between stages.

For all live trials, expect local completions, one numeric MV candidate per
two-second query window, retirement and PASS. Compare candidates to the panel.
Reports are uncorrelated observations. Local acceptance cannot prove execution.
Stop on mismatch, unexpected effect, FAIL, INCONCLUSIVE, absent PASS, nonzero
exit, watchdog or terminal loss. Inspect manually, assume possible delivery,
never replay or compensate automatically. Reestablish safe state independently
before a fresh read. Ctrl-C requests cancellation. Each command has a 3 s
transport deadline. Outer watchdog allows 2 s after timeout before forced kill.

### A · Optional Pi simulation

Non-interactive, no inputs, confirmations or input deadlines. Loopback only,
no equipment effects. Expect roughly 8–20 s and 30 tests OK. Stop on error,
failure or 90 s timeout.

```sh
PYTHONPATH=. timeout 90 python -B engineering/probes/qualify_023.py
```

### B · Read only

Each line is non-interactive. Supply A_IP only. No tokens or input deadlines.
Expect about 16 s each, three MV? queries, one connect and two reuses, with
10 s idle between second and third. Record unsolicited reports if any. Silence
is acceptable but leaves live unsolicited reception unverified. No volume,
mute, input, sound mode or power changes. Expect PASS for transport and MV
observations only. Compare receive logs, reuse, timings and wakes. For longer
observation adjust idle from 0.1 to 300 s and allow idle plus about 6 s.

```sh
timeout -k 2 400 python -Bu -m engineering.probes.denon_015 'A_IP' --mode POLL --stage read --idle 10
timeout -k 2 400 python -Bu -m engineering.probes.denon_015 'A_IP' --mode EVENT --stage read --idle 10
```

**Stop for owner review.** No changing operation follows from a read PASS.

### C · Individually authorized trials

Choose each trial and mode separately after B passes. For cancellation,
authorize a separate repeat of the corresponding B line with the same address
and no confirmation tokens. Press Ctrl-C once during the logged 10 s idle
(about 4–14 s from launch). Expect retirement, INCONCLUSIVE and exit 1,
no third query or equipment change. After inspection authorize a fresh full B
run and require a new connection and PASS. Avoid deliberate live write faults.

**Switch.** Non-interactive, A_IP and B_IP only, no tokens or input deadlines.
First qualify both receivers individually with B. About 6 s per line.
Read only, no state changes. Require A/B/A queries on three fresh connections,
matching panels and PASS. Skip without two approved receivers.

```sh
timeout -k 2 400 python -Bu -m engineering.probes.denon_015 'A_IP' --mode POLL --stage switch --second 'B_IP'
timeout -k 2 400 python -Bu -m engineering.probes.denon_015 'A_IP' --mode EVENT --stage switch --second 'B_IP'
```

**Volume prerequisites for every line below.** Interactive Termius TTY,
A_IP only, quiet source, exclusive control, safe low level with margin from
configured limits. Volume may unmute. The −75 to −20 dB (5–60 absolute)
baseline guard cannot determine speaker safety. Allow about 10–11 s plus
response time per trial. Type each token with Enter within **30 s of its own
prompt** only after verification. Require one connection, reuse throughout,
settled panel and query agreement and PASS owner verified. If uncertain,
decline immediately. No automatic restoration.

**Pair.** Interactive, exact order within 30 s each: `pair` for safety,
`MVDOWN` after verifying baseline, `MVUP` only after verifying −0.5 dB
from baseline, `RESTORED` only after verifying original level. One step each way.

```sh
timeout -k 2 400 python -Bu -m engineering.probes.denon_015 'A_IP' --mode POLL --stage pair
timeout -k 2 400 python -Bu -m engineering.probes.denon_015 'A_IP' --mode EVENT --stage pair
```

**Burst.** Only after a successful pair here in the same mode and separate
authorization. Interactive, exact order within 30 s each: `burst` for safety
and prior pair, `MVDOWN` after verifying baseline, `MVUP` only after verifying
−1.5 dB from baseline, `RESTORED` only after verifying original level.
Three steps each way, six maximum. Expect approximately 50 then 25 ms between
local completions per group. Intermediate reports may skip steps and a whole
group may precede feedback. Record lag, overshoot or missed steps.

```sh
timeout -k 2 400 python -Bu -m engineering.probes.denon_015 'A_IP' --mode POLL --stage burst
timeout -k 2 400 python -Bu -m engineering.probes.denon_015 'A_IP' --mode EVENT --stage burst
```

## Cloud cancellation observation

During Assignment 033, `qualify_023.Event.test_cancel_wait` failed once
on cloud loopback. The peer recorded only `MV?`, missing the expected
`MVDOWN`. The next combined run passed all 132 tests with unchanged
transport code and assertions. Cause unknown. Revisit during integrated
Denon/Roku qualification.

Assignment 034 also observed this signature on cloud loopback in
`qualify_023.Poll.test_cancel_wait` at line 101 (141 of 142 passed).
The peer recorded only `MV?`. Both POLL and EVENT cancellation tests
passed on the unchanged repeat. The cause remains unknown.

### Assignment 035 cloud follow-up

On Python 3.12.14 the initial 160-test run passed. The expanded run
reproduced the EVENT line 101 mismatch. The isolated pair then passed.
The PeerFixture in qualify_015.py appends commands on another thread.
Its cleanup joins that thread **after** test_cancel_wait checks the list.

A temporary TestResult observed the unchanged tests. First series, 3/20
failures (1 EVENT, 2 POLL), all had both commands after cleanup. The
fixture captured the first series' immediate stdout. With a retained
snapshot, 5/20 failures (1 EVENT, 4 POLL) showed only MV? at addFailure
and exactly MV? then MVDOWN at stopTest. Both series had zero errors.
No ResourceWarnings observed. This demonstrates a peer observation race
in these samples. It cannot retrospectively establish every earlier
failure's cause. For integrated qualification consider synchronizing
with the peer before comparing the exact list. Keep the cancelled
operation and no-write assertions. No transport or test change here.

```sh
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning - <<'PY'
import unittest
from qualify_023 import Event, Poll
class Observation(unittest.TestResult):
    def addFailure(self, test, err):
        self.at_failure = test.commands.copy()
        super().addFailure(test, err)
    def stopTest(self, test):
        if self.failures and self.failures[-1][0] is test:
            print(test.id(), self.at_failure, "after cleanup", test.commands.copy(), self.failures[-1][1].split("AssertionError:")[-1][:90])
        super().stopTest(test)
result = Observation()
for _ in range(10):
    for case in Event, Poll:
        case("test_cancel_wait").run(result)
print(result.testsRun, len(result.failures), len(result.errors))
PY
```

### Peer synchronization

PR #41 follow-up calls `doCleanups()` in test_cancel_wait before comparing
the exact peer list. PeerFixture checks for extra bytes, joins the reader
with its existing four-second bound, surfaces reader errors and closes the
listener. The cancelled outcome, absent write and exact MV? then MVDOWN
assertions remain intact. No transport change. This addresses the observed
fixture race without assigning a cause to earlier uninstrumented failures.

```bash
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v $(for i in {1..25}; do echo qualify_023.Event.test_cancel_wait qualify_023.Poll.test_cancel_wait; done)
```

Cloud loopback passed 50/50 (25 EVENT and 25 POLL) in 6.277 s with no
warnings or intermittent failures.
