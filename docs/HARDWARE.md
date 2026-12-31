# Hardware

## Clonker 10000

The original 1.8-pound fully loaded design uses a Pico 2 W and Cowbell screw terminals in a zippered case with an aluminum faceplate. Two Bourns encoders handle volume/mute and Custom Actions/run. A three-position selector chooses the room. Navigation, playback and the guarded Power Toggle control equipment. The guard protects a momentary command button, independent of the remote's supply.

CONFIG/RUN controls management access. Internal SERVICE/DEVICE selects CircuitPython storage ownership at boot. David confirms the installed display is a 1.3-inch 128×64 SH1106 I²C OLED. The parts list still describes an earlier SSD1306.

Two 18650 cells power the remote through a DFRobot DFR0969 with panel USB-C charging access. David confirms that **removing charging power still interrupts DFR0969 output and reboots the Pico**. The same transition remains untested with the Zero 2 W.

## Clonker 20000

The Zero 2 W now uses the physical controls, SH1106 and shared ground and 3.3 V WAGOs.
SERVICE/DEVICE is retired. Linux filesystem access and SSH remove its purpose.
Use the [085 bench checklist](../engineering/investigations/085_SURGERY.md)
for David’s confirmed views, WAGO topology, exact transfer order and gates.
[Linux pins.py](../clonker/controls/pins.py) governs all 23 signals.
Physical pin 9 returns the OLED,
25 and 39 return the buses and 17 supplies the retained OLED supply WAGO.

Battery operation depends on demonstrating supply continuity, controlled shutdown, storage recovery and measured runtime under Linux. The [transplant and USB first power](../engineering/investigations/085_SURGERY.md#owner-results) succeeded. The battery board remains disconnected. Ground continuity and static resistance checks passed. The initial Up discontinuity prompted the [completed grouped acquisition investigation](../engineering/investigations/092_LIGHTER_TOUCH.md#owner-closeout). Final [standalone controls](DEVELOPMENT.md#schrödingers-switches), physical SH1106 operation and production integration remain pending.

See the [hardware reuse investigation](../engineering/investigations/005_HARDWARE_REUSE.md) for part numbers, original GPIO assignments, evidence and staged checks.
