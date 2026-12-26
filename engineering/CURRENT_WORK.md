# Chapter 9 — Bringing the Clonker to Life

**Start with immutable runtime configuration.** Assignment 032 closes the
standalone TCP and ordinary HTTP qualification checkpoint. This roadmap
sets the approved order. Each implementation needs its own assignment.

Read [AGENTS.md](../AGENTS.md), the [application decisions](decisions/APPLICATION_ARCHITECTURE.md)
and [deferred enhancements](DEFERRED_ENHANCEMENTS.md). Review the relevant
[Clonker 10000](https://github.com/djacobson/clonker-10000) source, tests
and history before each subsystem. Apply the source readability guidance
to new or naturally revisited modules. Leave qualified transports alone
for cosmetic changes.

## Approved sequence

1. Immutable runtime configuration
2. Dumb Queue
3. Action dispatcher
4. Device router
5. Synthetic control input
6. Production Roku adapter
7. Integrated Denon and Roku qualification

## Implementation guidance

**Configuration.** Preserve Clonker 10000 v5 JSON compatibility. Start
with existing files at startup. Load, validate, normalize and prepare
efficient immutable structures outside command execution. Keep room and
Custom Action selection fast without repeated parsing or validation.
Support unused rooms and valid no-op actions, including a whole no-op
room (Fidget Mode). Allow future atomic replacement of the active snapshot.
Keep live sessions and gesture history separate. Defer the HTML editor.

**Queue and dispatch.** Review the original Dumb Queue and dispatcher
source against [historical behavior](investigations/002_APPLICATION_ARCHITECTURE.md).
Reconcile the 16-slot and 128 references and storage differences from
source before choosing capacity or representation. Keep admission bounded
before task creation and the queue independent of configuration. Preserve
useful ordering, fairness and completion semantics. Time Custom Action
waits from acceptance and return continuations to the tail even at zero
wait. Let independent owners progress concurrently.

**Routing and feedback.** Dispatch decides when, routing selects the target
and adapters own device policy. Preserve generic HTTP without mandatory
device interpretation. Reuse Denon TCP for matching Custom Actions. Never
retry an uncertain TCP send over HTTP. Keep pending work and active holds,
including releases, on their original targets across room changes. Keep
local selection and OLED feedback independent of network progress.
Implement DE-001 in the dispatcher with device-specific semantics. Track
simulated history separately from verified state. Exercise room changes,
saturation, no-op inputs and slow peers with synthetic controls.

**Roku.** Use [029](investigations/029_ROKU_TRANSFER.md) for behavioral
transfer. Retain shared HTTP endpoint ownership, persistent sequential
reuse with provisional one-second retention, press-first navigation,
native holds, fixed 100 ms demand braking, local demand extensions and
release before reversal. Maintain holds independently even with an empty
queue. Bound defensive releases, respect retirement fences and never
replay uncertain commands. Keep adaptive braking as a dormant experiment
where simple and independently testable. Leave [029 owner decisions](investigations/029_ROKU_TRANSFER.md#owner-review-before-committing-design)
open, including conflict scope, overload, cleanup and raw key handling.

## Completed standalone qualification

- [031](investigations/031_DENON.md) records owner Pi regression on clean
  main `6b8274e` (PR #37). All 120 passed, no ResourceWarnings observed,
  one 101 ms asyncio slow-task diagnostic. Listener cleanup qualified on
  cloud and Pi. Use nonblocking Session with EVENT by default, POLL optional.
- David completed 23 unpaced TCP transmissions in five Sunroom AVR-X1800H
  trials. Keep Denon unpaced by default with internal adaptive pacing
  available. Short bursts succeeded. Write completion preceded receiver
  reports. Sustained rates and immediate Denon reversal remain unqualified.
- [026/027 Pi HTTP](investigations/026_PI_HTTP.md) passed loopback.
  Preserve [HTTP limits](../docs/NETWORKING_API.md#ordinary-asynchronous-http).
  Owner Roku probes passed [102 GETs](investigations/028_ROKU_HTTP.md)
  and [33 POSTs](investigations/030_ROKU_POST.md). Only Sunroom covered
  every POST stage. Both Roku via HDMI-CEC and direct Denon TCP showed
  implicit unmute. Direct Denon also reported `MUOFF`.

## Open and subsequent work

- **Owner review proposal.** Consider historical aggregate Denon diagnostics
  during Flight Recorder integration. No decision yet.
- Mixed traffic, integrated queue behavior and physical rotary comparison
  remain unqualified. Revisit CPU, timer delay and feedback under load.
- TLS, WS, WSS, LG adapter, full configuration editor, physical controls
  and Flight Recorder integration follow later. Retain [platform](../docs/PLATFORM.md)
  and [deployment](../docs/DEVELOPMENT.md) references for storage, recovery,
  power and hardware follow-up.
