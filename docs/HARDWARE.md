# Hardware

## Clonker 10000

The working 1.8-pound fully loaded remote houses a Pico 2 W and Cowbell screw terminals in a zippered case with an aluminum faceplate. Two Bourns encoders handle volume/mute and Custom Actions/run. A three-position selector chooses the room. Navigation, playback and the guarded Power Toggle control equipment. The guard protects a momentary command button, independent of the remote's supply.

CONFIG/RUN controls management access. Internal SERVICE/DEVICE selects CircuitPython storage ownership at boot. David confirms the installed display is a 1.3-inch 128×64 SH1106 I²C OLED. The parts list still describes an earlier SSD1306.

Two 18650 cells power the remote through a DFRobot DFR0969 with panel USB-C charging access. David confirms that **removing charging power still interrupts DFR0969 output and reboots the Pico**. The same transition remains untested with the Zero 2 W.

## Clonker 20000 plan

Retain the physical controls, SH1106 and shared ground and 3.3 V WAGOs.
Retire SERVICE/DEVICE. Linux filesystem access and SSH remove its purpose.
This leaves 21 inputs and two I²C signals. David confirmed both board
orientations and prefers one wire-by-wire transplant after standalone
checks. [080](../engineering/investigations/080_MAPPING.md) holds the
provisional mapping and approval gates. Match the transplant diagram to the
[BCM, header, terminal and color inventory](../clonker/controls/pins.py).

Battery operation depends on demonstrating supply continuity, controlled shutdown, storage recovery and measured runtime under Linux. No wiring, fit or power path has been approved or tested for this integration.

See the [hardware reuse investigation](../engineering/investigations/005_HARDWARE_REUSE.md) for part numbers, original GPIO assignments, evidence and staged checks.
