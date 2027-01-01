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
4. **Shut down.** Release controls and let actions and saves finish.
   Run `sudo systemctl stop clonker.service`, then
   `systemctl show clonker.service -p ActiveState -p Result -p ExecMainStatus`.
   Require inactive, success and 0. On failure follow inspection below.
   Otherwise run `sudo poweroff`. Watch for **9–10 green ACT flashes
   followed by at least 30 seconds dark**. If uncertain keep power stable
   and recover console access. SSH loss alone cannot confirm halt.
5. **Disconnect and charge.** After confirmed halt double-press the
   board button within one second. Check for darkness on both boards
   for 30 seconds, then physically unplug the USB-A feed at the board.
   Keep the Pi disconnected before charger insertion, throughout charging
   and through charger removal. Removal can reboot a connected Pi.
   Verify charger absent and board output off before repeating step 1.
   See [HOLD limits](HARDWARE.md#dfr0969-supply).

**INSPECT or unexpected failure:** Release controls, secure equipment with
independent remotes, and run `sudo systemctl disable --now clonker.service`
if accessible. Keep power stable. Preserve evidence and follow
[inspection](#process-recovery-and-inspection) before any start or reboot.
After unexpected power loss inspect suspect media offline if automatic
startup could bypass inspection. Never replay an uncertain command.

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
