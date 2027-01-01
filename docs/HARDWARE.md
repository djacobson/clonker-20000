# Hardware

## Clonker 10000

The original 1.8-pound fully loaded design uses a Pico 2 W and Cowbell screw terminals in a zippered case with an aluminum faceplate. Two Bourns encoders handle volume/mute and Custom Actions/run. A three-position selector chooses the room. Navigation, playback and the guarded Power Toggle control equipment. The guard protects a momentary command button, independent of the remote's supply.

CONFIG/RUN controls management access. Internal SERVICE/DEVICE selects CircuitPython storage ownership at boot. David confirms the installed display is a 1.3-inch 128×64 SH1106 I²C OLED. The parts list still describes an earlier SSD1306.

Two 18650 cells power the remote through a DFRobot DFR0969 with panel USB-C charging access. David confirms that **removing charging power still interrupts DFR0969 output and reboots the Pico**. [L11](PLATFORM.md#l11--power-and-persistence-qualification) reproduced this reboot on a bench Zero 2 W in NORMAL and HOLD. David also observed that an unloaded, fully off board in HOLD started and charged on wall charger connection and remained on after removal. Controller state alone cannot establish uninterrupted output.

## DFR0969 supply

DigiKey Electronics, 1738-DFR0969-ND, purchased November 9, 2026.
[DFRobot DFR0969](https://www.dfrobot.com/product-2578.html) specifications
below come from the owner-supplied summary of ChatGPT’s review of
`DFR0969_Web.pdf` and `4629101.pdf`. Neither PDF was available here for
independent inspection. Purchase identity does not establish board revision.

* Two 18650 cells. Use the same brand and similar voltages. Check polarity
  even if an acrylic insulating bottom plate is present. The newer revision
  adds that plate and reverse-polarity protection. A bottom plate is visible.
  Its material, board revision and reverse-polarity protection remain unconfirmed.
* Unzip the case to reach the supply button. The board can stay mounted.
* Rated 5 V / 2 A (3 A maximum, discouraged), 3.3 V / 1 A. Micro USB and
  USB-C charging inputs. Four LEDs indicate charge level and charging state.
  Overcharge and over-discharge protection. One short press starts output,
  two presses within one second stop it. Verify electrically.
* NORMAL shuts down at low output current. HOLD maintains output until
  manual shutdown or over-discharge protection. Exact current and discharge
  voltage thresholds, charging transition continuity and battery-side
  efficiency are unspecified.

**Use HOLD with the sole USB-A feed to Pi PWR IN.** Exclude other USB
and GPIO feeds. Keep SSH available and ample reserve. Never run to cutoff.
Follow the [accepted interim charging procedure](APPLIANCE.md#interim-charging-and-automatic-restart).
Insertion preserved operation in the assembled exercise. Charger removal
after ACT-confirmed halt produced an automatic cold start. HOLD does not
prevent power interruption. One observation establishes neither electrical
margins nor endurance or guaranteed future startup.

For manual foreground operation use Ctrl-C and confirm exit 0 before
Linux poweroff. A halted Pi can still draw power. On battery alone,
double-press OFF after confirmed halt and disconnect the USB-A feed
for physical isolation. David observed that double-press OFF has no
effect while charging. [Charger-connected recovery](APPLIANCE.md#recovery-with-the-charger-already-connected)
requires opening the case slightly to isolate the Pi first. Connecting
a charger can activate an off board. Check output before reconnection.

## Clonker 20000

The Zero 2 W now uses the physical controls, SH1106 and shared ground and 3.3 V WAGOs.
SERVICE/DEVICE is retired. Linux filesystem access and SSH remove its purpose.
Use the [085 bench checklist](../engineering/investigations/085_SURGERY.md)
for David’s confirmed views, WAGO topology, exact transfer order and gates.
[Linux pins.py](../clonker/controls/pins.py) governs all 23 signals.
Physical pin 9 returns the OLED,
25 and 39 return the buses and 17 supplies the retained OLED supply WAGO.

The [supervised battery procedure](../engineering/investigations/107_UNPLUGGED.md) excludes charger transitions and deep discharge. Battery halt, physical USB isolation, deliberate cold restart and fresh isolated input passed. Loaded voltage and button-only isolation remain unverified. The [transplant and USB first power](../engineering/investigations/085_SURGERY.md#owner-results) succeeded. The assembled Pi ran the qualified application on HOLD with SSH, live Denon, Roku and LG controls and diagnostic capture. Ground continuity and static resistance checks passed. The initial Up discontinuity prompted the [completed grouped acquisition investigation](../engineering/investigations/092_LIGHTER_TOUCH.md#owner-closeout). The [standalone monitor](../engineering/investigations/094_GRIP.md#owner-closeout) demonstrated controls with an accepted Custom Action rotation exception. Retain that encoder provisionally. The [physical SH1106 demo](../engineering/investigations/084_OLED.md#084-b--physical-oled-pass) passed. The owner completed [integrated GPIO and OLED qualification](../engineering/investigations/100_WAKES.md#owner-results) with simulated destinations.
[Live qualification](../engineering/investigations/105_GRADUATES.md) also
passed on direct USB power with the stock OLED transfer at a provisional
nominal 300 kHz. Battery and transition reliability remain open.

See the [hardware reuse investigation](../engineering/investigations/005_HARDWARE_REUSE.md) for part numbers, original GPIO assignments, evidence and staged checks.
