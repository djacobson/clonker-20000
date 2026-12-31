# 106 — The Homecoming Plan

> **Historical plan.** [107](107_UNPLUGGED.md) supersedes the provisional
> NORMAL recommendation, documentation gap and preliminary battery gates
> below. See [HOLD and manufacturer evidence](../../docs/HARDWARE.md#dfr0969-supply).

**Recommendation for David.** Restore supervised, charger-free handheld use
during 107, immediately after the assembled remote passes the short supply
and shutdown check below. Keep the DFR0969. Service installation, charging
continuity and endurance can follow independently. This is a static review.
No new Pi, pack or equipment results.

## Evidence and limits

[105](105_GRADUATES.md) qualifies direct USB only. At main `924b246`,
`clonker/` and `requirements.txt` match `6247e44`. Preserve that application,
including dispatcher and Dumb Queue, unpaced Denon volume, Roku discrete
taps and native holds, LG WS/WSS sessions, decoding and fault containment,
accepted Custom Action tolerance, independent OLED at provisional 300 kHz
and full Black Box. Keep simulation the default.

| Event | Evidence and consequence |
|---|---|
| Battery alone | [L11](../../docs/PLATFORM.md#l11--power-and-persistence-qualification) booted a bare Zero 2 W with terminal HAT at a sampled 5.120 V / 132 mA. The assembled load, cable movement and enclosed temperatures remain open. |
| Insert charger | Running Pi survived in both modes at roughly 4.75 V observed. Margin unknown. David now reports that connecting a wall charger with HOLD selected, board completely off and no load turned it on and started charging. |
| Remove charger | In that new observation the board stayed on. This establishes retained controller state only. Expect a connected Pi to reboot as in all three NORMAL and one HOLD L11 trials with meter reset. Duration and cause unknown. Postboot logs cannot exclude lost writes. |
| Linux poweroff | Halted HOLD load was about 47 mA. NORMAL remained on at least 60 seconds without the meter after shutdown. Neither mode provides a demonstrated automatic disconnect. |
| Electrical off | Isolate the Pi supply physically after confirmed halt. Verify loss of Pi power separately from board indications. The guarded equipment button has no supply function. |
| Next boot | Deliberately restore battery output to the isolated, halted Pi and verify a new boot ID and SSH. Board LEDs alone establish neither boot nor wake. |

**Mode choice.** Retain provisional NORMAL for 107. Meter-only cutoff at
15–20 s versus minutes on a 41–43 mA Pico load and successful Pi boot
support trying it first. Check actual idle without a meter adding load.
HOLD remains a candidate if assembled low-load cutoff is observed. Neither
a HOLD failure at idle nor a battery-side efficiency penalty is established.
Compare only for a demonstrated problem. Neither mode fixes removal.

**Historical transfer.** At [10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67),
[Chapter 9](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/DEVELOPMENT_HISTORY.md#L3775-L3948)
isolated removal resets even on a tester alone. About 19 h 26 mostly asleep
and [29 h 20 awake](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/HARDWARE_DESIGN.md#L1043-L1131)
were partial runs. Pico USB demand fell from 38 to 24–25 mA in software
sleep. Neither figure predicts Linux endurance. Despite the runtime-only
wording in OPERATING_MODES, [sleep_manager.py](https://github.com/djacobson/clonker-10000/blob/c908b67/firmware/clonker/system/sleep_manager.py)
defaults sleep off since 6dc65dc. The alarm probes in firmware/tests/hardware
and button wake do not transfer to this Pi with no advertised sleep state.

**Documentation gap.** DFRobot's product and wiki sites denied access from
this environment. Its [GitHub wiki](https://github.com/DFRobot/Wiki) yielded
no matching SKU document. Before connection verify the fitted revision
against the manufacturer's DFR0969 sheet, including cell compatibility,
polarity, output rating, protections, switch and start/stop instructions
and charging limits. Do not infer a UPS guarantee or threshold. Compare
with the [Pi supply guidance collected in 005](005_HARDWARE_REUSE.md)
(5.1 V, 2 A recommended capacity). Zero lacks the cited undervoltage
detector. Quiet throttle flags cannot clear a questionable supply.

## 107 — Minimum supervised release gate

1. Obtain David's approval for the connection, mode, media and trial.
   Start with verified private backups, recoverable spare media, direct USB
   recovery available, reliable SSH and an independently observable halt
   indication established on USB. If halt cannot be confirmed or the Pi
   cannot be isolated safely, resolve that first. With supplies disconnected
   inspect cell condition, wraps, matching and retention, board clearance,
   cable rating, strain relief, polarity and the single 5 V PWR IN route.
   Exclude backfeed and simultaneous USB feeds. Resolve unknown ratings
   or damaged hardware before use.
2. Start well charged, charger absent. Check output before connection.
   Boot on battery, record boot ID and check SSH, writable root and kernel
   errors. Manually launch the [104 foreground setup](104_STRIDE.md#one-live-session)
   with a disposable private configuration targeting isolated test peers,
   physical input and no competing reader. Verify no startup action, OLED,
   local selection and one intentional action under Wi-Fi load. Check
   supply at the Pi under load where safely accessible, connector stability,
   normal handling and case heat. Include several minutes idle without an
   inline tester. Stop for reset, abnormal heat, supply outside limits,
   intermittency, I/O errors or unexpected commands. Investigate on USB.
3. End gestures, stop the application cleanly, confirm exit, request Linux
   poweroff and verify halt independently of SSH loss or OLED blanking.
   Disconnect the Pi physically. Verify off, then perform one deliberate
   battery cold start. Check changed boot ID, filesystem health, expected
   configuration identity and fresh input admission. Record pass or stop.
4. **At that second boot**, with David's live-use approval, permit a short
   attended session using the reviewed private 105 setup. Keep ample charge
   reserve and SSH access, stop early on falling indication and never run
   to cutoff. Repeat the clean stop and isolation before storage or charging.
   Charge separately with the Pi disconnected throughout insertion and
   removal. Assume output can remain live. If shutdown access fails, keep
   stable power and recover local control. Never use charger cycling as reset.

This isolates the new assembled-load risk. No repeat unplug experiment,
full discharge, scope campaign or Chapter 15 replay. After accidental loss
use the recovery path below. No unattended service claim.

## 108 — Proposed appliance contract

David approved the hybrid layout and conventional systemd integration.
**Design for portability. Deploy for the appliance.** Keep Linux policy in
the installation. Proposed paths below are relative to root-owned 0755
`/opt/clonker/`. Use a dedicated non-login `clonker-svc` user and group,
separate from the existing development login.

| Path | Owner and mode | Contents |
|---|---|---|
| `app/` | root:root 0755 directories, 0644 files | Clean revision export with package, web assets and requirements, no Git metadata |
| `.venv/` | root:root 0755 directories and executables, 0644 ordinary files | Rebuilt pinned environment, no service writes |
| `settings/service.env` | root:root 0700 directory, 0600 file | system manager reads private ADMIN_ADDRESS and ADMIN_SUBNET, no keys on command line |
| `data/` | clonker-svc:clonker-svc 0700, files 0600 | `config.json` v5 including saved LG keys, adjacent `.bak`, `.bak.old`, hidden `.clonker-incidents/` 0700 |
| `deployment/` | root:root 0700, scripts 0700, records 0600 | Administrator install/recovery tools, version manifest and previous release archive |

Place the root-owned 0644 unit at `/etc/systemd/system/clonker.service`.
Use Type=exec in foreground, multi-user.target enablement after validation,
After=network.target for stop ordering, no online wait. Set User and Group
as above, UMask=0077, NoNewPrivileges=yes, WorkingDirectory=/opt/clonker/app
and EnvironmentFile=/opt/clonker/settings/service.env. Check actual udev
ownership and grant only needed supplementary groups (expected gpio and
i2c) for /dev/gpiochip0 and /dev/i2c-1. Verify access under the unit,
including denied writes to app, environment, settings and tooling.
Keep devices visible. Route stdout and stderr to the volatile journal. Proposed ExecStart value follows.

```
/opt/clonker/.venv/bin/python -B -s -m clonker.main --input physical --config /opt/clonker/data/config.json --admin-address ${ADMIN_ADDRESS} --admin-subnet ${ADMIN_SUBNET}
```

Use Restart=on-failure, RestartSec=5s, StartLimitIntervalSec=120s and
StartLimitBurst=3 (three starts total within the interval). Preserve
SIGTERM and propose TimeoutStopSec=45s. Leave failures visible after the
limit. Inspect the current journal, correct the cause, reset failed state
and explicitly start. Ordinary stop stays stopped. No watchdog or wrapper.

### Why this fits the qualified source

* [main.py](../../clonker/main.py) validates an absolute config, starts
  optional [feedback](../../clonker/feedback.py), builds and publishes the
  graph then starts [Physical](../../clonker/controls/physical.py).
  Display failure can leave controls active. Grouped [GPIO](../../clonker/controls/gpio.py)
  acquisition can retry indefinitely with input inhibited. Process active
  therefore cannot certify hardware readiness.
* Initial levels clear targeting, mute held buttons through release and
  seed phases. Require 50 ms selector quiet, verified assigned position
  and actual and desired RUN. CONFIG owns management, blocks physical
  commands and ignores simulated mode signals. Omit --mode. A fresh process
  reconstructs no queue, gesture or incident commands. A crash can strand
  a native hold or leave delivery unknown. Inspect equipment before further
  input. Never synthesize replay or presume a release succeeded.
* [Visit](../../clonker/admin_web.py) binds the specified private IPv4
  address on 9090 only during CONFIG. Omitted LAN options disable serving.
  Keep [trusted LAN restrictions](../../docs/PLATFORM.md#administrative-access).
  If DHCP is late, the five-second startup budget can fail immediately on
  bind. Physical CONFIG stays unavailable until RUN then CONFIG after
  address recovery. Retain NetworkManager and reserved address. Expect
  offline commands to fail or time out. Check fresh requests on recovery.
* Requests.shutdown fences admission, cancels input and disarms incidents.
  Teardown leaves HTTP, settles saves, retires eligible graph and release
  work, observes writers and finishes reports. STOP is 30 s, retirement
  normally 10 s. Pending saves can preclude retirement. OLED exit follows
  outside that budget and kernel I/O can stall. Measure the proposed 15 s
  margin. Forced termination means uncertain cleanup and writes.

## Storage, upgrade and recovery

Keep [L11 ext4 and volatile journaling](../../docs/PLATFORM.md#l11--power-and-persistence-qualification).
Export needed journal and RAM evidence privately before shutdown. No global
sync, overlay or periodic report flush. [Storage](../../clonker/system/storage.py)
validates primary then backups without repairing them. Saves install previous
validated bytes as .bak before primary, leave .bak.old alone and use local
temporary files, fsync, validated readback, replace and directory fsync.
A fallback may silently change the operator's intended destinations or keys.
Check loaded revision and source before live use. Physical media durability
and multi-file atomicity remain unproven.

[Reports](../../clonker/system/reports.py) derives its directory from the
config parent, hence writable v5 belongs in data. Three 1 MiB slots,
synced pending replacement and five-minute rate limiting survive ordinary
restarts subject to clock accuracy. Shutdown shortens pending capture and
allows at most 500 ms within remaining time. RAM, blocked writes and recent
unsaved evidence can be lost. A clean stop generates no incident.

1. On stable USB, stop and prevent automatic boot starts during maintenance.
   Verify no other writer. Copy settings and all data including hidden files
   and backups to protected encrypted off-device storage. Record unit,
   tooling, OS/Python, revision and dependency pins. Verify checksums and
   trial restore privately. For first migration copy reviewed runtime files,
   never the development checkout or venv. Reapply ownership and modes.
2. Keep previous verified application archive and matching unit. Check space,
   stage a clean export, validate configuration compatibility offline and
   rebuild the venv at its final path from pinned wheels per
   [Development](../../docs/DEVELOPMENT.md), including pip check. Never
   relocate a built venv. Keep service disabled through incomplete changes.
   Reload changed unit, start once and verify revision, devices, CONFIG
   and logs before restoring boot enablement.
3. On failure stop, archive current evidence, restore previous code and
   unit and rebuild matching dependencies. Preserve current compatible
   data. If incompatible, obtain approval before restoring the matching
   snapshot, retaining newer incidents and reconciling keys and edits.
   After unexpected loss inspect mount flags, errors, fallback candidates
   and pending writes before resuming. For suspected media damage isolate
   the card, inspect offline and use the [verified image recovery path](../../docs/DEVELOPMENT.md)
   on spare media plus private restore. Never auto-promote leftovers.

## Remaining approvals and qualification

David separately authorizes hardware and live contact, 108 implementation
and migration, installation and boot enablement. Proposed acceptance sequence:

* **109 on direct USB** — isolated destinations. Verify unit permissions,
  cold RUN and CONFIG with held inputs, delayed Wi-Fi and switch re-entry,
  fresh commands only, graceful stop during hold and save, resource release
  and time to exit. Induce process failure against fakes, check bounded
  restart, no replay and intentional stop. Exercise invalid primary,
  exhausted backups, incident retention and one upgrade/rollback on copies.
* **110 on battery** — one approved production cold boot, supervised
  representative household use, feedback, CONFIG and diagnostics, clean
  halt, isolation and restart with retained state. Investigate only deltas.
  Require separately approved continuity engineering for charging in use,
  power control for unattended shutdown/wake or measured endurance for a
  runtime claim. Close against agreed operating limits.

106 corrects the stale untested-Pi claim in HARDWARE and planned-only
persistence language in PLATFORM and LINUX_CUSTOMIZATION. Earlier 005
predates L11. The development checkout remains valid for manual work.
