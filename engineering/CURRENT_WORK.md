# Current Work

**Chapter:** 1 — Same Monster. Bigger Brain.
**Current objective:** Establish project documentation and prepare selective engineering knowledge transfer.

## Verified baseline

- New repository: djacobson/clonker-20000; original reference: djacobson/clonker-10000.
- AGENTS.md is established. Assignment 001 README redesign merged as PR #2; original image assets verified. Temporary board photos added directly afterward.
- End-to-end GitHub handoff, Codex branch/PR creation, ChatGPT review and owner merge workflow exercised successfully.
- Raspberry Pi Zero 2 W and supporting hardware ordered, as reported by David; no Linux physical baseline or app implementation yet.
- Two-tier documentation framework established: docs/ for current human-readable reference, engineering/ for checkpoint, decisions, investigations and assignments.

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

After the documentation framework is merged and Working Copy is synchronized:

1. Plan targeted engineering knowledge transfer from the original repository; decide which documented protocol and architecture facts are relevant to the Linux platform.
2. Establish and validate the Linux platform when the hardware arrives.
3. Prioritize standalone LG WSS experiments before application integration.

## References

- [Engineering instructions](../AGENTS.md)
- [Architecture](../docs/ARCHITECTURE.md)
- [Platform](../docs/PLATFORM.md)
- [Protocols](../docs/PROTOCOLS.md)
- [Controller platform decision](decisions/CONTROLLER_PLATFORM.md)
- [Original repository](https://github.com/djacobson/clonker-10000)
