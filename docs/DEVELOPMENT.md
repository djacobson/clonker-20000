# Development

GitHub is the shared authoritative engineering record. David is the project owner and final engineering decision maker.

- ChatGPT: collaborative design, research, experiment planning, interpretation and continuity.
- Codex: authorized repository analysis, implementation, testing and documentation maintenance.
- Working Copy on iPad: manual editing, committing, pushing and pulling.
- SSH: preferred development/deployment interface to physical Linux hardware.

## Workflow

1. Read AGENTS.md and engineering/CURRENT_WORK.md.
2. Agree on the design, scope and validation strategy.
3. Make a small authorized direct edit, implement manually, or submit an approved assignment from engineering/assignments to Codex.
4. For substantial authorized Codex assignments, open a PR with validation results for review; only David authorizes merging.
5. Review the result together, merge approved changes, and pull main in Working Copy.
6. Perform physical tests when appropriate; record actual evidence and update the rolling checkpoint and only affected reference material.

Avoid transferring long reports manually between chats. Use GitHub files and PR descriptions as the communication bridge. Distinguish repository verification, local automated checks and actual physical hardware testing.

Verified deployment and test commands are documented below.

## Offline microSD backup and recovery (Windows)

Validated on the Lenovo with Win32 Disk Imager 1.0 and 7-Zip 26.06 x64 (December 20, 2026). The original 32 GB card was imaged, restored to a 64 GB SanDisk High Endurance card, verified and booted with SSH access. The compressed image subsequently passed integrity and original SHA-256 verification.

### Capture and compress

1. Shut down the Pi cleanly (`sudo poweroff`), wait for shutdown, disconnect power and remove the card.
2. Insert the card in the Windows reader. Identify the correct removable disk by capacity and partitions in Disk Management; assign an unused drive letter to its FAT32 boot partition if necessary. Do not format any partition.
3. In Win32 Disk Imager select that drive and a new image filename in a private backup directory. Use **Read**, not Write. Retain the original card until recovery is proven.
4. In PowerShell, change to the backup directory. Example commands (use a fresh archive name; never overwrite a known-good backup):

```powershell
Get-FileHash .\clonker-pizero-L4-baseline.img -Algorithm SHA256 |
    Format-List | Tee-Object -FilePath .\clonker-pizero-L4-baseline.sha256.txt
& "C:\Program Files\7-Zip\7z.exe" a -t7z -mx=5 -m0=LZMA2 .\clonker-pizero-L4-baseline-v3.7z .\clonker-pizero-L4-baseline.img
& "C:\Program Files\7-Zip\7z.exe" t -scrcSHA256 .\clonker-pizero-L4-baseline-v3.7z
```

5. Require successful exit, an error-free archive test and a `SHA256 for data` identical to the separate original image checksum (case-insensitive). Keep exactly one IMG in each archive, with the checksum stored alongside it. Do not consider an archive verified from its internal integrity test alone.
6. Keep a second verified copy of the archive and checksum on separate private storage before removing redundant raw images. Images contain private system configuration, credentials and keys; keep them out of Git and secure access to backups.

### Restore

1. Test the archive as above, then extract the image into a directory with sufficient free space; verify its SHA-256 against the saved checksum before writing it. Extraction to disk is the prescribed restore workflow; the L4 physical restore used the original raw image, not an extracted archive.
2. Insert a spare card at least as large in actual bytes as the image. Identify the target disk carefully; **Write destroys its previous contents**. Never select the original recovery card or a Windows system disk.
3. In Win32 Disk Imager select the image and the confirmed target drive, then Write and Verify Only. If Windows cannot lock the volume, close applications accessing it, safely eject/reinsert it, reconfirm the drive and retry as administrator. Do not format Linux partitions.
4. Shut down/disconnect the Pi before changing cards; boot from the restored card and verify hostname, SSH, storage and runtime. A larger destination may retain the original partition sizes; expansion is optional and has not been performed.
5. SSH-based file/configuration backups and automated scripts remain to be evaluated separately.

## Linux maintenance

During development, perform deliberate OS updates at least weekly and promptly address security updates. The owner disabled the scheduled APT and manual-page-index timers; see [customization checklist](LINUX_CUSTOMIZATION.md). Unattended-upgrades was not installed at the audit. Retain APT and manual pages, other systemd maintenance timers and cron. The timer changes do not disable package-triggered or manually invoked maintenance.

Use stable power and a verified recovery point for updates. Proposed manual sequence (not yet exercised as a maintenance workflow): `sudo apt update`, `apt list --upgradable`, review changes, then `sudo apt upgrade` with owner approval; verify system health and reboot when appropriate. Record relevant version changes before further qualification tests. Revisit scheduling and automated security maintenance for production after power characterization.

## Pi development and deployment (L13)

The user-owned installation is rooted at `~/clonker-20000/`: app/ is the native Git checkout, dev/ is the disposable Working Copy transfer tree, venv/ is the Python environment, runtime/ holds application data outside source, and bin/ holds local maintenance scripts. GitHub main remains authoritative. Keep secrets and runtime data out of both synchronized source trees.

