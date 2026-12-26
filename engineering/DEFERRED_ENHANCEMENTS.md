# Deferred enhancements

Review at subsystem entry. Recording a request grants no implementation authority.

## DE-001 — Mute history reconciliation

**Implemented and [qualified in simulation](probes/qualify_035.py). Router policy and equipment qualification remain open.** Historical [actions.py](https://github.com/djacobson/clonker-10000/blob/main/firmware/clonker/actions.py) advances room/action `_toggle_next` after accepted mute and power toggles. Volume skips this bookkeeping. Source confirms the omission. David physically verified implicit unmute on the Sunroom system through both [Roku HTTP VolumeDown via HDMI-CEC](investigations/030_ROKU_POST.md#owner-qualification--december-26-2026) and [direct Denon TCP MVDOWN](investigations/031_DENON.md#owner-equipment-qualification). The direct trial also captured the receiver’s `MUOFF` report.

For Fundamentals and Custom Action steps, when a successful volume adjustment implies unmute by device policy, set simulated mute history to OFF regardless of prior history (next direction ON) for the command's room and target only. Leave failed or uncertain commands alone. This records command history without claiming measured state. Review native Roku toggle separately from explicit Denon ON/OFF.

## DE-002 — Consistent OLED room header

**Deferred to OLED and UI design.** The owner favors the tiny room header above the large message in historical custom-action selection displays. Extend that style to all room-specific command messages through the OLED abstraction where practical. Consider the command's room when the selector has moved. Review exceptions for startup, configuration, global status and errors. Check fit and readability on the physical display.

## DE-003 — Optional Denon adaptive volume pacing

**Implemented in [031](investigations/031_DENON.md), physical comparison deferred.**
Use unpaced Linux operation by default. Select `Denon(adaptive_pacing=True)`
for historical timing. Compare rotary feel with actual controls when available.
