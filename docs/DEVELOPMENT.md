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

No Linux deployment or test commands have yet been established. Add verified setup and test instructions here when available.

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
