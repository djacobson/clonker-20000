# Current Work

**Chapter:** 2 — Engineering Knowledge Transfer

**Current objective:** Review [Assignment 002](assignments/002_APPLICATION_ARCHITECTURE.md) and its [application architecture investigation](investigations/002_APPLICATION_ARCHITECTURE.md). The source review is complete on the assignment branch. Owner review and merge are pending.

## Verified baseline

- New repository: djacobson/clonker-20000; original reference: djacobson/clonker-10000.
- AGENTS.md is established. Assignment 001 README redesign merged as PR #2; original image assets verified. Temporary board photos added directly afterward.
- End-to-end GitHub handoff, Codex branch/PR creation, ChatGPT review and owner merge workflow exercised successfully.
- Raspberry Pi Zero 2 W and supporting hardware ordered, as reported by David; no Linux physical baseline or app implementation yet.
- Two-tier documentation framework established and merged as PR #3: docs/ for current human-readable reference, engineering/ for checkpoint, decisions, investigations and assignments.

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

1. Review the proposed behavioral invariants, especially ordering, cancellation scope and feedback for unverified state. No Linux architecture decisions were made in Assignment 002.
2. Plan separate assignments for device adapters and protocols, hardware reuse and CircuitPython-specific workarounds.
   Keep source analysis read-only and distinguish verified behavior, observations and hypotheses. No wholesale migration or Linux application code yet.
3. Establish and validate the Linux platform once hardware arrives; prioritize standalone LG WSS experiments before application integration.
4. Pull the latest main in Working Copy after repository updates (local synchronization not independently verified).

## References

- [Engineering instructions](../AGENTS.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Platform](../docs/PLATFORM.md)
- [Protocols](../docs/PROTOCOLS.md)
- [Controller platform decision](decisions/CONTROLLER_PLATFORM.md)
- [Original repository](https://github.com/djacobson/clonker-10000)
