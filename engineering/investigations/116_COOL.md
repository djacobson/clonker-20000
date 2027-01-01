# Chapter 18 — The Monster Learns to Keep Its Cool

## Assignment 116 — Bounded Rotary Recovery

[Approved proposal](115_TWITCH.md#production-proposal) implemented in
[Reader](../../clonker/controls/gpio.py). David accepted Assignment 116
after review, approval, merge and deployment of [PR #120](https://github.com/djacobson/clonker-20000/pull/120)
and physical acceptance. Chapter 18 closes when this documentation merges.
No further deployment is required.

**Original implementation context.**
The Cloud checkout initially stopped at #117. Fetched main matched
`663bfe8174b12a5e5ac725c74b7f335ad39fc195` exactly. Its production package
matches the owner-reported installed #118 below. Implementation used no appliance access.

### Policy and ownership

One request. Four ordinary passes. Keep the existing conditional yield
and one continuation. Carry the remaining count, predictions, touches,
minimum event time and union of differences from committed levels on
discarded raced snapshots. A reversal cannot erase evidence. A quiet
disagreement precludes deferral. Each yield reserves a full 64-event read
from the same 256. At 192 consumed the final read may use all 64. At 193
decline even if only one more event seems likely.

Only a still-ready queue or raced snapshot on pass five can open the
last opportunity. Require an event on pass one, exactly one reported
rotary phase through pass five and no raced change outside that pair.
Require intact decoding, settled assigned RUN, no rearm, recovery in
progress, probes, pending deadlines, held or muted buttons. Check again
after one listener yield and at verification. Cancellation propagates
through existing listener cleanup. Never advance pending work to qualify.

Use the minimum reported monotonic timestamp across **all** batches,
including out-of-order timestamps. Keep the baseline and rejoin fences,
future-time and per-line sequence checks. The inclusive maximum age is
5,000,000 ns at admission, resume and final check after the grouped
snapshot and readiness poll. One ns more fails. This follows the approved
oldest-event refinement. Unlike the lab, time before the first edge
doesn't count. No turn-entry clock. Compare in ns before reporting whole µs.

The sixth pass must drain, match all predictions and leave every other
level unchanged. Either phase of the same pair may arrive in the tail.
Reseed just that encoder with verified A/B and zero travel before sampling.
One step may be lost. Preserve the other decoder history. Volume leaves
the existing interlock alone. Custom emits the existing interlock.
[Physical](../../clonker/controls/physical.py) requires a decoded scroll
that selects a choice before Run, including single-choice wrap.

No Shift reconstruction. Global loss abandons pending Run, cancels owned
demand and requires fresh gestures. A held button is muted through release.
This can still interrupt Shift. Keep the 30 ms exhaustion pause and 50 ms
room guard, immediate gap invalidation and verified baseline rules,
four-loss and consecutive exhaustion limits and source reopen policy.
A completed rescue counts once toward sixteen pressured completions in
one second. Pressure escalation precedes any rotary commit.

### Cost and evidence

* Healthy before and after, one ready batch takes three zero-time polls,
  one edge read and one grouped sample, no deferred yield. Idle uses two
  polls and one sample. Listener fairness yield unchanged. No additional
  calls, allocated objects, GPIO operations, clock reads, diagnostics or
  persistent writes on first-pass success by inspection. Extra frame
  space and local instructions remain. Initialize oldest, raced-state
  reference and first-read flag, cache the timestamp and compare/update
  the minimum per edge. Resume uses the record directly. No duration
  arithmetic or extra closure cells (both versions capture self and levels).
* Existing continuation still has one deferred yield and at most one
  read. Races now scan 21 levels and accumulate a set. Exhaustion builds
  a Deferred record and set if needed instead of a two-item tuple.
  Restore actual counters, check stage and retain normal pressure accounting.
* Exceptional only, evaluate gates, clock age, emit one outcome, and if
  admitted yield once more for up to one read and grouped verification.
  No new timer, task, dependency, pacing or per-edge logging.

[20123 ACQUISITION](../../clonker/system/diagnostic_catalog.py) uses
Volume, Custom or all when ambiguous. Read `rotary verified` alone,
`rotary declined` before the extra yield or `rotary failed` after it.
Evidence includes the pass-five cause, event count, age_us, check_us
(admission to check, None before admission) and rejection detail.
Use all/inhibited, masks, timing, short retry, verified-after and reopen
records to distinguish actual global loss, gaps and source errors.
20124 LOCAL_CORRECTION is unchanged. During ordinary use review Flight
Recorder outcomes by pair and cause, ages, delays and repeated fallback.
Retain both Bourns PEC11Rs unless component-specific evidence emerges.

### Completed host qualification

192 tests passed on the code revision below. Run from the repository root
with loopback available.

```bash
python -m unittest engineering.probes.{test_controls,test_diagnostics,test_grouped,test_gpio_086,test_gpio_090,test_gpio_lab,test_twitch,test_rotary_recovery,qualify_097,qualify_098,qualify_099,test_100}
```

[Native controls](../probes/test_rotary_recovery.py) passed all 14 tests,
including 4,999,999 / 5,000,000 / 5,000,001 ns in each batch, 192/193/256,
pressure, cancellation, rearm, gap, stale and invalid times, scope,
reversed changes, source failure and silent pair reset. Pipe integration
covered Shift Power/Mute, abandoned release, interlock and execution.
Separate experimental replay also passed 6/6 and four historical controls.

[Replay](../probes/gpio_lab/replay.py) used the same candidate harness
with two archived packages, baseline `41a7fc6a86464cc5aa37e2bdf04507f7c93a30ed`
and native `db318b9a159427952eb0f1a8dbdaf5441c8d4093`. No experimental hook
in either arm. Cloud x86_64 Linux 6.18.64, Python 3.12.14, nice +10.
Scripted GPIO, real monotonic ms, including tracing and scheduling.

| BCM/trial | Base attempt | Age at loss | Loss to RUN | Native attempt | Yield through completion | Total | Verified age |
|---|---:|---:|---:|---:|---:|---:|---:|
| 5/1 | .180 | .147 | 81.177 | .100 | .084 | .184 | .135 |
| 5/2 | .109 | .104 | 80.861 | .077 | .068 | .146 | .108 |
| 5/3 | .117 | .113 | 81.384 | .268 | .086 | .353 | .311 |
| 22/1 | .115 | .111 | 80.846 | .062 | .064 | .127 | .094 |
| 22/2 | .170 | .167 | 81.165 | .079 | .089 | .168 | .124 |
| 22/3 | .066 | .062 | 80.866 | .229 | .094 | .323 | .283 |

All six baselines lost globally after five reads and one deferred yield.
All six native trials verified after six reads and two deferred yields.
BCM 5 used 12+1 events (ready), BCM 22 used 5+1 (race). Baseline consumed
the last event during recovery. Including setup and recovery, each arm
used six event reads. Grouped samples were 6/5 baseline and 5/4 native
for BCM 5/22. Totals independently rounded. Native completion includes
sample and trace bookkeeping beyond check_us. Mean loss to RUN 81.050 ms,
mean additional interval 0.081 ms, maximum verified age 0.311 ms.
Experiment 9 on Pi measured 82.612, 0.450 and 1.298 ms respectively.
Outcomes agree. Host timing, different instrumentation and the refined
age origin preclude a Pi speed comparison. The quiet tail is synthetic.

### On-target deterministic replay

David ran the same baseline and native candidate on the Raspberry Pi
Zero 2 W with production service undisturbed. GPIO delivery was scripted
with real monotonic timing and no experimental recovery hook. Both arms
reported PASS. All six baseline failures reproduced, all six native
recoveries verified and all 14 native control tests passed.

| Trial | Baseline loss to RUN (ms) | Native yield + check (ms) | Native event age (ms) |
|---|---:|---:|---:|
| Volume 1 | 82.460 | 0.719 | 1.283 |
| Volume 2 | 84.416 | 0.608 | 1.146 |
| Volume 3 | 81.974 | 0.544 | 1.115 |
| Custom 1 | 82.005 | 0.562 | 0.829 |
| Custom 2 | 81.958 | 0.561 | 0.830 |
| Custom 3 | 82.029 | 0.559 | 0.859 |

The baseline took 82.474 ms on average from global loss to RUN. The
native interval averaged 0.592 ms for the additional yield and check.
These intervals measure different work. Their ratio cannot establish
overall application speedup. The oldest event at verification was at
most 1.283 ms against the approved 5 ms limit.

#### Replay procedure for reference

Zero 2 W, Raspberry Pi OS Lite Debian 13 Trixie, 6.18.65+rpt-rpi-v8,
Python 3.13.5, gpiod 2.6.0. No chip access or checkout change.

```bash
(
  cd ~/clonker-20000/app || exit 1
  set -eo pipefail
  base=41a7fc6a86464cc5aa37e2bdf04507f7c93a30ed
  rev=db318b9a159427952eb0f1a8dbdaf5441c8d4093
  git fetch origin "$rev"
  lab=$(mktemp -d)
  log=$(mktemp "$HOME/replay-116-XXXXXX")
  echo "Keep $log"
  mkdir "$lab"/{baseline,native}
  git archive "$base" clonker | tar -xC "$lab/baseline"
  git archive "$rev" clonker engineering/probes | tar -xC "$lab/native"
  {
    for arm in baseline native; do
      (cd "$lab/$arm"
       echo "$arm base=$base candidate=$rev"
       PYTHONPATH="$lab/native" nice -n 10 ~/clonker-20000/venv/bin/python -Bu -m engineering.probes.gpio_lab.replay "$arm")
    done
  } 2>&1 | tee "$log"
)
```

### Production deployment and physical acceptance

The routine [Clonker - Deploy](../../docs/APPLIANCE.md#routine-use) procedure
confirmed the previous revision `41a7fc6a86464cc5aa37e2bdf04507f7c93a30ed`
and deployed `e55d66eb388e02698ac32c17e8f9b9fafbf337ba`. Compatibility
and staging passed, the service retired cleanly and offline verification
passed. Household configuration was `287adc27`, activation sequence 1.
Both after restoration and after the exercises, the service was enabled,
active and running with result success and zero restarts.

David confirmed immediate Volume response, brisk direction reversal,
Custom Action selection and execution, Shift Power and Mute corrections,
silent Shift release, room ownership, CONFIG priority and normal service
health. Flight Recorder captured 166 records with no overwrites or
rejections. Four successful 20124 LOCAL_CORRECTION events confirmed
Power and Mute prediction corrections and restoration.

There were no 20123 ACQUISITION events. The exercises never triggered
bounded rotary recovery, so natural effectiveness remains unverified.
Active Shift and other live gestures remain conservatively excluded.
Both Bourns PEC11Rs remain installed. No further mechanical investigation
is requested. David will use Clonker normally and provide Flight Recorder
captures if meaningful anomalies occur.

### Incidental Den HTTP timeout

After the exercises David observed UNCERTAIN HOME in the Den. Flight
Recorder showed the following sequence.

| Invocation | Connection | Outcome | Elapsed (ms) |
|---|---|---|---:|
| 8 | New, generation 1 | HTTP 200 | 70.286 |
| 9 | Reused, generation 1 | `ReadTimeout` during `receive_response_headers`, delivery uncertain | 511.368 |
| 10 | New, generation 2 | HTTP 200 | 61.578 |

The failed connection retired cleanly and normal operation resumed.
The cause remains unknown. No evidence links this timeout to GPIO
acquisition or bounded rotary recovery. Monitor during ordinary use.
It does not block Chapter 18 closure. No HTTP policy change is authorized.
