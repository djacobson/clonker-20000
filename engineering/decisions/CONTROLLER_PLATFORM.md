# Controller platform decision

**Status:** Accepted — December 2026. Design validation pending.

## Decision

Develop the Clonker 20000 on a Raspberry Pi Zero 2 W running Linux. Preserve the Clonker 10000 Pico 2 W / CircuitPython implementation as a working project and engineering reference. Replace the brain, not necessarily the body.

## Rationale

The original architecture proved useful in real daily remote operation. Complex manufacturer-specific network interfaces, especially encrypted WebSockets, motivate access to mature networking infrastructure and greater resources. The original intermittent WSS failure remains unresolved; Linux is a proposed alternative, not a demonstrated fix.

Continuing to improve CircuitPython remains a valid option for the first-generation project. The separate Linux generation allows experimentation without replacing that implementation.

## Tradeoffs and follow-up

Validate Linux networking and recovery independently, especially LG WSS, before building the application core. Reevaluate boot time, controlled shutdown, power consumption, physical GPIO and enclosure integration. Transfer behavior selectively, and avoid blindly importing microcontroller-specific infrastructure.
