# Deferred enhancements

Review at subsystem entry. Recording a request grants no implementation authority.

## Owner decisions after Chapter 21

Chapter 21 remains closed.

| Status | Entries |
| --- | --- |
| Complete | DE-001, DE-002, DE-006 and the Time Snapshot portion of DE-007 |
| Shelved experiments | DE-003 and DE-004. Preserve implementations and findings. |
| Shelved, very low priority | DE-005. Preserve compatibility safeguards. |
| Open-ended | DE-007 remains available for future OLED ideas. |
| Retained on standby, dynamic priority | DE-008. Household behavior may raise priority from low to high. |
| Retained, low priority | DE-009 |

## DE-001 — Mute history reconciliation

**Implemented and [qualified in simulation](probes/qualify_035.py). [Router policy](probes/qualify_036.py) passed Denon loopback. [Roku](probes/qualify_038.py) passed loopback. [Live Denon reconciliation verified](investigations/040_INTEGRATED.md#volume-observations).** Historical [actions.py](https://github.com/djacobson/clonker-10000/blob/main/firmware/clonker/actions.py) advances room/action `_toggle_next` after accepted mute and power toggles. Volume skips this bookkeeping. Source confirms the omission. David physically verified implicit unmute on the Sunroom system through both [Roku HTTP VolumeDown via HDMI-CEC](investigations/030_ROKU_POST.md#owner-qualification--december-26-2026) and [direct Denon TCP MVDOWN](investigations/031_DENON.md#owner-equipment-qualification). The direct trial also captured the receiver’s `MUOFF` report.

An accepted volume command, including a recipe step, sets the next mute
direction to ON for that room and target. Use only existing toggle history.
See the [dispatcher contract](../docs/ARCHITECTURE.md#scheduling-and-execution-contract).

## DE-002 — Consistent OLED room header

**Implemented independently, approved in [080](investigations/080_MAPPING.md).** Use a small
room heading above large room-specific messages, including Custom Action
selection. Use the originating room for command feedback. David confirmed on the appliance at
`92b50cb` that CONFIG stays global across assigned room changes and RUN
restores the selected room heading. This closes the ordinary status issue.

## DE-003 — Optional Denon adaptive volume pacing

**Shelved.** David is satisfied with unpaced Linux volume control and
reports no problematic skidding. The experiments in [031](investigations/031_DENON.md)
established the trade-offs between pacing, responsiveness and skidding.
Preserve those findings and the dormant `Denon(adaptive_pacing=True)`
implementation for historical timing. Revisit only if a genuinely new
mechanism or practical need emerges.

## DE-004 — Roku volume selection

**Shelved.** David is satisfied with native managed volume holds with
fixed 100 ms braking. He has no current interest in further adaptive
braking or discrete volume experiments. Preserve both experimental
implementations and their findings. Revisit only if a genuinely new
mechanism or practical need emerges.

The [live session](investigations/105_GRADUATES.md) supports retaining
tap and hold behavior. It did not compare Volume strategies. **Standalone rotary acquisition is settled.**
The [paired trials](investigations/040_INTEGRATED.md#volume-observations)
remain the reference for feel, reversal, stopping and overshoot.
No hybrid strategy was proposed.
Navigation and skip retain independent press-first and hold behavior.

## DE-005 — Custom Action IDs that match Fundamental Actions

**Shelved — very low priority.** David has no current interest in
implementation. Preserve the existing safeguards. Imported v5 recipes
can reuse a Fundamental Action ID. Dispatcher resolves the Fundamental
Action first. The [Test Remote](investigations/049_TEST_REMOTE.md) disables
Run for these ambiguous choices. Physical Run also blocks them.

Any future compatibility review should consider editor and codec validation
together, including how existing files would load, edit and save without
losing recipes or changing the meaning of their IDs.

## DE-006 — Clonker 20000 recipe website

**Complete. Assignment 112 merged, published and accepted by David.**
[Independent library](../recipes/README.md) adapted from clonker-10000
c908b67. Both public starters pass the Linux v5 codec unchanged. Only
equipment and broadcast IPs changed in the recipe files for privacy.
[Offline Chromium check](probes/browser_recipes.py) covers the editor link,
selection, preview, download, cancelled and confirmed import, revision
retention and DE-005 collisions. [Publication checklist](../docs/DEVELOPMENT.md#recipe-publication).

## DE-007 — Further OLED ideas

**Open-ended.** Time Snapshot is complete. David accepted the physical Custom slot
for frozen local time in [Assignment 118](assignments/118_TIME_SNAPSHOT.md#appliance-acceptance).
Keep this entry permanently open for future OLED ideas from David.

## DE-008 — Runtime Reset

**Retained on standby — dynamic priority, currently low.** David wants to
preserve Runtime Reset as an operational recovery capability. Recent GPIO
and HTTP reliability improvements have reduced the immediate need.
Persistent or unexplained runtime misbehavior during ordinary household use
may prompt David to raise priority to high immediately. Reconsider priority
even before the root cause is known.

The proposed soft reset would affect only the application. It would
neither reboot Linux nor perform a factory reset.

- Capture and preserve diagnostic evidence before resetting transient state.
- Safely settle outstanding operations and managed holds while preserving
  delivery-certainty semantics.
- Preserve configuration, credentials, household state and Flight Recorder history.
- Reinitialize appropriate transient state, potentially including GPIO
  acquisition and decoding, network transports and other runtime subsystems.
  Consider making GPIO reset separately callable.
- Show global `RESETTING` feedback on the OLED. Restore normal status only
  after verifying normal operation.

Reset would require deliberate activation. Custom Action Shift + OK is a
possible manual trigger, subject to conflict and architecture review.
Exact scope, trigger, architecture and implementation remain undecided.
Proceeding requires separate owner authorization.

## DE-009 — LG webOS button holds

**Retained — low priority.** David wants to preserve the option of future
implementation. For architectural completeness, a future investigation
could explore native LG webOS key hold and repeat behavior. There is no
current household need or implementation pressure.
