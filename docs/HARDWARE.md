# Hardware

## Clonker 10000

The original 1.8-pound fully loaded design uses a Pico 2 W and Cowbell screw terminals in a zippered case with an aluminum faceplate. Two Bourns encoders handle volume/mute and Custom Actions/run. A three-position selector chooses the room. Navigation, playback and the guarded Power Toggle control equipment. The guard protects a momentary command button, independent of the remote's supply.

CONFIG/RUN controls management access. Internal SERVICE/DEVICE selects CircuitPython storage ownership at boot. David confirms the installed display is a 1.3-inch 128×64 SH1106 I²C OLED. The parts list still describes an earlier SSD1306.

Two 18650 cells power the remote through a DFRobot DFR0969 with panel USB-C charging access. David confirms that **removing charging power still interrupts DFR0969 output and reboots the Pico**. [L11](PLATFORM.md#l11--power-and-persistence-qualification) reproduced this reboot on a bench Zero 2 W in NORMAL and HOLD. David also observed that an unloaded, fully off board in HOLD started and charged on wall charger connection and remained on after removal. Controller state alone cannot establish uninterrupted output.

## Clonker 20000

The Zero 2 W now uses the physical controls, SH1106 and shared ground and 3.3 V WAGOs.
SERVICE/DEVICE is retired. Linux filesystem access and SSH remove its purpose.
Use the [085 bench checklist](../engineering/investigations/085_SURGERY.md)
for David’s confirmed views, WAGO topology, exact transfer order and gates.
[Linux pins.py](../clonker/controls/pins.py) governs all 23 signals.
Physical pin 9 returns the OLED,
25 and 39 return the buses and 17 supplies the retained OLED supply WAGO.

The [proposed supervised battery procedure](../engineering/investigations/106_HOMECOMING.md) excludes charger transitions and deep discharge. Integrated supply, halt and restart checks remain open. The [transplant and USB first power](../engineering/investigations/085_SURGERY.md#owner-results) succeeded. The battery board remains disconnected. Ground continuity and static resistance checks passed. The initial Up discontinuity prompted the [completed grouped acquisition investigation](../engineering/investigations/092_LIGHTER_TOUCH.md#owner-closeout). The [standalone monitor](../engineering/investigations/094_GRIP.md#owner-closeout) demonstrated controls with an accepted Custom Action rotation exception. Retain that encoder provisionally. The [physical SH1106 demo](../engineering/investigations/084_OLED.md#084-b--physical-oled-pass) passed. The owner completed [integrated GPIO and OLED qualification](../engineering/investigations/100_WAKES.md#owner-results) with simulated destinations.
[Live qualification](../engineering/investigations/105_GRADUATES.md) also
passed on direct USB power with the stock OLED transfer at a provisional
nominal 300 kHz. Battery and transition reliability remain open.

See the [hardware reuse investigation](../engineering/investigations/005_HARDWARE_REUSE.md) for part numbers, original GPIO assignments, evidence and staged checks.
