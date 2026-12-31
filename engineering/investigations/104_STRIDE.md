# 104 — The Monster Finds Its Stride

## Owner evidence

After [103](103_FAST_LANE.md), David and ChatGPT chose 300 kHz instead
of the proposed 400 kHz trial. David confirmed Raspberry Pi Zero 2 W,
Debian 13.8 Trixie, kernel 6.18.65+rpt-rpi-v8, existing SH1106, direct
USB wall power and DFRobot disconnected. He verified the single-line
[boot change](../../docs/PLATFORM.md#oled-bus-and-rollback) against
`/boot/firmware/config.txt.before300`, successful reboot and device-tree
clock-frequency 300000. No competing GPIO or I²C processes reported.

Shortened Card 1 in tmux `monster300`, `operate_100`, stock transfer,
100 ms governor, full diagnostics and network-isolated simulated targets.
Owner medians in milliseconds against the 103 stock baseline.

| Measurement | 100 kHz | 300 kHz |
|---|---:|---:|
| Rendering | 3.769 | 3.812 |
| SMBus transfer | 146.038 | 50.941 |
| Conversion overhead | 12.946 | 12.695 |
| Post to output | 187.662 | 83.168 |
| Volume edge to decode | 1.010 | 1.005 |
| Volume decode to admission | 0.626 | 0.668 |
| Custom decode to post | 0.325 | 0.328 |
| Event-loop delay | 0.282 | 0.283 |

* 87.30 s at 300 kHz, CPU 3.05% of one core, VmRSS 57,256 kB.
  51 posts, 43 frame writes, eight superseded. SMBus p95 58.271 ms,
  post to output p95 151.931 ms. Loop p95/p99/max 0.502/1.674/66.346 ms.
* Five Home and five Back admissions. Three Volume Up and three Volume
  Down admissions during a balanced native Roku Down hold and release.
  Five decoded Custom Action scroll events for six intended detents.
  Normal room selection and return to Den.
* No reported OLED errors or retries. No active acquisition pause,
  quarantine or interlock at report. Clean shutdown, status 0, about 9.15 ms.

> I did notice rendering seemed quick, the inversion backlit (like a curtain coming down) was slightly faster, not instant though.

Median SMBus time fell 65.1% and post to output 55.7%. Software completion
does not time visible inversion. These short unmatched samples establish
no CPU effect. Power consumption remains unmeasured.

For symmetric SCL, nominal low time is 1/(2f), about 1.67 µs at 300 kHz
versus 1.25 µs at 400 kHz. Relative to the [1.3 µs Fast-mode minimum](103_FAST_LANE.md#what-can-run-faster)
that gives about 0.37 µs headroom versus a 0.05 µs shortfall in this model.
Duty cycle, transitions and actual clock remain unmeasured. David has no
oscilloscope. This is encouraging operational compatibility only. Electrical
compliance and long-duration reliability remain open.

**David approves retaining 300 kHz provisionally.** No further 400 kHz
experiment planned. Retire packed and combined transfers from active
experimentation. Keep stock rendering and transfer, independent worker,
100 ms governor, 15 s idle blank, protected alerts and full diagnostics.
Keep GPIO acquisition, bounded continuation and decoders unchanged.
The accepted Custom rotation exception still matters when choosing a recipe.

## One live session

**Closed successfully.** See [105](105_GRADUATES.md) for the owner-approved
live results and limitations. The isolated OLED measurements above belong
to a separate run. The original plan below grants no repeat authorization.

**Original proposal.** Require separate explicit owner authorization for this
session, revision, private configuration, LAN access, exact equipment,
actions and limits before starting. PR approval alone grants none.
[Two Pi rounds](102_REFLEXES.md#two-completed-pi-rounds) covered simulated
destinations, faults, recovery and saves. [043](040_INTEGRATED.md#owner-qualification)
used synthetic controls and [072](072_DANCE.md#owner-qualification) verified
ten LG cycles visually. The remaining question is what real equipment
does under physical control with integrated feedback. Skip simulator
reruns, fault injection, saturation and pairing.

### Preflight and limits

* Use private SSH and a trusted isolated household LAN under the
  [admin precautions](../../docs/PLATFORM.md#administrative-access).
  No guests or forwarding. HTTP exposes keys and write access. Keep
  original remotes, mute and the foreground terminal immediately available.
  Use the same power and wiring as above.
* Review the existing private v5 file offline. Verify physical selector
  numbers and names for Den and Sunroom, exact Denon Volume and Roku
  arrow mappings, LG identities, saved keys, every Picture Cycle step,
  wait, target and unique displayed name/ID. Rule out Fundamental ID
  collisions. Do not infer mappings from the bench. Require Den with
  Denon and Roku for the sequence below. No remapping, Save, Test Remote,
  discovery or pairing. Stop if the private topology differs.
* Apply [040 audio safeguards](040_RUNBOOK.md#safety-contract-for-every-row-below)
  in both rooms with a second observer. Verify HDMI-CEC routing, exclusive
  Denon TCP 23 and Roku ECP 8060 access, independently enforced safe upper
  limits and independent mute and power controls on every audio destination.
  Volume can unmute. Stop immediately with independent mute or power if unsafe.
* Already awake, quiet equipment only. Set a low safe Denon starting level
  with a firm ceiling and floor, allowing two steps in either direction.
  Use a harmless Roku list with room to scroll, away from purchases and
  playback. Establish stable TV input and dynamic range. Follow
  [072 focus checks](072_DANCE.md#owner-preflight) with original remotes.
  Record exact successors including wrap, Den M0→M1→M2 and Sunroom M0→M1.
  Recheck immediately before each run. Require dismissed menus, known
  focus and no overlays. Watch the active set throughout.
* Start released in RUN at the verified Den position. Check `tmux ls`,
  then `tmux new-session -s monster104` once. In Bash run only the first
  read-only block of [100](100_WAKES.md#termius-after-separate-approval)
  through the sysfs listing. Require clean approved deployed
  `6247e44fa06775024002cb5558f167fcb650726e` (103 changed docs only),
  pinned venv, matching platform, BCM2/3 I²C1, **300000**, free devices,
  accessible GPIO and I²C, owned list empty and no other controller.
  Check `ip -4 addr`, `ip -4 route` and `ss -ltn` privately for the
  correct private address, trusted CIDR and free TCP 9090. No bus scan.

### Launch once

Prompt order, all untimed, one line plus Enter each. Supply the absolute
private v5 path, Pi private IPv4 address, then trusted network CIDR.
**No application confirmation tokens or deadlines.** Physical RUN can
send immediately. Ctrl-C stops. No bench tokens or mode signals.
Use a new private copy without fallback files so only reviewed bytes can
load. Keep the directory private outside Git for incident recovery.

```bash
cd ~/clonker-20000/app
umask 077
ulimit -c 0
read -r -p 'Absolute v5 path: ' cfg
read -r -p 'Pi IPv4: ' addr
read -r -p 'Trusted IPv4 CIDR: ' net
session=$(mktemp -d "$HOME/monster104.XXXXXXXX") &&
printf 'Private evidence %s\n' "$session" &&
[[ $cfg = /* && -f $cfg && -n $addr && -n $net ]] &&
install -m 600 -- "$cfg" "$session/config.json" &&
cmp "$cfg" "$session/config.json" &&
../venv/bin/python -B -m clonker.main --input physical \
  --config "$session/config.json" --admin-address "$addr" --admin-subnet "$net"
echo "exit $?"
```

### Stop rules

Release controls immediately on wrong target, unexpected movement or level,
lag or stuck hold, uncertain delivery, wrong focus, pairing prompt, error,
missing or corrupt feedback, OLED retry, inhibition or lost supervision.
For active risk press Ctrl-C immediately and secure equipment with original
remotes. Sent steps cannot be recalled. Never wait for diagnostics first.
For a settled failure with no continuing risk, collect evidence below before
exit. No retries, compensating commands or second instance. If detached,
reattach with `tmux attach-session -t monster104`. A blocked I²C call can
delay shutdown.

### Owner sequence

Wait for verified RUN / Den and normal controls. Record each gesture,
room, time, OLED and actual equipment effect separately. Let each operation
finish before continuing except for the specified overlaps.

1. Switch to CONFIG. Require CONFIG heading and `Actual mode=config admin=available`.
   Open `http://<Pi IPv4>:9090/` in Safari, verify Diagnostics with one
   fresh capture. No equipment effects. Return to RUN, confirm admin
   unavailable on a fresh request and Den restored. After 15 s idle blank,
   turn Volume down one detent, then up one. Expect wake and prompt
   corresponding receiver changes. Turn two down then two up briskly.
   Note lag, reversals, missing or trailing changes and final level.
2. Tap Roku Down then Up for single moves. Hold Down about one second
   then release. Expect initial movement, native repeat after promotion
   and prompt stop. Check release evidence before leaving the room.
3. In Den scroll the physical Custom Action encoder to Picture Cycle.
   Scroll alone must send nothing. Pause and verify the exact choice
   before one Run push. Watch inverted admission, accepted step counts
   and Done after successful cleanup. Fast intermediate frames can
   coalesce. Expect Den C6H Quick Settings, correct Picture Mode path,
   exactly M1 and return to content. Read back independently if needed.
4. Re-establish focus and deliberately select the same recipe again.
   Push once and while it progresses turn Denon Volume one down then
   one up. Expect prompt receiver response and uninterrupted advance
   to M2 with dismissal. Verify overlap by invocation times. If missed,
   mark concurrency unverified. Volume takes OLED focus so a late Done
   may be absent. This is why the preceding cycle ran alone.
5. With all controls released and work drained, move to Sunroom. Require
   correct settled heading and no travel commands. Repeat the unopposed
   physical selection and single push on G1. Expect its reviewed menu
   path, exactly M1 and dismissal. Verify no Den activity. Return to Den
   after completion. Restore settings manually after shutdown as agreed.

### Evidence and exit

After the Roku block and each cycle, while safely idle, switch to CONFIG
and use [Diagnostics](../../docs/PLATFORM.md#diagnostic-downloads) →
**Capture and download** before bounded history turns over. Save each
`clonker-capture.txt` separately. Return promptly to RUN and verify the
room before continuing. For a settled failure also get **Latest incident**
after the one-second follow-up and relevant **Retained 1–3** if present.
Check boot, run, sequence, capture time, persistence and suppression.
A missing or older incident cannot clear a failure. After urgent shutdown
preserve console evidence and any `.clonker-incidents` under the printed
directory. RAM history may be lost. Do not relaunch to recover it.

Correlate graph, room, action and invocation with admission, dispatch,
accepted/uncertain/failed/skipped steps, terminal reason and cleanup.
Check native hold and original-owner release (9304), Volume timing,
GPIO transitions (20123), OLED readiness, errors and retry count throughout.
Record any protected Stopped or Cleanup alert and interrupted index
(display one-based, recorder steps zero-based). See
[feedback semantics](../../docs/ARCHITECTURE.md#independent-oled).
Record gaps explicitly. Command acceptance alone cannot verify TV mode,
receiver level or stopped motion.

Finish with controls released, Ctrl-C once. Require exit 0, dark panel,
closed listener and released lines/devices (repeat ss, fuser and GPIO
ownership checks). Record duration and shutdown observations. Keep raw
reports, configuration, addresses and keys private. Share only a redacted
per-stage pass, failure or unverified result with observed effects and
failure context. No long-duration claim from this session.
