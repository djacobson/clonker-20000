# Current Work

**Chapter:** 2 — Engineering Knowledge Transfer

**Current objective:** [Assignment 005 — Hardware Reuse Inventory](assignments/005_HARDWARE_REUSE.md), [PR #7](https://github.com/djacobson/clonker-20000/pull/7) under review with owner confirmations in [investigation 005](investigations/005_HARDWARE_REUSE.md). Owner reports microSD flashing and Lenovo clone complete; Pi Zero 2 W not yet received at last report.

## Verified baseline

- New repository: djacobson/clonker-20000; original reference: djacobson/clonker-10000.
- AGENTS.md is established. Assignment 001 README redesign merged as PR #2; original image assets verified. Temporary board photos added directly afterward.
- End-to-end GitHub handoff, Codex branch/PR creation, ChatGPT review and owner merge workflow exercised successfully.
- Raspberry Pi Zero 2 W and supporting hardware ordered, as reported by David; no Linux physical baseline or app implementation yet. Owner reports flashed Raspberry Pi OS boot media and Lenovo GitHub Desktop clone completed; actual image/version, local clone contents, first boot and SSH not independently verified.
- Two-tier documentation framework established and merged as PR #3: docs/ for current human-readable reference, engineering/ for checkpoint, decisions, investigations and assignments.
- Assignment 002 merged (PR #4, 82ccb65): [source-grounded application behavior investigation](investigations/002_APPLICATION_ARCHITECTURE.md) and proposed regression checks. Verified by static analysis and review; no Linux or equipment test.
- Assignment 003 merged (PR #5, 3f14136): [protocol investigation](investigations/003_DEVICE_PROTOCOLS.md) and [reference](../docs/PROTOCOLS.md), same source snapshot as 002. Owner confirmed matching Denon Custom Actions intentionally reuse TCP and fixed 100 ms Roku braking is the baseline; adaptive Roku braking was rejected. Static review only; no new equipment tests or Linux implementation.
- Assignment 004 merged (PR #6, 2813d4e): [platform mechanisms and owner-reviewed preferences](investigations/004_PLATFORM_WORKAROUNDS.md). Early TCP import present in original source; production qualification remains open. No experiments run or Linux implementation selected.

## Owner confirmations for 005

David confirms the installed 1.3-inch 128×64 SH1106 and intentional press-first behavior for the four arrows and both skips.

## Decisions and constraints

- Follow the [owner-reviewed baseline](investigations/004_PLATFORM_WORKAROUNDS.md#owner-reviewed-design-preferences) for the dispatcher, Dumb Queue, diagnostics and integrated CONFIG tools. Preserve proven responsibilities while evaluating implementations independently.
- Establish and validate Linux before developing application code.
- Prefer non-blocking Linux network I/O. Concurrency and resource management choices remain open.
- Human reference stays concise. This checkpoint is replaced as work changes, ideally within about 100 lines.
- ChatGPT guides the workflow and manages continuity; Codex handles substantial authorized changes; David approves engineering decisions and merges.

## Outstanding issues

- Track long native sends, GH22C discovery-write EINVAL and GH23A pointer TLS-wrap MemoryError separately. Persistent production failures remain unexplained. Linux behavior is untested.
- The DFR0969 still interrupts output on charger removal and reboots the Pico. Zero 2 W behavior is untested. Evaluate [unexpected power loss](../docs/PLATFORM.md#unexpected-power-loss) during platform development.
- Distribution, software baseline, GPIO mapping, enclosure reuse, power, startup and shutdown behavior are not validated.
- David's own side-by-side board photographs are pending.

## Next steps

1. Complete review of 005 and the press-first corrections in 002 and 003. Obtain scaled enclosure photos, component markings and clearance measurements. Preserve the working remote. No physical validation, wiring selection or integration authorized.
2. When Assignment 005 is reviewed and merged, reconcile Chapter 2 and prepare platform bring-up. Owner reports boot media and Lenovo clone ready; confirm actual image/version and first boot before updating platform reference. Keep original source read-only; no wholesale migration or Linux application code yet.
   Defer decisions on endpoint ordering, cancellation scope and verified state until protocol review and Linux validation.
3. Once hardware arrives, validate platform defaults, CPython stack and heap management, Linux resource limits, file descriptor counts and runtime memory use. Prioritize standalone LG WSS experiments before application integration.
4. Pull the latest main in Working Copy after repository updates (local synchronization not independently verified).

## References

- [Engineering instructions](../AGENTS.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Platform](../docs/PLATFORM.md)
- [Hardware](../docs/HARDWARE.md)
- [Protocols](../docs/PROTOCOLS.md)
- [Controller platform decision](decisions/CONTROLLER_PLATFORM.md)
- [Original repository](https://github.com/djacobson/clonker-10000)
