# Platform

**Status:** Initial physical Linux baseline established (L1–L3, December 19, 2026); optimization, recovery and application qualification pending.

- Controller: Raspberry Pi Zero 2 W Rev 1.0, passive heatsink, dedicated bench power.
- Operating system: Raspberry Pi OS Lite, Debian 13.8 (Trixie), 64-bit ARM (aarch64), kernel 6.18.65+rpt-rpi-v8.
- Application environment: distribution CPython 3.13.5 installed; application dependencies and virtual environment not yet established.
- Preferred device access: SSH from Termius on iPad; successful boot and SSH reconnection after localization. Hostname and DHCP reservation configured by owner; local network details kept outside the repository.
- Time zone: America/Chicago; synchronized clock; locale changed to en_US.UTF-8; global WLAN regulatory domain US.

See the [official board specifications](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/).

## Initial measured resource baseline

Owner-provided terminal output, with no Clonker application running and before service optimization. Values are snapshots, not load tests.

| Measurement | Result |
|---|---|
| CPU | Four Cortex-A53 cores, 600–1000 MHz; ondemand governor |
| Load average (1 minute) | 0.10 |
| RAM | 415 MiB visible, 137 MiB used, 277 MiB available (rounded) |
| Firmware memory split | 448 MiB ARM / 64 MiB GPU |
| Swap | ~415 MiB zram, zstd, no swapped data observed |
| Root filesystem | ~29 GiB partition, 2.3 GiB used, ~26 GiB available |
| CPU temperature | 35.4°C with heatsink |
| Throttling/undervoltage | 0x0 at sample |
| Wi-Fi | 2.4 GHz, -51 dBm; power saving enabled |
| SSH shell limits | Stack 8 MiB; open files 1024; max user processes 728 |
| System sleep states | None advertised by /sys/power/state |
| CPU idle driver | None reported; does not establish absence of hardware idle behavior |

Onboard audio, camera/display autodetection and VC4 graphics are configured; audit actual services and dependencies before changing anything. Retain recovery access. No bare-heatsink comparison, sustained workload, boot timing, complete package/OpenSSL inventory, battery runtime or GPIO test yet. Service optimization and backup/recovery remain pending. The installed OLED is SH1106; see [hardware reference](HARDWARE.md).

## Unexpected power loss

The [original remote’s charging transition](HARDWARE.md) makes abrupt power loss a platform risk even if normal shutdown works. The Zero 2 W has yet to undergo this test. Evaluate the following options during platform development. No mechanism has been selected or implemented.

- **Durable atomic configuration saves and backup recovery.** Test interruption during each save stage. Check that startup can recover a complete, valid configuration and that acknowledged changes survive restart. Include a damaged primary and a missing or invalid backup.
- **RAM-based diagnostics and fewer routine storage writes.** Identify frequent writes and measure how much diagnostic evidence would disappear on power loss. Decide what must survive for troubleshooting.
- **Raspberry Pi read-only or overlay filesystems.** Assess protection of the base system, how configuration and backups would persist, and how maintenance and updates would work. Verify which changes survive reboot.
