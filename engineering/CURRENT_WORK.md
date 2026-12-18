# Current Work

**Chapter:** 2 — Engineering Knowledge Transfer

**Current objective:** [Assignment 003](assignments/003_DEVICE_PROTOCOLS.md) reviewed and merged ([PR #5](https://github.com/djacobson/clonker-20000/pull/5)); proceed with [Assignment 004 — CircuitPython Mechanisms and Workarounds](assignments/004_PLATFORM_WORKAROUNDS.md), ready for owner initiation in Codex.

## Verified baseline

- New repository: djacobson/clonker-20000; original reference: djacobson/clonker-10000.
- AGENTS.md is established. Assignment 001 README redesign merged as PR #2; original image assets verified. Temporary board photos added directly afterward.
- End-to-end GitHub handoff, Codex branch/PR creation, ChatGPT review and owner merge workflow exercised successfully.
- Raspberry Pi Zero 2 W and supporting hardware ordered, as reported by David; no Linux physical baseline or app implementation yet.
- Two-tier documentation framework established and merged as PR #3: docs/ for current human-readable reference, engineering/ for checkpoint, decisions, investigations and assignments.
- Assignment 002 merged (PR #4, 82ccb65): [source-grounded application behavior investigation](investigations/002_APPLICATION_ARCHITECTURE.md) and proposed regression checks. Verified by static analysis and review; no Linux or equipment test.
- Assignment 003 merged (PR #5, 3f14136): [protocol investigation](investigations/003_DEVICE_PROTOCOLS.md) and [reference](../docs/PROTOCOLS.md), same source snapshot as 002. Owner confirmed matching Denon Custom Actions intentionally reuse TCP and fixed 100 ms Roku braking is the baseline; adaptive Roku braking was rejected. Static review only; no new equipment tests or Linux implementation.

## Decisions and constraints

- Preserve the successful first generation; selectively transfer architecture, behavior and protocol knowledge.
- Establish and validate Linux before developing application code.
- Favor mature networking facilities; reevaluate platform-specific workarounds.
- Human reference stays concise. This checkpoint is replaced as work changes, ideally within about 100 lines.
- ChatGPT guides the workflow and manages continuity; Codex handles substantial authorized changes; David approves engineering decisions and merges.

## Outstanding issues

- Original CircuitPython WSS Gremlin remains unresolved. Linux behavior is untested.
- Distribution, software baseline, GPIO mapping, enclosure reuse, power, startup and shutdown behavior are not validated.
- David's own side-by-side board photographs are pending.

## Next steps

1. Execute Assignment 004 after owner initiation. Distinguish transferable principles, embedded workarounds and experiments; track prolonged WSS sends, GH22C EINVAL and GH23A pointer TLS allocation failure separately.
2. Follow with Assignment 005 (hardware reuse). Keep original source read-only; no wholesale migration or Linux application code yet.
   Defer decisions on endpoint ordering, cancellation scope and verified state until protocol review and Linux validation.
3. Establish and validate the Linux platform once hardware arrives; prioritize standalone LG WSS experiments before application integration.
4. Pull the latest main in Working Copy after repository updates (local synchronization not independently verified).

## References

- [Engineering instructions](../AGENTS.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Platform](../docs/PLATFORM.md)
- [Protocols](../docs/PROTOCOLS.md)
- [Controller platform decision](decisions/CONTROLLER_PLATFORM.md)
- [Original repository](https://github.com/djacobson/clonker-10000)
