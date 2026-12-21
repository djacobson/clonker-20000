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

Unchecked entries are planned or awaiting verification, not applied settings. Retain Cloud-init packages. Never commit credentials, wireless profiles or private network addresses here.
