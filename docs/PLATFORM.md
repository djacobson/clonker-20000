# Platform

**Status:** Initial physical Linux baseline established (L1–L3, December 19, 2026); offline recovery demonstrated; optimization in progress and application qualification pending.

- Controller: Raspberry Pi Zero 2 W Rev 1.0, passive heatsink, dedicated bench power.
- Operating system: Raspberry Pi OS Lite, Debian 13.8 (Trixie), 64-bit ARM (aarch64), kernel 6.18.65+rpt-rpi-v8.
- Application environment: distribution CPython 3.13.5 installed; OpenSSL 3.5.10 (Python ssl module, Dec 1 2026); application dependencies and virtual environment not yet established. `dpkg-query -W | wc -l` returned 635 package records (not a full package inventory).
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

Onboard audio, camera/display autodetection and VC4 graphics are configured; audit actual services and dependencies before changing anything. Retain recovery access. No bare-heatsink comparison, sustained workload, complete package manifest, battery runtime or GPIO test yet. Service optimization in progress; offline recovery demonstrated on new media. The installed OLED is SH1106; see [hardware reference](HARDWARE.md).

## Initial boot timing (December 20, 2026)

- Kernel 4.992 s; userspace 23.474 s; systemd total 28.467 s (rounded reported values, firmware excluded).
- Multi-user target reached 19.559 s into userspace.
- Reported critical chain includes: filesystem check 1.224 s; cloud-init-main 3.962 s, cloud-init-local 0.861 s, cloud-init-network 0.335 s; D-Bus 0.335 s; NetworkManager 5.643 s; SSH 0.316 s. Cloud-init stages total 5.158 s of activation time.
- Other long activations reported by `systemd-analyze blame`: apt-daily 3.376 s, apt-daily-upgrade 3.374 s, NetworkManager-wait-online 3.310 s, rpi-resize-swap-file 2.431 s, root device 1.971 s, e2scrub_reap 1.182 s, man-db 1.177 s. Not all are on the critical chain or necessarily part of initial boot.
- L5/L6 review candidates: cloud-init provisioning and persistent Wi-Fi/SSH settings, network-online dependencies, maintenance timer scheduling, swap sizing and unused Bluetooth. Preserve filesystem checks, security maintenance, networking and recovery. See first Cloud-init trial below. Other changes remain unselected; activation durations alone do not establish recoverable boot-time savings.

## Current storage and first optimization trial (December 20, 2026)

- Restored the original 32 GB raw image (31,914,983,424 bytes) to a 64 GB SanDisk High Endurance card; Win32 Disk Imager write and Verify Only succeeded, then Linux boot and SSH verified. Original card retained; new card has 59.5 GiB physical capacity, 512 MiB boot partition and 29.2 GiB root partition (not expanded).
- Owner created /etc/cloud/cloud-init.disabled and rebooted; Cloud-init confirmed disabled by marker file, hostname/Wi-Fi/SSH retained, zero failed systemd units.

| Same 64 GB card | Cloud-init enabled | Cloud-init disabled |
|---|---:|---:|
| Kernel | 4.986 s | 4.994 s |
| Userspace | 23.573 s | 15.554 s |
| Total | 28.559 s | 20.548 s |
| Multi-user target (userspace) | 19.611 s | 15.548 s |

Single observations, not a repeatability or rollback test. Total improvement 8.011 s (28.1%); multi-user improvement 4.063 s. Other scheduled activity may explain part of total difference. New reported critical chain includes basic target 8.801 s, D-Bus 0.326 s, NetworkManager 5.909 s and SSH 0.436 s. Re-enable/reboot and repeat measurements before finalizing; see [customizations](LINUX_CUSTOMIZATION.md).

## Unexpected power loss

The [original remote’s charging transition](HARDWARE.md) makes abrupt power loss a platform risk even if normal shutdown works. The Zero 2 W has yet to undergo this test. Evaluate the following options during platform development. No mechanism has been selected or implemented.

- **Durable atomic configuration saves and backup recovery.** Test interruption during each save stage. Check that startup can recover a complete, valid configuration and that acknowledged changes survive restart. Include a damaged primary and a missing or invalid backup.
- **RAM-based diagnostics and fewer routine storage writes.** Identify frequent writes and measure how much diagnostic evidence would disappear on power loss. Decide what must survive for troubleshooting.
- **Raspberry Pi read-only or overlay filesystems.** Assess protection of the base system, how configuration and backups would persist, and how maintenance and updates would work. Verify which changes survive reboot.