Install Git and python3-venv using APT; create the environment with `python3 -m venv ~/clonker-20000/venv`. Use its Python/pip rather than system-wide pip. Python 3.13.5 verified. Pi Git access uses a dedicated read-only deploy key and SSH host alias github-clonker20000; keep private keys private and verify host fingerprints. Clone the repository into app/ using that alias.

Development checkout update: run `~/clonker-20000/bin/deploy.sh`. The local script checks main and a clean working tree, pulls fast-forward-only and reports previous/current commit. Clean no-op deployment and refusal of dirty checkout and non-main branch tested; no automatic app launch. For rollback, review the desired commit and deployment procedure with owner before changing checkout; no rollback tested.

For a fresh Pi environment use `../venv/bin/python -m pip install --only-binary=:all: -r requirements.txt`
from app/ and check with `../venv/bin/python -m pip check`. The shared
venv already has the [six qualified hardware wheels](../engineering/investigations/081_NERVES.md#owner-closeout).
This checkout update does not provision the venv.

Rapid experiments: Working Copy repository menu > SSH Command; server is the private Pi SSH endpoint, Remote is /home/clonker/clonker-20000/dev/, Local blank selects repository root. Verify host fingerprint. Command example: `../venv/bin/python deployment_test.py`. Initial upload, unchanged-file skip, new and modified file upload, remote execution and console output verified. Local deletion did NOT remove remote file; manually remove stale files or refresh disposable dev tree when needed. Blank Remote uploaded into home; explicitly set dev path. A validation error ("Cannot validate upload without visible presenter") occurred once; a fresh visible command session succeeded. Do not target app/ or runtime/. Remote changes may be downloaded; keep generated/private data outside synchronized tree. Test script removed after qualification.

Termius snippets (target clonker-pizero, close session after running off):

- Clonker - Deploy uses [appliance maintenance](APPLIANCE.md#one-time-termius-setup). Keep deploy.sh for development checkout updates only.
- Clonker - Status: `git -C ~/clonker-20000/app status; git -C ~/clonker-20000/app log -1 --oneline`
- Clonker - Platform: hostname; uptime; free -h; df -h /; vcgencmd measure_temp; vcgencmd get_throttled; systemctl --failed --no-pager
- Clonker - Dev Shell: `cd ~/clonker-20000/dev && source ../venv/bin/activate`
- Clonker - App Shell: `cd ~/clonker-20000/app && source ../venv/bin/activate`
- Clonker - Persistent Session: `tmux new-session -A -s clonker`

Use `deactivate` and `cd ~` to leave the interactive environment.

### Persistent application console

Prefer [tmux](LINUX_CUSTOMIZATION.md#persistent-console) for interactive
engineering. See the [appliance procedure](APPLIANCE.md) for the separate,
systemd installation qualified on direct USB with isolated peers. Never run both readers together.

1. In Termius tab A run **Clonker - Persistent Session** to create or attach
   to the named session. For a fresh shell inside tmux run
   `cd ~/clonker-20000/app && source ../venv/bin/activate` as needed.
   Keep the application console here.
2. Use tab B as an independent engineering shell for signals, resource
   measurements and `tmux ls`. Use Safari for the editor and Test Remote
   in CONFIG.
3. Press Ctrl+B, release, then D to detach. Log out, reconnect and run
   the same snippet to resume the console.

David verified intentional detach, SSH logout, reconnect and reattachment
with PID, run identity and listener preserved. A session normally survives
an abrupt SSH disconnect while attached, but that case was not tested.

## Optimized baseline archive (L12)

December 22: use Read Only Allocated Partitions in Win32 Disk Imager when the larger card retains original partition sizes. Image was 31,914,983,424 bytes. Verify Only failed twice at different sectors, then passed after restarting Imager. Raw SHA-256 matched on repeated reads: 1D5C84EE2897AD436071E1E575794CC8DC3006F8D8A448B3B862C8AD156402AF. First multithreaded archive failed CRC; single-thread Normal LZMA2 v2 passed. Archive Clonker20000_Optimized_Baseline_2026-12-22-v2.7z (542,602,881 bytes), companion .sha256 created. Use -mmt=1 for future compression on this Lenovo, test with 7z t -scrcSHA256 and compare decompressed data hash to raw hash. Cause of intermittent failures unknown. Physical restore of this particular archive not tested; retain earlier verified recovery point and separate private copies. Linux-native offline imaging and SSH backups remain future investigations.

## Physical application regression

From the repository root, run `python -m unittest -v engineering.probes.{qualify_097,qualify_098,qualify_099}` in Bash.
This drives the application with a pipe-backed GPIO request, a controlled
input clock, disposable configurations, fake OLED panels and local fake destinations. It
needs loopback sockets and no hardware. For the related Linux regression
run the following in Bash.

```sh
python -m unittest engineering.probes.{test_fingerprints,qualify_099,test_reports,qualify_098,qualify_097,test_diagnostics,test_controls,test_grouped,qualify_039,qualify_046,qualify_047,qualify_048,qualify_049,qualify_035,qualify_036,test_action_history,test_display,test_100,test_102}
```

See [physical input](ARCHITECTURE.md#physical-input-boundary) for lifecycle
and limits. The application defaults to `--input simulated`. Selecting
`--input physical` opens GPIO and OLED and can control configured equipment.

## Schrödinger’s Switches

[Standalone results and Custom Action exception](../engineering/investigations/094_GRIP.md#owner-closeout).
For isolated diagnostics, verify clean approved
app/main, direct USB wall power, battery board disconnected, application
and probes stopped. Start in Room 1, RUN, buttons released, knobs at rest.
No confirmation tokens or deadlines. Use the existing Termius snippet.

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m clonker.controls.monitor
```

**Monitor policy only.** Room 1 is assigned. Rooms 2 and 3 are unassigned.
This says nothing about household assignments. CONFIG and uncertain
selectors inhibit actions. No equipment commands, network or OLED.

Wait for Room 1, RUN and `Controls enabled`. Stop with Ctrl-C and expect
`Stopped.` and the shell prompt. For unexpected inhibition or loss, retain
the exact messages, retry reasons, reseed and admission status or exit.

The two earlier unwired Zero runs verified initial readings, shutdown
and reacquisition. Historical [GPIO laboratory](../engineering/investigations/088_GPIO_LAB.md)
and [Rhythm](../engineering/investigations/092_LIGHTER_TOUCH.md#owner-closeout)
procedures are retired from qualification. No repeat needed.

## Standalone OLED

### Unwired Zero qualification

David [passed 084-A](../engineering/investigations/084_OLED.md#084-a-owner-closeout)
on the installed PR #88 merge. Recorded command only. No repeat needed.
No prompts, deadlines, GPIO, network equipment or hardware access.

The tests render with installed Pillow, exercise timing and faults with a
fake device and supply a mock SMBus to luma's SH1106 driver. The installed
stack check requires Pillow 13.0.0, luma.core 2.6.0, luma.oled 3.16.0 and
smbus2 0.6.1. No I²C device is opened.

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m engineering.probes.test_display
```

All 22 tests passed in 2.527 seconds with final `OK`.

This checks software only. The portable subset runs from the repository
root with `python3.13 -m unittest engineering.probes.test_display`.

### Wired demonstration

[Physical OLED qualification passed](../engineering/investigations/084_OLED.md#084-b--physical-oled-pass).
Use only on the wired Zero with the application stopped.

Use the reviewed installed revision and owner account without sudo.

There are no prompts, tokens or response deadlines. The snippet starts
output immediately. Ctrl-C once is the only optional input. Stop for an
unexpected image, missing final choice, clipping, flicker, electrical
concern, retry or error. Record revision, stage and symptoms. Investigate
before repeating. Normal completion or Ctrl-C should blank the panel,
release the bus, print “Stopped.” and return to the shell. A blocked
kernel transfer may delay shutdown. Initialization, rendering, transfer
(including recovered retries) or cleanup faults fail strict qualification
with a nonzero exit. A manual interruption does not qualify the panel.

1. Expect CLONKER / READY!, Room / Den, VOL + replaced by Mute on,
   which persists for three seconds. Explicitly timed Ready then returns
   to Den after two seconds. Check orientation, margins and small headers.
2. Rapid choices may skip. Require Movie at rest, inverse Movie for
   three seconds on acceptance and Movie done for simulated local completion. Check CONFIG
   and RUN mode screens.
3. Expect Den with 2/5 accepted and 1 unsure / 2 skipped for about four
   seconds despite another selection. Music follows, then Queue full, then Music again.
4. DAVID SENT ME stays visible until idle off 15 seconds from the
   handshake. Expect Play on the first wake update about two seconds
   later. Compare actual visibility and timing with the shell cues.

Permanent Termius snippet **Clonker - OLED Demo**

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m clonker.display.demo --hardware
```

## Recipe publication

[Library and local checks](../recipes/README.md) · [Pages workflow](../.github/workflows/recipes-pages.yml)

Only the contents of the root recipes directory go into the Pages artifact.
Changes to that directory or the workflow on main trigger publication.
The application archive excludes the library.

After merge, the owner should open [Settings → Pages](https://github.com/djacobson/clonker-20000/settings/pages)
and select **Build and deployment → Source → GitHub Actions** if needed.
Actions must allow the GitHub-owned actions in the workflow. If the
github-pages environment restricts deployments, allow main. No custom domain,
publishing branch or personal token is required. If the initial run missed
setup, use **Actions → Publish Clonker Recipes → Run workflow → main**.

Check the successful deployment for the merged revision and open
https://djacobson.github.io/clonker-20000/. Verify both summaries, JSON previews
and downloads. Obtain owner approval before updating the appliance via
[routine application maintenance](APPLIANCE.md#routine-application-maintenance).
Verify Browse Recipes from the updated editor, import each example in a
disposable draft and reload without saving. Keep the household configuration private.
