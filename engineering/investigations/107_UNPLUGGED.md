# 107 — The Monster Unplugged

## Disposition — December 31, 2026

David completed gates A–D for supervised, charger-free handheld use on
HOLD with the Chapter 15 manual launch. The Pi is halted and physically
disconnected. See [operating limits](../../docs/HARDWARE.md#dfr0969-supply).
No application change, installation or deployment. No runtime estimate.

**Measurement limits.** USB ON was sampled at the board. OFF readings were
on the 5 V pads only. Physical unplugging established isolation. Cable
rating, individual cell voltages, loaded Pi voltage and transient margin
were not measured or independently verified. Four LEDs indicate reserve
only. The two uptime samples describe separate boots.

## Owner-assisted results

Main `933544a` includes #110. Git comparison against
[105’s qualified revision](105_GRADUATES.md#qualified-production-application)
shows identical `clonker/` and `requirements.txt`.


### Recovery and board checks

* **A1 passed (owner report).** Recovery image, restore tools, spare media,
  private backup including keys and USB supply available. No restore attempted.
* **A2 ready (owner report).** Running on direct USB with board disconnected,
  Termius access and ACT visible with case open.
* **A2.1 passed (owner Termius screenshot, December 31, 2026).** Clean
  checkout at exact 105 SHA, kernel `6.18.65+rpt-rpi-v8`, Python 3.13.5,
  `pip check` clear and device tree 300000 Hz. Earlier console output shows
  application exit 0, only SSH listening on TCP and no reported GPIO/I²C
  users.
* **A2.2 passed (owner Termius screenshot, December 31, 2026).** All 20
  applicable pins in `6247e44` match `pip freeze`. The `typing_extensions`
  pin applies only below Python 3.13.
* **A2.3 passed (owner observation on direct USB).** After authenticated
  `sudo poweroff`, Termius disconnected promptly. Green ACT flashed 9–10
  times then stayed dark for at least 30 seconds with USB still attached.
  Use that full sequence as the halt cue independent of SSH. One observation,
  case open.
* **A3.1 access confirmed (owner observation).** Button reachable with case
  unzipped and board installed. Selector already on HOLD. Bottom plate
  visible, material uncertain. No output measurement reported.
* **A3.2 passed (owner visual inspection).** Same manufacturer and capacity,
  intact wraps, no visible damage, corrosion or leakage. Both cells secure
  with correct polarity. Board secure with adequate metal clearance. No
  pinched wires, exposed conductors or loose connectors seen. Cell voltage
  similarity and charge level remain unverified.
* **A3.3 owner report.** Intended sole feed is DFR0969 USB-A to Pi Micro USB
  PWR IN via the former Pico cable. Other USB port empty, no other known
  feed. L11 USB meter and digital multimeter available.
* **A4.1 visual identification (owner photo and report).** Upper 5 V row
  has repeated minus and plus pairs. Lower row is 3V3. USB meter loses
  its display without bus power. Pad switching relative to USB and actual
  cable voltage remain unverified.
* **A4.2–3 (owner report and photo).** Meter initially dark, board reported
  off. During the HOLD single-press trial the USB meter showed a
  sampled 5.127 V and displayed 0.000 A with no downstream load. Four red
  indicators visible. Exact duration and meter consumption unconfirmed.
  This does not establish loaded voltage, endurance or electrical isolation.
* **A4.4 OFF indications passed (owner report).** Charger disconnected.
  Before shutdown the meter display blanked and woke immediately on a
  meter button press. Timeout interval unknown. Double-pressing DFR0969
  ON/OFF darkened the meter immediately. Both meter and board indicators
  stayed dark for 30 seconds. USB off-state voltage remains unmeasured.
* **A4.5–6 (owner measurements, Pi and charger disconnected).** DMM on
  5 V pads settled at 0.04–0.06 V after OFF. After one short press the
  same pads read 5.133 V and the USB meter read 5.128 V. The 5 mV
  agreement while energized cannot verify USB isolation when off.
* **A4.7 repeat OFF (owner measurement).** After the second double press
  the same pads again settled at 0.04–0.06 V. Retain physical USB
  disconnection after confirmed halt. No loaded Pi measurement yet.
* **A final preparation (owner confirmed all six).** Probes and inline meter
  removed, board remounted in HOLD, charger and direct USB disconnected,
  cable ready with adequate clearance and no strain.

### Assembled battery operation

* **B1.1–2 passed (owner authorized and confirmed).** Assembled Pi booted
  on HOLD without charger or inline meter. Termius connected. Start on
  insertion versus button press unspecified.
* **B1.3 (owner screenshot, December 31, 2026).** Boot ID observed privately,
  uptime one minute, ext4 rw, zero failed units, 34.3 °C and throttled=0x0.
  No storage or supply errors visible in the kernel warning excerpt. One
  `brcmf_inetaddr_changed: fail to get arp ip table err=-52` despite working
  SSH. Loaded supply margin unknown.
* **B1.4 (owner screenshot, December 31, 2026).** Through three minutes
  uptime the sole error in the current kernel journal was that Wi-Fi event
  at +23.696119 s. SSH responsive at recheck. Cause unresolved. Watch for
  recurrence or loss of connectivity during load and cold restart.
* **B2 authorized** for isolated physical operation only.
* **B2.1 preflight passed (owner screenshot, December 31, 2026).** Clean
  qualified SHA, starter fixture and namespace tools present. No reported
  GPIO or I²C users, no tmux server, 36.5 °C and throttled=0x0.
* **B2.2 isolation confirmed (owner screenshot).** Unprivileged shell in
  app checkout after network unshare, only lo with 192.0.2.3/32 and no
  main IPv4 routes.
* **B2.3 owner confirmed** isolated Python HTTP responder ready at
  192.0.2.3:8060. It logs POST paths and returns 200.
* **B2.4 isolated startup passed (owner screenshot and report, December 31, 2026).**
  Same boot as B1. Physical launch published `a2354e43`, activation 1, RUN
  with admin unavailable. OLED showed RUN / Den then blanked. Timing unmeasured.
  No unsolicited POST visible in the responder output.
* **B2.5a passed, B2.5b paused (owner report and screenshot).** Custom
  rotation woke the OLED and advanced selection. One Down tap produced one
  logged POST /keypress/Down and server status 200. Client 9101 reported
  RemoteProtocolError receiving headers, 20105 UNCERTAIN, OLED UNCERTAIN
  NAV DOWN. The supplied BaseHTTPRequestHandler lacked protocol_version,
  defaulting responses to HTTP/1.0. The log shows the request version.
  [Client](../../clonker/net/http.py#L102) requires HTTP/1.1. Correct only
  the test peer, then verify a fresh intentional tap. No automatic replay.
* **B2.6** Owner confirmed application shutdown. Numeric exit status not
  separately reported.
* **B2.7 owner confirmed** replacement peer passed local HEAD verification
  (HTTP/1.1 200).
* **B2.8 passed (owner report and screenshot, December 31, 2026).** Same
  battery boot, fresh RUN with a2354e43 activation 1. One Down POST logged
  with status 200, OLED confirmed and no exchange failure visible. Only
  the test responder changed.
* **B2.9 owner observation passed.** Five minutes idle without inline meter.
  No new Termius messages, four battery LEDs lit, no noticeable heat.
* **B2.10 passed (owner report).** Comfortable handheld operation and
  responsive Custom Action rotation and Down navigation. No noticeable
  heat or reported intermittency. Four LEDs lit.
* **B2.11 passed (owner screenshot, December 31, 2026).** At 38 minutes
  uptime a second SSH session confirmed unchanged boot ID, ext4 rw, zero
  failed units, 39.2 °C and throttled=0x0. Only the original +23.696119 s
  Wi-Fi error at kernel error priority or higher. Loaded voltage unmeasured.
* **B2.12 deferred.** Access would involve moving the installed pack while
  powered. Gate B passed within observed limits. Cable drop and transient
  margin remain unknown. Owner approved Gate C only.

### Shutdown and restart

* **C1 passed (owner screenshots, December 31, 2026).** Two Down POSTs
  with HTTP 200 in the corrected run. Application logged shutdown and
  exited 0. Responder terminated. No matches from pgrep for clonker.main
  or fuser for gpiochip0 and i2c-1.
* **C2 owner confirmed** battery shutdown reproduced the USB ACT cue,
  9–10 flashes then dark. Four DFRobot LEDs remained lit in HOLD.
* **C3 passed by physical isolation (owner confirmed).** After 30 seconds
  of ACT darkness, double press extinguished the board LEDs. Neither board
  showed activity for 30 seconds. Owner unplugged the sole USB-A supply
  at the DFRobot. Button-only USB isolation remains unverified.
* **C4 cold boot confirmed (owner screenshot, December 31, 2026).** New
  boot ID, SSH, uptime under a minute, writable ext4, zero failed units,
  39.2 °C and throttled=0x0. Same Wi-Fi ARP error at +23.664115 s, only
  kernel error shown. Owner confirmed cable insertion
  left the board off until one deliberate press.
* **C5.1 passed (owner screenshot).** Cold-boot unprivileged shell in the
  app checkout with only lo, test address 192.0.2.3/32 and no default route.
* **C5.2–3 passed (owner screenshot and report, December 31, 2026).**
  HTTP/1.1 HEAD verified. Cold boot identity matched C4. Physical RUN
  published a2354e43 activation 1. No replay visible. One deliberate Down
  POST returned 200, OLED showed navigation feedback then blanked normally.
* **C6 passed (owner screenshot, December 31, 2026).** Shutdown logged,
  exit 0, peer terminated, isolated shell exited, wlan0 up. No application
  or GPIO/I²C users reported. Gate C complete using physical isolation.

### Supervised household use

* **Gate D approved** by owner with four battery LEDs indicated. Scope is
  the supervised Den exercise and diagnostic check.
* **D1 owner confirmed** offline search of Chapter 15 session copies found
  a valid v5 configuration matching revision 287adc27.
* **D2 owner confirmed** Den readiness, safe audio limits, second observer,
  independent controls, Roku focus, known LG successor, released controls
  in Den RUN and trusted Wi-Fi with SSH.
* **D3 console (owner screenshot, December 31, 2026).** Physical launch
  on the C4 boot published 287adc27, activation 1, RUN, admin unavailable
  as expected. Owner confirmed RUN / Den on OLED. Quiet startup not separately reported.
* **D4 passed (owner report).** One Denon volume detent down, then one
  up restored the original level. Owner described OLED as very responsive.
* **D5 passed (owner report).** Roku Down moved one position and Up
  restored the initial selection. Owner again reported very responsive OLED.
* **D6 passed (owner report).** Den LG Picture Cycle worked perfectly.
  No per-step timing or capture review claimed.
* **D7 owner report.** Diagnostic capture available, four LEDs indicated,
  very responsive handheld operation. Console later confirmed CONFIG to RUN.
* **Separate follow-up.** During faster turns owner saw one brief RUN / Den
  among Custom Action selections, no recurrence. No specific unwanted
  equipment effect reported. Neither private capture reviewed. Trigger unknown.
  [Feedback](../../clonker/feedback.py#L84) uses mode above room for room
  status and room above selection for scrolling. Owner raised consistency
  question. No behavior change or attribution to encoder or power.
* **D8 owner confirmed** Ctrl-C shutdown of the live application with exit 0.
  D9 screenshot confirms exit 0 and CONFIG admin available then RUN unavailable.
* **D9 passed (owner screenshot, December 31, 2026).** Same C4 boot at 34
  minutes, ext4 rw, no failed units, 39.2 °C, throttled=0x0, four LEDs.
  No application, GPIO or I²C users or TCP 9090 listener shown. Only the
  earlier Wi-Fi kernel error. Event 20123 shows short GPIO retries (queue
  still ready and snapshot race) and verification after about 83–90 ms.
  Room reselection could explain the transient heading. No timing correlation
  established.
* **D10 passed (owner confirmed all five steps).** After Linux poweroff,
  ACT flashed 9–10 times then stayed dark for 30 seconds. Double press
  extinguished the board LEDs. Owner disconnected the USB-A supply.

## Qualification procedure

Keep raw IDs, logs, configuration and captures private. The results above
identify where direct measurements were unavailable.

Present one step at a time. Obtain explicit approval before each hardware
change or test, including shutdown and restart. Before launch repeat the
exact gestures, expected effects, prompts and timing for that step. Owner
reports are untimed. No automatic progression. Keep direct USB recovery ready.

**Stop immediately** for a reset, loss of power, questionable voltage, abnormal
heat, intermittent contact, storage/filesystem errors, unintended command,
lost supervision or uncertain halt or isolation. Release controls, secure
equipment independently and stop the app if running. If halt is uncertain,
maintain safe stable power and recover console access. Never pull power
to diagnose a hang. If off is uncertain after confirmed halt, disconnect
physically and verify isolation before proceeding. After unexpected loss
follow [106 recovery](106_HOMECOMING.md#storage-upgrade-and-recovery)
on isolated direct USB or inspect suspect media offline. No charger cycling.

### A — Recovery and preparation

1. **Inventory only.** Confirm access to the [verified recovery image and
   restore tools](../../docs/DEVELOPMENT.md), spare media, direct USB supply
   and a current readable off-device private configuration backup including
   saved keys. Report gaps only. Resolve gaps before power work.
2. On approved direct USB with battery disconnected, verify SSH and
   [104 preflight](104_STRIDE.md#preflight-and-limits) for the installed
   development app and venv. Require clean qualified SHA or reviewed
   equivalent application and pins, free GPIO/I²C and 300000 Hz. Stop on
   drift for review. No pull or install. With app stopped, establish a
   repeatable visible halt cue usable on battery, e.g. observe the complete
   final ACT shutdown pattern against a local console halt indication on
   USB using `sudo poweroff`. Record exactly what is visible through the
   case. SSH loss, dark OLED or simple inactivity are insufficient. Resolve
   any ambiguity before disconnecting USB.
3. With Pi isolated and charger absent, locate the board button and fallback
   disconnect. Confirm safe access when assembled. Inspect markings, plate,
   insulation, clearance from metal, matching charged cells, voltage similarity,
   wraps, retention and polarity. Treat installed cells as live. Check rated
   cable, routing, strain relief and secure connectors. Trace one 5 V path
   from board to Pi PWR IN. Exclude USB data power, GPIO feeds and backfeed.
4. Pi still disconnected. Confirm [HOLD and reserve](../../docs/HARDWARE.md#dfr0969-supply).
   Agree safe insulated voltage measurement points and acceptable range
   before energizing. Use [Pi guidance](005_HARDWARE_REUSE.md) (5.1 V,
   2 A recommended supply) and board rating. Resolve uncertain limits first.
   From measured off, short press once. Record actual DC voltage and polarity
   at cable output. Press twice within one second and verify sustained 0 V
   with an independently powered meter. LEDs or a blank tester cannot prove
   isolation. Where a safe USB OFF reading is unavailable, record that
   limitation and use physical disconnection for isolation.

### B — Assembled battery, isolated destinations only

After approval confirm halt, USB absent, charger absent and output off.
Connect PWR IN. Check for startup before pressing once if still off. SSH in. On this and each later boot
record `cat /proc/sys/kernel/random/boot_id`, inspect `findmnt -no FSTYPE,OPTIONS /`
(ext4, rw), `systemctl --failed` and `sudo journalctl -k -b` for resets,
MMC, I/O, ext4, voltage and thermal issues. Recheck after load. A quiet
throttle flag cannot clear this supply. Zero lacks the cited detector.

Use [104 foreground launch](104_STRIDE.md#launch-once) in tmux with a
fresh private v5 copy containing **only verified isolated test peers**
and no fallback files. Verify every destination, room, action and observer
before launch. No live keys or routes to equipment. Stop if unavailable.
For B2 and the isolated C recheck use the published v5 Roku/Denon starter
(`a2354e43`) in a fresh network namespace. Assign `192.0.2.3/32` to lo
only, drop privileges, verify distinct namespace and no external interfaces
or default route. Observe Den Down locally on port 8060. Omit admin flags
for these isolated runs. The three prompts below apply to D only.
Never acknowledge a USB-only probe on battery. Preserve physical input,
full diagnostics and qualified defaults. No mode override.

For the live foreground launch supply absolute v5 path, private Pi IPv4 and
trusted IPv4 CIDR in order, Enter after each, all untimed. No app tokens
or response deadlines. Ctrl-C once to stop. Start released, knobs at rest,
RUN and verified Den position. Require correct primary revision, settled
room, enabled controls and no unsolicited traffic to equipment or action
at the peer. Turn Custom Action one detent without pushing. Expect local
OLED selection only. Tap Roku Down once briefly and release. Expect one
matching tap at the isolated peer and feedback. Check voltage near Pi under
load where safe, record location and limitations. Avoid exposed live probes.
Observe ordinary handling, connectors and case heat. Idle five minutes
without an inline meter from boot (never unplug one while running). Expect
normal OLED blanking, continued SSH and unchanged boot ID. If measurement
requires breaking power, plan a separate approved shutdown first.

### C — Shutdown and cold start

1. Release controls, drain work, retain private evidence and press Ctrl-C
   once. Require exit 0, shell prompt, process absent, listener and devices
   released per [104 exit](104_STRIDE.md#evidence-and-exit). Request
   `sudo poweroff`. Wait for the complete A halt cue. Only then double
   press within one second. Physically unplug the sole USB feed.
   Only claim button isolation if directly verified at the Pi. Investigate any failure before restart.
2. Reconnect, observe for 10 seconds and press once only if still off. Repeat B boot checks, require a
   different boot ID and repeat isolated launch with the same reviewed
   configuration. Verify revision, no replay or startup command and one
   fresh Down tap only on request. Exit cleanly as above, keeping Linux
   running only if supervised with ample reserve for D. Otherwise halt and
   isolate. Repeat boot checks if returning later.

### D — Separate live approval after A–C

Agree targets, limits and expected picture successor first. Apply
[104 live safeguards](104_STRIDE.md#preflight-and-limits), including second
observer, independent audio limits, mute and original remotes. Maintain
SSH and ample reserve. Stop early on falling charge. Use the same launch
prompts with reviewed **105 live** primary `287adc27`, activation 1.
Verify RUN / Den and quiet startup. From the couch, pause after each effect.

* Turn Denon Volume down one detent, then up one. Check actual level and OLED.
* On a harmless Roku list tap Down then Up, releasing each. Expect one move
  each way and no continued motion.
* With reviewed TV focus, scroll to Den Picture Cycle, verify exact name,
  push Run once. Expect admission, one intended mode advance and dismissal.
  Check the TV and OLED completion independently.
* Once idle select CONFIG, verify heading and download one private Diagnostics
  capture. Return to RUN, verify Den and closed admin access. Record feel,
  responsiveness, heat and any anomalous effects. Finish with C step 1.

Supervised charger-free use only. Follow [disconnected charging](../../docs/HARDWARE.md#dfr0969-supply).
No endurance claim, cutoff trial, charger transition exercise or service work.
