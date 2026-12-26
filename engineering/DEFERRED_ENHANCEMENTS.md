# Deferred enhancements

Review at subsystem entry. Recording a request grants no implementation authority.

## DE-001 — Mute history reconciliation

**Deferred to adapter and dispatcher design.** Historical [actions.py](https://github.com/djacobson/clonker-10000/blob/main/firmware/clonker/actions.py) advances room/action `_toggle_next` after accepted mute and power toggles. Volume skips this bookkeeping. The owner reports implicit unmute on Denon and Roku. Source confirms the omission. Equipment behavior awaits independent verification.

When a successful volume adjustment implies unmute by device policy, set simulated mute history to OFF regardless of prior history (next direction ON) for the command's room and target only. Leave failed or uncertain commands alone. This records command history without claiming measured state. Review native Roku toggle separately from explicit Denon ON/OFF.

## DE-002 — Consistent OLED room header

**Deferred to OLED and UI design.** The owner favors the tiny room header above the large message in historical custom-action selection displays. Extend that style to all room-specific command messages through the OLED abstraction where practical. Consider the command's room when the selector has moved. Review exceptions for startup, configuration, global status and errors. Check fit and readability on the physical display.

## DE-003 — Optional Denon adaptive volume pacing

**Owner-approved near-term Denon completion review, after 030.** Keep Linux
transmission unpaced by default. If clean and uncomplicated, add a simple
internal engineering toggle in the Denon adapter. Preserve the Clonker 10000
algorithm including quadratic Attack Zone behavior, 50 ms baseline, 25 ms
minimum, gesture timing, reset logic and send interval enforcement. Keep
shared TCP and the HTML configuration editor unchanged. Qualify synthetic
timing first if useful, then test the physical rotary encoder.
