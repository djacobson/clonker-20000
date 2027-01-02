# Chapters 10–21 roadmap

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
operation. Keep full diagnostics enabled in production.

## Chapter 14 — The Monster Grows Fingers

[Mapping](../investigations/080_MAPPING.md) and the
[transplant](../investigations/085_SURGERY.md#owner-results) led to
[standalone control results](../investigations/094_GRIP.md#owner-closeout)
with a Custom Action rotation exception and a
[physical OLED pass](../investigations/084_OLED.md#084-b--physical-oled-pass).

## Chapter 15 — Physical integration complete

David accepted the [live production application baseline](../investigations/105_GRADUATES.md)
on direct USB power. The [application regression](../../docs/DEVELOPMENT.md#physical-application-regression),
[two Pi rounds with simulated destinations](../investigations/102_REFLEXES.md#two-completed-pi-rounds),
[physical comparisons](../investigations/103_FAST_LANE.md) and
[stock OLED trial](../investigations/104_STRIDE.md) document complementary
coverage and gaps. The owner closes the original plan at this coverage.
No further exploratory rotary campaign or tuning is scheduled.

## Chapter 16 — The Monster Comes Home

Design for portability. Deploy for the appliance. David selected a
self-contained /opt/clonker installation with conventional systemd
integration. Preserve the qualified Chapter 15 application.

Proposed sequence and [release gates](../investigations/106_HOMECOMING.md)

1. 106 — Read-only battery and deployment plan.
2. [107 — The Monster Unplugged](../investigations/107_UNPLUGGED.md) —
   completed supervised charger-free handheld operation on HOLD using
   manual launch and physical disconnection after halt.
3. [108 — The Monster Gets a Home](../../docs/APPLIANCE.md) — service and private-state tooling implemented.
4. [109 — The Monster Moves In](../investigations/109_MOVES_IN.md) —
   completed direct USB lifecycle, recovery and rollback qualification with isolated peers.
5. [110 — Production handheld qualification](../investigations/110_COMES_HOME.md) accepted by David for charger-free HOLD operation.

6. [111 — Lightweight maintenance and CONFIG shutdown](../investigations/111_TRICKS.md) in review. Pi maintenance passed. Revised policy demonstrated halt and cold start. David accepted the interim HOLD charging procedure.

Hardware, implementation, live contact and deployment require separate
approval. Scope charging continuity, power control, endurance and closeout
according to remaining needs.

## Chapter 17 — Complete

The [Shift investigation](../investigations/115_TWITCH.md) led to the
bounded rotary recovery proposal. Active Shift remains excluded.

## Chapter 18 — The Monster Learns to Keep Its Cool

David accepted [116 — Bounded Rotary Recovery](../investigations/116_COOL.md)
after Pi replay, deployment and physical acceptance. Household use subsequently
showed both selective recovery and global fallback.

## Chapter 19 — The Monster Learns to Push Buttons

[117 — Ordinary Button Acquisition Investigation](../investigations/117_BUTTONS.md).
Owner exercise and trace review complete. Proposed closeout without production changes.

## Chapter 20 — The Monster Learns to Tell Time

[118 — Time Snapshot](../assignments/118_TIME_SNAPSHOT.md) accepted and closed.

## Chapter 21 — The Monster Learns to Shake Hands

**Closed.** The [HTTP resilience](../investigations/119_HTTP_RESILIENCE.md)
and [cancellation](../investigations/121_HTTP_CANCELLATION.md) investigations
informed the Roku connection allowance and HTTP send safeguards. The owner
accepted [120 — Let TCP Be TCP](../assignments/120_LET_TCP_BE_TCP.md) and
[122 — The Monster Learns to Be Reliable](../assignments/122_RELIABLE.md#production-acceptance)
after all seven production checks passed. Ordinary household monitoring continues.
