# 100 — The Monster Wakes!

Original procedure prepared for review. See [owner results](#owner-results). Start from
099 merge `68870b6`. [084](084_OLED.md) and [094](094_GRIP.md) established
standalone operation. Reuse [097–099 regression](../../docs/DEVELOPMENT.md#physical-application-regression)
for exhaustive mapping, ownership, lifecycle, fault permutations and
display semantics. Run `python -m unittest engineering.probes.test_100`
on Linux with loopback to check this probe without hardware.

[Bench](../probes/operate_100.py) runs main.run, real grouped GPIO, Controls,
Dispatcher, adapters, CONFIG Visit and the OLED worker. It reuses 036/048/049
loopback setup, ephemeral ports and temporary private storage. Only fake
Roku and Denon receive commands. Test Remote and download use the actual
HTTP endpoints from inside the namespace. Safari was covered in 079.
No owner files, LAN listeners, discovery, WoL or selective edge suppression.
Keep installed encoders, diagnostic defaults and all production pacing.

## Termius after separate approval

Direct USB wall power only, DFRobot disconnected. Verify visually before
power. No powered wiring changes. Start released in RUN 1. From SSH use
`tmux ls`, then `tmux new-session -s monster100` once. Detach with Ctrl-B
then D. Reattach using `tmux attach-session -t monster100`. Never start a
second copy. In that shell run these read-only checks.

```bash
cd ~/clonker-20000/app
git rev-parse HEAD
git status --porcelain
uname -r
cat /proc/device-tree/model; echo
../venv/bin/python -V
../venv/bin/python -m pip check
../venv/bin/python -m pip freeze
command -v sudo unshare ip setpriv fuser
id
ls -l /dev/gpiochip0 /dev/i2c-1
test -r /dev/i2c-1 && test -w /dev/i2c-1 && echo accessible
pinctrl get 0-27
ps -eo pid,comm,args | grep -Ei 'python|clonker|oled|gpio'
sudo fuser -v /dev/gpiochip0 /dev/i2c-1
../venv/bin/python - <<'PY'
import gpiod
from clonker.controls.gpio import INPUTS
with gpiod.Chip('/dev/gpiochip0') as chip:
    print('owned', [n for n in INPUTS if chip.get_line_info(n).used])
PY
grep -nE 'include|i2c|^\[' /boot/firmware/config.txt
readlink -f /sys/class/i2c-adapter/i2c-1/device/driver
cat /sys/class/i2c-adapter/i2c-1/name
cat /sys/module/i2c_bcm2835/parameters/clk_tout_ms
od -An -tu4 --endian=big /sys/bus/i2c/devices/i2c-1/of_node/clock-frequency
ls -l /sys/bus/i2c/devices/
```

Require clean approved SHA, Zero 2 W, matching requirements, gpio/i2c
access, no competing process, line, kernel panel client or service,
100000 Hz baseline and understood config including includes. Compare
[platform](../../docs/PLATFORM.md) and driver below. Stop on missing
tools, unknown ownership, conflicting configuration or failed checks
(fuser normally exits 1 when unused). Do not scan the bus. Keep output
private. After checks launch from that same directory.

```bash
umask 077
monster100() {
  sudo unshare --net -- sh -ec '
    ip link set lo up
    exec setpriv --reuid="$1" --regid="$2" --init-groups --no-new-privs \
      env HOST_NET="$3" "$4" -B -m engineering.probes.operate_100 --ms "$5"
  ' sh "$(id -un)" "$(id -gn)" "$(readlink /proc/self/ns/net)" "$PWD/../venv/bin/python" "$1"
}
monster100 100
```

Only namespace setup runs privileged. Python checks non-root, different
network namespace and only lo. No fallback to host networking. Type
`USB-ISOLATED` only after confirmation. No config path accepted.
The following cards are loaded verbatim. Common tokens on every card
are `help`, `log` (new timestamped events), `mark` (reset sample),
`report`, `quit` (early orderly stop), Ctrl-C, and `next` (owner confirms
card 1–3) or `finish` (card 4). One token per line. No stage timeout.
Wait for each prompt. Repeat gestures in place. Review log before advancing.
Allow ≥0.2 s per stable position and wait for responses unless testing bursts.

<!-- cards -->
### 1. RUN and load

* Expect RUN / Den. Enter idle, leave untouched 30 s (blank at 15 s),
  report. Tap Home once to wake AND send /keypress/Home. Tap Back, Select,
  Play/Pause and Volume push. Check Den header, brief inverted admission
  where visible, ordinary acceptance, MUON. Use log to distinguish fast
  coalesced feedback from missing admissions.
* Hold Up 1 s, travel to 2 while held, release. Expect original Den
  /keydown/Up then /keyup/Up even across travel. No command during
  unsettled travel. At 2 expect Unassigned, tap Home (silent). At 3 expect
  Room 3 (configured Fidget), tap Home (No action, no wire). Return 1.
* mark, turn Volume +5, −5 then five quick +1/−1 reversals. Rapidly scroll
  Custom both ways through Movie, Music, Picture Cycle. Latest choice wins,
  no wire from scrolling. report. Enter mixed, repeat that pattern while
  holding Down for 1 s and tapping Home between turns. Release Down.
  Check MVUP/MVDOWN and balanced Down in log. report.
* Enter slow (180 ms Roku delay), mark, tap Home, watch inversion clear,
  repeat mixed pattern with Volume, report. Enter normal. Scroll deliberately
  to Movie and push Custom once. Wait 3 s for progress then Done: Movie.
  Check text and log. next.
---
### 2. Physical authority

* At 1 flip CONFIG and wait 1 s. Expect CONFIG. Tap Home, turn Volume,
  push Custom. No wire. Move 2 3 2 3 2 3 within 10 s, settling each.
  Expect DAVID SENT ME. If missed return 1 and repeat in CONFIG.
* Enter remote. Expect queued Den Home, diagnostic character count >0,
  no change to physical focus or handshake. Check log. Return 1.
* Hold Up, enter save while still holding (Den becomes Study, repeats
  toggle the name). Wait for saved/active, flip RUN still holding. Wait
  1 s for RUN / Study. Release. No stale command. Tap Up anew and check
  one fresh keypress. Confirm mode run and no admin via log. next.
---
### 3. Completion and protected alerts

* RUN 1, select Picture Cycle. mark, enter stop, push Custom once.
  During 1/3 accepted move to 3 within 1.5 s. Fake Roku drops the
  second response. Expect Stopped: Picture Cycle under originating
  Study (or Den), prefix 1/3 OK, interrupted step 2 and one skip.
  While protected tap Home in 3. Alert holds 4 s from successful output
  then latest ordinary state. Check log, report, normal. Return 1.
* Select Movie, enter cleanup, push once, wait 3 s. Expect Cleanup! Movie
  and 3/3 OK after simulated post-cleanup failure, never Done. Check
  alert for 4 s. Enter normal. Record legibility, truncation, inversion,
  progress, attribution and times. Repeat either from quiet with normal
  restored first. next.
---
### 4. Acquisition and release

* Quiet RUN 1. Enter local. Expect Custom paused, only (10,22) quarantined,
  no global pause. Leave Custom phases still. Turn Volume +3/−3, tap Home,
  push Custom (Scroll first). log must show both Volume directions and
  Home while isolated, no recipe. Enter clear. Wait for Custom ready.
  Push again (Scroll first), deliberately scroll to Music, push, wait
  for Done. Repeat from quiet if needed.
* Enter wide. Expect Inputs paused. Tap Home, turn Volume, hold Up,
  enter clear still holding. Wait for verified room, release Up. No wire
  for those inputs. Push Custom (Scroll first), scroll deliberately and
  push for Done. Tap Home and turn Volume again for normal traffic.
  log, report. Release everything, wait for quiet and type finish.
<!-- cards -->

## Stops and interpretation

Stop for unexpected wire, incorrect target, unintended command, missed
release, unexplained inhibition, unresolved recovery, corrupted display,
retry, electrical concern or lost isolation. Preserve evidence. Occasional
Custom selection error is accepted, reselect without retuning. Startup and
fault entry checks allow 3 s, clear 12 s, HTTP client 8 s. Unexpected errors
abort. Require status 0, panel dark, worker joined and repeat ownership
checks. Save console privately with `tmux capture-pane -p -S - -t monster100 > ~/monster100.txt`
before leaving tmux (increase history before launch if needed). Acknowledging
cards is not an automated pass.

Local flips one snapshot bit twice through the real mismatch classifier,
then varies only that masked bit to dirty the guard. Wide raises a source
error on snapshot and reopen until cleared. Recovery uses normal budgets.
Cleanup raises after actual router cleanup. These are software injections,
not electrical, kernel, reconfiguration or real equipment evidence.

## Measurement and OLED decision

Use mark/report around separate room, command, rapid selection and alert
bursts. Wait for output to settle before reporting. Keep log printing outside
timed windows. Record SHA, kernel, bus, governor, temperature, gesture counts,
wire counts, retries, owner observations and each [timing](../probes/timing_100.py)
table (ms, n, median, nearest-rank p95/p99, max). Small tails are descriptive.
Compare per-action admissions and failures, decoded count, superseded intents,
pixel matches and actual writes. Exclude fault/recovery windows from healthy
figures. Repeat matched 30 s idle and similar-rate mixed windows if noisy.

* Last contributing BCM edge timestamp (latest phase of pair) to decoded
  callback includes stabilization and scheduling, not first finger motion.
  Decode to successful admission return includes synchronous dispatch.
  Scroll ends at post. Loop lateness samples a 20 ms sleep. CPU is process
  time / wall, RSS current and high-water include fake peers, retained log
  and instrumentation. Compare deltas at similar run lengths.
* Post to first worker selection includes busy time or protection.
  Worker to update includes remaining governor (reported separately,
  do not add twice). Minimum 100 ms **start to start** includes work.
  Pillow includes monochrome conversion. Remaining update time outside
  render and bus approximates packing, pixel comparison and Python overhead.
  Time both smbus2 command blocks and managed i2c_rdwr data. Post to last
  successful write includes wake if needed. Post to output includes dedup.
  Neither measures photons. Compare visible lag and text at normal distance.
* SH1106 128×64 payload alone costs ≥92.16 ms at 100 kHz (9 clocks/byte)
  versus 23.04 ms at 400 kHz. Check measured shares first. If governor
  wait matters compare `monster100 80` in the same shell after clean exit,
  same bus and workload. Repeat card 1 and representative alerts, quit
  early for a partial comparison. Compare command tails, loop, CPU, memory,
  coalescing, faults and readability. Reject regressions. Only consider
  equal-frame render avoidance if pixel matches are frequent, bounded
  caching if render dominates. Preserve identity, expiry and notice timing.
  No queue, font, layout, retry or partial-transfer changes.

### Conditional bus trial — separate owner approval and reboot required

[081](081_NERVES.md) records one effective dtparam in /boot/firmware/config.txt.
Confirm installed SH1106 module revision and all clients against the
[SH1106 AC timing table](https://www.waveshare.com/w/upload/7/7e/SH1106.pdf)
and [Fast-mode limits](https://www.nxp.com/docs/en/user-guide/UM10204.pdf)
before approval. Require 400 kHz support, low ≥1.3 µs, high ≥0.6 µs,
rise/fall ≤300 ns and valid sink levels at 3.3 V. [085](085_SURGERY.md)
measured 3.059 kΩ across SDA/SCL, consistent with 1.8 kΩ parallel inferred
10 kΩ per line (~1.53 kΩ, ~1.9 mA at 0.4 V, nominal 0.8473 RC rise
budget ~231 pF). Check tolerances, total capacitance, actual waveform
and divider duty cycle. Static resistance cannot qualify the harness.
If unresolved retain 100 kHz. No powered rewiring.

Only after separate approval, verify exactly one literal line as below,
no overrides or prior backup. Back up and edit only that line.

```bash
f=/boot/firmware/config.txt
test ! -e "$f.before100" && test "$(grep -cx 'dtparam=i2c_arm=on' "$f")" = 1 &&
sudo cp "$f" "$f.before100" &&
sudo sed -i 's/^dtparam=i2c_arm=on$/dtparam=i2c_arm=on,i2c_arm_baudrate=400000/' "$f"
sudo diff -u "$f.before100" "$f"
```

Review single change before `sudo reboot`. Reconnect, repeat preflight
expecting 400000 and compare at unchanged 100 ms first. Stop at first
error, retry, corruption or regression. To restore after comparison,
confirm no unrelated edits with diff, then
`sudo cp /boot/firmware/config.txt.before100 /boot/firmware/config.txt && sudo reboot`.
Verify 100000 and baseline operation. No production recommendation yet.

### Shutdown evidence

Recorded Pi OS kernel 6.18.65+rpt-rpi-v8. Check running binding and package
version (`dpkg-query -W "linux-image-$(uname -r)"`) against exact downstream
sources before accepting the bound. In Raspberry Pi
[rpi-6.18.y bcm2835](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/i2c/busses/i2c-bcm2835.c)
NACK returns EREMOTEIO, other errors EIO, missing completion uses
wait_for_completion_timeout(adap->timeout) then ETIMEDOUT.
[Core](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/i2c/i2c-core-base.c)
defaults zero timeout to HZ (one second). Clock stretch parameter (35 ms
source default) is distinct. Expect finite ordinary transfer waits on that
path. This is per transfer, subject to adapter settings, scheduling and
locking. It does not bound a whole multi-write frame, retry, final hide,
close or worker join. Record normal shutdown duration. If stuck, preserve
process/thread state from another SSH session, never disconnect live wires.
Exact installed source, settings and failure duration remain unverified.
No process split or live bus fault trial. If needed separately review an
isolated spare controller and programmable I²C target for NACK/timeout tests.

## Owner results

David completed all four interactive cards on the Zero 2 W with physical
controls and the actual OLED. The integrated exercise covered RUN load,
room travel, CONFIG authority, handshake and save, action progress and
protected failures, localized isolation, wider pause and recovery. Only
simulated destinations accepted commands. No household execution is inferred.
Recorded traffic shows no stale command across wide recovery. David has
not separately confirmed holding Up across that recovery.

“Cards acknowledged — review evidence.” Normal shutdown status 0 in
approximately 0.00981 s. Final RUN, room-1, admin False, paused False,
empty quarantine, interlock False, injection and peer normal. OLED ready
True, error None, retries 0. This does not bound driver failure time.

Card 1 recovered from three `loss None pass limit` events at 57296.169,
57296.800 and 57351.303. During travel the panel sometimes showed No room
and Unassigned before settling. Slightly past Movie's detent, pushing
advanced selection to Music and Music succeeded. David deliberately
returned to Movie and executed it successfully. See [101](101_TAMING.md)
for measurements, interpretation and the remaining physical checks.
