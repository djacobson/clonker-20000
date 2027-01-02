# Clonker appliance

## Everyday handheld operation

1. **Start.** Check for unresolved failures before applying power. With
   the charger and direct USB absent, use HOLD and the sole USB-A feed
   to Pi PWR IN. Leave controls released and select the intended room
   in RUN. Watch for startup for ten seconds. If still off, short-press
   the board button once. The enabled service starts automatically.
   Check the room above RUN before sending commands.
2. **Check.** In Termius run
   `systemctl show clonker.service -p ActiveState -p SubState -p UnitFileState -p Result -p NRestarts`.
   Expect active, running, enabled and success. Investigate unexpected
   restarts. Keep SSH available and shut down with ample reserve.
3. **Capture.** When idle select CONFIG on the trusted LAN. In Safari
   open the Pi's private HTTP address on port 9090, choose Diagnostics,
   capture and download `clonker-capture.txt` privately. Return to RUN.
   Preserve needed incidents and volatile journal evidence before shutdown.

### Physical Shift

In RUN, turn the Custom Action knob to select. Press and release it to
run the selection once on release. Holding alone has no time limit and
shows no Shift message.

If the remote predicts the wrong direction, hold the Custom Action knob
down and press Power or the volume knob (Mute). Read **Next Pwr: OFF**
or **Next Mute: ON**, for example, under the room name. This flips only
Clonker’s prediction for the next command. It sends nothing and cannot
tell you the equipment’s actual state. An unavailable toggle stays idle.
No recipe selection is needed.

Tap either target again during the same hold to flip it again. Holding a
target does not repeat. Other controls still work immediately, including
both knobs and navigation. Using another control consumes the recipe
press, so releasing the knob afterward runs nothing. Start fresh after a
room or mode change or input interruption.

Clonker does not check pending commands. Work already queued may use or
change the prediction. Successful volume adjustment can reset the next
Mute to ON. Correct again if needed.

### Interim charging and automatic restart

David accepted this procedure for the assembled production appliance on
HOLD with the revised poweroff policy. **Never unplug the charger while
Linux is running or halt is uncertain.** Charger removal can interrupt
power even in HOLD.

1. With Clonker operating normally on battery, connect the charger.
   Confirm operation continues. Stop on a reset or unexpected behavior.
2. When ready to disconnect, finish saves and commands in all sessions.
   Preserve needed evidence. Select room 1, enter physical CONFIG and
   settle at **2–3–2–3–2–3 within ten seconds**. Release the controls.
   Expect **REQUESTING OFF**. Termius may remain connected.
