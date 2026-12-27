# Chapter 9 — Bringing the Clonker to Life

**Assignment 042 — [HTTP cancellation and resumption](investigations/042_CANCELLATION.md).**
Owner approved D1–D8 after [041](investigations/041_CANCELLATION.md), PR #47.
Cloud changes pending review and owner deployment. Chapter 9 remains open.
[040](investigations/040_INTEGRATED.md) paused on Pi Zero 2 W at `53d8f9b`.
Owner reports 279/279 regression and 21/25 live passes including all volume
pairs and mixed. Keep private `~/040-cancel-9891.json` unchanged. First
Right was 200 / UNCERTAIN, effect unknown. No second Right or Home.
After review follow the [runbook](investigations/040_RUNBOOK.md) for Pi
regression through 042, cancel, shutdown, sustain and finally both rooms.
Review each artifact before continuing. No volume strategy changes or repeats.
Keep [037 intermittent Denon evidence](investigations/037_SYNTHETIC_CONTROLS.md)
and preserve the CONFIG-only Test Remote for the editor port.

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
7. Gesture integration (039)
8. Integrated Pi Zero Denon and Roku qualification (040)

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
the original snapshot until dispatcher and router close. Repeat synthetic room
changes, saturation, no-op inputs, slow peers and local feedback with
physical controls. Run `python -B -m unittest -v engineering.probes.qualify_036`.
LG remains unsupported except for endpoint-independent wake.

**Gestures.** Use [normalized edges](../docs/ARCHITECTURE.md#normalized-button-gestures)
for press-first arrows and skips. Keep one Controls per Dispatcher, bind
router wake and stop input before dispatcher then router close. Distinguish
press, admission, eligibility, peer receipt, acceptance and physical response.
Repeat boundary, saturation, release retry, cancellation and room-change
cases on Pi. Retain [029](investigations/029_ROKU_TRANSFER.md) as history.

**040 integrated qualification.** Measure mixed Pi load, timer lateness,
admission age, repeated direction changes, stop and overshoot, shared
aliases, HTTP reuse and Denon progress. Set safe model-specific fixtures
and independent recovery before owner equipment trials. Keep fixed 100 ms
braking and provisional one-second reuse. No detent shedding policy.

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
- Live sustained mixed traffic, physical controls and rotary comparison
  remain unqualified. Revisit CPU, timer delay and feedback under load.
- TLS, WS, WSS, LG adapter, full configuration editor, physical controls
  and Flight Recorder integration follow later. Retain [platform](../docs/PLATFORM.md)
  and [deployment](../docs/DEVELOPMENT.md) references for storage, recovery,
  power and hardware follow-up.
