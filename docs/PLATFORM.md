# Platform

**Status:** Chapter 4 platform and development workflow qualification completed December 22, 2026; simulated application acceptance completed. The owner completed [integrated GPIO and OLED qualification](../engineering/investigations/100_WAKES.md#owner-results) with simulated destinations.

- Controller: Raspberry Pi Zero 2 W Rev 1.0, passive heatsink, dedicated bench power.
- Operating system: Raspberry Pi OS Lite, Debian 13.8 (Trixie), 64-bit ARM (aarch64), kernel 6.18.65+rpt-rpi-v8.
- Application environment: distribution CPython 3.13.5 installed; OpenSSL 3.5.10 (Python ssl module, Dec 1 2026); virtual environment established in L13; application dependencies were pending at L13. `dpkg-query -W | wc -l` returned 635 package records (not a full package inventory).
- Preferred device access: SSH from Termius on iPad; successful boot and SSH reconnection after localization. Hostname and DHCP reservation configured by owner; local network details kept outside the repository.
- Time zone: America/Chicago; synchronized clock; locale changed to en_US.UTF-8; global WLAN regulatory domain US.

See the [official board specifications](https://www.raspberrypi.com/products/raspberry-pi-zero-2-w/).

## Header interfaces

The Zero exposes BCM offsets on `/dev/gpiochip0` (pinctrl-bcm2835).
The isolated project venv includes libgpiod v2 (Linux Python binding `gpiod==2.6.0` in [requirements](../requirements.txt)) and the I²C display stack.
Header I²C1 is provisionally set to 300 kHz on BCM2 SDA1 and BCM3 SCL1 via /dev/i2c-1.
[Owner qualification](../engineering/investigations/081_NERVES.md#owner-closeout)
verified grouped input acquisition and release without sudo. Subsequent [bench checks](HARDWARE.md#clonker-20000) and grouped rotary acquisition passed owner review. See the [standalone OLED pass](../engineering/investigations/084_OLED.md#084-b--physical-oled-pass) and [control qualification and exception](../engineering/investigations/094_GRIP.md#owner-closeout).

### OLED bus and rollback

On direct USB wall power with DFRobot disconnected, David approved retaining
`dtparam=i2c_arm=on,i2c_arm_baudrate=300000` in `/boot/firmware/config.txt`
for the existing SH1106. This affects all of I²C1. See the
[operational evidence and limits](../engineering/investigations/104_STRIDE.md).
Keep offline boot recovery available.

For owner-directed rollback to 100 kHz, stop the application and other
bus users first. Inspect the original backup against the current file.

```bash
f=/boot/firmware/config.txt
sudo diff -u "$f.before300" "$f"
```

Proceed with the copy **only** for exactly one replacement (diff exit 1),
from `dtparam=i2c_arm=on` to the line above. On errors or other differences
stop and reconcile manually, preserving unrelated edits. In that case
reverse only the baudrate edit, verify the resulting configuration including
overrides and reboot separately. Never overwrite later changes.

```bash
sudo cp "$f.before300" "$f" && sudo cmp "$f.before300" "$f" && sudo reboot
```

Reconnect and require 100000 from the following check. Verify released
devices and normal display at next authorized startup. If SSH fails, use
local console or, after safe shutdown, inspect and repair the boot partition
offline with the same precautions.

```bash
od -An -tu4 --endian=big /sys/bus/i2c/devices/i2c-1/of_node/clock-frequency
```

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

Onboard audio, camera/display autodetection and VC4 graphics are configured; audit actual services and dependencies before changing anything. Retain recovery access. No bare-heatsink comparison, sustained workload, complete package manifest, battery runtime or long-duration OLED qualification yet. Offline recovery demonstrated on new media; see the service audit below. The installed OLED is SH1106; see [hardware reference](HARDWARE.md).

## Initial boot timing (December 20, 2026)

- Kernel 4.992 s; userspace 23.474 s; systemd total 28.467 s (rounded reported values, firmware excluded).
- Multi-user target reached 19.559 s into userspace.
- Reported critical chain includes: filesystem check 1.224 s; cloud-init-main 3.962 s, cloud-init-local 0.861 s, cloud-init-network 0.335 s; D-Bus 0.335 s; NetworkManager 5.643 s; SSH 0.316 s. Cloud-init stages total 5.158 s of activation time.
- Other long activations reported by `systemd-analyze blame`: apt-daily 3.376 s, apt-daily-upgrade 3.374 s, NetworkManager-wait-online 3.310 s, rpi-resize-swap-file 2.431 s, root device 1.971 s, e2scrub_reap 1.182 s, man-db 1.177 s. Not all are on the critical chain or necessarily part of initial boot.
- L5/L6 review candidates: cloud-init provisioning and persistent Wi-Fi/SSH settings, network-online dependencies, maintenance timer scheduling, swap sizing and unused Bluetooth. Preserve filesystem checks, security maintenance, networking and recovery. See first Cloud-init trial below. Activation durations alone do not establish recoverable boot-time savings; see the service audit for subsequent decisions.

## Current storage and first optimization trial (December 20, 2026)

- Restored the original 32 GB raw image (31,914,983,424 bytes) to a 64 GB SanDisk High Endurance card; Win32 Disk Imager write and Verify Only succeeded, then Linux boot and SSH verified. Original card retained; new card has 59.5 GiB physical capacity, 512 MiB boot partition and 29.2 GiB root partition (not expanded).
- Owner created /etc/cloud/cloud-init.disabled and rebooted; Cloud-init confirmed disabled by marker file, hostname/Wi-Fi/SSH retained, zero failed systemd units.

| Same 64 GB card | Cloud-init enabled | Cloud-init disabled |
|---|---:|---:|
| Kernel | 4.986 s | 4.994 s |
| Userspace | 23.573 s | 15.554 s |
| Total | 28.559 s | 20.548 s |
| Multi-user target (userspace) | 19.611 s | 15.548 s |

First before/after observations, not an isolated repeatability or rollback test. Total improvement 8.011 s (28.1%); multi-user improvement 4.063 s. Other scheduled activity may explain part of total difference. New reported critical chain includes basic target 8.801 s, D-Bus 0.326 s, NetworkManager 5.909 s and SSH 0.436 s. Owner accepted the disabled state and deferred rollback and controlled comparison; see [customizations](LINUX_CUSTOMIZATION.md).

## Service audit and post-reboot verification (December 20, 2026)

- Originally 13 running service units during SSH login. Retain networking, SSH, Avahi, cron, local console, logging, time synchronization and core service/device management. Bluetooth service disabled; after reboot it remains disabled/inactive and the radio is soft-blocked. The user-session `/usr/bin/mpris-proxy` still runs; review separately if useful. No measured radio power savings yet.
- Retain enabled service definitions, including NetworkManager-wait-online (no reverse dependencies shown in the loaded-unit snapshot), udisks2 (inactive), and the EEPROM updater (detects unsupported hardware and exits successfully). Cloud-init definitions remain enabled but bypassed by the marker file.
- Disable apt-daily, apt-daily-upgrade and man-db timers; retain the other six timers (dpkg-db-backup, logrotate, fstrim, tmpfiles-clean, rpi-zram-writeback, e2scrub_all) and cron. Unattended-upgrades was not installed; use the [manual maintenance policy](DEVELOPMENT.md#linux-maintenance). SD advertises discard support; retain defaults for swap and filesystem maintenance.
- Listener snapshot: SSH TCP 22 and Avahi UDP 5353 plus dynamic UDP ports on IPv4/IPv6. Retain both and the 17 listed local systemd sockets; not an external security scan.
- After 4.5 hours of uptime with one SSH user: 415 MiB RAM, 145 MiB used, 269 MiB available; zero swap use, load 0.03/0.01/0.00, CPU idle 100% (rounded short vmstat sample), journal usage 1.7 MiB. Largest RSS process NetworkManager (~19 MiB); no compelling resource reduction candidate.
- Reboot with Cloud-init marker, Bluetooth and three timers disabled: kernel 5.015 s, userspace 15.669 s, reported total 20.685 s; multi-user target 15.666 s into userspace. Wi-Fi/SSH reconnection, zero failed units, six remaining timers, Cloud-init disabled by marker and Bluetooth disabled/inactive with soft block confirmed. RAM 142 MiB used, 272 MiB available; zero swap used.
- Total startup remains ~28% faster than the 28.559 s pre-optimization observation; the 20.685 s result is 0.137 s slower than the first Cloud-init-disabled boot. No incremental speedup attributable to Bluetooth/timer changes demonstrated. Cloud-init rollback and controlled comparison were deferred by owner; See L7 resource baseline below.

## Current measured resource baseline (L7, December 20, 2026)

64 GB Endurance development card, dedicated bench power, no application, one SSH user, about five minutes after the L5 verification reboot.

| Measurement | Initial L3 | Current L7 |
|---|---|---|
| CPU | 4 Cortex-A53, 600–1000 MHz | All four online; same range; ~800 MHz sampled |
| Load average (1 minute) | 0.10 | 0.00 (5/15 minute: 0.05/0.03) |
| RAM (visible / used / available) | 415 / 137 / 277 MiB | 415 / 138 / 276 MiB |
| Swap | ~415 MiB zram, unused | 414 MiB usable zram, zstd, zero swap used |
| Root filesystem | 2.3 GiB used, 26 GiB available | Same rounded values, 9% used |
| CPU temperature | 35.4°C | 34.3°C |
| Throttling/undervoltage | 0x0 | 0x0 |
| Wi-Fi | 2.4 GHz, -51 dBm, power save on | 2.4 GHz (2457 MHz), -39 dBm, power save on |
| Boot time (systemd total) | 28.467 s on original card | 20.685 s on restored card (same boot as L5 verification) |
| Failed system units | — | 0 |

Wi-Fi/SSH operational. Reported link rates 6.5 Mbps receive and 72.2 Mbps transmit are snapshots, not throughput measurements. No material change in idle memory; temperature and signal differences are not controlled comparisons. No measured battery consumption or application performance yet. Retain current configuration for L8/L9 and subsequent testing.

## Python runtime qualification (L8, December 20, 2026)

- Distribution CPython 3.13.5, 64-bit, conventional GIL build; main-thread stack soft limit 8 MiB (hard unlimited), address-space limits unlimited, recursion limit 1000, default thread stack setting, GC enabled with thresholds (2000, 10, 10). Retain defaults; no CircuitPython-specific workarounds selected.
- Cumulative standard-library import experiment: initial 8.21 MiB RSS / 6.45 MiB PSS; socket, ssl, JSON, HTTP, threading, queue, asyncio, logging and HTTP server plus default TLS context reached 25.92 MiB RSS / 20.51 MiB PSS. These are one-process snapshots, not individual independent module costs or application memory usage.
- Five repeated 16 MiB bytearray allocations succeeded; traced allocations returned to 0.00 MiB (rounded) each time. PSS initially 8.29 MiB, then plateaued at 24.73 MiB after the second allocation even after deletion/GC. Independent three-cycle repeat: glibc malloc_trim(0) returned 1 and PSS fell from 25.23 to 9.13 MiB (initial 8.84 MiB), demonstrating reclaimable allocator retention.
- Shared default SSL context and 100 sequential SSLObject/MemoryBIO creation/deletion cycles succeeded: initial PSS 10.31 MiB, context 13.04 MiB, sampled cycles 1/25/50/75/100 all 13.76 MiB with 0.12 MiB traced allocations; after context deletion/GC 13.82 MiB. No cumulative growth observed at sampled points. No handshakes, sockets, network traffic or concurrent TLS sessions exercised.
- Keep default allocator, GC, stack, swap and runtime settings; manual trimming and tracemalloc are diagnostic tools, not production requirements. No permanent OS changes in L8; actual workload, leaks, fragmentation under varied load and network behavior remain unqualified.

## Networking and socket qualification (L9, December 20, 2026)

- SSH shell limits: open files 1024 soft / 524288 hard, user processes 728, stack 8 MiB soft, locked memory 8 MiB. TCP listen backlog cap 4096; ephemeral ports 32768–60999; TCP receive/send autotuning maxima 3224640 bytes each. Keepalive defaults 7200 s idle, 75 s interval, 9 probes (when enabled on a socket). No resource pressure observed; retain defaults and prefer explicit application deadlines and per-socket settings. Future service limits may differ from the SSH shell.
- Local Python tests, sequential except the simultaneous socket allocation test:

| Test | Result | Mean cycle time | File-descriptor count |
|---|---|---:|---|
| Allocate 64 TCP + 64 UDP sockets | 3 cycles passed | — | 4 → 132 → 4 each cycle |
| Non-blocking TCP loopback echo | 100 passed | 0.772 ms | 4 → 4 |
| Non-blocking UDP loopback echo | 100 passed | 0.280 ms | 4 → 4 |
| Non-blocking TLS handshake, echo and shutdown over loopback TCP | 100 passed | 65.600 ms | 4 → 4 |

- Socket allocation PSS 7.72 MiB initially, 8.20 MiB after the third release. TLS with reused client/server contexts and a temporary locally trusted self-signed certificate negotiated TLS 1.3 / TLS_AES_256_GCM_SHA384; PSS 11.55 MiB initial, 13.56 MiB after context creation, and 14.47 MiB at every sampled release (25/50/75/100) and after socket closure. Final context deletion did not establish that all context references were gone.
- TLS TCP connection setup used socket timeouts before switching to non-blocking TLS. Times include the entire local cycle, not just handshake or remote latency. Both endpoints ran on the Pi. No descriptor leaks or cumulative sampled memory growth observed in these bounded experiments; process PSS excludes kernel socket memory. No remote TLS/WSS, negative certificate validation, simultaneous active TLS connections, Wi-Fi load or long-duration application test yet. No permanent settings changed. This qualifies local mechanisms, not resolution of the original remote's networking failures.

## L10 — Startup, shutdown and recovery (December 20, 2026)

- Baseline: vendor journal policy is `Storage=volatile`; journal files reside in `/run/log/journal`, with no persistent journal files. Only the current boot appears in journal history. The successful journal-flush service does not override this policy. Retain existing policy; application diagnostics and durable failure records remain separate design concerns.
- Orderly software reboot: new boot ID, 20.633 s kernel + userspace startup, Wi-Fi and SSH recovered, zero failed units and `throttled=0x0`.
- Orderly shutdown followed by USB power removal/reconnection: new boot ID, 20.732 s startup, Wi-Fi and SSH recovered, zero failed units, root mounted ext4 `rw,noatime`, temperature 34.9 °C and no reported throttling.
- Controlled 60 s Wi-Fi radio interruption: transient systemd restore timer verified active before radio disable; restore service succeeded, WLAN reassociated, SSH recovered, boot ID unchanged and zero failed units. This was a local radio interruption, not an access-point outage or an application reconnect test.
- Final health: system running, zero failed units, load 0.00/0.00/0.00; 415 MiB RAM total, 140 MiB used, 274 MiB available; 414 MiB usable zram swap, unused; root 2.3 GiB used, approximately 26 GiB available (9%); temperature 34.3 °C; `throttled=0x0`; Bluetooth and Cloud-init disabled; six retained maintenance timers; volatile journal 1.7 MiB.
- Four measured optimized boot times: 20.548, 20.685, 20.633 and 20.732 s (range 0.184 s), approximately 27–28% shorter than the same-card pre-optimization measurement of 28.559 s. These are kernel + userspace measurements, not wall-clock cold-start timing or an isolated causal comparison.

**Result:** L10 passed; Chapter 3 standalone baseline accepted, with the previously noted deferrals. No permanent settings changed during L10. Abrupt power-loss, DFRobot battery transitions, remote LG WSS and application-level recovery remain unqualified.

## Unexpected power loss

The [original remote’s charging transition](HARDWARE.md) makes abrupt power loss a platform risk even if normal shutdown works. The Zero 2 W transition tests are recorded in L11 below. Application-level mechanisms remain unimplemented.

- **Durable atomic configuration saves and backup recovery.** Test interruption during each save stage. Check that startup can recover a complete, valid configuration and that acknowledged changes survive restart. Include a damaged primary and a missing or invalid backup.
- **RAM-based diagnostics and fewer routine storage writes.** Identify frequent writes and measure how much diagnostic evidence would disappear on power loss. Decide what must survive for troubleshooting.
- **Raspberry Pi read-only or overlay filesystems.** Assess protection of the base system, how configuration and backups would persist, and how maintenance and updates would work. Verify which changes survive reboot.

## L11 — Power and persistence qualification

DFR0969 battery pack tested on expendable microSD, bare Zero 2 W with terminal HAT. NORMAL meter-only load cut off after 15–20 s; Pico test load ~41–43 mA stayed on for minutes. Zero battery boot succeeded (5.120 V, 132 mA); charger insertion survived in NORMAL and HOLD (output ~4.75 V). Charger removal rebooted Pi and meter in all three NORMAL trials and one HOLD trial; SSH recovered, no failed units or postboot throttling, no matching filesystem I/O errors in inspected logs. No scope measurement; interruption duration and long-term storage integrity unknown. HOLD does not prevent transition reboot. Halted Pi in HOLD drew ~47 mA / 0.241 W; pack remained on in NORMAL after shutdown even without meter for 60 s. Physical power disconnect needed; no native wake-on-LAN after poweroff. NORMAL provisional for 20000, HOLD retained for original remote. Battery runtime and battery-side HOLD overhead unqualified.

Retain writable ext4, ordered data, barriers, five-second journal commit, default dirty-page settings, volatile journal and RAM-backed temporary directories. Root errors=remount-ro applied and verified (PR #8; 20.708 s boot, zero failed units). No overlay or periodic global sync.

Read-only boot investigation: NetworkManager activation 6.113 s, including ~4.781 s log gap near settings/Netplan generation (cause not proven); actual network startup complete ~23.7 s after kernel start vs systemd total ~20.7 s. WPA association/handshake fast; DHCP ~2.2 s. No changes. Deferred L6 candidate: on spare media compare reversible NetworkManager disablement with systemd-networkd + wpa_supplicant, preserving DHCP reservation, Wi-Fi power policy, SSH and reconnect behavior; benchmark actual network readiness and adapter compatibility. Keep vendor packages and rollback path.

L12 optimized archive verified by CRC and original image SHA-256; see DEVELOPMENT.md. L13 final idle snapshot after 6h37m: 276 MiB available RAM, 12 MiB swap used, root 9%, 35.4°C, throttled=0x0, zero failed units. No application workload qualified.

## Configuration storage

[storage.read_validated](../clonker/system/storage.py) tries the primary,
then adjacent `.bak` and `.bak.old` files in order. Reads are bounded.
An I/O error, size mismatch or caller validation failure (ValueError)
logs the path and error type and permits fallback. Exhaustion raises
RuntimeError. Loading leaves all candidates untouched.

During a save, strict reads refuse ambiguous I/O and length changes.
Use a private directory with the application as sole writer. The previous
validated active bytes replace `.bak` before the new primary. Keep
`.bak.old` untouched. For each destination `storage.replace_bytes` uses
an exclusive local 0600 temporary, writes, flushes, fsyncs and closes it,
then checks bounded readback against the bytes and caller validation.
Atomic replacement and parent directory fsync complete each install.
Ignore crash leftovers. Inspect uncertain outcomes before restart.
[Cloud process interruption tests](../engineering/investigations/047_CONFIGURATION_PERSISTENCE.md)
do not qualify media flush behavior or physical power loss.

## Administrative access

Use the project virtual environment and `python -m pip install -r requirements.txt`.
The pins include aiohttp for inbound HTTP. Verify Python, available space,
package currency and the actual LAN configuration before approved installation.
No LAN settings means no listener. Example for an assigned private address
and an already resolvable local hostname (omit the hostname option for IP only)

```sh
python -m clonker.main --config /absolute/path/to/private.json --mode config \
  --admin-address 192.168.1.40 --admin-subnet 192.168.1.0/24 \
  --admin-hostname clonker.local
```

Use `http://192.168.1.40:9090/` or `http://clonker.local:9090/` after
`Actual mode=config admin=available`. The hostname only permits a Host
header. It creates no DNS entry. Use the narrow household IPv4 subnet.
Only RFC1918 or engineering loopback addresses are supported. There is
no wildcard fallback or IPv6 socket. Keep these options outside v5.
In simulation return to RUN with SIGUSR2 and re-enter with SIGUSR1.
With `--input physical`, omit `--mode` and use the switch.

**Anyone on the permitted LAN can read keys and change configuration.**
HTTP has no authentication, encryption or tamper protection. Use only on
an isolated trusted LAN, never with guests, untrusted clients, public
access or router forwarding. Verify ingress restrictions before use.
Keep exports private, review imported endpoints and return to RUN promptly.
The storage indicator checks parent directory permissions and mount flags.
A future write, sync or activation can still fail. Inspect the controller
after uncertain or inactive results before restarting or saving again.

### Diagnostic downloads

During a trusted CONFIG visit, open **Diagnostics** on the editor page.
The same LAN exposure applies to reports. Keep downloads private.
Use one download at a time and return to RUN promptly. Check Downloads
for clonker-capture.txt, clonker-latest.txt or clonker-1.txt through
clonker-3.txt. The editor shows request errors beside the buttons.

* **Capture and download** takes a fresh snapshot without saving edits,
  restarting, replacing the graph or opening device connections.
* **Latest incident** downloads the first fault in the latest burst from
  RAM, falling back to the newest retained file after restart. Inspect
  `persistence` and `suppressed`. If pending, download again after the
  follow-up window. Save a local copy promptly if failed or rate-limited.
* **Retained 1–3** read the private archive newest first. Slot 1 can match
  Latest. The numbers change as incidents rotate. Identify a report by
  boot, run, capture time and sequence.

An empty slot returns 404. If busy or unavailable, check the current
visit and retry after the active download. Storage errors can leave the
RAM report available. Capture again for recovery events outside the
[one-second follow-up](ARCHITECTURE.md#diagnostic-capture-and-retention).
The UTC clock may need synchronization. Use monotonic times within a boot.
The Linux section is sampled later. Delivery evidence cannot verify
equipment state. No PIN or physical gesture is required.