3. Watch the Pi’s green ACT LED. Require **9–10 flashes followed by at
   least 30 seconds of continuous darkness**. Neither the OLED announcement,
   a dark screen nor SSH loss confirms halt. On failure or doubt, leave
   the charger connected and follow [shutdown recovery](#handshake-shutdown).
4. After confirmed halt, return to RUN, select the intended room and
   remove the charger once. Leave HOLD selected and the board button
   untouched. Allow up to 90 seconds for automatic startup. Check the room
   above RUN and normal remote operation.
5. If the Pi remains off with no sign of startup, leave the charger absent.
   Double-press OFF within one second, confirm both boards stay dark for
   30 seconds and isolate the Pi at the USB-A feed. Follow the cold start
   in step 1 of everyday operation. If boot began but failed or its state
   is unclear, keep power stable and inspect instead of cycling power.

### Controlled SSH shutdown and disconnected charging

Release controls and let actions and saves finish. Run
`sudo systemctl stop clonker.service`, then
`systemctl show clonker.service -p ActiveState -p Result -p ExecMainStatus`.
Require inactive, success and 0. On failure follow inspection below.
Otherwise run `sudo poweroff` and require the full ACT sequence above.
If already charging, use [charger-connected recovery](#recovery-with-the-charger-already-connected).

For disconnected charging with the charger initially absent, after
confirmed halt double-press OFF within one second. Check both boards
stay dark for 30 seconds, then unplug the USB-A feed at the board.
Keep the Pi isolated through charger insertion, charging and removal.
Verify charger absent and output off before reconnecting.

**INSPECT or unexpected failure:** Release controls, secure equipment with
independent remotes, and run `sudo systemctl disable --now clonker.service`
if accessible. Keep power stable. Preserve evidence and follow
[inspection](#process-recovery-and-inspection) before any start or reboot.
After unexpected power loss inspect suspect media offline if automatic
startup could bypass inspection. Never replay an uncertain command.

### Recovery with the charger already connected

Leave the charger connected during controlled SSH shutdown. Require clean
service exit and the full ACT sequence above. If either is uncertain,
maintain stable power and recover access.

1. After confirmed halt, leave the charger connected and open the case
   slightly to unplug the Pi’s USB-A feed at the DFRobot.
2. With the Pi physically isolated, remove the charger.
3. Double-press OFF within one second and verify the board is off before
   reconnecting the Pi. Resume at step 1 of everyday operation when ready.

## Handshake shutdown

Use the [accepted procedure](#interim-charging-and-automatic-restart).
The service can shut down Linux even with another user logged in.
The DFRobot can continue supplying power after Linux halts.

On **SHUTDOWN FAILED**, **OFF UNCONFIRMED** or uncertain halt, keep power
stable, leave the charger as found and recover console access. Do not
repeat the gesture. Check service state, journal, logind sessions,
inhibitors and polkit. A timeout can leave the request outcome unknown.
Use [inspection](#process-recovery-and-inspection). If Linux is still up
and stable, use the controlled SSH stop and check above. The gesture can request
shutdown once per process. A restart never replays it. Existing inspection
rules still apply, including before any intentional restart or reboot.

## Routine application maintenance

Use stable power with reserve, a current encrypted backup and one
administrator. Resolve pending work and [inspection concerns](#process-recovery-and-inspection)
first. Preserve evidence, let saves finish, select RUN and release controls
before executing. Leave the remote idle through the report. Use only a
reviewed full Git commit from the trusted origin. Approval covers the
brief outage and returning an enabled, healthy unit to operation.

### One-time Termius setup

On the prepared Pi (installed maintenance engine, policy, tmux and
read-only Git access), run this Bash block as the login user. Paste the
approved 40-character commit containing the reviewed
[driver](../engineering/deploy.py) at the untimed prompt. Repeat only
when deliberately upgrading the driver. This installs no appliance files.
If the existing helper asks for an approved full commit on every run,
upgrade it once using this block. Changing the snippet alone cannot
upgrade that helper.

~~~bash
(
  set -e
  umask 077
  cd ~/clonker-20000/app
  read -r -p 'Approved driver commit: ' rev
  [[ $rev =~ ^[0-9a-f]{40}$ ]] || exit 1
  git --no-replace-objects fetch --no-tags --no-write-fetch-head origin "$rev"
  test "$(git --no-replace-objects rev-parse --verify "$rev^{commit}")" = "$rev"
  mkdir -p ../bin
  tmp=$(mktemp ../bin/driver.XXXXXXXX)
  git --no-replace-objects show "$rev:engineering/deploy.py" > "$tmp"
  mv -T "$tmp" ../bin/appliance-deploy.py
  echo "Installed driver from $rev"
)
~~~

Replace **Clonker - Deploy** on clonker-pizero with this single line.
Use a normal SSH terminal outside tmux. Keep the session open after execution.

~~~bash
tmux new-session -A -s clonker-deploy 'python3 -Iu ~/clonker-20000/bin/appliance-deploy.py; read -r -p "Enter to close report "'
~~~

### Routine use

Run **Clonker - Deploy** once. The driver fetches only the main branch
from the trusted origin into a separate Git ref, leaving the development
checkout in place. It pins one full commit ID. Authenticate to sudo if
prompted (normal local timeout) so it can read the installed record.
Compare Installed, Proposed and the one-line commit subject. A verified
match reports **Already current** without stopping the service.

At `Deploy this commit? [y/N]` type **y** or **yes** and press Enter
to approve the displayed commit (untimed, case insensitive). Enter alone
or any other answer cancels. Only that pinned SHA is archived and deployed,
even if main advances while you decide. Copy the report before pressing
Enter to close it. On SSH loss run the same snippet to reattach. If a
fresh fetch starts instead, decline any proposal and inspect the records
before retrying. tmux cannot survive a reboot or session termination.

A branch awaiting merge is never selected by default. Wait for the
intended change to land on main. The default refuses an ancestor of the
installed revision or an unavailable history comparison. Divergent
history still requires careful review. For a deliberate exception, add
`--sha FULL_COMMIT` immediately after `appliance-deploy.py` inside the
snippet quotes, substituting a trusted 40-character lowercase commit ID.
This bypasses main selection and its ancestry check only. The same
confirmation and maintenance gates apply. Keep the saved snippet on
the default path. Use the separate rollback procedure for recovery.

The archive header alone cannot establish authenticity. The login user
creates the archive. The installed root-owned tool verifies the old
installation and prepares while live, including compatibility, integrity,
private primary and live authorization checks. The driver checks for a
stable invocation, clean disabled stop and matching shutdown identity
before update, verifies offline before enable/start and again after a
six-second settling interval. SUCCESS requires fresh matching household
activation, enabled active/running success and zero restarts. This is a
startup sample. The venv, settings, private data and diagnostic archives
stay in place. No package installation or automatic recovery.

The driver locks the stable venv directory against other drivers.
Do not run manual maintenance concurrently. The engine retains its own
per-operation lock. Missing journal evidence, expired sudo credentials
or a slow start can prevent confirmation. On FAILED, save the report.
Inspect the service and journal locally. Never paste raw logs or secrets.
After disable the service may remain offline. After enable it may be
enabled even if startup failed. Respect the existing restart policy and
inspection gates. No automatic restart on driver failure.

### Exceptional manual maintenance

For separate approved administrator work or recovery, use Bash in
`~/clonker-20000/app`. Set `rev` to the reviewed full target ID.

~~~bash
base=/opt/clonker
admin=$base/deployment
appliance() { sudo /usr/bin/python3 -I "$admin/appliance.py" "$@"; }
work=$(mktemp -d)
~~~

**Rollback.** Compare `sudo cat "$admin/previous"` with the saved old
ID. Set `rev` to that approved ID. While healthy and running use
`appliance prepare "$rev"` with the retained archive. Release controls,
check for INSPECT and run `sudo systemctl disable --now clonker.service`.
Require inactive, disabled, success, exit 0 and clean retirement in
the journal before `appliance rollback "$rev"`. Stop on any doubt.
After successful rollback or recovery, require `appliance verify "$rev"`
offline and explicit startup approval before
`sudo systemctl enable clonker.service && sudo systemctl start clonker.service`.
Repeat verification live and check service health and household activation.
Rollback swaps only the application trees. Both releases must read the
same private primary configuration and report the same configuration
revision. Rollback leaves the separately installed policy in place and
does not restore a configuration backup.

**Interruption.** Leave disabled. If `deployment/pending` exists, the
revision file alone is inconclusive. Power can fail after the trees swap
but before the revision is recorded. Recovery compares the installed
manifest with the target manifest to avoid swapping back to the old
release. Read the old and target IDs from `deployment/pending`,
inspect storage and both trees, then use `appliance recover "$rev"` with
the approved target. It validates both archives and trees and completes
the pending exchange or just its records. After reboot only this pending
operation may reuse prior authorization evidence for an unchanged rule.
Recheck authorization at startup. Without pending, verify the recorded
revision before resuming. Never hand-edit a revision or start on mismatch.

**Full installation.** If requirements, Python, service or deployment
layout change, stop and review the new requirements. Resolve any inspection
or pending transaction first. Use [maintenance](#maintenance) and
[install or upgrade](#install-or-upgrade) with approved tools and wheel
access. Review any separate privileges. Full rollback rebuilds the venv.
Never restore stale private state just to change code.

### Separate administrator preparation

Requires separate approval. No change to the existing unit, sudoers or
service groups. Before installing either file, verify the approved Git
revision and review the diff. Check the target has polkit with system_unit
and no_new_privileges support, PIDFD support, systemd-logind and the fixed
/usr/bin/busctl executable. Check for existing local grants or conflicting
rules. Stop on conflicts. On the review machine run
`node engineering/probes/policy_111.js` at the exact approved revision
for syntax and allow/deny cases. Node is not needed on the Pi.

~~~bash
command -v busctl pkaction
/usr/bin/busctl --system introspect org.freedesktop.login1 /org/freedesktop/login1 org.freedesktop.login1.Manager
pkaction --action-id org.freedesktop.login1.power-off --verbose
pkaction --action-id org.freedesktop.login1.power-off-multiple-sessions --verbose
systemctl show clonker.service -p NoNewPrivileges -p User -p MainPID
sudo systemd-analyze verify /etc/systemd/system/clonker.service
git show "$rev:deployment/appliance.py" > "$work/appliance.py"
git show "$rev:deployment/49-clonker.rules" > "$work/49-clonker.rules"
python3 -I -m py_compile "$work/appliance.py"
git hash-object "$work/appliance.py" "$work/49-clonker.rules"
git rev-parse "$rev:deployment/appliance.py" "$rev:deployment/49-clonker.rules"
~~~

Require identical corresponding IDs, PowerOff with boolean input, the
dedicated identity, NoNewPrivileges=yes and a healthy unit. Preserve the
old tool and any prior rule in a root-only backup. For the transition
from ec54ba1, verify both installed files against that exact revision
before replacing either. Stop on any other existing policy. With separate
administrative approval, install the reviewed files while the original
service is still active. Do not stage policy backups in the rules directory.

~~~bash
rules=/etc/polkit-1/rules.d
file=49-clonker.rules
backup=$(sudo mktemp -d "$admin/policy.XXXXXXXX")
sudo cp -p "$admin/appliance.py" "$backup/"
# For the ec54ba1 transition only
prior=ec54ba1ac184f6e4c1f4669beb48c039a73f2cf4
git show "$prior:deployment/appliance.py" > "$work/old.py"
git show "$prior:deployment/$file" > "$work/old.rules"
sudo cmp "$work/old.py" "$admin/appliance.py"
sudo cmp "$work/old.rules" "$rules/$file"
sudo cp -p "$rules/$file" "$backup/"
# Install after all comparisons succeed
sudo install -o root -g root -m 0700 "$work/appliance.py" "$backup/new"
sudo mv -T "$backup/new" "$admin/appliance.py"
pending=$(sudo mktemp "$rules/.clonker.XXXXXXXX")
sudo install -o root -g root -m 0644 "$work/$file" "$pending"
sudo mv -T "$pending" "$rules/$file"
sudo cmp "$work/$file" "$rules/$file"
sudo journalctl -b -u polkit.service -n 15
~~~

The updater recognizes the exact ec54ba1 archive by revision and prior
tool and rule hashes. It still requires the new policy on disk and both
live grants before replacement. A compatible application rollback leaves
the new rule and administrator tool installed. Restore the prior pair
only by separate administrative decision with a matching application.

Check for successful reload without rule errors. Run prepare while the
qualified service is still active. The administrator sends the running
service PIDFD and UID to polkit CheckAuthorization via busctl. It requires
a positive response without a challenge for both
`org.freedesktop.login1.power-off` and
`org.freedesktop.login1.power-off-multiple-sessions`, then checks the PID
again. No shutdown is requested. Stop if either check fails.

On this dedicated appliance, a Termius login should not prevent a
deliberate shutdown. Only clonker-svc in clonker.service with
NoNewPrivileges=yes receives these grants. Any compromised process in
that boundary can also end all users’ sessions with loss of unsaved work.
The rule grants no reboot, inhibitor override or other action.
Actual logind decisions may still deny a request. A full first installation
needs this policy separately and a live verification before gesture use.

## Installation and isolated USB qualification

[Direct USB lifecycle qualification](../engineering/investigations/109_MOVES_IN.md)
completed on the Pi Zero 2 W with isolated peers. The instructions below describe isolated installation and testing.
For routine use follow the operating procedure above. Use Bash and stop at
any unexpected result. All prompts below are untimed, in command order.
No application confirmation tokens or deadlines. RUN can send immediately.

David separately approves direct USB with battery disconnected, installation
and import, startup, boot enablement, failure tests and power operations.
Use disposable v5 data with **isolated peers only**, including backups and
wake destinations. No household tests. Keep [HOLD limits](HARDWARE.md#dfr0969-supply).
Require SSH, local recovery, spare media, verified image, encrypted off-device
backup including keys, [physical preflight](../engineering/investigations/104_STRIDE.md#preflight-and-limits)
and [trusted LAN](PLATFORM.md#administrative-access). Keep addresses, data
and evidence private. No other process reading controls or writing state.

## Prepare once

~~~bash
python3 --version
dpkg -s git python3-venv
df -h /opt
stat -c '%n %G %a' /dev/gpiochip0 /dev/i2c-1
systemctl cat clonker.service
sudo ls -ld /opt/clonker
getent passwd clonker-svc
getent group clonker-svc
~~~

Expect Pi Python 3.13, space for archives and rebuild, group read/write
for gpio and i2c respectively. Require absent unit, tree and account on
first installation. Resolve collisions before proceeding.

~~~bash
sudo useradd --system --user-group --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin clonker-svc
id clonker-svc
sudo passwd -S clonker-svc
~~~

Require locked password and own private group only. The unit grants
supplementary groups for its process.

## Install or upgrade

For upgrades first follow Maintenance below. Use trusted reviewed commits
containing this layout. Fetch without switching the development checkout.
Check both IDs against the approved full SHA before granting root execution.
An archive ID does not authenticate an arbitrary tar file.

~~~bash
cd ~/clonker-20000/app
umask 077
git fetch origin main
read -r -p 'Approved full commit: ' rev
git show -s --format='%H %s' "$rev"
work=$(mktemp -d)
git archive -o "$work/app.tar" "$rev" clonker requirements.txt deployment
git get-tar-commit-id < "$work/app.tar"
git show "$rev:deployment/appliance.py" > "$work/appliance.py"
sudo /usr/bin/python3 -I "$work/appliance.py" install "$work/app.tar"
base=/opt/clonker
tool=$base/deployment/appliance.py
sudo cat "$base/deployment/revision"
sudo systemd-analyze verify /etc/systemd/system/clonker.service
systemctl is-enabled clonker.service
systemctl is-active clonker.service
~~~

Expect matching revision, pinned binary wheels, pip check success, no unit
errors, disabled and inactive (status probes return nonzero). Installation
reloads definitions only. Maintenance rebuilds the venv in place and needs
wheel access even for rollback. After interruption or missing revision
reinstall before starting. The switch is not atomic.

## First import only

Stage a private directory outside Git containing only reviewed runtime
files. Name the primary config.json and retain adjacent config.json.bak,
config.json.bak.old and hidden .clonker-incidents if present. No links.
Use the reserved private Pi address and narrow trusted subnet.

~~~bash
read -r -p 'Absolute private directory: ' src
read -r -p 'Pi IPv4: ' addr
read -r -p 'Trusted network CIDR: ' net
seed=$(mktemp -d)
mkdir "$seed/settings"
cp -aT "$src" "$seed/data"
printf 'ADMIN_ADDRESS=%s\nADMIN_SUBNET=%s\n' "$addr" "$net" > "$seed/settings/service.env"
sudo /usr/bin/python3 -I "$tool" restore "$seed"
sudo diff -qr "$seed/data" "$base/data"
~~~

Restore refuses either existing destination. Secure the temporary copy
like a backup. Root owns settings and deployment, the service owns data.
Private directories are 0700, files 0600, administrator script 0700.

## Before starting

Check LAN values privately. Compare the primary revision with the reviewed
source and later journal identity. Require byte comparisons for migration.
Verify root ownership of app and venv and no group or other write access.

~~~bash
sudo cat "$base/settings/service.env"
sudo stat -c '%U %G %a %n' "$base"/{app,.venv,deployment,settings,data} "$base/data/config.json"
find "$base/app" "$base/.venv" ! -type l \( ! -user root -o -perm /022 \) -print
cd "$base/app"
sudo -u clonker-svc "$base/.venv/bin/python" -Bs -c '
from pathlib import Path
from clonker.main import _candidate
print(_candidate(Path("/opt/clonker/data/config.json").read_bytes()).revision)'
sudo -u clonker-svc sh -ec '
cd /opt/clonker
test -w data
for p in . app .venv settings deployment; do test ! -w "$p"; done
test ! -r settings/service.env
test ! -r deployment/appliance.py'
~~~

## USB lifecycle gates

1. With a button held in RUN, start once. Verify actual groups against
   device group IDs, new identity, activation 1, expected revision, no
   file rejection, Den above RUN and no commands on boot or release.
   Confirm one fresh tap. Active alone cannot prove GPIO or OLED readiness.

   ~~~bash
   sudo systemctl start clonker.service
   systemctl status --no-pager clonker.service
   grep Groups /proc/$(systemctl show -p MainPID --value clonker.service)/status
   sudo journalctl -b -u clonker.service --no-pager
   ~~~

2. Verify unchanged CONFIG, blocked physical commands and listener at
   http://PI-IP:9090/ only during CONFIG. Stop during a fake hold and
   separately during a disposable save. Restart explicitly between trials.
   Check release, recoverable bytes, resource reacquisition and no restart
   after intentional stop.

   ~~~bash
   time sudo systemctl stop clonker.service
   systemctl show clonker.service -p Result -p ExecMainStatus -p ActiveState
   ~~~

   An ordinary stop requires success, exit 0 and inactive within 45 s.
   For a save overlapping shutdown, verify the ordering from journal and
   writer evidence. If the new primary became durable but shutdown prevented
   activation, require HTTP 503 `inactive`, `SAVE_STATUS inactive` in phase
   `stopping`, `INSPECT`, the previous activation identity, exact new primary
   and previous backup bytes, exit 42 and a failed unit. Verify released
   resources, no restart and completion within 45 s in either case. A
   successful stop command alone cannot establish the process outcome.
   Inspect before any restart. Uncertain persistence fails this check.

   SIGTERM fences input.
   [main.py](../clonker/main.py) shares 30 s across shutdown including
   settlement, retirement and reports. OLED exit follows. Measure the 15 s
   margin. Blocked I/O or forced exit leaves delivery and writes uncertain.
3. After boot approval, while stopped, run `sudo systemctl enable clonker.service`.
   Expect enabled and still inactive. With approval use `sudo systemctl reboot`
   for RUN and CONFIG boots with held inputs. Repeat identity and release
   checks. Observe delayed address assignment with local recovery ready.
   A failed CONFIG bind stays unavailable. Once the address returns switch
   RUN then CONFIG and verify a fresh visit. Check for no replay.
   Passively compare `sudo journalctl -b -k -o short-monotonic | grep brcmf`
   on USB against battery err=-52 at 23.696119 and 23.664115 s. Possible
   firmware ARP offload interaction, cause unverified. Monitor only.
   Export needed volatile journal and RAM evidence privately before reboot.
4. After fault approval run `sudo systemctl disable --now clonker.service`,
   then `sudo systemctl reset-failed clonker.service` and start once.
   Against fakes with no outstanding work use
   `sudo systemctl kill --kill-whom=main --signal=SIGKILL clonker.service`
   once per ready process, three times within 120 s. Expect two restarts
   after five seconds each, fresh admission with held button, no replay,
   then start-limit failure. Inspect journal and peers before reset.
   A real crash may strand a hold.
5. On stopped disposable copies after backup, exercise invalid primary
   with known valid backup, then all three invalid using `sudoedit` on
   individual files. Start for each trial. Expect rejection evidence and
   correct fallback identity, then bounded failure. Restore verified copies.
   Verify incidents and backup bytes through one approved upgrade and rollback.

## Process recovery and inspection

The unit uses `Restart=on-failure` with a five-second delay and three starts
per 120 seconds. Ordinary failures (including exit 1) remain eligible.
CLI usage errors use 2. Only inspection-required termination uses **42**.
`RestartPreventExitStatus=42` leaves that failure visible and suppresses
automatic process recovery. An intentional systemd stop alone cannot test
this distinction.

After `INSPECT`, retain the journal and private evidence. Keep the unit
stopped and disabled. Inspect primary and backups, incident records,
storage health, equipment and unresolved work before authorizing a start.
Never replay commands or silently promote a backup. Verify the expected
revision and fresh activation on recovery. Clearing failed state does not
resolve the cause.

**No persistent lockout.** An explicit start or a later boot with the unit
enabled can still run the service. A signal or forced kill before the
process returns 42 can also bypass this exit-status rule.

## Maintenance

Stop, disable and verify no other writer. Use a new snapshot name on
mounted encrypted off-device storage with Unix permissions. Verify the
mount first and record revision and OS separately.

~~~bash
base=/opt/clonker
tool=$base/deployment/appliance.py
sudo systemctl disable --now clonker.service
systemctl is-active clonker.service
sudo cat "$base/deployment/revision"
read -r -p 'New absolute snapshot path: ' snap
sudo /usr/bin/python3 -I "$tool" backup "$snap"
sudo diff -qr "$base/data" "$snap/data"
sudo diff -qr "$base/settings" "$snap/settings"
~~~

Require inactive or failed and identical trees. Trial restore on fresh
media. For rollback reinstall the previous retained archive with matching
unit and pins. Repeat preflight and approved start before enablement.
Neither operation imports state.

~~~bash
read -r -p 'Previous full commit: ' old
sudo /usr/bin/python3 -I "$tool" install "$base/deployment/$old.tar"
~~~

If incompatible, obtain David's restore approval. Retain newer keys,
edits and incidents for reconciliation. After verified backup, quarantine
both trees and select the compatible snapshot. Inspect any partial move
before retrying.

~~~bash
read -r -p 'Reviewed snapshot path: ' snap
hold=$(sudo mktemp -d "$base/deployment/hold.XXXXXXXX")
sudo mv "$base/data" "$base/settings" "$hold/" &&
sudo /usr/bin/python3 -I "$tool" restore "$snap"
~~~

Compare trees again. On failure keep disabled, inspect journal and media
health, correct cause before reset-failed. For manual recovery verify
service stopped and disabled, then use the unchanged
[foreground procedure](../engineering/investigations/104_STRIDE.md#launch-once)
with separate reviewed data and appropriate approval. End USB trials
stopped and disabled. After approved `sudo poweroff` confirm halt
independently before disconnecting.
