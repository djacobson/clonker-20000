# Chapter 9 — Bringing the Clonker to Life

**Assignment 036.** [Device Router](../docs/ARCHITECTURE.md#device-router)
integrates Denon, generic HTTP and Wake-on-LAN. See the [transfer and
qualification record](investigations/036_DEVICE_ROUTER.md). Assignment
035 merged in PR #41. PR #42 review preserves completed TCP writes
through interruption and retains sequential HTTP reuse. See the
[candidate adapter lifecycle](../docs/ARCHITECTURE.md#candidate-pattern-for-asynchronous-adapters)
before Roku and LG integration. Synthetic input is next. No deployment or live tests.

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

**Configuration.** Retain prepared commands and their original devices
for accepted work. Keep selection and simulated history outside the snapshot.
Run the non-interactive [configuration suite](probes/qualify_033.py) with
`python -B -m unittest -v engineering.probes.qualify_033` from repository root.

Use the [ordered catalog](../clonker/devices/device_types.py) for editor metadata.

**Queue and dispatch.** Run
`python -B -m unittest -v engineering.probes.qualify_035` from root.
Keep the [queue decision](decisions/APPLICATION_ARCHITECTURE.md#5107--dumb-queue).
Supply conflict groups, readiness wakeups and acceptance evidence. Preserve
cleanup fences and release obligations independently of disposable work.

**Routing and feedback.** Bind router wake before admitting work. Retain
the original snapshot until dispatcher and router close. Exercise room
changes, saturation, no-op inputs, slow peers and local feedback with
synthetic controls. Run `python -B -m unittest -v engineering.probes.qualify_036`.
Roku and LG remain unsupported except for endpoint-independent wake.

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
- The [Denon cancellation fixture](investigations/023_PI_QUALIFICATION_DENON_ASYNCIO.md#peer-synchronization)
  now joins its reader before checking commands. Retain EVENT and POLL
  cancellation coverage during integrated qualification.
- Sustained mixed traffic, integrated controls and physical rotary comparison
  remain unqualified. Revisit CPU, timer delay and feedback under load.
- TLS, WS, WSS, LG adapter, full configuration editor, physical controls
  and Flight Recorder integration follow later. Retain [platform](../docs/PLATFORM.md)
  and [deployment](../docs/DEVELOPMENT.md) references for storage, recovery,
  power and hardware follow-up.
