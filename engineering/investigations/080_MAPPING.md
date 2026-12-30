# 080 — Mapping the Nervous System

Chapter 14 — The Monster Grows Fingers · Engineering review at Linux
`0b407ca` · **Provisional. No wiring or implementation approval.**

David approved the general approach and provisional allocation subject
to the platform and electrical gates below. Moving SPI-labelled wires now buys nothing if SPI
is unused. Keeping the serial pair together preserves a recovery option.
The owner has confirmed both views, retention of the controls, SH1106 and
WAGOs, and retirement of SERVICE/DEVICE. Linux storage and SSH remove its
purpose. No reservation, emulation or boot switch.

## What the original actually does

Source review against [Clonker 10000 c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/clonker)
(paths below relative to that directory), following [005](005_HARDWARE_REUSE.md)
at its earlier revision. These are code observations, not new measurements.

* **Wiring.** `controls/pins.py` holds developer integer assignments.
  `../boot.py` alone samples GP17 once, high for USB ownership, low for
  firmware write access, then releases it. Display bus construction lives
  in `display/oled.py`. Keep one Linux pin inventory including bus roles.
* **Press.** `controls/buttons.py:Button.initialize/poll` samples actual
  startup levels into both raw and stable state. Each change restarts a
  monotonic timer. Open high, grounded low, 30 ms stable both ways except
  10 ms release for the four arrows and both skips
  (`controls/physical.py:initialize`). A held startup button generates no
  press. Power Toggle is a guarded equipment action. OK is Select.
  Home, Back, Play/Pause, Select, Power, mute and Run fire on press only.
  The old sleep manager consumes a wake press. OLED idle alone should
  never consume a Linux command.
