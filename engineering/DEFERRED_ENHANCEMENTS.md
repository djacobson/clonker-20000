# Deferred enhancements

Review at subsystem entry. Recording a request grants no implementation authority.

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

**Implemented in [031](investigations/031_DENON.md), retained as a dormant reference.**
Use unpaced Linux operation by default. Select `Denon(adaptive_pacing=True)`
for historical timing. No routine comparison required.

## DE-004 — Roku volume selection

**Deferred pending a separately approved Roku Volume comparison.**
The [live session](investigations/105_GRADUATES.md) supports retaining
tap and hold behavior. It did not compare Volume strategies. **Standalone rotary acquisition is settled.** Compare native
managed holds (default fixed 100 ms braking) with experimental discrete
volume for feel, reversal, stopping and overshoot. See the [paired
trials](investigations/040_INTEGRATED.md#volume-observations). Keep the
compact adaptive braking experiment dormant. No hybrid strategy proposed.
Navigation and skip retain independent press-first and hold behavior.

## DE-005 — Custom Action IDs that match Fundamental Actions

**Deferred for configuration compatibility review.** Imported v5 recipes
can reuse a Fundamental Action ID. Dispatcher resolves the Fundamental
Action first. The [Test Remote](investigations/049_TEST_REMOTE.md) disables
Run for these ambiguous choices. Physical Run also blocks them. Evaluate editor and codec validation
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

**Time Snapshot implemented for review.** David authorized
[118 — Time Snapshot](assignments/118_TIME_SNAPSHOT.md). One physical
Custom slot shows frozen local time. Appliance acceptance remains open.
Other OLED ideas remain deferred.
