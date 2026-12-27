# Chapter 9 — Bringing the Clonker to Life

**Closed in Assignment 043.** David completed [integrated Pi qualification](investigations/040_INTEGRATED.md#owner-qualification)
on actual Den and Sunroom equipment with synthetic controls. All 25 stages
passed across revisions. Final application revision `fa6de6e` passed 297/297.
Keep the [original cancellation](investigations/041_CANCELLATION.md),
[HTTP correction](investigations/042_CANCELLATION.md) and [intermittent
Denon evidence](investigations/037_SYNTHETIC_CONTROLS.md) as history.

## Proposed Chapter 10 — LG networking qualification

For owner review only. Linux LG networking remains unqualified and the
CircuitPython LG networking Gremlin remains unresolved.

1. Review [historical protocols](investigations/003_DEVICE_PROTOCOLS.md),
   Clonker 10000 source, tests and failure evidence. Define reproducible
   success and recovery criteria for the G1 and C6H before implementation.
2. Qualify TLS and persistent WebSocket lifecycle on controlled peers,
   including disconnect, timeout, reconnection and cleanup.
3. With owner approval, qualify webOS SSAP registration and persistent
   pointer operation separately on G1 (WS) and C6H (WSS). Exercise idle
   reuse and recovery before mixed-device trials to isolate failures.

## Subsequent integration

- Production application orchestration, orderly shutdown and system service.
- Physical GPIO, switches and rotary encoders. Repeat synthetic boundary,
  room-change and saturation cases. Review [deferred enhancements](DEFERRED_ENHANCEMENTS.md)
  for Roku volume selection and the OLED room header during display abstraction.
- Configuration persistence and recovery, editor and CONFIG-only Test Remote.
- Flight Recorder integration. Consider aggregate Denon diagnostics with
  the owner. Retain [platform](../docs/PLATFORM.md) and [deployment](../docs/DEVELOPMENT.md)
  follow-up for power, storage and recovery.

Start with [AGENTS.md](../AGENTS.md), the [architecture](../docs/ARCHITECTURE.md)
and [application decisions](decisions/APPLICATION_ARCHITECTURE.md).
