# Deferred enhancements

Review at subsystem entry. Recording a request grants no implementation authority.

## DE-001 — Mute history reconciliation

**Deferred to adapter and dispatcher design.** Historical [actions.py](https://github.com/djacobson/clonker-10000/blob/main/firmware/clonker/actions.py) advances room/action `_toggle_next` after accepted mute and power toggles. Volume skips this bookkeeping. The owner reports implicit unmute on Denon and Roku. Source confirms the omission. Equipment behavior awaits independent verification.

When a successful volume adjustment implies unmute by device policy, set simulated mute history to OFF regardless of prior history (next direction ON) for the command's room and target only. Leave failed or uncertain commands alone. This records command history without claiming measured state. Review native Roku toggle separately from explicit Denon ON/OFF.

## DE-002 — Consistent OLED room header

**Deferred to OLED and UI design.** The owner favors the tiny room header above the large message in historical custom-action selection displays. Extend that style to all room-specific command messages through the OLED abstraction where practical. Consider the command's room when the selector has moved. Review exceptions for startup, configuration, global status and errors. Check fit and readability on the physical display.
