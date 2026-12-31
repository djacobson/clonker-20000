# Chapters 10–14 roadmap

The owner approved application infrastructure before LG in Assignment 044.
This supersedes the LG-first proposal in [043](https://github.com/djacobson/clonker-20000/pull/49).
The sequence below guides planning. Detailed architecture, implementation
choices and work orders still need owner review. Retain the
[application decisions](APPLICATION_ARCHITECTURE.md).

## Chapter 10 — Assembling the Monster

1. Review Linux production source for readability, read-only ([044](../investigations/044_READABILITY.md)).
2. Have the owner review and explicitly approve any individual improvements.
3. Assemble the production application, including initialization, orchestration and orderly shutdown.
4. Establish configuration persistence, replacement and recovery. Preserve v5 compatibility. Leave unchanged saves undisturbed and keep original destinations through cleanup on replacement.
5. Prefer an integrated configuration server with the existing HTML editor. Keep the listener confined to CONFIG.
6. Connect the CONFIG-only Test Remote to the actual dispatcher.
7. Qualify Denon and Roku in the integrated production application before requiring physical controls.

The [Chapter 9 trials](https://github.com/djacobson/clonker-20000/pull/49)
exercised real equipment with synthetic controls. Chapter 10 adds the
application lifecycle and administrative work to the workload.

[050 results and outstanding checks](../investigations/050_PI_SAFARI.md)
close the Denon/Roku integration phase. Compare Chapter 11 workloads with
the [pre-LG snapshot](../investigations/050_PI_SAFARI.md#pre-lg-baseline).

## Chapter 11 — The Gremlin’s Last Stand

Use the production editor, persistence and Test Remote for LG development.
Preserve the generic pairing interface with registration and
credentials owned by the adapter. This avoids building temporary equivalents.
Keep one shared LG webOS adapter and report two qualification targets separately.

| Equipment | Transport | Port | Owner observations on Clonker 10000 |
|---|---|---:|---|
| Older Sunroom LG G1 | WS | 3000 | Exceptionally reliable. The Gremlin was never observed here. |
| Newer Den LG C6H | WSS/TLS | 3001 | Intermittent production failures. |

Extensive standalone CircuitPython trials rarely reproduced the Den failures.
Restoring application execution context and scheduling made reproduction
easier, though still intermittent. Resource constraints and execution context
are strong suspects. No single cause was established. The two sets also
differ in equipment, so the comparison cannot isolate TLS. Linux removes
many CircuitPython constraints and changes networking, TLS and WebSocket
implementations. The historical Gremlin remains unresolved.

[060](../investigations/060_LG.md#owner-supervised-pi-closeout) established
pairing and registration on both sets. [061](../investigations/061_LG.md#owner-pi-closeout)
completed controlled Pi qualification of the pairing feedback revision.
Cloud Chromium passed. Optional Pi Chromium and iPad Safari checks remain deferred.

## Chapter 12 — The Gremlin’s Natural Habitat

[063 Pi discovery](../investigations/063_LG_POINTER_DISCOVERY.md#owner-pi-closeout)
passed. [064 retained connections](../investigations/064_LG_POINTER_LIFECYCLE.md#owner-pi-closeout)
passed controlled cloud and Pi qualification. Preserve [D1–D15](APPLICATION_ARCHITECTURE.md#lg-pointer-ownership).
[065](../investigations/065_LG_PHYSICAL_DISCOVERY.md#owner-physical-closeout)
qualified one discovery per TV. [066](../investigations/066_LG_PHYSICAL_CONNECTION.md#owner-closeout)
passed controlled Pi and both quiet physical dual-socket gates. David approved
[D19–D23](APPLICATION_ARCHITECTURE.md#lg-pointer-ownership).
[067 button and warm reuse](../investigations/067_LG_PHYSICAL_POINTER.md#owner-closeout)
passed on both models. [068](../investigations/068_COEXISTENCE.md#owner-closeout)
confirmed independent cold and warm overlap. [069](../investigations/069_VINES.md)
retires the drain. [070](../investigations/070_PICTURE.md#owner-pi-closeout)
qualified both published cycles on Pi loopback. [071](../investigations/071_APPLICATION.md#owner-pi-closeout)
qualified the full application on Pi loopback. [Physical cycles and integrated endurance](../investigations/072_DANCE.md)
passed on both TVs, closing Chapter 12 with 072. No historical Gremlin
signature appeared in this workload. Earlier scheduling excursions remain
open and nonblocking.
Equipment work requires separate authorization.

### Qualification strategy and continuing reliability work

Keep results and failures separate at each level for each target.

1. **Standalone transport.** Exercise WS and WSS/TLS establishment, idle reuse,
   timeout, disconnect, cleanup and reconnection under controlled conditions.
2. **Equipment and adapter.** On each actual television exercise pairing,
   registration, SSAP commands, pointer operation, idle reuse and recovery.
   Distinguish protocol results from observed television behavior.
3. **Integrated production application.** Exercise the real application loop,
   dispatcher, Dumb Queue, configuration server, Test Remote and concurrent
   adapters. Include RUN operation and CONFIG sessions with the server active.
   Record workload, mode, equipment, duration and failure context.

For integrated runs combine repeated Den Picture Cycles with interleaved
Denon and Roku commands. Alternate WS and WSS operations across room changes.
Include long idle periods followed by LG operations. During CONFIG exercise
page activity, Test Remote commands, saves and configuration replacement.
Repeat combinations in extended mixed-device runs.

Observe process CPU, resident memory, file descriptors, sockets, outstanding
tasks and event-loop responsiveness (including late timers) across idle,
load, recovery and drain. Correlate excursions with the command sequence
and connection history. Repeat relevant integrated trials with physical
controls and Flight Recorder enabled when available.

Standalone success is necessary but insufficient. Neither transport nor
adapter passes establish resolution. Report the exposure and limits of
even a clean integrated run given the intermittent history.

## Production observability and physical controls

Chapter 13 closed with owner acceptance of 073–079 through PR #84.
[079](../investigations/079_WEIGHING.md) records Pi costs and simulated
operation. Keep full diagnostics enabled through physical qualification.

## Chapter 14 — The Monster Grows Fingers

[Mapping](../investigations/080_MAPPING.md) and the
[transplant](../investigations/085_SURGERY.md#owner-results) led to
[standalone control results](../investigations/094_GRIP.md#owner-closeout)
with a Custom Action rotation exception and a
[physical OLED pass](../investigations/084_OLED.md#084-b--physical-oled-pass).

## Chapter 15 — Physical integration

Reuse the standalone evidence above and the
[hardware-free application regression](../../docs/DEVELOPMENT.md#physical-application-regression).
No further exploratory rotary campaign. Keep the installed encoders,
provisional 300 kHz bus, 100 ms governor and diagnostic defaults. Selective kernel
edge suppression stays disabled pending separate platform evidence and review.

### Original Pi plan

See [two completed rounds](../investigations/102_REFLEXES.md#two-completed-pi-rounds) for actual coverage and gaps.

Use direct USB wall power with the battery board disconnected. Use isolated
fake destinations only. Confirm the exact approved revision, fake endpoints
and no household traffic before running.

1. Check verified rooms, Fidget Mode, unassigned positions, CONFIG, D42,
   independent diagnostic downloads and RUN isolation. Check sleep, wake,
   holds, room changes, saves while held and release to original owners.
2. Compare normal Volume response and rapid local Custom selection with
   idle, slow and unavailable peers. Check for unnecessary inhibition.
   Record GPIO monotonic edge to admission latency, loop lateness and CPU
   overhead at comparable rates with and without mixed command/display
   load. Separate debounce from dispatch delay. Report sample counts,
   distributions, worst cases, admission failures and visible lag.
3. Correlate input and terminal evidence with timed panel observations.
   Measure publication to presentation latency and coalescing, including
   final choices, actual alert holds, overlap and replacement. Verify
   inversion, accurate Done, partial/uncertain execution, cleanup failure
   and readable room and action identity. Check the first command after idle.
4. Inject a demonstrably localized fault. Verify healthy controls including
   Volume continue, then test wider inhibition, guarded rejoin, deliberate
   Custom reselection and normal responsiveness following recovery.
5. Check exit and reopen. Qualify driver timeouts on an isolated approved
   bus-fault fixture before promising bounded shutdown. If an OS transfer
   can hang indefinitely, review process isolation and supervisor recovery
   with the owner. A timed thread join cannot reclaim a blocked bus.

### Proposed live phase — separate equipment approval required

Use the [consolidated owner session](../investigations/104_STRIDE.md#one-live-session).
Agree on systems, commands, safe levels, limits and stop conditions first.
Exercise physical gestures and releases across rooms, safe saturation,
Volume reversals and concurrent commands. Select and run actual physical
Custom Action Picture Cycles on **both LG televisions**. Compare OLED
feedback and command/cleanup evidence with owner-observed screen changes.
Verify shutdown. Defer service installation, battery work and optional tuning.
