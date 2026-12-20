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
- [ ] Confirm console keyboard layout is US English (not yet independently verified).

## External network setup

- [x] Reserve the Pi's DHCP address in the router (address kept privately).

## OS optimization

- [ ] Trial disabling Cloud-init using `sudo touch /etc/cloud/cloud-init.disabled` and reboot; confirm persistent networking first.
- [ ] Verify Cloud-init rollback using `sudo rm /etc/cloud/cloud-init.disabled` and reboot.

Unchecked entries are planned or awaiting verification, not applied settings. Retain Cloud-init packages. Never commit credentials, wireless profiles or private network addresses here.