* **Gesture.** `physical.py:134–162,464–635,855–885` puts the same six in
  HOLD_BUTTONS and NAV_BUTTONS with NAV_PRESS_FIRST enabled. Despite
  [hardware design §8.3](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/HARDWARE_DESIGN.md#83-six-roku-hold-capable-buttons)
  describing immediate keydown, send an ordinary tap on press, then
  promote a continuing eligible press at 250 ms. This can add an initial
  step. Blank target/command skips, failed admission must prevent promotion,
  Generic HTTP gets one activation. Short release sends nothing. Native
  release retains original device and command across room changes. Failed
  releases are retained for retry before further promotion.
* **Knobs.** `controls/encoders.py:Encoder` seeds AB with A high bit.
  00 → 01 → 11 → 10 → 00 adds four, reverse subtracts four. Repeated
  samples do nothing, backtracking cancels, diagonal jumps clear partial
  travel. Emit one signed step at ±4 and reset. Both use four and neither
  reverses despite configurable 1/2/4 and reverse (the “future” comment in
  physical.py is stale). Polling can miss movement during blocking work.
  `physical.py:375–458,886–956` maps clockwise to volume-up, reverse to
  volume-down, push to mute-toggle. Repeated volume feedback extends idle.
  Custom steps wrap locally in room order, including empty-list handling.
  Room/configuration changes reset the index. Push submits the selected ID,
  acknowledging acceptance by inversion. Selection alone never executes.
* **Selector.** `controls/selectors.py` takes one uniquely grounded
  position immediately at initialization or starts with none. Changes
  require 50 ms continuous unique low. Breaks and overlaps reset the
  candidate and retain the last valid room. A real but missing room is
  distinct from electrical ambiguity. The caller displays UNASSIGNED.
* **Management.** `controls/switches.py` reads GP18 directly without
  debounce. Override wins, otherwise use physical low CONFIG/high RUN
  (comment calls polarity provisional), simulated if unassigned. An open
  wire looks like RUN. Both modes allow equipment actions.
  `physical.py:244–374,770–804` requires actual physical CONFIG and real
  debounced transitions 2 → 3 → 2 → 3 → 2 → 3 within ten seconds from
  the first change. Startup position does not count. Mismatch or leaving
  physical CONFIG resets progress. After timeout a new 2 can start again.
  The original shows REBOOTING!, waits, tries a manual snapshot and
  reloads/resets. The separate 1/2 alternating sequence toggles sleep.
  Linux preserves only recognition of the 2/3 sequence and uses the
  event for OLED humor under revised D42.
* **Pixels.** `display/oled.py:21–88,142–249,254–396` uses 0x3C,
  400 kHz, two-column offset and a small uppercase bitmap alphabet
  including :) and :( as single glyphs, ? fallback and final dot on
  truncation. Center 21 small cells (6 px pitch) on page 1 over ten
  double-size cells (12 px pitch) on pages 4–5, or large alone on 3–4.
  Clear obsolete pages on layout switches. One dirty request replaces
  pending text. Changed content or explicit reset clears acknowledgment.
  Inversion persists independently of redraw. Repeated content refreshes
  activity, touch avoids bus traffic. Limit dirty refresh to one per
  100 ms. At 15 s idle restore normal polarity and turn off, wake on text.
  This is idle expiry, not a FIFO or per-message countdown.
  `_log_custom_selection` shows the name alone, as does Run. The small
  ROOM n heading appears on room changes. DE-002 extends that treatment.
  [Parts list and installed controller differ](005_HARDWARE_REUSE.md)
  (older SSD1306 versus 128×64 SH1106).

[Standalone tests](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/tests)
include hardware/test_buttons, test_physical_button, test_rotary_encoder
and test_oled for isolated inputs and display, plus system/test_oled_rendering
for simulated page RAM, inversion, expiry and wake. Reuse the cases.
[Development history](https://github.com/djacobson/clonker-10000/blob/c908b67/docs/DEVELOPMENT_HISTORY.md#L13469-L13495)
reports ~66% lower sampled heap drawdown and ~27% shorter benchmark time
with reusable buffers, yet the TCP fault recurred. Linux need not inherit
the packet workspace or cooperative polling loop.

## Transfer sheet for review

Both faces as David sees them, row 01 at top. Inverted Cowbell below
Zero HAT (HDMI top, power USB bottom, connectors left). L is odd on the
Zero, R even. Draw from source row to destination row within the named
bank except traced supplies/returns. Numbers in the BCM column are line
numbers on the SoC controller. A0–A2 are digital. Dashes mean no assigned
destination. G and V are trace points resolved below, **not** permission
to move every ground or add feeds.

| Source | Cowbell | Function | Zero row | BCM | Header | HAT |
|---|---|---|---|---:|---:|---|
| L01 | GP15 | Down | L04 | 4 | 7 | IO4 |
| L02 | GP14 | Up | L06 | 17 | 11 | IO17 |
| L03 | GND | G | — | — | — | — |
| L04 | GP13 | Custom Action Run | L07 | 27 | 13 | IO27 |
| L05 | GP12 | Custom B | L08 | 22 | 15 | IO22 |
| L06 | GP11 | Custom A | L10 | 10 | 19 | MOSI |
| L07 | GP10 | Mute | L11 | 9 | 21 | MISO |
| L08 | GND | G | — | — | — | — |
| L09 | GP9 | Volume B | L12 | 11 | 23 | SCLK |
| L10 | GP8 | Volume A | L15 | 5 | 29 | IO5 |
| L11 | GP7 | Room 3 | L16 | 6 | 31 | IO6 |
| L12 | GP6 | Room 2 | L17 | 13 | 33 | IO13 |
| L13 | GND | G | — | — | — | — |
| L14 | GP5 | OLED SCL/SCK | L03 | 3 | 5 | SCL |
| L15 | GP4 | OLED SDA | L02 | 2 | 3 | SDA |
| L16 | GP3 | Room 1 | L18 | 19 | 35 | IO19 |
| L17 | GP2 | Power Toggle | L19 | 26 | 37 | IO26 |
| L18 | GND | G | — | — | — | — |
| L19 | GP1 | No transfer | — | — | — | — |
| L20 | GP0 | No transfer | — | — | — | — |
| R01 | GP16 | Left | R06 | 18 | 12 | IO18 |
| R02 | GP17 | SERVICE/DEVICE retired, isolate | — | — | — | — |
| R03 | GND | G | — | — | — | — |
| R04 | GP18 | CONFIG/RUN | R08 | 23 | 16 | IO23 |
| R05 | GP19 | Right | R09 | 24 | 18 | IO24 |
| R06 | GP20 | OK | R11 | 25 | 22 | IO25 |
| R07 | GP21 | Back | R12 | 8 | 24 | CE0 |
| R08 | GND | G | — | — | — | — |
| R09 | GP22 | Home | R13 | 7 | 26 | CE1 |
| R10 | R | No transfer | — | — | — | — |
| R11 | A0 | Skip Back GP26 | R16 | 12 | 32 | IO12 |
| R12 | A1 | Play/Pause GP27 | R18 | 16 | 36 | IO16 |
| R13 | GND | G, verify AGND | — | — | — | — |
| R14 | A2 | Skip Forward GP28 | R19 | 20 | 38 | IO20 |
| R15 | Vr | No transfer | — | — | — | — |
| R16 | 3V | V | — | — | — | — |
| R17 | EN | No transfer | — | — | — | — |
| R18 | GND | G, verify return identity | — | — | — | — |
| R19 | VS | No transfer | — | — | — | — |
| R20 | VB | No transfer | — | — | — | — |

For the diagram annotate each populated G by continuity to shared bus A
→ L05/9 GND, bus B → L13/25 GND, or separate OLED → R03/6 GND if
present. Trace V to shared 3.3 V WAGO → L09/17 3V3 and independent OLED
VCC → L01/1 3V3 if separate. If fed from the WAGO, retain that branch
and leave pin 1 free. Same rule for shared OLED return and pin 6.
Record actual fan-out before drawing lines. Never parallel extra feeds
by inference. Check R13 (Pico analog ground vicinity) against the board.

**Static audit.** 13 switches including the two pushes + 4 phases + 3
room contacts + 1 mode = 21 inputs. With I²C, 14 left and 9 right
signals, all 23 BCM and physical positions distinct. Header row n gives
2n−1 or 2n. Only the bus pair doubles back up the left bank. Check slack
there first. Five possible power/return destinations are distinct from
each other and the signals. Of 26 usable BCM2–27, spare 14/TXD/8,
15/RXD/10 and 21/IO21/40. Exclude IDSD/IDSC BCM0/1 pins 27/28 and
both 5 V pins 2/4. See [header and electrical references in 005](005_HARDWARE_REUSE.md#zero-2-w-constraints).

## Linux allocation and safety

[BCM2835 peripherals, GPIO chapter and reset table](https://datasheets.raspberrypi.com/bcm2835/bcm2835-peripherals.pdf)
give the legacy pad baseline for this BCM2710-class Zero, distinct from
Pi 5 RP1. Expect reset inputs, weak pulls up on 0–8 and down on 9–27.
Thus 4/5/6/7/8 tend high, all other contact lines tend low even open.
BCM2/3 have fixed board pull-ups around 1.8 kΩ to 3.3 V. Firmware,
boot settings, pinctrl and drivers can change pulls, direction and mux
before userspace. A permanently grounded room or CONFIG contact, encoder
phase or held button against a driven high output can short a pad.
Software debounce cannot protect it. Check cold boot, restart, halt and
post-release behavior before connecting. Never drive contacts, even briefly.

| Potential owner | Review consequence |
|---|---|
| I²C1 BCM2/3 | Reserve for kernel bus and i2c-dev only. Check bus alias, speed, display driver/address claims and BCM3 wake/shutdown overlays. A stuck clock can interfere with halt/wake. |
| SPI0 BCM7–11 | Both selects, MISO, MOSI and clock are needed as inputs. Even an idle chip select can drive high. Require unused SPI and no matching mux or consumers. |
| SPI1 / PCM / PWM | Check SPI1 on 16–21, PCM/I²S on 18–21, PWM on 12/13/18/19 including sound overlays. Check alternate serial routing too. |
| GPCLK, 1-Wire and overlays | Especially BCM4 clock or w1-gpio, plus GPIO keys, LEDs, fans, IR, shutdown, poweroff, hogs and explicit firmware gpio directives on any line. |
| UART | Leave 14/15 available for console/debug. Firmware, Bluetooth routing and serial getty affect availability. TX can idle high. Spare does not mean safe to ground. |

Linux has no general preference for contiguous numbers or adjacent phases.
All four phases need both edges on one interrupt-capable controller.
Kernel pin ownership and actual burst fidelity matter more than terminal
labels. A free character line alone does not prove GPIO mux or boot safety.
Check [overlay definitions](https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README)
against the installed version. Resolve conflicts first, reconsider individual
pins only if a required function must stay. No assumption that a HAT is
passive until its revision and continuity are checked.

### Owner inventory before approval

Run once on the standalone Pi as the intended service user in the intended
Python environment. Read only, no line requests, bus probes, sudo or
equipment commands. Keep output private and redact identifiers before
sharing. Missing tools, denied reads and included files left unexamined
are evidence gaps. Repeat after separately approved platform changes.

```sh
(
tr -d '\0' </proc/device-tree/model; echo
uname -srmo
grep -E '^(PRETTY_NAME|VERSION_CODENAME)=' /etc/os-release
id
ls -l /dev/gpiochip* /dev/i2c-* /dev/serial* /dev/spidev*
for f in /boot/firmware/config.txt /boot/config.txt; do
  if test -r "$f"; then
    echo "$f"
    grep -Ei '^[[:space:]]*(\[|include|dtparam|dtoverlay|gpio|enable_uart|device_tree|force_eeprom_read)' "$f"
  fi
done
tr ' ' '\n' </proc/cmdline | grep -E '^(console=|earlycon)'
systemctl list-units --all 'serial-getty*' --no-pager
for cmd in 'dtoverlay -l' 'gpiodetect' 'gpioinfo --version' 'gpioinfo' 'i2cdetect -l'; do
  echo "$cmd"; $cmd
done
if command -v pinctrl >/dev/null; then pinctrl get 0-27
else raspi-gpio get 0-27; fi
ls -l /sys/bus/i2c/devices/
for f in /sys/kernel/debug/pinctrl/*/pinmux-pins; do
  if test -r "$f"; then cat "$f"; else echo "unavailable $f"; fi
done
dpkg-query -W 'gpiod' 'libgpiod*' 'python3-*gpio*' 'python3-luma*' 'python3-pil' 'python3-smbus*'
python3 -B - <<'PY'
import sys, importlib.metadata as m, importlib.util as u
print(sys.executable, sys.version, sys.prefix, sys.base_prefix)
for name in ('gpiod','gpiozero','lgpio','luma','PIL','smbus2'):
    print(name, u.find_spec(name))
for name in ('gpiod','gpiozero','lgpio','luma.core','luma.oled','Pillow','smbus2'):
    try: print(name, m.version(name))
    except m.PackageNotFoundError: print(name, 'no distribution metadata')
PY
)
```

Identify the SoC chip by label and line names, confirm offset→BCM including
all 21 free inputs, permissions, bus adapter and expected SDA/SCL mux.
Review active conditional sections and follow includes locally. Overlay
listing alone misses firmware configuration. Inventory cannot prove edge
support, effective bias, early transients or electrical limits. Missing
I²C or occupied lines block transplant until resolved and rechecked.

## Software recommendation for Bookworm / CPython 3.11

* Prefer official **libgpiod Python v2** if available or approved for a
  compatible project environment. [Bookworm Debian baseline](https://packages.debian.org/bookworm/python3-libgpiod)
  is 1.6.x. Raspberry Pi packages, interpreter paths and wheels can differ.
  Check actual API (`request_lines`, `LineSettings`, `LineRequest.fd`)
  and kernel v2 support (introduced 5.10) independently. V1 uses Chip/Line,
  separate event descriptors and no equivalent grouped sequence evidence.
  Sorting per-line batches by time cannot prove completeness. Avoid dual
  bindings or assuming CLI version identifies Python. Verify Python 3.11
  wheel/build availability for actual ARM userspace before dependency
  approval. Keep system Python intact.
* [GPIO Zero](https://gpiozero.readthedocs.io/en/stable/api_input.html)
  makes buttons, RotaryEncoder and mocks easy. Pin factory choice, callback
  scheduling and built-in gesture policy complicate a shared ordered trace
  and duplicate Controls timing. [lgpio](https://abyz.me.uk/rpi/pigpio/python.html)
  offers chip alerts with timestamps, group reads and debounce. A credible
  fallback if packaged locally, but notification callbacks need safe loop
  handoff, ordering and loss tests. Group reads alone cannot recover edges.
  Compare only if v2 packaging or measured capture fails.
* Use one [v2 request](https://libgpiod.readthedocs.io/en/latest/python_line_request.html)
  with explicit input, pull-up, both edges, monotonic timestamps and raw
  levels. Never claim I²C. Register its fd with asyncio add_reader. Drain
  bounded ready batches without blocking, yield fairly, process in kernel
  request order with offset, edge, timestamp, global and per-line sequence
  numbers (account for wrap). Reconstruct AB from events, not repeated
  present-level reads. Kernel order does not guarantee physical simultaneity.
  [Kernel buffering](https://docs.kernel.org/userspace-api/gpio/gpio-v2-line-event-read.html)
  can overflow. Count gaps, inhibit uncertain input, release outstanding
  gestures safely, discard partial travel and resample a quiet baseline.
  Sequence continuity cannot detect every missed electrical pulse.
* Seed grouped levels after bias settles, drain startup races and repeat
  until quiet. Require stable release before arming held keys. Reconstruct
  stable button intervals in timestamp order even if both edges accumulated
  during a stall. Recheck pending deadlines against queued events and
  levels before publishing. Use loop timers for quiet deadlines. Never
  apply button dead time to quadrature. Keep hold timing in Controls,
  measure delayed promotion under load. On exit remove reader, cancel
  timers, end gestures through normal cleanup, release request and chip.
  Fail closed on partial setup or lost input. No spin loop or per-pin tasks.

### Display

Prefer [luma.oled SH1106](https://luma-oled.readthedocs.io/en/latest/hardware.html)
with luma.core I²C serial interface, Pillow monochrome canvas and smbus2
over Linux i2c-dev. Confirm release-specific dependencies (including SPI
or GPIO extras), ARM/Python compatibility, font availability and memory
cost. Use only I²C. Verify actual offset, orientation, inversion and
hide/show/cleanup behavior. Adafruit CircuitPython SH110x plus Blinka
is viable but adds board compatibility and framebuffer plumbing. Direct
SMBus page writes save traffic at the cost of maintaining initialization,
addressing and error recovery. Reconsider only with measurements.

A 1024-byte frame needs at least 92 ms at 100 kHz or 23 ms at 400 kHz
including ACK bits before framing and commands. Pico speed does not set
Linux speed. Start at verified bus settings. Use one serialized off-loop
worker for rendering and blocking bus access, one replaceable pending
state and monotonic expiry. Use a simple internal minimum refresh interval
constant, initially 100 ms. While turning the knob, render the latest choice
at each eligible refresh without waiting for motion to stop. David enjoys
seeing intermediate choices flicker by. Skip superseded states when busy
and show the final choice promptly. Tune only after measuring visible
updates, bus time and control responsiveness. No HTML setting, per-detent
queue or additional scheduler. Restore normal polarity and blank after
15 seconds idle. Wake with the next message and process its command normally.
Avoid stale timer clears by checking generation.

On errors record bounded evidence, back off,
retain control operation and repaint latest state on recovery. Bound
shutdown waiting and test a stalled bus (cancelling an await cannot stop
an ioctl). Blank and close on normal exit. Compare idle/load CPU, RSS,
loop delay and edge losses with display enabled and disabled.

## Smallest application change after approval

Follow [application decisions](../decisions/APPLICATION_ARCHITECTURE.md)
and [gesture qualification](039_GESTURES.md). Keep hardware imports
optional. Put BCM constants in `clonker/controls/pins.py`, acquisition
and pure timestamp/level normalization under controls/, and presentation
and the bus owner under display/. Inject replay events and a fake sink.
No new scheduler, device knowledge or network waits in either boundary.

1. Own the physical source for the [Requests](../../clonker/main.py)
   lifetime. Call `Requests.control(Controls.method, ...)` on its loop,
   resolving the active graph each time. [Controls](../../clonker/controls/__init__.py)
   already supports select, scroll(±1), volume(±1) per detent,
   run_selected, activate for one-shots, press/release for arrows and
   skips. It promotes after successful tap retirement and the 250 ms
   deadline, gives release priority and retains original ownership.
   Handle rejection without replay, keep consuming releases even after
   overflow. Leave [Dispatcher](../../clonker/actions.py), Dumb Queue,
   mute reconciliation, router and adapters in charge of execution.
2. Dispatcher initially selects the first configured room. Gate physical
   commands until a stable unique selection matches a configured room.
   Retain last valid through contact travel. For a stable missing room
   show UNASSIGNED and inhibit new commands, never fall through to the
   previous target. Maintain release cleanup. On save closure discard
   new activations, keep tracking switches and reapply stable selection
   on publication before rearming. Never replay held presses across graphs.
   Test Remote uses explicit room IDs independently. Guard ambiguous
   imported Custom IDs as Test Remote does ([DE-005](../DEFERRED_ENHANCEMENTS.md)).
3. In physical mode start RUN, request CONFIG only on stable low (trial
   50 ms), invalidate promptly on high or loss. Use Requests.request_mode
   and existing listener lifecycle. The physical switch is authoritative
   in physical mode. Keep CLI and signal mode selection for simulation.

   In `clonker/controls/selectors.py` recognize the historical six changes
   described above only while physically in CONFIG. Use monotonic event
   times, independent of configured room assignments. Emit one generic
   handshake event on success and reset the recognizer. Keep its purpose
   outside the selector module. Handle it after ordinary room feedback
   so the final selection does not immediately erase the joke. Its sole
   effect is an OLED message such as “DAVID SENT ME” (split across lines
   if needed). Preserve normal selection and ongoing actions. No diagnostic
   trigger, snapshot, persistence, reboot or new endpoint. Existing CONFIG
   capture and downloads are unchanged.
4. In main._build attach Controls feedback for immediate local state
   and Dispatcher terminal observer for D45. Track Custom identity at
   admission against the originating graph (one-step recipes count).
   Use ticket.room_id and original label even after switching rooms.
   Apply approved DE-002 with a small room header above large room-specific
   commands and selections. Keep startup, management and system errors
   global. Inversion acknowledges admission only. Preserve nonblocking
   incomplete-action feedback from Terminal.accepted, interrupted
   (zero-based), outcome and unattempted. Distinguish cancellation,
   uncertainty and cleanup failure without claiming observed TV success.
   Decide wording, layout and duration on the physical OLED. Revisit
   [additional OLED ideas](../DEFERRED_ENHANCEMENTS.md#de-007--further-oled-ideas)
   only after migration.
5. Keep full D36–D47 evidence. Correlate sampled edge-to-detent timing,
   selection, press, ticket, terminal, transport and capture in qualification.
   Count gaps, invalid transitions and rejected events separately. Avoid
   routine per-edge logging. [079](079_WEIGHING.md#rotary-decision)
   found CPU and recipe threshold overruns in simulation. It did not
   isolate encoder cost. Defer diagnostic reduction, Denon adaptive pacing
   and Roku volume experiments until measured physical behavior warrants them.

## Standalone control monitor

Plan a permanent troubleshooting tool for initial post-transplant wiring
checks and future repairs. Proposed invocation from the repository root
with the production application stopped is `python3 tools/control_monitor.py`.
Implementation belongs to a later assignment.

Reuse production `controls/pins.py`, input acquisition, debounce, selector
logic and quadrature decoding. Print directly to the terminal.

* Show initial room selector (including invalid or ambiguous input) and
  CONFIG/RUN states. Print subsequent transitions of both selectors.
* Report named button presses and releases with BCM GPIO numbers,
  including both encoder pushes.
* Identify each encoder and print signed detents and direction, for example
  `Volume +1 clockwise` and `Custom Action -1 counterclockwise`.

No device configuration, dispatcher, networking, equipment access or OLED
dependency. No timed exercises, confirmation tokens or qualification
framework. Ctrl-C must stop acquisition cleanly and release all GPIO
resources. Verify by restarting the monitor after exit. An idle high on a
pulled-up input cannot distinguish a passive open contact from a disconnected
wire. Actuate every contact and check continuity separately if uncertain.

## Gates and targeted qualification

These are future checks. No platform, equipment or electrical test was
performed in 080. Stop on unexplained contention, wrong destinations,
missed releases, spontaneous actions, unsafe supply or unstable capture.

1. **Before transplant authorization.** Review inventory, wiring drawing
   and HAT schematic/pass-through continuity. Confirm pin 1, header joints,
   conductor gauge, clamp limits, strain relief, hinge travel, insulation
   from plate and standoffs, antenna and cable clearance. Photograph and
   tag both ends including actual G/V fan-out and retired leads. With all
   power isolated verify dry contacts, selector poles, phase commons,
   CONFIG polarity and no unintended rail paths. Identify every shared
   3.3 V load. Confirm total current margin, OLED pad order, address strap,
   pull-up voltage and parallel resistance (including board pulls), sink
   current and rise time for cable and intended speed. Reject 5 V logic,
   backfeed or unknown loads.
2. **Standalone Zero, donor intact.** After separate software/bench
   authorization use known-good regulated USB power. Verify SSH, clean
   halt/restart, inspect unloaded pads through boot/halt with suitable
   instrumentation and check actual bias with safe current-limited test
   loads before any hard grounding. Prove grouped input claims, both-edge
   delivery and release, I²C adapter access and optional spare display.
   Replay bounce, 249/250/251 ms holds, invalid rooms, full queue, delayed
   batches, gaps, graph replacement, blocked bus and terminal failures
   with isolated peers. Review evidence and rollback plan with David.
3. **One authorized transfer.** Disconnect both boards, cells/boost,
   charger, USB and other power paths. Verify dead. Position Zero above
   Pico. Check off each wire against the annotated sheet left top to
   bottom, then right top to bottom. Isolate retired conductors. Stop on
   unrecorded wires or insufficient reach. Remove Pico last, retain it
   and photos for rollback. Before power check continuity end to end,
   adjacent shorts, ground integrity, resistance between rails and no
   connection to 5 V. Use protected bench power, equipment isolated.
4. **One assembly, software stages.** With the application stopped use
   the [standalone monitor](#standalone-control-monitor) first. Check
   initial selector states, every position and transition, all 13 buttons
   against labels and BCM numbers, bounce, fast repeats and both knobs
   in both directions. Exit before starting the isolated application.
   Boot held/released, invalid selector and both modes. Require no launch,
   synthetic press or transient listener. Verify held startup release.
   With recording peers verify single tap, sustained
   hold, original release through room change, blank mappings and queue
   refusal. Exercise selector breaks, overlaps, missing rooms and save.
   Check CONFIG opens once and RUN invalidates. Verify startup on 2 does
   not count. Reject wrong order, timeout, interrupted CONFIG and simulated
   entry. Six valid changes within ten seconds should produce one event
   and one joke, with ordinary selection and ongoing work intact. Verify
   no capture, persistence or reboot from the event. Independently exercise
   existing CONFIG capture and downloads without a handshake and confirm
   RUN denies access.
5. **Knobs and OLED.** Compare counted clicks each way on both encoders
   (start with 20 slow each, then fast bursts, partial reversals and
   abrupt stops) to raw trace, signed counts and admissions. Require
   exact counts and direction, no phantom movement, gaps or stuck keys.
   Check mute, wrap, empty selection and one Run per push. Confirm actual
   SH1106 at expected address using targeted access, edges of screen,
   font fit, room header, inversion and intermediate choices during fast
   rotation. Verify final choice, 15 s expiry and first-command execution
   on wake. Evaluate incomplete-action presentation on the panel.
   Inject stalls/errors safely without hot unplugging. Measure input to
   visible feedback p50/p99/max with idle, slow and absent peers, capture
   and CONFIG load. Compare last visible choice to executed choice.
   Review missed counts, overshoot, backlog, 20 ms p99 loop lateness or
   100 ms gaps before proceeding. Verify incomplete feedback against
   injected failures and saved incident evidence.
6. **Separate equipment approval.** Repeat only affected physical gesture
   and volume cases first. With full diagnostics select and launch
   Picture Cycle from the physical knob, verify intended room and each
   visible result with David against [072](072_DANCE.md), correlate
   accepted steps, waits, LG pointer evidence and recovery. Include room
   movement during execution and a long idle restart of activity. Review
   before household rollout. A local write alone cannot pass this gate.

Battery qualification remains independent. The DFR0969 charger-removal
interruption in 005 rules out assuming safe continuity. Keep it off the
GPIO bench. Separately qualify power transfer under load, shutdown energy
margin, storage recovery, thermal behavior and runtime.

**Remaining review.** Confirm platform compatibility for the preferred
libgpiod Python v2 and proposed display dependencies. Review traced returns,
standalone evidence and the annotated drawing before David’s separate
transplant decision. Implementation, deployment and live trials require
separate authorization. No production changes in 080.
