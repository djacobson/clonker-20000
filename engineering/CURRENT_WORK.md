# Current Work

**Denon adapter review**

[Assignment 024](assignments/024_TCP_ENGINEERING_CLOSEOUT.md) closes current TCP engineering. The owner qualified both readiness modes on the Pi with simulated peers and actual Denon receivers at [023 closeout](investigations/023_PI_QUALIFICATION_DENON_ASYNCIO.md#owner-qualification-on-314dd27). Use nonblocking Session with EVENT by default in the future Linux application. Retain selectable POLL.

**[025 ordinary HTTP](assignments/025_ORDINARY_HTTP.md) passed cloud and Raspberry Pi Zero 2 W loopback qualification.**

- Direct async httpcore 1.0.9 with one owner per endpoint, one-shot or sequential reuse. See [API and limits](../docs/NETWORKING_API.md#ordinary-asynchronous-http). Preserve [019 association limits](investigations/019_HTTP_CONNECTION_OWNERSHIP.md) and [020 retirement obligations](investigations/020_APPLICATION_EXECUTION_ARCHITECTURE.md). Never replace a fenced owner or replay uncertain actions.
- [026 closed December 26, 2026](investigations/026_PI_HTTP.md#owner-qualification). The intermittent cloud TCP cancellation assertion did not recur on the Pi. Its cause remains unproven.

## Owner-approved sequence

1. [029 Roku knowledge transfer](investigations/029_ROKU_TRANSFER.md) complete (#35).
2. [028 physical read-only HTTP](investigations/028_ROKU_HTTP.md#owner-qualification) complete, 102/102 GETs. Keep one-second retention. No shared HTTP changes or pipelining indicated.
3. [030 controlled Roku POST](investigations/030_ROKU_POST.md#owner-qualification--december-26-2026) closed December 26. Owner reported 33/33 POSTs, 135/135 combined. Only Sunroom covered all stages.
4. **[031 Denon comparison and DE-003](investigations/031_DENON.md) ready for review.** Linux previously always paced. Default now unpaced, historical pacing opt-in. Earlier Pi evidence covers paced operation. Physical rotary comparison deferred.
5. Port the Dumb Queue and core action dispatcher. Bring these forward for realistic adapter development and testing with synthetic control events before GPIO.
6. Complete and integrate the Roku adapter.
7. Engineer TLS / WS / WSS transports.
8. Transfer LG adapter knowledge and implement the adapter.
9. Integrate physical controls and qualify the full application.

## Follow-up

- Revisit burst CPU and timer delays with GPIO, OLED, dispatcher and mixed traffic. Defer SparkFun until representative load. Revisit provisional cleanup timing and restart supervision separately. Review [deferred items](DEFERRED_ENHANCEMENTS.md) at dispatcher, adapter and OLED design.
- Update the [Networking Library API Guide](../docs/NETWORKING_API.md) with validated examples as capabilities become supported.
- For the later Roku adapter review [historical braking and owner direction](investigations/003_DEVICE_PROTOCOLS.md). Default to fixed 100 ms idle release. Retain selectable adaptive demand braking if independently testable without complicating that path.

## Architecture baseline

- [Assignment 006](investigations/006_COMPARATIVE_ARCHITECTURE.md) merged in PR #11. Static comparison only. The [Chapter 5 owner decisions](decisions/APPLICATION_ARCHITECTURE.md) take precedence over its proposals. See the [architecture overview](../docs/ARCHITECTURE.md).
- Standalone platform and development workflow established. Application integration, other device qualification and physical GPIO integration remain open.
- Prior evidence covers [application behavior](investigations/002_APPLICATION_ARCHITECTURE.md), [protocols](investigations/003_DEVICE_PROTOCOLS.md), [platform workarounds](investigations/004_PLATFORM_WORKAROUNDS.md) and [hardware reuse](investigations/005_HARDWARE_REUSE.md). Retain press-first arrows and skips, fixed 100 ms Roku braking and persistent Denon TCP for matching Custom Actions.
- Keep the [customization checklist](../docs/LINUX_CUSTOMIZATION.md) current and secrets private. David approves engineering decisions and merges.

## Completed platform work

- L1–L10 accepted December 20; further L6 optimization deferred. See PLATFORM.md and DEVELOPMENT.md for measurements and L4 recovery. Original card retained; optimized 64 GB Endurance card retains 29.2 GiB root. Local TCP/UDP/TLS passed, remote WSS not tested.
- L11: DFR0969 NORMAL and HOLD battery operation and charger insertion passed; charger removal rebooted Pi in 3 NORMAL and 1 HOLD trials on expendable media. Recovery passed; no guarantee of write integrity. Halted Pi keeps pack on even NORMAL, no native WoL after poweroff. NORMAL provisional for 20000, HOLD retained for 10000. Battery-side overhead and runtime not measured.
- L11E/F: retain writable ext4 and default writeback, volatile journal, RAM temporary files; root errors=remount-ro verified, PR #8 merged. Approved storage.py design under clonker/system, atomic durable saves and backup recovery not implemented. Extended interruption tests deferred.
- L12: optimized image 31,914,983,424 bytes, Verify Only passed after restart; single-thread v2 archive CRC and decompressed SHA matched raw. Companion archive checksum created. No physical restore of this archive; intermittent Lenovo errors unexplained. Earlier L4 physical restore remains evidence.
- L13: ~/clonker-20000/{app,dev,runtime,venv,bin}; native Git clone with dedicated read-only deploy key, guarded deploy.sh (clean main, ff-only), no-op and dirty/wrong-branch rejection passed. Working Copy SSH Command isolated dev upload, unchanged skip, new/modified file and venv execution passed; deletion leaves stale remote files. Accidental home upload cleaned; app checkout clean. Five Termius snippets passed. Platform closeout deployment was 5efa74a. No app service or device dependencies.
- Final platform snapshot: 6h37m uptime, 276 MiB available RAM, 12 MiB swap used, 35.4°C, root 9%, throttled=0x0, zero failed units.

## Deferred investigations

- L6 alternative networking: read-only NM timing found 6.113 s activation and ~4.781 s log gap near Netplan settings; actual network readiness ~23.7 s vs systemd total ~20.7 s. Cause not proven. Owner wants reversible networkd + wpa_supplicant trial on spare media, disable NM without uninstalling, preserve DHCP reservation, Wi-Fi power policy and recovery, compare readiness and adapter compatibility. No change approved now. Cloud-init rollback, swap resize investigation and further service tuning deferred.
- Extended power-loss write integrity, battery runtime, HOLD internal consumption, durable storage implementation and recovery tests. No additional abrupt power tests on valuable media.
- Linux-native offline imaging, SSH backup, full package manifest, reproducible deployment script source and actual rollback/fast-forward update validation as needed.
- GPIO mapping, fit, owner board photos, remote LG WSS and combined adapter stress. Track native send stalls, GH22C EINVAL and GH23A MemoryError separately; Linux local tests do not resolve original failures.

## Chapter 6 closeout and remaining qualification

- [TCP evidence](investigations/012_SUPPORTED_NATIVE_TCP_EXTENSION.md) covers 19,000 directly documented Pi lifecycle exchanges, 20,000 including one inferred run. Final idle recovery unmeasured. Nonblocking Session remains the default. NativeSession supports optional positive timeouts and true blocking without cooperative deadline guarantees for blocking calls.
- [Controlled Denon](investigations/014_DENON_TCP_ADAPTER.md) and [standalone equipment qualification](investigations/015_REAL_DEVICE_DENON_QUALIFICATION.md) complete on Pi, deployed commit `b9aa62b`. Keep nonblocking operation, optional adaptive discrete-command pacing and readiness-driven idle receive maintenance.
- Qualify mixed workloads, full application and recipe execution, sustained production use and physical controls separately. Before interactive commands give exact confirmation tokens and response deadlines.
- [008 cloud loopback](investigations/008_LINUX_TRANSPORT_LIBRARY_EVALUATION.md) showed WS/WSS receive cancellation and reuse, with descriptor recovery. WSS memory stability remains open.
- Retain standalone LG-shaped WSS/WS fault testing with websockets, including redirect and identity checks, stalled writes and separate-process churn. No stack selected. Retain independent transport and adapter comparisons before mixed stress and core development.
- Owner reports possible classic stall improvement on CircuitPython 11.0.1 with other Picture Cycle abandonments. No confirmed fix or shared cause. No deployment or equipment tests in 008.

## References

- [Engineering instructions](../AGENTS.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Platform](../docs/PLATFORM.md)
- [Development](../docs/DEVELOPMENT.md)
- [Customization](../docs/LINUX_CUSTOMIZATION.md)
- [Original repository](https://github.com/djacobson/clonker-10000)
