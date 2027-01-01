# Chapter 18 — The Monster Learns to Keep Its Cool

## Assignment 116 — Bounded Rotary Recovery

[Approved proposal](115_TWITCH.md#production-proposal) implemented in
[Reader](../../clonker/controls/gpio.py). Review candidate only.
The Cloud checkout initially stopped at #117. Fetched main matched
`663bfe8174b12a5e5ac725c74b7f335ad39fc195` exactly. Its production package
matches the owner-reported installed #118 below. No appliance access.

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

### Outstanding owner Pi replay

Zero 2 W, Raspberry Pi OS Lite Debian 13 Trixie, 6.18.65+rpt-rpi-v8,
Python 3.13.5, gpiod 2.6.0. No prompts, deadlines or gestures. Run only
this scripted command alongside service. No chip access or checkout
change. Expect PASS twice and 14 native controls. Keep the entire log
including any unexpected result.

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

### Outstanding physical acceptance

After review, owner merge and separate deployment authorization, use
[the routine pinned update](../../docs/APPLIANCE.md#routine-use).
Confirm the reviewed main revision and retain #118 for rollback. No OS,
configuration or hardware changes. In one short session in a safe assigned room:

1. Confirm immediate Volume response, then brisk direction reversals.
2. Select a safe Custom Action and execute it once on ordinary release.
3. Hold Custom, tap Power and release silently. Check local prediction
   only. Repeat separately for Mute. Restore intended predictions.
4. Verify room travel inhibits commands until the assigned room settles.
   Verify CONFIG takes priority across room changes and return to RUN.
5. Confirm normal service health, display, targeting and recorder evidence.

Stop for stray actions, sluggish Volume, ownership errors or recurring
pressure. Preserve the capture and use [rollback](../../docs/APPLIANCE.md#exceptional-manual-maintenance)
only with owner approval. No twitch required. This checks ordinary
behavior. Natural recovery effectiveness remains open for normal use.
