# Current Work

**Chapter:** 4 — Power, Persistence & Recovery (closed December 22, 2026); Chapter 5 — Architecture & Separation of Concerns (next).

**Objective:** Review original architecture and Linux design boundaries before application implementation. Preserve working Clonker 10000.

## Verified baseline

- New repository: djacobson/clonker-20000; original reference: djacobson/clonker-10000.
- AGENTS.md is established. Assignment 001 README redesign merged as PR #2; original image assets verified. Temporary board photos added directly afterward.
- End-to-end GitHub handoff, Codex branch/PR creation, ChatGPT review and owner merge workflow exercised successfully.
- Owner successfully booted the Zero 2 W with prepared microSD and bench power; SSH from Termius on iPad, hostname and Deco DHCP reservation configured, locale corrected and reconnection observed. Measured OS and resource baseline recorded in [platform reference](../docs/PLATFORM.md) (commit 028a1fb). No Clonker application or physical GPIO integration yet.
- Two-tier documentation framework established and merged as PR #3: docs/ for current human-readable reference, engineering/ for checkpoint, decisions, investigations and assignments.
- Assignment 002 merged (PR #4, 82ccb65): [source-grounded application behavior investigation](investigations/002_APPLICATION_ARCHITECTURE.md) and proposed regression checks. Verified by static analysis and review; no Linux or equipment test.
- Assignment 003 merged (PR #5, 3f14136): [protocol investigation](investigations/003_DEVICE_PROTOCOLS.md) and [reference](../docs/PROTOCOLS.md), same source snapshot as 002. Owner confirmed matching Denon Custom Actions intentionally reuse TCP and fixed 100 ms Roku braking is the baseline; adaptive Roku braking was rejected. Static review only; no new equipment tests or Linux implementation.
- Assignment 004 merged (PR #6, 2813d4e): [platform mechanisms and owner-reviewed preferences](investigations/004_PLATFORM_WORKAROUNDS.md). Early TCP import present in original source; production qualification remains open. No experiments run or Linux implementation selected.

- Assignment 005 merged (PR #7, b1af2a0): [hardware reuse investigation](investigations/005_HARDWARE_REUSE.md), [hardware reference](../docs/HARDWARE.md) and [unexpected power loss considerations](../docs/PLATFORM.md#unexpected-power-loss). Owner confirmed installed 1.3-inch 128×64 SH1106, intentional press-first arrows and skips (002/003 corrected), and continued Pico reboots on DFR0969 charger removal. Static review only; Zero 2 W fit and wiring untested; power transition results below.

## Decisions and constraints

- Follow the [owner-reviewed baseline](investigations/004_PLATFORM_WORKAROUNDS.md#owner-reviewed-design-preferences) for the dispatcher, Dumb Queue, diagnostics and integrated CONFIG tools. Preserve proven responsibilities while evaluating implementations independently.
- Standalone Linux and development workflow established; application qualification remains open.
- Prefer non-blocking Linux network I/O. Concurrency and resource management choices remain open.
- Human reference stays concise. Maintain [Linux customization checklist](../docs/LINUX_CUSTOMIZATION.md) as a separate one-line-per-setting reprovisioning reference; distinguish applied/verified settings from pending changes and keep secrets private. This checkpoint is replaced as work changes, ideally within about 100 lines.
- ChatGPT guides the workflow and manages continuity; Codex handles substantial authorized changes; David approves engineering decisions and merges.

## Completed platform work

- L1–L10 accepted December 20; further L6 optimization deferred. See PLATFORM.md and DEVELOPMENT.md for measurements and L4 recovery. Original card retained; optimized 64 GB Endurance card retains 29.2 GiB root. Local TCP/UDP/TLS passed, remote WSS not tested.
- L11: DFR0969 NORMAL and HOLD battery operation and charger insertion passed; charger removal rebooted Pi in 3 NORMAL and 1 HOLD trials on expendable media. Recovery passed; no guarantee of write integrity. Halted Pi keeps pack on even NORMAL, no native WoL after poweroff. NORMAL provisional for 20000, HOLD retained for 10000. Battery-side overhead and runtime not measured.
- L11E/F: retain writable ext4 and default writeback, volatile journal, RAM temporary files; root errors=remount-ro verified, PR #8 merged. Approved storage.py design under clonker/system, atomic durable saves and backup recovery not implemented. Extended interruption tests deferred.
- L12: optimized image 31,914,983,424 bytes, Verify Only passed after restart; single-thread v2 archive CRC and decompressed SHA matched raw. Companion archive checksum created. No physical restore of this archive; intermittent Lenovo errors unexplained. Earlier L4 physical restore remains evidence.
- L13: ~/clonker-20000/{app,dev,runtime,venv,bin}; native Git clone with dedicated read-only deploy key, guarded deploy.sh (clean main, ff-only), no-op and dirty/wrong-branch rejection passed. Working Copy SSH Command isolated dev upload, unchanged skip, new/modified file and venv execution passed; deletion leaves stale remote files. Accidental home upload cleaned; app checkout clean. Five Termius snippets passed. Last deployed commit 5efa74a before closeout. No app service or device dependencies.
- Final platform snapshot: 6h37m uptime, 276 MiB available RAM, 12 MiB swap used, 35.4°C, root 9%, throttled=0x0, zero failed units.

## Deferred investigations

- L6 alternative networking: read-only NM timing found 6.113 s activation and ~4.781 s log gap near Netplan settings; actual network readiness ~23.7 s vs systemd total ~20.7 s. Cause not proven. Owner wants reversible networkd + wpa_supplicant trial on spare media, disable NM without uninstalling, preserve DHCP reservation, Wi-Fi power policy and recovery, compare readiness and adapter compatibility. No change approved now. Cloud-init rollback, swap resize investigation and further service tuning deferred.
- Extended power-loss write integrity, battery runtime, HOLD internal consumption, durable storage implementation and recovery tests. No additional abrupt power tests on valuable media.
- Linux-native offline imaging, SSH backup, full package manifest, reproducible deployment script source and actual rollback/fast-forward update validation as needed.
- GPIO mapping, fit, owner board photos, remote LG WSS and combined adapter stress. Track native send stalls, GH22C EINVAL and GH23A MemoryError separately; Linux local tests do not resolve original failures.

## Chapter 5 — proposed first assignment

Read AGENTS.md, this checkpoint, docs/ARCHITECTURE.md and investigations 002–005. Conduct read-only comparative Codex audit of djacobson/clonker-10000 and djacobson/clonker-20000; owner approves scope before submission. Examine module organization, dependency direction, separation of concerns, global state/import order, dispatcher and Dumb Queue, adapters vs transports, hardware, custom actions, integrated config/editor, Flight Recorder and numeric diagnostics. Distinguish proven behavior from CircuitPython-specific mitigations. Preserve owner-approved non-blocking default with per-adapter choice, Denon TCP custom actions, and owner-reviewed Roku braking policy as documented; reconcile discrepancies with owner. Recommend minimal Linux boundaries, testability and migration order without wholesale port or premature abstractions. No implementation or hardware changes in audit. Record findings in engineering/investigations and update architecture only after review. Then plan standalone remote LG WSS experiments and independent adapter qualification.

## References

- [Engineering instructions](../AGENTS.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Platform](../docs/PLATFORM.md)
- [Development](../docs/DEVELOPMENT.md)
- [Customization](../docs/LINUX_CUSTOMIZATION.md)
- [Original repository](https://github.com/djacobson/clonker-10000)
