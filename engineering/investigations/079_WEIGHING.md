# 079 — Weighing the Black Box

Owner plan for [D36–D47](../decisions/APPLICATION_ARCHITECTURE.md#black-box-decisions)
after [078](078_CAPTURE.md). Pi execution, acceptance and Chapter 13 closeout remain open.
No deployment or equipment access. Both stages use disposable data.

## Stage A · non-interactive

Allow 6–10 minutes on the Zero 2 W. No prompts, tokens or response
deadlines. Each child has a 120 s watchdog. Stop on a traceback, timeout,
missing summary or wrong revision and retain the partial output.
Optional `--smoke` takes roughly 1–2 minutes and cannot qualify performance.

After authorization use an isolated clean Git checkout of the reviewed PR
at `~/clonker-20000/qualification-079` with full history and the project's
pinned venv. Leave app, dev, runtime and any live process alone. Use a quiet
Pi, stable power and cooling, the same SSH/tmux console, no concurrent
benchmarks. Confirm the private output directory is on the SD filesystem
and has at least 64 MiB free. Keep stderr on the console. From Bash run

```bash
cd ~/clonker-20000/qualification-079
source ../venv/bin/activate
git status --short
git log -1 --oneline
git cat-file -t 49622206ef43c04b12c16c5e91b6fa41c8d84318
umask 077
export TMPDIR="$(mktemp -d "$HOME/clonker-20000/weigh-079.XXXXXX")"
echo "$TMPDIR"
df -h "$TMPDIR"
python -m pip freeze > "$TMPDIR/packages.txt"
conditions() {
    date -u
    uptime
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
    vcgencmd measure_temp
    vcgencmd get_throttled
}
conditions > "$TMPDIR/before.txt"
python -B engineering/probes/qualify_079.py > "$TMPDIR/results.jsonl"
echo "probe exit $?"
conditions > "$TMPDIR/after.txt"
wc -l "$TMPDIR/results.jsonl"
tail -1 "$TMPDIR/results.jsonl" | python -m json.tool
```

Expect a clean tree, baseline type `commit`, exit 0, 38 lines (10 for smoke).
Keep packages, conditions, JSONL and notes on unusual load, warnings,
storage and throttling private. Share sanitized measurements for review.
The script removes temporary source and archives. It never checks out or
imports the working tree as the baseline.

### Comparison design

[Driver](../probes/qualify_079.py) runs fresh isolated interpreters.
`4962220` merged 074 immediately before 075 added the recorder. It includes
qualified Chapter 12 behavior and the same dependency pins and mixed fixture
as 078. Git archive supplies its actual source and probe imports. Disabling
today's console still pays for history, counters, correlation and providers.

Five rounds rotate starting case and reverse alternate orders. Each process
warms one batch then measures 16. One batch schedules 64 synthetic volume
inputs against absolute 5 ms offsets, reversing every four, drains, then
runs two Movie recipes. The 033 starter's Roku Home and Denon Quick Select
pair repeats six times with eleven 5 ms waits. Each run checks 1,408 results,
order and attempted writes against expectations. A compressed high load
makes small differences visible. No physical encoder or household timing claim.

* **base, off, info** compare old code with current recorder alone and
  default INFO. Quiet successes are intentional. Publication exercises the
  console before timing. Warnings occur in fault runs.
* **blocked** holds the DEBUG worker in a stream write through child exit.
  Require saturation and console drops. The recorder must remain usable.
* **capture** starts a manual report during each reversal train. A competing
  call must encounter the occupied gate. Check overlapping inputs, reader
  busy/idle launch tails and process minus loop-thread CPU for contention.
* **base-fault, fault** fail eight consecutive volume operations before
  adapter execution in batch nine, then resume. Only current code pins,
  suppresses seven repeats and saves. Retrieve Latest twice and slot 1
  during activity if saved in time. Always verify the final archive.
  Smoke moves injection to batch one.
* **profile** independently traces 32 batches with bounded timing buffers,
  eight bursts and three retained ranks. Only this child zeros quiet and
  write intervals to accelerate rotation. Follow-up, fsync and real rotation
  remain enabled. Inspect live allocations and RSS every fourth batch from
  batch 16 at equivalent post-write phases. Exclude these timings from comparisons.

### Reading the evidence

JSONL starts with revisions and platform, then one row per child including
profile. Final deltas give each round's current minus matched baseline and
the median of those differences. Compare off to info and info to stresses
within each round too. `ms` contains sample count, nearest-rank p50/p99 and
maximum. Small-sample p99 often equals maximum.

| Measure | Boundary and limitation |
|---|---|
| input_jitter, admission, input_execution, input_write | Scheduled to observed input, submit duration, observed to router entry and fake TCP send respectively. Failed inputs have no write. |
| spacing, write_spacing, late, service | Within-train router and write intervals, task creation minus production due, router duration including simulated service. Lateness includes eligibility and contention. |
| recipe_net, gap | Submit to drain less 55 ms, including timer overshoot. Actual interval of a 5 ms asyncio heartbeat. |
| empty_ms, snapshot, full_snapshot, render, capture/latest/1, fsync | Empty freeze before publication, all and full freezes, worker rendering, end-to-end in-process download and file/directory sync calls. No HTTP transfer cost here. |
| memory, growth_bytes | RSS bytes, entries, overwrite count and retained seconds per batch. Profile adds traced live bytes and final minus batch 16. Includes allocator caching and probe bookkeeping. |
| cpu_s, loop_cpu_s, cpu_core_pct | Process and owner thread CPU, paired difference in percentage points of one core. Worker CPU includes other threads. Cannot isolate GIL wait. |
| write_bytes, mmc_bytes, archive_bytes | Linux process storage accounting, whole mmcblk0 sectors × 512 if exposed, logical retained sizes. Filesystem metadata, delayed writeback and unrelated traffic affect counts. No physical flash wear estimate. |

The driver instruments only child processes. It reuses 077's writable socket
approach, production Denon send path and Roku owner with immediate HTTP
acceptance. No device round trips, idle reader, real transport contention or
protocol qualification. Clock pair cost is in ns. Heartbeat, observer,
memory reads and timing lists add work. The recorder occupancy sample copies
references once per batch on current builds. A blocked stream models worker
backpressure, not a stalled shell's other output. Stage B covers actual HTTP.

### Proposed owner review criteria

1. Require all functional checks, zero rejected records, no unexpected
   incidents, console errors or ordinary drops, and no routine diagnostic
   writes. Check all 16 captures, positive overlap, archive sizes ≤1 MiB,
   suppression, independent recovery and three distinct rotated files.
   Review any missing slot read, incomplete marker or lost terminal.
2. Require 4,096 entries after fill, correct overwrite accounting and at
   least three full overwrites in profile. Inspect retained seconds and
   complete recipe plus lead-up. Investigate sustained growth across equal
   phases, especially >256 KiB live or >2 MiB RSS after batch 16.
3. For normal operation propose ≤1 ms median paired p99 increase for
   admission, execution entry, write, spacing and dispatch lateness,
   ≤2 ms for heartbeat p99 and median net recipe, ≤5 additional core
   percentage points and ≤8 MiB additional steady RSS. Review stress
   deltas separately for interference and recovery. Flag downloads near
   the five-second work limit and any p99 lateness >20 ms or gap >100 ms
   in any case per D47.
4. These are investigation thresholds. Compare all five signs and spreads,
   input jitter, worker overlap, console backlog, sync and thermal evidence.
   Repeat the matched series under quiet conditions for ambiguous or
   persistent shifts. Separate scheduler spikes shared by controls from
   repeatable changes. Record tradeoffs and unresolved losses for David.
   No automated timing verdict or chapter closure.

## Stage B · interactive, owner supervised

Allow 3–5 minutes. No confirmation tokens or prompt deadlines. Wait for
each actual mode before continuing. Allow 10 s per transition or download
(five seconds each for work and response), then stop and record the symptom.
Use an unused loopback port 9090 and a trusted local session. The
[wrapper](../probes/operate_079.py) runs main with the sanitized fixture,
replaces all routed execution, blocks outbound connect/sendto and deletes
its temporary directory at exit. No private configuration. Never use a
live controller for this procedure.

In the same Pi shell as above run

```bash
python -B -m engineering.probes.operate_079
echo "application exit $?"
```

1. Note the printed PID. Expect INFO startup, publication at revision
   `a2354e43` and actual RUN. In a second Pi shell set `pid` to that
   exact decimal PID and run `kill -USR1 "$pid"`. Expect CONFIG admin
   available. On a workstation with the owner's configured Pi SSH alias
   in `PI`, run `ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:9090:127.0.0.1:9090 "$PI"`.
2. Open <http://127.0.0.1:9090/> through the tunnel. Under Diagnostics
   choose **Capture and download**. Keep the attachment private. Do not
   edit, pair or save. Open <http://127.0.0.1:9090/remote.html> in a
   second tab. In Den press **Home** once. Expect admission and an
   INTERRUPTED warning with OSError. This is the only injected action.
3. After two seconds download **Latest incident** then **Retained 1**.
   If pending, retry after the follow-up. Match run, UTC, primary sequence
   and invocation. Expect saved versus archive snapshot, failed terminal
   and no cleanup error. Retained 2 and 3 should return 404 in this fresh
   directory. Stage A checks populated older ranks.
4. Press **Back** in Den, then capture again. Verify a new completed
   invocation, depth zero, unchanged activation and still available CONFIG.
   Check all reports for identity, clocks, reason, losses, six timestamped
   providers, resources and ordered events. Check for missing sections,
   raw errors, `private-canary`, addresses, credentials, paths, private
   names and payloads. Compare [078 samples](078_CAPTURE.md#offline-evidence).
   Keep four downloads and a private checklist of console observations.
5. Run `kill -USR2 "$pid"`, verify RUN and listener closure, then
   `kill -TERM "$pid"`. Expect orderly shutdown and exit 0. Close the SSH
   tunnel with Ctrl-C. On any abort stop only the verified wrapper PID.

## Cloud checks and review item

CPython 3.12.14, Linux. Completed the smoke command above with `--smoke`
and separately exercised 16-batch capture and fault children. Profile ended
at 4,096 entries and 14,259 overwrites. Batch 16 to 32 growth was 16,921
traced bytes and 131,072 RSS bytes. Repeated rotation and blocked-console
saturation succeeded. A baseline heartbeat gap reached 98 ms in smoke.
One short cloud comparison cannot establish a Pi performance difference.

**Visibility limit for review.** In the 16-batch fault child, both Latest
reads and Retained 1 preserved the original INTERRUPTED sequence and time.
All three flagged a gap and lacked the matching TERMINAL. The first
snapshot ends at interruption. Continued work generates more than 128
records before the one-second follow-up, which takes only the newest 128.
The driver records this separately in `incomplete` and `incident_terminals`.
Review whether the bounded loss is acceptable or terminal preservation needs
separate work. No production policy change here.

Loopback bind failed in the restricted sandbox. With cloud loopback enabled,
HTTP checks against the Stage B wrapper exercised startup, USR1, capture,
Home, Latest, Retained 1, Back, recapture, USR2 and TERM (exit 0).
The second manual report contained failed then completed terminals.
Browser interaction, SSH tunnel, full five-round comparison, SD behavior
and Pi acceptance remain unverified.
