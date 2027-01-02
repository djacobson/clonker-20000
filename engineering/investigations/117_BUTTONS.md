# Chapter 19 — The Monster Learns to Push Buttons

## Assignment 117 — Ordinary Button Acquisition Investigation

**Proposed closeout for owner review.** Keep production unchanged.
The scripted Home-only failure remains possible. The owner exercise
did not reproduce it. The original Sunroom misses remain unexplained.
No deployment required.

Fetched main abed462 (#122). All Python modules in clonker/controls match
the last reported deployment e55d66e by parsed syntax tree. Cloud Linux
6.18.64 x86_64, Python 3.12.14, no gpiod. Owner Pi inventory below.
See [115](115_TWITCH.md), [116](116_COOL.md) and
[recovery contracts](../../docs/ARCHITECTURE.md#recovery).

### Owner Pi run

David verified Zero 2 W Rev 1.0, Debian 13.8 Trixie, Linux
6.18.65+rpt-rpi-v8, Python 3.13.5 and gpiod 2.6.0 in both environments.
GPIO group permissions, probe import and matching pin maps checked.
Production e55d66eb388e02698ac32c17e8f9b9fafbf337ba was healthy with zero
restarts. Investigation checkout 0e15d506eaca04763310d537c0ced7bf9e90887a.
Clean stop confirmed inactive, success, exit 0, MainPID 0, no competing
process identified.

The initial plan listing was mistaken for live prompts. David aborted,
observed the exclusive file creation guard refuse overwrite and completed
all 13 blocks with a fresh trace-2.jsonl (about 236 KB, kept private).
After probe exit the service remained cleanly inactive. David subsequently
confirmed Clonker was running again. Detailed post-start systemctl results
were not supplied.

### Physical evidence — independent review

Parsed all 4,337 JSONL records. The 4,263 timed rows include 13 begin/done
pairs, one complete marker, 218 reads and 562 kernel reports. Checked read
sizes, recomputed direction totals and clusters, and compared raw emits
with all 13 summary rows. All edge timestamps, read returns and emits
fall within their respective block boundaries. The preliminary numerical
results reproduce with the following qualifications.

**39 target gestures, 40 decoded presses and 40 releases.** Home had
30 targeted and 31 paired. Back, OK and Play/Pause each had three targeted
and three paired. Every block matched its target except 13. No incomplete
pair, suppressed button, quarantine, global failure or unexpected replay
appears. Startup and four room changes account for all gate closures.

#### Which block had the additional Home?

David recalls one extra Home at the end of Block 10. Relative to its
begin marker, Block 10 has exactly four BCM7 reports, rise/fall at
14.025/14.158 and 17.823/17.986 s, with two decoded pairs. Last release
emitted at 18.018 s, done at 20.883 s. No outstanding Home deadline
crosses a boundary.

Block 13 has three distinct contact intervals starting at 9.553, 16.025
and 17.141 s. The second release emitted at 16.210 s. The third begins
with rise/fall/rise over 80 µs, then a separate fall at 17.263 s.
Fresh active and inactive candidates yielded press at 17.173 and release
at 17.296 s, 32.129 and 33.139 ms after their respective final reports.
Done at 21.307 s. This is independently supported BCM7 activity, with
no evidence of duplicate decoding or carryover from Block 10. The trace
cannot assign intent or explain the difference from David's recollection.

#### Contact reports and decoding

Rebuilt same-block, same-line clusters in delivery order with successive
intervals in [0, 10 ms). These group reported changes heuristically.
They do not measure the electrical waveform or necessarily count bounces.

| Button | Reports | Clusters | Multi-report | Largest count | Longest ms | Median ms, both | Press | Release |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Home | 85 | 62 | 10 | 7 | 1.677 | 32.169 | 32.339 | 32.115 |
| Back | 25 | 6 | 2 | 13 | 0.405 | 32.493 | 32.505 | 32.245 |
| OK | 10 | 6 | 2 | 4 | 4.876 | 32.172 | 32.241 | 32.004 |
| Play/Pause | 6 | 6 | 0 | 1 | 0 | 32.149 | 32.195 | 32.090 |

Each of these 80 clusters matched one alternating press/release emit
on the same pin and block. Checked final logical polarity, read before
candidate, matching candidate level and deadline reached before emission.
Latency runs from that last supporting kernel timestamp to emit. Home
range 31.101–33.139 ms. Median Home read age was 0.450 ms. Median time
to verified sample (due minus 30 ms) was 0.901 ms including read age.
Then intentional 30 ms debounce and median 1.252 ms from deadline to
emit including scheduling and verification. Medians need not add.
No anomalously late gesture evident. Neither physical onset nor command
completion was timed. Home had neither the densest nor longest cluster,
with only six comparison clusters per other button.

Of 83 debounce observations, one Block 3 Home release restarted its
deadline 1.711 ms later. Two Block 7 observations left no deadline and
cleared none. OK was already active during one release cluster. The other
was an isolated logical falling **Power** report (BCM26) while already
inactive, about 73 ms before the second OK rise. No Power activation.
Its origin is unknown. Temporal proximity alone cannot establish coupling.

#### Timing and actual overlap

* Block 1 first Home report was 12.956 s after begin and the next was
  14.587 s after the prior release report. Both worked. Neither interval
  establishes the planned 15 s from the recorded reference.
* Block 9 Home clusters began 713 and 699 ms after Sunroom enable.
  Both presses decoded normally. Neither tested the 50 ms guard itself.
* Blocks 10 and 11 Home began about 545/672 ms after Custom and
  675/576 ms after Volume reports respectively.
* In Blocks 12 and 13 the first two Home cycles per block were bracketed
  by rotary motion in the broad sense. No knob report fell inside any
  Home contact interval. The table gives gaps in ms from preceding knob
  report to first Home report and from final Home report to next knob
  report, using kernel timestamps.

| Block | Trial 1 before / after | Trial 2 before / after |
|---|---:|---:|
| 12 Custom | 203 / 216 | 36 / 187 |
| 13 Volume | 401 / 424 | 91 / 249 |

The extra Home began 485 ms after the last Volume report. No acquisition
episode mixed a button with rotary reports. No rotary episode ended with
a live or pending button. Decoded steps in blocks 10–13 were 4, 5, 8, 6
respectively, all positive, versus planned magnitudes 4, 4, 8, 8 and
suggested alternation. Physical detents and direction lack independent
confirmation. These trials show adjacency without demonstrated interference.
They cannot qualify genuinely simultaneous activity or rotary accuracy.

#### Acquisition pressure

597 Reader.turn invocations ended on passes 1–6 with counts
577, 14, 1, 3, 1, 1. Join deferred ends through the next nondeferred
end. The resulting **595 episodes** finished with counts
577, 14, 1, 2, 0, 1. These include timer wakes. Blocks 1–11 never
exceeded pass two. The lone pass three was BCM22 in Block 12. All
three episodes reaching at least four were confined to single phases.

| Block / BCM | Reports per pass | Reason and outcome |
|---|---|---|
| 12 / 22 Custom | 1+2+2+3+2+3 | Ready after reads 1, 2, 4 and 5. Snapshot raced on 3. Deferred after 4 and 5. Quiet verification on 6. |
| 13 / 11 Volume | 5+4+5+1 | Ready after first three reads. Quiet snapshot on 4. |
| 13 / 5 Volume | 0+1+2+1 | No first read. First three snapshots raced. Quiet on 4. |

Both Volume episodes completed ordinarily. The second illustrates how
few reports can consume passes. It stopped short of the Capture 15
failure. Custom alone emitted an interlock and verified selective
recovery with queue still ready as the initiating reason, n=13,
age_us=3250 and check_us=1091. No button report or active button in
that window. Next Home kernel rise came 145.8 ms after the recovery
record and decoded press 177.7 ms after it. The reported 178 ms refers
to the emission. No global fallback occurred.

#### Sequence policy

Recomputed deltas in delivery order starting from zero. Of 562 global
numbers, 350 advanced by one. The 212 flags comprise 198 forward skips,
seven adjacent repeats and seven reversals. Reversals all crossed phase
lines and coincided with backwards timestamps. Ordering by kernel time
for comparison removes every reversal. Repeats were same-line with
distinct timestamps and consecutive line numbers. Values 1–888 contained
555 distinct numbers, leaving 333 absent even after allowing reordering.
Ordering explains only part of the irregularity. Neither these holes nor
repeated global identifiers demonstrate dropped or duplicated contacts.

Every line independently progressed from 1 without gaps, repeats or
reversals. This agrees with [090](090_RHYTHM.md) and the
[115 IRQ analysis](115_TWITCH.md) on delivery order and limitations.
Keep per-line validation, fences and grouped verification. Making each
global anomaly fatal would reject otherwise verified activity. Clean
line counters cannot exclude coalescence before numbering or prove
complete physical capture.

### Evidence ledger

Owner reports and excerpts, monotonic seconds. No independent physical clock.

* **13** Den Home dispatched. Reused HTTP connection timed out waiting
  for headers at about 511 ms. UNCERTAIN, retired, no replay. Subsequent
  fresh Home succeeded. Separate transport incident.
* **15** Sunroom selected 912.269233351. Decline 917.030412130,
  global pass-limit inhibition 917.030835983, room republished
  917.120637442, verified 917.120916660. About 90.1 ms inhibited.
  Sole Home request 918.103657363, admission .103943613, dispatch
  .104812568, fresh HTTP .105906836, 200 at .239661970 (134.2 ms),
  ACCEPTED .240366448. No failed HTTP operation. The request came
  about 983 ms after verification. David recalls several misses without
  SUNROOM / HOME, then HOME and possibly a flash. No timing ties those
  misses to the pause. The original room guard alone cannot span 4.76 s.
* **16** Two physical Homes about 13 s apart and one CONFIG Test Remote
  Home all dispatched within 2 ms, fresh HTTP 200 in 60.3, 59.2 and
  47.4 ms respectively, all ACCEPTED, no new acquisition failure.
  Test Remote bypasses the physical path.

### From contact to feedback

1. [Wiring](../../clonker/controls/pins.py) puts Home on BCM7, header
   26. Closure grounds a pulled-up input. [acquire](../../clonker/controls/gpio.py)
   requests all 21 lines together on gpiochip0, both edges, active-low,
   monotonic, no kernel debounce requested. Electrical falling is logical
   RISING_EDGE. Linux GPIO character device v2 buffers notifications
   per request before userspace runs. No explicit kernel buffer size.
   Linux documents a default 16 events per requested line (336 nominal,
   distinct from read and turn budgets). Overflow can discard old events.
   Neither this size nor every transition was measured on this Pi.
   See [kernel request](https://docs.kernel.org/userspace-api/gpio/gpio-v2-get-line-ioctl.html)
   and [event read](https://docs.kernel.org/userspace-api/gpio/gpio-v2-line-event-read.html).
2. asyncio listen wakes on fd readiness or deadlines, including the
   50 ms held check. Reader.turn polls zero-time, reads at most 64,
   checks per-line sequence modulo 2^32 and timestamp fences and predicts
   levels. Request-wide numbering is recorded experimentally because
   prior Pi traces showed irregularities. A ready tail costs a pass.
   Otherwise read grouped values and poll again. A raced snapshot costs
   a pass even with zero reads. Quiet disagreement can cost a retry.
   Two matching confined early disagreements can quarantine a button
   until quiet released rejoin. Unconfined persistent disagreement,
   bad timing or line gaps invalidate globally.
3. Four passes share 256 reports. Settled assigned RUN, intact decoder,
   no selector touch, mismatch or rearm and 64 remaining allow one
   yield and pass five on continued pressure. Another 64 within the
   same budget and the full [116 criteria](116_COOL.md#policy-and-ownership)
   are required for rotary-only pass six. Ordinary buttons never qualify.
   The 5 ms oldest-event bound applies to that rescue. It is **not**
   a general button expiry. Six single-edge reads offered continuously
   can leave the sixth queued after five. Scheduling changes batching,
   race probability and deadline service. A yield may collect a useful
   batch or more activity. Sixteen pressured completions in one second,
   four losses in two seconds or four consecutive exhaustions can retire
   the source. Production Physical retries with backoff.
4. **15 decoded.** No first read means the first poll was quiet and the
   post-snapshot poll ready with a decoder. Pass five still had a ready
   tail after reading. n=10 counts consumed events across the turn,
   excluding unread work. age_us=2576 measures oldest consumed event
   age at decline. The first veto is missing anchor. Scope all means
   no single rotary phase was selected from touches. It does not identify
   Home, imply every line changed or prove rotary activity. A button
   alone, multiple phases or mixed controls fit. The test scripts an
   empty raced snapshot then 2+3+2+3 Home events and another pending.
   All can be continuous. A benign burst could therefore trigger global
   protection even with no actual loss. Verification still lacked a
   quiet boundary. No evidence justifies bypassing it.
5. Only verified Reader.sample advances [Buttons](../../clonker/controls/buttons.py)
   and [Decoder](../../clonker/controls/decode.py). Touched inputs use
   final sampled levels and sample time. Returning to stable cancels a
   candidate. Another touched opposite level resets its deadline. Press
   and release each need 30 ms except navigation release at 10 ms.
   Reports already spent acquisition resources. A complete cycle between
   samples can vanish, and new activity before a late deadline check can
   cancel or postpone it. A short release can merge taps.
6. Reader.output gates presses and pairs releases with live presses.
   Selector activity cancels ownership and can mute a press even on
   the sample completing settlement. [Physical](../../clonker/controls/physical.py)
   requires assigned room, accepting requests and actual and desired RUN.
   Home is a single PUSHES activation on press. Release rearms. Navigation
   uses owned press/tap and possible hold, Custom push reserves Run until
   release. Shift corrections concern Power and Mute. Home needs no
   hold promotion or fresh scroll.
7. Requests.control invokes [Controls.activate and _submit](../../clonker/controls/__init__.py).
   [Dispatcher.submit](../../clonker/actions.py) records the request,
   resolves the current room/action and checks admission. _admit gives
   real work to [DumbQueue.admit](../../clonker/dumb_queue.py) with
   captured context. Capacity includes active and pending, no eviction.
   _dispatch claims eligible work and _run executes via the router.
   Controls posts admitted feedback immediately after submission,
   independently of HTTP completion. Overflow has separate feedback.
   [Display arbitration](../../docs/ARCHITECTURE.md) can replace frames.
   Physical.loss can post Inputs paused, then selection can restore room
   feedback before HOME. A flash is plausible. Actual panel visibility,
   ordering and duration cannot be inferred from intent alone.

### Loss boundaries and remaining uncertainty

Invalidation clears live state and drops the decoder including pending
debounce. Physical.pause releases navigation owners and abandons pending
Run. It does not flush the dispatcher or replay tickets. In ordinary RUN,
a pending Home remains eligible. The new PipeFixture test admits Home,
forces a Back sequence gap before dispatch, checks pending count through
loss and observes exactly one loopback POST. This covers pending Home.
In-flight execution has no GPIO cancellation path in this flow. Explicit
cancellation, lifecycle shutdown, owned hold cleanup and transport
uncertainty are separate. No household evidence of admitted work loss.

Exhaustion keeps the fd open, suspends readiness for 30 ms, drains and
seeds silently from verified levels, then requires 50 ms room stability.
Events can remain buffered through sleep. Drained history contributes
no reconstructed gesture. A late pre-baseline or pre-rejoin timestamp
violates the fence. Sequence history survives reseed. A held baseline
starts stable and muted. A guard-time press can likewise be suppressed.
A stable release then fresh press is required for held state. A full
tap during loss can disappear. There is no extra sacrificial Home press
after clean release and settlement. The scroll interlock protects Run.
Ordinary intact delayed batches can still cause late sample-based
activation if the contact remains active. No general wall-time guarantee.

[Recovery.Evidence](../../clonker/controls/recovery.py) also emits
mismatch, gap, selector and touched masks with drain reason and first
gap timing where available. Seek adjacent records, decode BCM7 as bit
128. A touch cannot establish an intended tap. The supplied decline
alone lacks those masks. Routine Flight Recorder data lacks a continuous
per-edge waveform, per-pass readiness and snapshots, button candidate
history, muted releases, exact physical intent and panel observation.
No first read might reflect another wake or deadline. The excerpts
cannot distinguish contact failure, short gestures, scheduling, guard
overlap or unrelated pressure. Clean numbering cannot detect transitions
never reported by hardware or kernel.

### Historical comparison

[Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/clonker/controls)
used CircuitPython digitalio pull-ups (Home GP22). physical.poll scanned
buttons after selectors. buttons.py compared raw samples to last raw and
stable state with monotonic_ns, default 30 ms both ways and separate
navigation release tuning (10 ms). Only stable changes reached routing. See
firmware/tests/hardware/test_buttons.py and test_physical_button.py,
docs/DEVELOPMENT_HISTORY.md GP2 verification and slow-poll work.
Bounce between scans could disappear without consuming a shared edge
budget. Long polls could also miss whole taps. Different risks, no
comparative reliability measurement.

## Owner exercise

**Tokens in order, all without deadlines.** Type `READY` and Return
once after reading the plan. Wait for each numbered live prompt. Send
one empty Return after each of 1 through 13, resting one second first.
No other probe inputs. Ctrl-C aborts. SSH or sudo authentication is
local and private. Start Sunroom, RUN, knobs at rest, buttons released.
Keep RUN throughout. Each tap includes full release. Allow one second
between trials except within the rapid series. Alternate rotation direction
between trials. Leave controls alone during prompts.

| Block | Intended gestures |
|---|---|
|1|Idle at least 15 seconds then Home once. Repeat including idle.|
|2|Five normal isolated Homes|
|3|Six rapid distinct Homes|
|4|Three slow Homes, hold one second each|
|5|Four naturally brisk isolated Homes|
|6–8|Three each Back, OK, Play/Pause in separate blocks|
|9|Select Den, wait one second, select Sunroom then immediately Home. Twice.|
|10–11|Two clicks then immediately Home, twice per knob, Custom then Volume|
|12–13|Tap Home midway through four continuous clicks, twice per knob, Custom then Volume|

Record deviations by block and trial including count, accidental knob
presses, pauses and intended versus actual overlap. Do not compensate
for suspected misses. No action or OLED feedback is expected.

### SSH procedure

Use stable power with ample reserve and the existing login account.
Follow [appliance precautions](../../docs/APPLIANCE.md). No charger
transitions. Keep independent remotes available. Start with healthy
production, no outstanding actions or saves, no other probes, deployments
or service operators. Run preflight only in Bash. A detached temporary
worktree leaves the development checkout and /opt installation intact.

```bash
cd ~/clonker-20000/app
git fetch origin refs/heads/investigation/buttons-117
git show -s --format='%H %s' FETCH_HEAD
work=$(mktemp -d "$HOME/buttons-117-XXXXXXXX")
echo "$work"
git worktree add --detach "$work/src" FETCH_HEAD
cd "$work/src"
py="$HOME/clonker-20000/venv/bin/python"
cat /proc/device-tree/model; echo
cat /etc/os-release
uname -a
id
ls -l /dev/gpiochip0
sudo cat /opt/clonker/deployment/revision
sudo -u clonker-svc /opt/clonker/.venv/bin/python -IB -c 'import sys,gpiod; print(sys.version,gpiod.__version__)'
"$py" -c 'import sys,gpiod; from engineering.probes import buttons_117; print(sys.version,gpiod.__version__,buttons_117.NAMES)'
sudo diff -u /opt/clonker/app/clonker/controls/pins.py clonker/controls/pins.py
systemctl show clonker.service -p ActiveState -p SubState -p Result -p NRestarts
```

Compare HEAD with the reviewed PR tip. Expect Zero 2 W, Trixie,
6.18.65+rpt-rpi-v8, Python 3.13.5 and gpiod 2.6.0 in both environments,
login GPIO access, unchanged wiring, known release, active/running,
success and no unexpected restarts. Resolve errors or differences first.
No live config or credentials needed. Preserve any incident evidence
before stop. In the same shell run separately and inspect.

```bash
sudo systemctl stop clonker.service
systemctl show clonker.service -p ActiveState -p Result -p ExecMainStatus -p MainPID
ps -eo pid,comm,args | grep -E '[c]lonker.main|[g]pio_lab|[c]ontrols.monitor'
```

Require inactive, success, exit 0, MainPID 0 and no competing owners.
Keep process details private. If stop or service health is uncertain,
follow [inspection](../../docs/APPLIANCE.md#process-recovery-and-inspection)
before any restart. Otherwise run once, still in the temporary worktree.

```bash
"$py" -m engineering.probes.buttons_117 "$work/trace.jsonl"
```

After completion **or abort**, wait for process exit. If disconnected,
reconnect and confirm no probe remains before touching the service.
Release controls, settle selector in RUN. Following a clean service stop
with no unresolved equipment or service failure, restore explicitly.

```bash
ps -eo pid,args | grep '[b]uttons_117'
systemctl show clonker.service -p ActiveState -p Result -p ExecMainStatus
```

Only with no probe and still inactive/success/0 proceed.

```bash
sudo systemctl start clonker.service
sleep 10
systemctl show clonker.service -p ActiveState -p SubState -p Result -p NRestarts -p MainPID
systemctl is-enabled clonker.service
```

Require active/running, success, positive PID, enabled, no restart loop,
normal room/RUN display and expected fresh activation. On failure retain
evidence and follow appliance inspection. Never replay an uncertain
command. Return preflight versions, revisions, printed totals, observations,
restoration status and the private JSONL via the owner review channel.
Keep files outside Git. If SSH was lost the printed work path identifies
the trace directory. A hard kill can leave an empty file.

### Reading the trace

[buttons_117](../probes/buttons_117.py) follows the 115 Trace pattern
and reuses GPIO lab names. Live gpio.listen, Reader, Recovery and Decoder
share one real production request. No separate raw run or simulated
timing. Raw here means **kernel-reported edges**, no analog observation.
Default listener treats all three positions as assigned. Restrict use to
known assigned Den and Sunroom. No Physical, graph, network, panel or
source reopen loop. Source failure ends the trial. Standalone scheduling
lacks normal application load. Recording adds Python calls, monotonic
reads, tuple allocation, retained batches and potential GC pauses.
No extra GPIO calls. Timing includes instrumentation. Compare turn/end
spans and continuation gaps, do not extrapolate household failure rates.
Prompts occur at boundaries. Memory capped at 60,000 rows before expansion.
Serialization and totals follow request close.

* Ordinary rows start with block (0 startup), monotonic ns, kind.
  Require complete for a full run. Unreached totals on abort are placeholders.
  Example `2 target/press/release 7 5 5 5` means five of each normalized
  edge. Count surplus suggests extras, deficit suppression or merged
  gestures, imbalance an incomplete pair. Check trial order and operator
  notes even on matching counts.
* turn gives starting pass. poll gives pass, location, ready. read gives
  pass and count. Sum across continuation turns until end says no deferral.
  snapshot lists pass and active BCMs. end gives final pass, exhaustion
  reason or null, deferred, pending deadlines, live and muted pins.
  Pass four signals pressure, five continuation, six rotary check.
  recovery includes scope, phase and evidence. Inspect loss, seed,
  position and gate through restoration, including inhibited releases.
* edge gives BCM, label, logical direction, kernel ns, global and line
  sequence, discontinuity keys, same-line interval or null and read-return
  age ns. Preserve signed intervals. total rows count directions.
  clusters list first ns, span ns and count for same-button reports
  separated by less than 10 ms within block. This heuristic estimates
  bounce only. It may split chatter or merge intentional changes.
* debounce gives pin, sampled active, stable, old and new due ns (null
  means absent). Follow through emit or inhibited gate. Compare first
  and last contact reports with emit times for delay, and bracket Home
  against selector settlement or first/last knob reports to classify
  actual overlap. Avoid assigning intent from interleaving alone.

### Validation and next decision

```bash
python -m unittest engineering.probes.{test_buttons_117,test_controls,test_rotary_recovery,qualify_097,qualify_098,qualify_099}
```

All 100 passed on Cloud Python 3.12.14. Tests use scripted readiness, real asyncio pipe deadlines, fake
panels and loopback peers. The separate physical run is described above.

### Proposed Chapter 19 closeout

Close Assignment 117 without implementation or further sample collection.
The physical run demonstrates low isolated pass pressure here and a real
rotary-only snapshot race with no first read. Capture 15 still lacks
contact attribution. Ten scripted Home reports prove a mechanism, not
its frequency. The small sample, uncertain physical timing, probe overhead
and lack of normal network, OLED, dispatcher and diagnostic workloads
limit generalization. No actionable button defect emerged.

Continue ordinary household observation. If a miss recurs, preserve the
adjacent recorder masks, room changes, visible feedback and approximate
press timing. Revisit only if evidence links misses to a specific stage.
Keep rotary policy and all containment unchanged. No replay or deployment.
