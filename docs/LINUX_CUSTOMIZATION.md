# Linux Customization Checklist

Reproduce the Clonker 20000 configuration from a fresh Raspberry Pi OS Lite image. Keep this list current as changes are verified; see [PLATFORM.md](PLATFORM.md) for measurements and [DEVELOPMENT.md](DEVELOPMENT.md) for procedures.

## Base and initial configuration

- [x] Flash Raspberry Pi OS Lite (64-bit ARM; initial baseline Debian 13.8/Trixie).
- [x] Set hostname to `clonker-pizero`.
- [x] Create local user `clonker` with privately managed credentials.
- [x] Configure home Wi-Fi (SSID and password stored privately); use DHCP.
- [x] Set WLAN country to US.
- [x] Enable SSH and verify remote login.
- [x] Set time zone to `America/Chicago`.
- [x] Set locale to `en_US.UTF-8`.
- [x] Set console keyboard layout to US English (owner confirmed).

## External network setup

- [x] Reserve the Pi's DHCP address in the router (address kept privately).

## OS optimization

- [x] Disable Cloud-init using `sudo touch /etc/cloud/cloud-init.disabled` and reboot (owner accepted; Wi-Fi/SSH and no failed units confirmed after reboot).
- Restore Cloud-init if needed with `sudo rm /etc/cloud/cloud-init.disabled` and reboot (rollback test deferred by owner).

- [x] Disable Bluetooth service: `sudo systemctl disable --now bluetooth.service` (verified disabled/inactive; radio soft-blocked; reboot verified). Restore with `sudo systemctl enable --now bluetooth.service` and, if needed, `sudo rfkill unblock bluetooth`.

- [x] Disable scheduled APT maintenance and manual-page indexing: `sudo systemctl disable --now apt-daily.timer apt-daily-upgrade.timer man-db.timer` (all three verified disabled; six remaining timers after reboot). Restore with the same unit names and `sudo systemctl enable --now`.
- [x] Retain other maintenance timers and cron; follow the [manual maintenance policy](DEVELOPMENT.md#linux-maintenance).

## Storage and persistence (L11)

- [x] Retain writable ext4 root filesystem with journaling and `noatime`; retain the FAT boot partition and existing filesystem check order.
- [x] Back up `/etc/fstab` with `sudo cp -a /etc/fstab /etc/fstab.pre-l11`. Edit only the root mount options from `defaults,noatime` to `defaults,noatime,errors=remount-ro`.
- [x] Validate with `sudo findmnt --verify --verbose`, reboot, and confirm `findmnt -no SOURCE,FSTYPE,OPTIONS /` and `grep '^errors=' /proc/fs/ext4/mmcblk0p2/options` report `errors=remount-ro`. Verified December 22, 2026: 20.708 s boot, zero failed units, `throttled=0x0`, SSH operational.
- Rollback if needed: `sudo cp -a /etc/fstab.pre-l11 /etc/fstab`, validate, then reboot. Rollback not tested.
- [x] Retain existing volatile system journal, RAM-backed `/tmp` and `/run`, zram swap, default Linux write-back settings, ext4 ordered data mode, barriers and five-second journal commit interval. No periodic system-wide sync or read-only overlay added.

Application-level durable writes are planned for `clonker/system/storage.py`; implementation and extended power-loss write-integrity testing are deferred. The error policy limits further writes after detected filesystem errors; it does not guarantee power-loss durability.

Unchecked entries are planned or awaiting verification, not applied settings. Retain Cloud-init packages. Never commit credentials, wireless profiles or private network addresses here.

## Development environment (L13)

- [x] Install Git and Python virtual environment support; create the user-owned installation layout. Run as `clonker` (use sudo only for APT):

```sh
sudo apt update
sudo apt install git python3-venv
mkdir -p ~/clonker-20000/{app,dev,runtime,bin}
python3 -m venv ~/clonker-20000/venv
```

- [x] Configure a dedicated read-only GitHub deploy key. The following is a reconstruction example; the key filename is illustrative. Do not overwrite an existing key.

```sh
mkdir -p ~/.ssh
chmod 700 ~/.ssh
ssh-keygen -t ed25519 -f ~/.ssh/clonker20000_deploy
cat ~/.ssh/clonker20000_deploy.pub
```

Add only the public key in the repository's Settings > Deploy keys, leaving write access unchecked. Add the following entry to `~/.ssh/config`, preserving existing entries and adjusting the key filename if needed:

```sshconfig
Host github-clonker20000
    HostName github.com
    User git
    IdentityFile ~/.ssh/clonker20000_deploy
    IdentitiesOnly yes
```

```sh
chmod 600 ~/.ssh/config
ssh -T github-clonker20000
git clone git@github-clonker20000:djacobson/clonker-20000.git ~/clonker-20000/app
```

Verify GitHub's host fingerprint before accepting it. Successful GitHub SSH authentication reports that shell access is unavailable (a nonzero exit status is normal). Clone only into an empty or absent app directory.

- [x] Install the local guarded deployment script at `~/clonker-20000/bin/deploy.sh`. Its tested behavior is documented in [DEVELOPMENT.md](DEVELOPMENT.md#pi-development-and-deployment-l13). Restore the actual script from a trusted backup; its canonical source has not yet been committed to Git.

```sh
chmod +x ~/clonker-20000/bin/deploy.sh
~/clonker-20000/bin/deploy.sh
git -C ~/clonker-20000/app status
~/clonker-20000/venv/bin/python --version
~/clonker-20000/venv/bin/python -m pip --version
```

- [x] Verify clean main checkout and Python 3.13.5 venv execution on the qualified baseline.
- [x] Configure Working Copy SSH Command to isolated dev/ and the initial five Termius snippets; see [DEVELOPMENT.md](DEVELOPMENT.md#pi-development-and-deployment-l13).

These commands reconstruct the established layout and access model; the complete sequence has not been rerun on a fresh image. At L13 no systemd application service or application dependencies were installed. Keep private SSH material and network addresses outside Git. No further OS optimization applied.

## Persistent console

- [x] Installed December 28, 2026 on ARM64. Observed tmux 3.5a, Debian package 3.5a-3.
- [x] Added the Termius [Clonker - Persistent Session snippet](DEVELOPMENT.md#persistent-application-console) and verified detach and reattachment.

```sh
sudo apt install -y tmux
tmux -V
```
