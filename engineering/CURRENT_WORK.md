# Current Work

**Chapter:** 3 — Linux Platform Bring-Up (pending hardware)

**Current objective:** Chapter 2 knowledge transfer is complete. Establish a measured, standalone Linux baseline on the Raspberry Pi Zero 2 W before porting application or device-adapter code. Owner reports microSD flashing and Lenovo clone complete; Pi Zero 2 W not yet received at last report.

## Verified baseline

- New repository: djacobson/clonker-20000; original reference: djacobson/clonker-10000.
- AGENTS.md is established. Assignment 001 README redesign merged as PR #2; original image assets verified. Temporary board photos added directly afterward.
- End-to-end GitHub handoff, Codex branch/PR creation, ChatGPT review and owner merge workflow exercised successfully.
- Raspberry Pi Zero 2 W and supporting hardware ordered, as reported by David; no Linux physical baseline or app implementation yet. Owner reports flashed Raspberry Pi OS boot media and Lenovo GitHub Desktop clone completed; actual image/version, local clone contents, first boot and SSH not independently verified.
- Two-tier documentation framework established and merged as PR #3: docs/ for current human-readable reference, engineering/ for checkpoint, decisions, investigations and assignments.
- Assignment 002 merged (PR #4, 82ccb65): [source-grounded application behavior investigation](investigations/002_APPLICATION_ARCHITECTURE.md) and proposed regression checks. Verified by static analysis and review; no Linux or equipment test.
- Assignment 003 merged (PR #5, 3f14136): [protocol investigation](investigations/003_DEVICE_PROTOCOLS.md) and [reference](../docs/PROTOCOLS.md), same source snapshot as 002. Owner confirmed matching Denon Custom Actions intentionally reuse TCP and fixed 100 ms Roku braking is the baseline; adaptive Roku braking was rejected. Static review only; no new equipment tests or Linux implementation.
- Assignment 004 merged (PR #6, 2813d4e): [platform mechanisms and owner-reviewed preferences](investigations/004_PLATFORM_WORKAROUNDS.md). Early TCP import present in original source; production qualification remains open. No experiments run or Linux implementation selected.

- Assignment 005 merged (PR #7, b1af2a0): [hardware reuse investigation](investigations/005_HARDWARE_REUSE.md), [hardware reference](../docs/HARDWARE.md) and [unexpected power loss considerations](../docs/PLATFORM.md#unexpected-power-loss). Owner confirmed installed 1.3-inch 128×64 SH1106, intentional press-first arrows and skips (002/003 corrected), and continued Pico reboots on DFR0969 charger removal. Static review only; Zero 2 W fit, wiring, power continuity and storage recovery untested.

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

1. When the Zero 2 W arrives, pull latest main in Working Copy and Lenovo as needed. Independently bring up the board on a stable bench supply with the prepared microSD; confirm actual OS/image, architecture, boot, Wi-Fi and SSH. Preserve the working Clonker 10000.
2. Establish and record the initial Linux/CPython baseline: installed versions, CPU and memory, storage, Python/native stack and heap behavior, file-descriptor/resource limits (including process/service limits), socket availability and clean shutdown/restart. Record measured values before deciding whether tuning is needed. Update platform reference with verified results.
3. Plan controlled power/storage resilience and GPIO/fit validation separately; no abrupt power-loss tests on the working remote or valuable media, final wiring, power-path selection or integration until reviewed. Obtain scaled photos, component markings and clearances. Evaluate unexpected power loss options without selecting an implementation prematurely.
4. After the platform baseline, prioritize standalone LG WSS networking experiments, then independent adapters and combined transport stress tests. Keep original source read-only; no wholesale migration. Defer endpoint ordering, cancellation scope and verified-state decisions until Linux validation.


## References

- [Engineering instructions](../AGENTS.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Platform](../docs/PLATFORM.md)
- [Hardware](../docs/HARDWARE.md)
- [Protocols](../docs/PROTOCOLS.md)
- [Controller platform decision](decisions/CONTROLLER_PLATFORM.md)
- [Original repository](https://github.com/djacobson/clonker-10000)
