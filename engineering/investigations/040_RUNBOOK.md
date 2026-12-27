# 040 · Owner runbook

> Historical record. See [completed owner qualification](040_INTEGRATED.md#owner-qualification)
> for final results and the current private archive location.

After review and owner deployment only. Use Termius App Shell on
clonker-pizero, Raspberry Pi OS Lite, project root, activated development
venv, Bash. No physical Clonker controls. Run one stage at a time.

## Resume after 042 review

Preserve every prior artifact, especially private `~/040-cancel-9891.json`.
That Right may have moved focus. Verify stopped equipment and reset manually
before a new trial. The owner confirmed 21 passes on `53d8f9b` including all
eight volume rows and mixed. Keep those results. After regression and the
setup below run only **cancel → shutdown → sustain → rooms**, individually.
Review each before proceeding. Never deliberately interrupt a live exchange
for coverage. Stop on missed coverage too. See [042](042_CANCELLATION.md).

## Pi regression first

Non-interactive, no tokens or input deadlines. No equipment needed, no
physical effects expected, no independent stop needed. Ctrl-C to abort.
Allow 420 seconds plus 5 seconds kill grace for the suite. Expect clean
reviewed revision, matching dependencies, 297 tests OK. Capture both streams.

```bash
git status -sb
git rev-parse HEAD
python -V
python -m pip check
python -m pip freeze
set -o pipefail
log=$(mktemp "$HOME/042-regression-XXXXXX.log")
echo "$log"
PYTHONPATH=.:engineering/probes timeout -k 5 420 python -B -W error::ResourceWarning -m unittest -v qualify_{010,011,014,015,022,023,025,028,030,031,033,034,035,036,037,038,039,040,041,042} 2>&1 | tee "$log"
echo "$?"
```

Retain count, elapsed, exit, warnings, tracebacks and every asyncio
"Executing ... took" line. Check EVENT/POLL cancel_wait and POLL
decline_restore individually in the log. Preserve any first failure.
Stop before live stages on discrepancies. Compare with [Cloud](042_CANCELLATION.md).
Never stretch internal deadlines to pass.

## Safety contract for every row below

**Interactive**. One exact token per row followed by Enter within **30 s**
of the prompt. Wrong input or timeout stops before device work. From launch
allow at most **65 s** (TERM 55 + KILL 10), **130 s** for sustain (120 + 10).
Cooperative work budgets after confirmation are 12 s and 75 s respectively,
then cleanup. These limits cannot bound physical repetition.

* Start with Sunroom AVR-X1800H and Ultra 4670X. Verify private LAN IPv4s
  against equipment displays, ECP access on 8060 and Denon TCP on 23.
  No other controller or TCP owner. Verify routing including HDMI-CEC.
  Keep both original remotes and accessible power controls ready.
* Before audio or volume work start unmuted with quiet material, record
  low starting level, lower bound and independently enforced safe upper
  limit on **every actual audio destination**. Verify the limit and
  independent mute, volume down and power controls first. Leave room for
  five decreases and one increase plus repetition. Volume can unmute.
  Skip if the route, limits, independent stop or observation is uncertain.
* **Abort immediately** on unexpected motion, sound, target, delay or
  failure. Use independent AVR mute or power off immediately for unsafe
  audio. Press and release the affected direction/volume key on the
  original Roku remote and use Home to leave playback. If repetition
  persists, disconnect Roku power and verify stop. Have a helper do this
  in parallel with one Ctrl-C in Termius. Let cleanup finish. Process exit
  and even successful keyup cannot guarantee physical stop. Do not replay
  uncertain work. Check both devices, restore manually and investigate.
* For navigation use a harmless menu with travel in the tested direction,
  away from purchases, settings and destructive choices. For skips and
  Play use expendable seekable content away from boundaries. Observe focus,
  playback and actual stop. Reset the screen before each invocation.

Setup only, no equipment traffic. Enter verified values locally, never
commit or publish the prompt display. Check the displayed pair before
each confirmation. The shell function applies the watchdog.

```bash
read -rp 'Sunroom AVR IPv4: ' SUN_AVR
read -rp 'Sunroom Roku IPv4: ' SUN_ROKU
export SUN_AVR SUN_ROKU
clonker_trial() {
    local limit=55
    if [[ $1 == sustain ]]; then limit=120; fi
    timeout --foreground -k 10 "$limit" python -Bu -m engineering.probes.qualify_040 "$1"
}
```

## Sunroom stages

Each row inherits the safety contract above. Review evidence between rows.
For each arrow or skip expect one 120 ms short press then one 550 ms
press. Both tap immediately. Only the second should promote at or after
250 ms to native down, then up on release. Slow tap acceptance can delay
or prevent promotion. Log missed coverage.

|Preparation and expected behavior|Exact token|Individual command|
|---|---|---|
|Blank room. All activations, two rounds of six gesture pairs and local Custom selection. Zero admissions, promotions, holds or traffic|RUN-FIDGET|`clonker_trial fidget`|
|Audio bounds. Mute on, down, mute on again then off, two down, up, down|RUN-DENON|`clonker_trial denon`|
|Audio bounds. Two down on reused TCP, 2 s idle, local retirement then one down on fresh TCP|RUN-IDLE|`clonker_trial idle`|
|Menu Up|RUN-NAV-UP|`clonker_trial nav-up`|
|Menu Down|RUN-NAV-DOWN|`clonker_trial nav-down`|
|Menu Left|RUN-NAV-LEFT|`clonker_trial nav-left`|
|Menu Right|RUN-NAV-RIGHT|`clonker_trial nav-right`|
|Content reverse|RUN-SKIP-BACK|`clonker_trial skip-back`|
|Content forward|RUN-SKIP-FORWARD|`clonker_trial skip-forward`|
|Content Play/Pause once|RUN-PLAY|`clonker_trial play`|
|Audio bounds. One native Roku VolumeMute toggle|RUN-MUTE|`clonker_trial mute`|
|Menu and audio bounds. Right held 500 ms with one Roku volume down at 350 ms|RUN-OVERLAP|`clonker_trial overlap`|
|Menu and audio bounds. Recipe Denon down, 600 ms wait then literal Roku Home. Independent Right and selection during wait|RUN-MIXED|`clonker_trial mixed`|
|Menu. Cancel retired Right tap before promotion, cancel second Right after owned down, verify up then independent Home|RUN-CANCEL|`clonker_trial cancel`|
|Menu. Same Right checks, then Left tap and owned down. Shutdown must release Left. No Home|RUN-SHUTDOWN|`clonker_trial shutdown`|
|Menu and audio bounds. 60 rounds of explicit MUON and alternating Right/Left with 750 ms rest, about 45–75 s. Expect muted throughout|RUN-SUSTAIN|`clonker_trial sustain`|

### Cancellation and shutdown gates

Allow travel in both directions. Confirm each physical stop independently.
The probe requires one accepted Right tap with successful ticket retirement,
an armed timer and cancellation before the recorded 250 ms due point.
No down or up on this first press. A missed window ends the stage after
release and cleanup. Keep the report and investigate load or latency.
Never adjust the delay or bypass a failed drain.

On the second Right require tap, accepted down, retired ticket and matching
`owned`, then cancel, exactly one Sunroom up and cleared debt before Home
or Left. Shutdown requires the same accepted Left tap and owned down before
dispatcher close, then one Sunroom Left up. Inspect `tap_retired`, `cancel`,
`owned`, `released_hold` and `closed`. Compare raw HTTP completion and
validation time against deadline for every request. Require clean close,
no fence or debt, empty queue and unchanged descriptor, socket and task
counts. A failure or uncertain effect requires the safety procedure above.

## Paired Sunroom volume trials

Interactive, same safety contract, 30 s token deadline and 65 s maximum
each. Restore identical safe level, audio bounds, route, mute state and
content manually before **each** row. Native uses down and 100 ms idle
braking with extensions and release before reversal. Discrete sends one
keypress per detent. Demand stops abruptly after the last listed input.

|Expected demand|Exact token|Individual command|
|---|---|---|
|One down|RUN-NATIVE-SINGLE|`clonker_trial native-single`|
|One down|RUN-DISCRETE-SINGLE|`clonker_trial discrete-single`|
|Three down 350 ms apart|RUN-NATIVE-SLOW|`clonker_trial native-slow`|
|Same|RUN-DISCRETE-SLOW|`clonker_trial discrete-slow`|
|Five down 40 ms apart|RUN-NATIVE-FAST|`clonker_trial native-fast`|
|Same|RUN-DISCRETE-FAST|`clonker_trial discrete-fast`|
|Down down up down 50 ms apart|RUN-NATIVE-REVERSE|`clonker_trial native-reverse`|
|Same|RUN-DISCRETE-REVERSE|`clonker_trial discrete-reverse`|

## Both rooms last

Add Den AVR-X3700H and Ultra 4850 only now. Apply all safety checks,
audio bounds and independent stops in **both rooms**, with a second
observer. Sunroom menu Right tap and hold, then Sunroom AVR down,
switch with work outstanding, Den selection, AVR down and Home. Right up
must stay in Sunroom. Interactive, **RUN-ROOMS** within 30 s, 65 s maximum.
Abort as above in both rooms.

```bash
read -rp 'Den AVR IPv4: ' DEN_AVR
read -rp 'Den Roku IPv4: ' DEN_ROKU
export DEN_AVR DEN_ROKU
clonker_trial rooms
```

## Review each run

Retain exit, commit, models, firmware, stage, route, summary and private
~/040-stage-PID.json. Expect completed true, empty failures, zero outstanding, accepted
results, 2xx per HTTP exchange and matching up for each down. Compare
actual sequences to the row even on exit zero. Flag retries, extra
generations, missing evidence or abnormal resource growth. Record separately
screen/content, start/end level, actual steps, overshoot after stopping,
reversal delay, mute, focus, stop and recovery or skipped reason. Software
acceptance cannot establish physical movement. Share only sanitized evidence.

For timing, find the `input` event with control `release` and the matching
action in args. Its t precedes the Controls call. The later `released`
event is local feedback. On the original Roku's HTTP keyup row compare
release[2] (adapter due), started (attempt start) and t (return), all in
monotonic seconds. A short tap needs no up. Cancellation or shutdown can
make up due before the normalized edge. See [timing details](040_INTEGRATED.md#reading-evidence).

Stop on any failures entry. An ACCEPTED result can coexist with cleanup
failure. Check abandoned keys by room and verify physical stop independently
even if shutdown raises. Preserve the traceback privately. Do not repeat
an accepted or uncertain command to diagnose cleanup.
