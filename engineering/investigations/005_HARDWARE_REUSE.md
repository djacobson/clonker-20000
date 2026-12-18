# 005 — Physical hardware reuse

**Static review only.** Preserve the working Clonker 10000. The panel controls look promising. The largest immediate risk is loss of power on charger removal. Qualify the Zero 2 W independently before considering a transplant.

## Evidence and parts

All original paths and line numbers refer to [Clonker 10000 at dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb](https://github.com/djacobson/clonker-10000/tree/dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb). P denotes [docs/HARDWARE_PARTS_LIST.md](https://github.com/djacobson/clonker-10000/blob/dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb/docs/HARDWARE_PARTS_LIST.md), D denotes [docs/HARDWARE_DESIGN.md](https://github.com/djacobson/clonker-10000/blob/dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb/docs/HARDWARE_DESIGN.md). Measurements and operation below are original project reports. Firmware establishes configured behavior only. Manufacturer revisions are linked separately below.

Under `images/`, `clonker_case_drilled.jpeg` and `clonker_final.jpeg` show the plate, perimeter fasteners and finished control layout. `clonker_nervous_system.jpeg` shows bundled leads crossing the hinge and lever connectors over mesh. The mockup and template in `clonker_prototype.png` and intermediate assembly in `clonker_prototype2.png` cannot establish final dimensions or today's internal layout.

**Likely direct** means potential retention of the physical part subject to inspection and independent tests. Every Linux interface still needs validation.

| Documented assembly | Assessment and evidence needed |
|---|---|
| Black semi-rigid zip case, trimmed foam, mesh battery partition. PATIKIL pta240807tt001253 (B0DHR7TLNX) brushed 6061-T651 aluminum, listed 152.4 × 203.2 × ~1.5 mm. Ten perimeter points, internal nuts, fender and smaller washers (P204–225, D606–634, 969–986). | **Unknown** case fit and model. **Likely direct** plate and fasteners. Measure finished plate, closed depth and obstructions. D's 4.5 × 6.5 inch and depth targets are preliminary. Loaded 1.8 lb belongs to this build. |
| Pico 2 W, Adafruit Pico Cowbell Terminal screw breakout (P149–161, D95–133, README.md:289). | **Replace candidate** for the new build. Confirm breakout revision, actual mounting, retention and terminal access. Preserve original assembly. |
| Insulated solder joints, solid-core and pre-crimped leads, strain relief, common WAGO 221-412, 221-413 and 221-415 ground distribution (same sources). | **Adaptation needed** for harness and terminations. **Likely direct** WAGOs subject to conductor type, gauge, condition and continuity checks. Record connector pitch, keying, slack and returns. |
| Two Bourns PEC11R-4215F-S0024 with push. Kilo OEJNI-90-3-5 volume and OEJL-63-4-7 Custom Actions knobs (P31–65, D267–349). | **Likely direct**. Check shaft travel, phase order and counts per click. Grayhill 62A22-02-040C was superseded. |
| Philmore 30-146 ×4 arrows, 30-2299 ×2 skips, 30-111 Play/Pause. E-Switch PS1023 red Home and PS1023ABLK black Back (P37–46, 67–79). | **Likely direct**. Verify red variant suffix, idle contacts, bounce and clearance. |
| Two YMJSAN 19 mm high-head normally open momentaries without illumination, Select and Power Toggle. Separate red flip guard on Power (P81–94). | **Likely direct**. Exact button and guard SKUs unknown. Check guard travel and unintended activation. |
| uxcell 2P3T rotary, 6 mm D shaft, s18102300ux0967 knob (P96–105). | **Likely direct**. Knob ID only. Verify switch variant, commons, second pole use and overlap between positions. |
| Side Dorman Conduct-Tite 84815 CONFIG/RUN and internal Philmore 30-10007 SPST SERVICE/DEVICE (P107–118). | **Likely direct** CONFIG contact pending terminal and isolation checks. **Adaptation needed** for SERVICE semantics. Retention undecided. |
| OLED, cable slot, four each PLPCI 9130870 M2.5 × 0.45 × 16 mm screws, 9120267 nuts and Bivar 907-3MM nylon spacers (P122–145, 155). | **Unknown** module and applicability of listed mounts. P describes a 0.49 inch 64×32 SSD1306. D436–460 explicitly retires it. Firmware targets a 1.3 inch 128×64 SH1106. Confirm PCB markings, hole spacing, cable order, pull-ups and supply limits. **Adaptation needed** for driver. |
| DFRobot DFR0969 (DigiKey 1738-DFR0969-ND), HOLD selected, two 18650 Li-ion cells, panel USB-C charging extension, nominal 5 V USB-A to Micro-USB Pico lead (P165–200, D959–977, 1146–1159). | **Replace candidate** module given interruption below. **Unknown** cells, cabling and extension. Obtain revision, schematic, cell labels, capacity, protection, condition, cable ratings and retention details. Later installation record supersedes D691's external trial. |

## Signal budget

[firmware/clonker/controls/pins.py](https://github.com/djacobson/clonker-10000/blob/dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb/firmware/clonker/controls/pins.py#L15-L63) agrees with D135–166. GP means Pico GPIO, distinct from connector positions, OLED pad labels and Linux GPIO identifiers. All 22 discrete lines are inputs with internal pull-ups, open high and grounded low. Encoder phases encode transitions. The two remaining signals form a shared I²C bus.

| Pico GP | Function in listed order | Lines |
|---|---|---:|
| 2 | Guarded momentary room equipment power action, independent of controller power or Linux shutdown (D206–220) | 1 |
| 3, 6, 7 | Left yellow room-1 (Den), middle green room-2 (Sunroom), right blue room-3 (placeholder in D224–263) | 3 |
| 8, 9, 10 | Volume A, B, mute push | 3 |
| 11, 12, 13 | Custom Actions A, B, run push | 3 |
| 14, 15, 16, 19, 20, 21, 22 | Up, Down, Left, Right, Select, Back, Home | 7 |
| 26, 27, 28 | Skip Back, Play/Pause, Skip Forward (Cowbell A0–A2 used digitally) | 3 |
| 17, 18 | Boot storage ownership, live management mode | 2 |
| 4, 5 | Reserved OLED SDA (bidirectional data), SCL (controller clock, module label SCK) | 2 |

**24 distinct lines** including 13 momentaries, four phases, three room contacts, two modes and two bus lines. Supply and shared return excluded. Omitting only the Pico storage function would leave 23. No dedicated shutdown, wake or battery telemetry line appears in this map.

Firmware references below are relative to `firmware/clonker/` except the boot file.

- `controls/buttons.py:24–110`, `controls/physical.py:134–162, 505–562, 603–635, 648–675, 855–875`. Stable press/release 30 ms, release 10 ms for arrows and skips. Contrary to the skip timing summary in [002](002_APPLICATION_ARCHITECTURE.md), both skips are in NAV_BUTTONS with NAV_PRESS_FIRST true. For native holds all six tap on press, can start a hold after 250 ms and release against captured context. Generic HTTP gets one press. D384–405 simplifies this sequence.
- `controls/encoders.py:51–161`, `controls/physical.py:402–458, 708–734`, D302–338. Both use four signed quadrature transitions per detent, no reversal override. Two-bit jumps clear partial counts. Clockwise raises volume, counterclockwise lowers it. Custom selection wraps within the room and resets on room change.
- `controls/selectors.py:28–126`. Capture a unique low at startup or none. Require 50 ms stable for changes. Zero or multiple lows preserve the last valid room.
- [firmware/boot.py:9–19](https://github.com/djacobson/clonker-10000/blob/dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb/firmware/boot.py#L9-L19), D170–198. GP17 is a comment in pins.py. Boot reads once and releases it. High SERVICE leaves USB host write ownership, low DEVICE remounts writable by firmware. Cold cycle for changes. No Linux storage equivalent assumed. GP18 reads directly without button debounce, low CONFIG enables management, high RUN disables it. Override takes precedence, simulation applies if unassigned (`controls/switches.py:63–108`). Both allow actions.
- `display/oled.py:7–22, 100–105, 210–236` constructs busio.I2C directly at 400 kHz and writes to 0x3C. [RP2350 SDK register definitions](https://github.com/raspberrypi/pico-sdk/blob/079c6f39023649b154152db30f1d781e884879bc/src/rp2350/hardware_regs/include/hardware/regs/io_bank0.h#L698-L834) identify I²C0 for this pair. pins.py records 3V3 and GND. Check actual pull-up rail, combined resistance, rise times, address conflicts, clock stretching and bus recovery before assuming compatibility.

## Zero 2 W constraints

Raspberry Pi's [header inventory](https://github.com/raspberrypi/documentation/blob/691dd2728542b8fe9942d92e195616a04547ee27/documentation/asciidoc/computers/raspberry-pi/gpio-on-raspberry-pi.adoc#L2-L96) gives 26 general GPIOs on the 40-position footprint after excluding power, ground and reserved ID lines 0/1. That leaves just two nominally free with full parity. Audit enabled buses, UART console, overlays and kernel ownership before allocating anything. Confirm fitted header variant, pin-one orientation and access from both sides.

[GPIO characteristics](https://github.com/raspberrypi/documentation/blob/691dd2728542b8fe9942d92e195616a04547ee27/documentation/asciidoc/computers/raspberry-pi/gpio-on-raspberry-pi.adoc#L353-L373) describe 3.3 V logic and reset inputs with default pulls. Treat 5 V exposure as disqualifying. Check each state through firmware startup, Linux initialization, application exit and halt for contention, floating inputs and false actions. Account for [fixed 1.8 kΩ bus pulls](https://github.com/raspberrypi/documentation/blob/691dd2728542b8fe9942d92e195616a04547ee27/documentation/asciidoc/computers/raspberry-pi/gpio-on-raspberry-pi.adoc#L148-L158). Verify per-line and aggregate current limits, rail budget, common return integrity, metalwork isolation and possible backfeed when independently powered. No component ratings inferred from contact names.

[Supply guidance](https://github.com/raspberrypi/documentation/blob/691dd2728542b8fe9942d92e195616a04547ee27/documentation/asciidoc/computers/raspberry-pi/power-supplies.adoc#L1-L33) and [Zero 2 W row](https://github.com/raspberrypi/documentation/blob/691dd2728542b8fe9942d92e195616a04547ee27/documentation/asciidoc/computers/raspberry-pi/power-supplies.adoc#L109-L112) list 5.1 V, 2 A recommended capacity and 350 mA typical active bare board. These figures cannot establish transient margin or runtime. The [Zero range lacks the cited low-voltage detector](https://github.com/raspberrypi/documentation/blob/691dd2728542b8fe9942d92e195616a04547ee27/documentation/asciidoc/computers/raspberry-pi/power-supplies.adoc#L200-L212). Quiet logs cannot rule out droop or storage damage.

[docs/DEVELOPMENT_HISTORY.md:3775–3815](https://github.com/djacobson/clonker-10000/blob/dfeb9114b4d0e1e8fae5af1aeead9e4e6e39fcfb/docs/DEVELOPMENT_HISTORY.md#L3775-L3815) reports charger insertion preserved operation, removal restarted the Pico and separately reset a tester alone in both HOLD and NORMAL. Duration and cause remain unknown. D1043–1131 reports ~29 h 20 min awake ending voluntarily at one LED, ~38 mA awake at Pico USB and ~1.8 A observed charging input. Neither measurement gives battery-side consumption. HOLD cutoff and light-load efficiency remain separate questions. Exact module, cell, display and switch manufacturer limits were not independently verified.

## Proposed sequence requiring separate authorization

1. Keep the original intact. Request scaled open and closed views, both board faces, component labels, terminal detail and mounting offsets. Check a reversible mock-up for lid compression, standoff and solder clearance, antenna surroundings, cooling, hinge motion, plug bend radius and microSD, USB and HDMI service access. No drilling or donor changes without David's approval.
2. Establish independent Linux boot, SSH, clean halt and restart on known suitable power. Complete standalone network trials including LG WSS per [004](004_PLATFORM_WORKAROUNDS.md). Then simulate startup with held controls, invalid rooms, blank mappings, bounce, reversals, room changes during holds and display failure using recording peers per [003](003_DEVICE_PROTOCOLS.md).
3. After electrical review, trial separate bench specimens one at a time. Compare raw edges and accepted events against known presses and detents at slow and fast rates under network load. Require no spurious startup actions, missed releases or direction errors. Exercise OLED identification, redraw, disconnect recovery and continued input processing.
4. Characterize boot, Wi-Fi bursts, display load, idle and halted demand. Test candidate charger/boost paths first with an instrumented substitute load across charge levels, both transfer directions and sustained low load. Capture minimum voltage, interruption time, current peaks, cable loss and temperatures. Stop on interruptions, overheating or exceeded limits. Require demonstrated shutdown warning and energy margin through completed OS halt before supply loss, plus defined restart behavior. Check unexpected-loss recovery only on expendable test media with backups and filesystem and configuration integrity checks.
5. Only after review, repeat combined tests in a reversible assembly. Compare closed-case radio performance and temperatures, action latency and recovery. Log battery-side energy and runtime over a defined workload to controlled shutdown, including charging transitions. Record failures and rollback before considering permanent integration.
