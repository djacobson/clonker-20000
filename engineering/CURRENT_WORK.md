# Current Work

**Chapter:** 3 — Linux Platform Bring-Up (closed December 20, 2026; L6 further work deferred); Chapter 4 — Power, Persistence & Recovery (proposed next)

**Current objective:** Chapter 3 established a measured standalone Linux baseline on the Raspberry Pi Zero 2 W; L10 orderly startup, shutdown and Wi-Fi/SSH recovery passed. Next, qualify battery/power transitions and persistence, preserve an optimized recovery image, and validate development/deployment workflow before adapter or application work.

## Verified baseline

- New repository: djacobson/clonker-20000; original reference: djacobson/clonker-10000.
- AGENTS.md is established. Assignment 001 README redesign merged as PR #2; original image assets verified. Temporary board photos added directly afterward.
- End-to-end GitHub handoff, Codex branch/PR creation, ChatGPT review and owner merge workflow exercised successfully.
- Owner successfully booted the Zero 2 W with prepared microSD and bench power; SSH from Termius on iPad, hostname and Deco DHCP reservation configured, locale corrected and reconnection observed. Measured OS and resource baseline recorded in [platform reference](../docs/PLATFORM.md) (commit 028a1fb). No Clonker application or physical GPIO integration yet.
- Two-tier documentation framework established and merged as PR #3: docs/ for current human-readable reference, engineering/ for checkpoint, decisions, investigations and assignments.
- Assignment 002 merged (PR #4, 82ccb65): [source-grounded application behavior investigation](investigations/002_APPLICATION_ARCHITECTURE.md) and proposed regression checks. Verified by static analysis and review; no Linux or equipment test.
- Assignment 003 merged (PR #5, 3f14136): [protocol investigation](investigations/003_DEVICE_PROTOCOLS.md) and [reference](../docs/PROTOCOLS.md), same source snapshot as 002. Owner confirmed matching Denon Custom Actions intentionally reuse TCP and fixed 100 ms Roku braking is the baseline; adaptive Roku braking was rejected. Static review only; no new equipment tests or Linux implementation.
- Assignment 004 merged (PR #6, 2813d4e): [platform mechanisms and owner-reviewed preferences](investigations/004_PLATFORM_WORKAROUNDS.md). Early TCP import present in original source; production qualification remains open. No experiments run or Linux implementation selected.

- Assignment 005 merged (PR #7, b1af2a0): [hardware reuse investigation](investigations/005_HARDWARE_REUSE.md), [hardware reference](../docs/HARDWARE.md) and [unexpected power loss considerations](../docs/PLATFORM.md#unexpected-power-loss). Owner confirmed installed 1.3-inch 128×64 SH1106, intentional press-first arrows and skips (002/003 corrected), and continued Pico reboots on DFR0969 charger removal. Static review only; Zero 2 W fit, wiring, power continuity and storage recovery untested.

## Decisions and constraints

- Follow the [owner-reviewed baseline](investigations/004_PLATFORM_WORKAROUNDS.md#owner-reviewed-design-preferences) for the dispatcher, Dumb Queue, diagnostics and integrated CONFIG tools. Preserve proven responsibilities while evaluating implementations independently.
- Establish and validate Linux before developing application code.
- Prefer non-blocking Linux network I/O. Concurrency and resource management choices remain open.
- Human reference stays concise. Maintain [Linux customization checklist](../docs/LINUX_CUSTOMIZATION.md) as a separate one-line-per-setting reprovisioning reference; distinguish applied/verified settings from pending changes and keep secrets private. This checkpoint is replaced as work changes, ideally within about 100 lines.
- ChatGPT guides the workflow and manages continuity; Codex handles substantial authorized changes; David approves engineering decisions and merges.

## Outstanding issues

- Track long native sends, GH22C discovery-write EINVAL and GH23A pointer TLS-wrap MemoryError separately. Persistent production failures remain unexplained. Linux local socket/TLS mechanisms passed L9; remote WSS and production-equivalent behavior remain untested.
- The DFR0969 still interrupts output on charger removal and reboots the Pico. Zero 2 W behavior is untested. Evaluate [unexpected power loss](../docs/PLATFORM.md#unexpected-power-loss) during platform development.
- Initial OS and memory/CPU/Wi-Fi baseline established; OpenSSL and boot timing captured; full package manifest remains open. Orderly shutdown/reboot, clean cold boot and controlled Wi-Fi/SSH recovery passed. GPIO mapping, enclosure reuse, battery power, abrupt power loss and application behavior remain unvalidated. Offline restore and SSH successful.
- David's own side-by-side board photographs are pending.

## Chapter 3 — approved task list

L1 completed; L2/L3 baseline captured, including OpenSSL and boot timing/critical chain. L4 offline recovery and archive validation passed; SSH-based backup evaluation remains open. L5 audit complete; L6 first trial applied and persistence confirmed. Owner deferred further L6 work and accepted the current configuration; L7 resource rebaseline, L8 Python runtime measurements, L9 local networking and L10 recovery qualification complete. Chapter 3 closed. Preserve the working Clonker 10000.

- [x] L1 — First boot and SSH connectivity: stable bench power, prepared microSD, confirm OS/image, architecture, Wi-Fi and SSH; pull latest main locally as needed.
- [x] L2 — Software and OS inventory: kernel, CPython, OpenSSL and package count verified; retain full package manifest privately before optimization.
- [x] L3 — Initial system resource baseline: CPU, RAM, swap, storage, temperature, Wi-Fi, load and boot timing captured; detailed service audit in L5.
- L4 (in progress) — Backup and restore procedures: offline microSD image via Lenovo; evaluate SSH-based environment backups from PowerShell and Termius, private configuration protection and reproducible setup scripts. Known-good original card and 31,914,983,424-byte raw image retained; SHA-256 saved and rechecked; restored to 64 GB Endurance A, Win32 Disk Imager Verify Only and boot/SSH passed. Original partition size retained. 7z v1 (Normal, checksum added afterward) failed integrity; v2 (Fast, single thread, two files) passed internal test but decompressed SHA-256 differed, confirmed by PowerShell streaming and native 7z hashing; raw image hash remained stable in both programs. v3 (Normal LZMA2, default threads, IMG only, command-line creation) passed internal test and matched original SHA-256; 547,025,160 bytes vs 31,914,983,424 raw. Cause of earlier failures unresolved; multiple settings changed. Verified procedure in [development reference](../docs/DEVELOPMENT.md#offline-microsd-backup-and-recovery-windows); retain original card and archive/checksum, make a second verified copy before deleting raw image. Physical recovery tested from raw image, not archive extraction. Second Endurance card reserved for later recovery.
- [x] L5 — System services and background process audit: running/enabled services, timers, sockets, dependencies, startup and resource costs reviewed. Owner approved disabling Bluetooth service and apt-daily, apt-daily-upgrade and man-db timers; other reviewed services/timers retained. Reboot and SSH passed; zero failed units, changes persisted. User-session mpris-proxy still running; possible later review, no change made. See [platform audit](../docs/PLATFORM.md#service-audit-and-post-reboot-verification-december-20-2026) and [customizations](../docs/LINUX_CUSTOMIZATION.md).
- L6 — Controlled OS optimization: first evaluate reversible Cloud-init disabling via /etc/cloud/cloud-init.disabled after verifying persistent network configuration; first disable/reboot passed (20.548 s total vs 28.559 s on same card, zero failed units); second disabled-state reboot 20.685 s after L5 changes; owner explicitly deferred rollback and isolated comparison on December 20, 2026; retain marker and installed Cloud-init packages. L6 deferred, not fully validated; no additional service changes approved; preserve networking, SSH and recovery access. No speculative tuning.
- [x] L7 — Post-optimization resource baseline: 415 MiB RAM, 138 MiB used/276 MiB available, zero swap use, 34.3°C, throttled 0x0, Wi-Fi/SSH working, zero failed units. 20.685 s systemd startup (same L5 verification boot). See [current baseline](../docs/PLATFORM.md#current-measured-resource-baseline-l7-december-20-2026). No application workload or battery measurements yet.
- [x] L8 — Python memory, stack and runtime resources: default stack/GC and standard-library memory footprint measured; 5 repeated 16 MiB allocations and independent 3-cycle native reclamation test passed; 100 sequential TLS object allocations with one shared context showed flat sampled PSS after initial warmup. No handshakes or networking tested. Retain defaults; no permanent OS changes. See [Python runtime qualification](../docs/PLATFORM.md#python-runtime-qualification-l8-december-20-2026).
- [x] L9 — Networking and socket resources: SSH limits and TCP settings inventoried; 3 cycles of 128 simultaneous unconnected sockets and 100 cycles each of non-blocking TCP, UDP and TLS loopback exchanges passed. TLS 1.3, 65.600 ms mean full cycle, sampled PSS flat at 14.47 MiB from cycle 25 through 100; final descriptors returned to baseline. TCP setup for TLS used timeout mode. No permanent tuning; remote WSS, Wi-Fi workload and service-specific limits remain unqualified. See [networking qualification](../docs/PLATFORM.md#networking-and-socket-qualification-l9-december-20-2026).
- L10 — Startup, shutdown and recovery behavior: **PASS** (December 20, 2026). Software reboot 20.633 s; clean cold boot 20.732 s; controlled 60 s Wi-Fi interruption recovered without reboot; SSH recovered; zero failed units. Final idle: 140 MiB used / 274 MiB available RAM, zero swap use, 34.3 °C, no throttling. Volatile journal policy retained. See `docs/PLATFORM.md` for evidence.

## Chapter 4 — proposed continuation
- L11 — Power-loss and storage resilience: controlled tests only after review; no abrupt power-loss tests on working remote or valuable media. Evaluate atomic saves, RAM diagnostics and filesystem protection without premature selection.
  - Retain DFR0969 and replaceable 18650 cells provisionally. Reevaluate HOLD necessity and possible internal load/energy overhead (unverified resistor hypothesis); measure NORMAL/HOLD cutoff behavior and battery-side consumption. Characterize charger insertion/removal in both modes with dummy load first; historical comparison not confirmed. Measure Pi idle/active/post-shutdown current and actual battery runtime before considering sleep. USB output monitor may miss internal load and brief interruptions; use suitable instrumentation. No hardware or DIP setting change authorized yet.
- L12 — Final platform backup and recovery validation: capture approved baseline and verify recovery.
- L13 — Development workflow validation (before any Clonker adapter/application implementation): evaluate native Git clone/pull on Pi as preferred default (fast-forward-only updates, identify deployed commit, refuse dirty checkout); test Working Copy SSH Upload separately in isolated sandbox for rapid prototyping. Establish user-owned source/runtime/config separation and Python environment; run, observe, stop and rerun a minimal non-device test through Termius. Evaluate version-controlled shell scripts invoked by Termius Snippets for deployment, version, run and diagnostics; deployment must not overwrite local changes or automatically launch app. Document verified commands in docs/DEVELOPMENT.md. No systemd service until later; no credentials or runtime data in Git or synchronized source tree. Final workflow subject to test results.

Record verified platform configuration and service decisions in docs/PLATFORM.md; repeatable backup, restore and maintenance procedures in docs/DEVELOPMENT.md; substantial measurements and rationale in engineering/investigations/. Offline imaging and compressed archive validated; SSH backup evaluation remains pending; L6 further optimization and rollback testing deferred by owner.

## Subsequent work

- Plan GPIO/fit validation separately; obtain scaled photos, component markings and clearances. No final wiring, power-path selection or integration until reviewed.
- After platform and development workflow validation, prioritize standalone LG WSS experiments, then independent adapters and combined transport stress tests. Keep original source read-only; no wholesale migration. Defer endpoint ordering, cancellation scope and verified-state decisions until Linux validation.

## References

- [Engineering instructions](../AGENTS.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Platform](../docs/PLATFORM.md)
- [Hardware](../docs/HARDWARE.md)
- [Protocols](../docs/PROTOCOLS.md)
- [Controller platform decision](decisions/CONTROLLER_PLATFORM.md)
- [Original repository](https://github.com/djacobson/clonker-10000)
