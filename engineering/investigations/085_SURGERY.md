# 085 — Preparing for Surgery
Chapter 14 — The Monster Grows Fingers

## Owner results

David transferred all 27 retained conductors per the approved map and
individually insulated both retired SERVICE leads. Mechanical inspection,
tug checks and shared ground continuity passed. Post-transfer GND to 3V3
measured 68 kΩ, GND to 5V 1.1 MΩ and 3V3 to 5V about 500–663 kΩ.
SDA to SCL was stable at 3.059 kΩ versus 3.051 kΩ predicted from the
Zero’s 1.8 kΩ and inferred OLED 10 kΩ pull-ups. Static resistance does
not establish dynamic signal integrity.

First power via direct USB wall charger succeeded with the DFRobot board
disconnected. Linux boot, Wi-Fi, SSH and /dev/i2c-1 confirmed. Production
stopped. The standalone monitor acquired all 21 inputs with 13 buttons
released, Volume and Custom Action both 00, Room 1, RUN and no spontaneous
events observed. The first Up press and release each independently produced

> GPIO loss: sequence, timestamp or level discontinuity. Resetting controls.

Replacement baselines showed BCM17 pressed then released, with all other
displayed states unchanged. Stage 3 suspended immediately. No other controls
exercised. OLED operation was untested at that point. See [086](086_TWITCHES.md).
Later [control results](094_GRIP.md#owner-closeout) and the
[OLED pass](084_OLED.md#084-b--physical-oled-pass) supersede the remaining
standalone exercises below.

## Original bench procedure

ChatGPT review, David’s documentation
approval and merge grant no bench authority. David releases each gate
separately after reviewing the preceding evidence. Record readings, exceptions
and decisions alongside the checked rows in a working copy. On any mismatch,
stop, photograph and review. Never improvise a destination.

## Reference check

[Donor definitions](https://github.com/djacobson/clonker-10000/blob/main/firmware/clonker/controls/pins.py),
[080](080_MAPPING.md), [082 Linux assignments](../../clonker/controls/pins.py)
and [084](084_OLED.md) agree on the retained signals, including GP20 Select
(OK) and OLED SCK (SCL). Linux constants govern. Tables follow David’s actual
donor order. The Linux wiring comments now reflect David’s traced returns
and shared supply, replacing the provisional options in 080.

## 1 · Electrical preflight approval required

### A · Documentation and read-only configuration review

- [ ] Start with [081](081_NERVES.md#owner-closeout). No SPI nodes or
  control claims were observed in the initial inventory. After enabling
  I²C1, BCM2/3 served SDA1/SCL1 at 100 kHz and all 21 inputs were available.
  No software retest. Use saved evidence where current and complete.
  For missing evidence, inspect the actual Zero configuration only under
  separate authorization. No boot or changes authorized here.

Read-only snapshot for an approved session on the isolated Zero, donor
intact. No prompts, confirmation tokens or deadlines.

```sh
cat /boot/firmware/config.txt /proc/cmdline
pinctrl get 0-27
gpioinfo -c gpiochip0
```

- [ ] Follow every applicable include and model filter in order, including
  `[all]`. Check `gpio=`, `dtparam=`, `dtoverlay=` against the installed
  overlays/README and [firmware reference](https://www.raspberrypi.com/documentation/computers/config_txt.html).
  Review enabled services and startup scripts for GPIO use. Compare with
  [reset and mux references](080_MAPPING.md#linux-allocation-and-safety).
  Expect reset inputs with weak pulls up on BCM0–8 and down on 9–27.
  Monitor pull-ups apply only while requested. A closed room contact,
  phase or switch could short a driven high even before Linux starts.
- [ ] Require all 21 controls idle as unclaimed GPIO inputs and no configured
  drive during boot, restart, release or halt. Check SPI0 BCM7–11, SPI1
  BCM16–21, PWM/PCM, alternate serial, BCM4 clock/1-Wire and shutdown
  overlays including BCM3. Confirm I²C1 only on BCM2/3 for this harness.
  Recorded audio, KMS and ttyS0 settings alone do not establish a conflict.
  Check actual routing. Stop on missing evidence, unexpected mux or owner,
  or any plausible output path. Do not edit settings or remap pins.

### B · David’s visual and multimeter checks

### Look first, donor intact

- [ ] Photograph and tag both ends. Zero viewed from above, HDMI upper
  left, USB power lower left, pin 1 top left, odd left and even right.
  Inverted Pico/Cowbell viewed from underneath, Terminal PiCowbell text
  at bottom USB end. Top pair GP15 / GP16, bottom GP0 / VB. Keep these views.
- [ ] Match both banks below including empty locations. Trace both WAGO
  ground feeds separately by sight, the independent OLED return and the
  switch return. Common ground continuity cannot identify individual wires.
  Right 3V between Vr and EN feeds the retained supply WAGO. Only the
  OLED red branch leaves it. Leave all component ends in WAGOs untouched.
  No duplicate OLED leads, amplifier, external source or other load.
  Future accessories need separate voltage and current review.
- [ ] Check breakout seating, solder, clamp specification for 22 AWG stranded
  wire, access, insulation and slack, especially the upward I²C run and
  crossover. David expects clearance and sufficient length for most or all
  wires. Fit remains unproven.

### Isolate and measure

- [ ] DFRobot already completely disconnected and OFF. Keep it so through
  stages 1–4. Unplug **both** processors from everything external including
  charger, data USB, HDMI and debug paths. Linux shutdown alone leaves power.
- [ ] Meter leads in COM and V/Ω. Check DC volts against a known working
  source before and after. Black on local GND, red separately on donor
  VB, VS, 3V and OLED VCC relative to OLED GND, then Zero 2, 4 and 17
  relative to 9. Expect steady zero after discharge. Use insulated probes
  without bridging terminals. Stop on residual or returning voltage,
  uncertain access or failed meter check.
- [ ] **Resistance and continuity only after verifying dead.** Repeat the
  voltage check after any reconnection or interruption. Compare shorted
  probes with each direct wire path. Use accessible test ports or pads,
  never open WAGOs. Check each bus to its listed donor ground, OLED pad 1
  to its own return and pad 2 through the WAGO to 3V. Expect wire-like
  continuity. Check SDA/SCL pads to GP4/5 separately.
- [ ] From each control terminal to its common, look for a direct ground
  path on closure that clears on release. Sweep buttons, turn encoders
  slowly for both phase changes, check one grounded room per settled
  position and GP18 grounded only in CONFIG. Verify passive contacts with
  no supply feed. Check 3V to GND for a persistent apparent short.
  Capacitors can charge and semiconductor paths can depend on polarity.
  Let readings settle and compare reversed probes if ambiguous. Neither
  a beep nor a resistance cutoff proves safety. Stop for unexplained
  paths, missing continuity or inconclusive identification.
- [ ] Photograph module markings, address strap and resistor codes on
  both accessible faces. Trace SDA and SCL pull-ups to their supply using
  the matching schematic or visible tracks. Stop for an unknown rail,
  5 V, backfeed or uncertain module identity. In-circuit resistance
  cannot reliably separate parallel paths.

### C · Engineering review and escalation before transfer

- [ ] [Donor records](005_HARDWARE_REUSE.md) support 128×64 SH1106 at
  0x3C on 3.3 V. The old SSD1306 parts entry cannot establish this PCB’s
  ratings or pull-ups. Confirm 3.3 V power and logic, peak supply margin
  and each pull-up from the exact board documentation or identifiable
  parts. No installed module resistor value is established here.
- [ ] Per line, combine the Zero’s approximately 1.8 kΩ to 3V3 in parallel
  with all module pulls. **Illustration only** — a confirmed 472 marking
  on a conventional three-digit pull-up would mean 4.7 kΩ, giving 1.30 kΩ
  equivalent and about 2.54 mA at zero volts low. For conservative review
  use maximum rail and minimum resistance for sink demand, maximum
  resistance and total bus capacitance for 30–70% rise time (≈0.85 RC).
  Compare against each driver’s guaranteed low-level capability and the
  [100 kHz Standard-mode](https://www.nxp.com/docs/en/user-guide/UM10204.pdf)
  1 µs rise limit. These estimates are not measured performance.
- [ ] Record the basis for clearance and residual uncertainty for David.
  Configuration and steady readings cannot exclude brief output drive.
  A multimeter cannot verify transient GPIO behavior or I²C integrity.
  If startup behavior or bus margins remain unresolved, **stop before
  transfer** for additional engineering review. If needed, separately
  approve specialist capture of unloaded pads through boot, release,
  restart and halt with current-limited bias checks, or a separate
  representative bus waveform test. Never hard-ground a pad to test it.
  No such equipment is assumed. Any powered platform work needs separate
  approval, isolated wall power and an intact donor. Shut down, unplug
  and repeat the dead checks afterward.

## 2 · Transplant approval required

- [ ] Confirm electrical review passed and David released transfer.
  Repeat isolation and DC checks above. Support the Zero independently
  above the inverted donor with a stable insulating barrier. Keep tools,
  metal plate, standoffs and solder tails clear. Ensure access to both
  terminal rows without board movement.
- [ ] Move **one row at a time**. Read donor label and destination aloud.
  Inspect copper. Restrip only damaged or unsuitable ends with the 22 AWG
  stripper to clamp specification. Preserve length and all strands.
  Insert fully with copper under clamp, insulation outside and no exposed
  tails or whiskers. Tighten per terminal instructions, gently tug and
  tick. Route with slack. If short, stop for suitable replacement.
  Never stretch, swap banks ad hoc or change GPIOs.

Colors corroborate labels and continuity. Encoder A yellow, B green,
push blue, common black. Rooms 1/2/3 yellow/green/blue. CONFIG and
A0–A2 yellow. OLED PCB pads 4 SDA yellow, 3 SCK green, 2 VCC red,
1 GND black. **GP** is Pico. **Zero** is printed terminal.
**Pin** is physical header. **BCM** is Linux. Dashes mean no assignment.

### Left · top down, all stay left

| ✓ | Donor | Function | Zero | Pin | BCM |
|---|---|---|---|---:|---:|
| □ | GP15 | Down | IO4 | 7 | 4 |
| □ | GP14 | Up | IO17 | 11 | 17 |
| □ | GND GP14/13 | OLED only | GND | 9 | — |
| □ | GP13 | Custom Action Run | IO27 | 13 | 27 |
| □ | GP12 | Custom Action B | IO22 | 15 | 22 |
| □ | GP11 | Custom Action A | MOSI | 19 | 10 |
| □ | GP10 | Mute | MISO | 21 | 9 |
| □ | GND GP10/9 | Unused | — | — | — |
| □ | GP9 | Volume B | SCLK | 23 | 11 |
| □ | GP8 | Volume A | IO5 | 29 | 5 |
| □ | GP7 | Room 3 | IO6 | 31 | 6 |
| □ | GP6 | Room 2 | IO13 | 33 | 13 |
| □ | GND GP6/5 | WAGO ground | GND | 25 | — |
| □ | GP5 | OLED SCL ↑ | SCL | 5 | 3 |
| □ | GP4 | OLED SDA ↑ | SDA | 3 | 2 |
| □ | GP3 | Room 1 | IO19 | 35 | 19 |
| □ | GP2 | Power | IO26 | 37 | 26 |
| □ | GND GP2/1 | WAGO ground | GND | 39 | — |
| □ | GP1 | Unused | — | — | — |
| □ | GP0 | Unused | — | — | — |

### Right · top down, only 3V crosses

| ✓ | Donor | Function | Zero | Pin | BCM |
|---|---|---|---|---:|---:|
| □ | GP16 | Left | IO18 | 12 | 18 |
| □ | GP17 | SERVICE/DEVICE yellow | Remove | — | — |
| □ | GND GP17/18 | Switch return | Remove | — | — |
| □ | GP18 | CONFIG | IO23 | 16 | 23 |
| □ | GP19 | Right | IO24 | 18 | 24 |
| □ | GP20 | OK | IO25 | 22 | 25 |
| □ | GP21 | Back | CE0 | 24 | 8 |
| □ | GND GP21/22 | Unused | — | — | — |
| □ | GP22 | Home | CE1 | 26 | 7 |
| □ | R | Unused | — | — | — |
| □ | A0 / GP26 | Skip Back | IO12 | 32 | 12 |
| □ | A1 / GP27 | Play/Pause | IO16 | 36 | 16 |
| □ | GND A1/A2 | Unused | — | — | — |
| □ | A2 / GP28 | Skip Forward | IO20 | 38 | 20 |
| □ | Vr | Unused | — | — | — |
| □ | 3V | Supply WAGO | 3V3 left | 17 | — |
| □ | EN | Unused | — | — | — |
| □ | GND EN/VS | Unused | — | — | — |
| □ | VS | Unused | — | — | — |
| □ | VB | Unused | — | — | — |

- [ ] Remove both retired leads from the harness. Individually insulate
  and secure if switch stays. Never reuse. Verify GP18 CONFIG retained.
  Check donor completely free, slip it out last and retain for recovery.

## 3 · Qualification plan · no execution authorized

### Stage 1 · unpowered closeout before first power

- [ ] Secure Zero. Check terminal retention, strain relief, bends,
  clearances through closure, insulation from metal, loose strands,
  adjacent clamps and trapped wires. Photograph both banks.
- [ ] Read back each row. Count 21 controls + 2 I²C + 3 grounds + 1 supply
  = 27 (26 same bank, one crossover). Spare BCM14/15/21 at pins 8/10/40.
  Reserve 27/28. **No 5 V connections** at 2/4. All unlisted pins empty.
- [ ] Recheck dead. From header contacts verify continuity to corresponding
  endpoints, especially 9 to OLED black, 25 and 39 to respective buses,
  17 through WAGO to red, 3 to yellow and 5 to green. Confirm common
  ground. Check 17 to ground, 17 to 5 V, SDA to SCL and suspect adjacent
  pairs for unintended shorts. Account for intentional grounds, closed
  contacts and device paths as above. Stop if uncertain. Remove probes.
  Record findings and wait for explicit first-power approval.

### Stage 2 · first power only

- [ ] Confirm production autostart disabled before connection. RUN, Room 1,
  buttons released. Only the Zero wall charger into PWR IN. Verify normal
  Linux boot and SSH, production stopped and no unexpected GPIO owner.
  Stop on unexpected launch, heat, smell, instability or undervoltage.
  Disconnect immediately for electrical danger. Otherwise shut Linux down
  normally before unplugging. Never adjust live wiring.

Keep production stopped, battery disconnected and equipment commands
disabled throughout. Obtain David’s approval separately for each exercise.
No confirmation tokens, prompts or response deadlines for either command.

### Stage 3 · interactive standalone monitor

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m clonker.controls.monitor
```

- [ ] Check initial 13 released, encoder bits consistent with rest,
  Room 1 and RUN. Tap individually, pausing between edges. Expect one
  named `press` then `release` on the table BCM for Up, Down, Left, Right,
  OK, Back, Home, Skip Back, Play/Pause, Skip Forward, Power, Volume
  push (Mute) and Custom Action push (Run). Hold Up once past 250 ms
  for the additional held message.
- [ ] Each knob one detent clockwise then back. Expect +1 then −1 per
  pair (Volume BCM5/11, Custom Action BCM10/22). Check several detents.
- [ ] In RUN select 2 → 3 → 2 → 1, pausing at each. Expect Room and
  BCM13 → 6 → 13 → 19. CONFIG then RUN should print each mode on BCM23.
  Allow more than 50 ms stable at each selection.
- [ ] Ctrl-C once, expect `Stopped.` and shell. Stop for GPIO loss,
  unexpected, missing, reversed or duplicate events or failed cleanup.

### Stage 4 · separately approved standalone OLED

Automatic sequence, no input required. Ctrl-C aborts and invalidates the run.

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m clonker.display.demo --hardware
```

- [ ] Keep I²C1 at 100 kHz and initial refresh at 100 ms. Follow
  [timed cues and failure criteria](../../docs/DEVELOPMENT.md#wired-demonstration).
  Check upright readable headers and margins, scrolling settling on Movie,
  inverted acceptance, protected incomplete notice despite selection,
  DAVID SENT ME until 15 s idle blank, Play wake and final blank,
  bus release, `Stopped.` and successful exit. Stop for visual faults,
  retries, errors or stalled cleanup. Record stage and symptom before review.
- [ ] End with normal Linux shutdown and unplug. Record revision and results.

### Stage 5 · later assignment

Production integration requires fresh approval. Battery integration, HOLD,
charger transitions, shutdown margin and runtime remain separate later work.
