# 103 — The Monster’s Fast Lane

**Historical proposal only.** [104](104_STRIDE.md) supersedes the 400 kHz
procedure and rollback below. Neither was used. Do not run them.

## Owner comparison at 100 kHz

David deployed #106, `6247e44fa06775024002cb5558f167fcb650726e`, clean.
Three shortened runs with physical controls, installed OLED and simulated
destinations. Owner-supplied medians in ms, in [102 mode order](102_REFLEXES.md#oled-accounting-and-decision).

| Measurement | Baseline (stock) | Page transfer (packed) | Combined |
|---|---:|---:|---:|
| Rendering | 3.769 | 3.798 | 4.696 |
| Conversion overhead | 12.946 | 2.540 | 2.019 |
| SMBus transfer | 146.038 | 150.048 | 154.025 |
| Post to output | 187.662 | 188.557 | 180.539 |
| Volume edge to decode | 1.010 | 1.024 | 1.078 |
| Volume decode to admission | 0.626 | 0.690 | 0.646 |
| Custom decode to post | 0.325 | 0.326 | 0.343 |
| Event-loop delay | 0.282 | 0.280 | 0.286 |

Responsive controls, no undesirable flashing, no appreciably quicker
inversion. Volume commands continued during native Roku navigation holds.
Custom Action and room selection worked normally. All three exited cleanly
in about 9 ms each. No complete cards, raw distributions or explicit retry
counts supplied for this comparison. Keep the [two full rounds](102_REFLEXES.md#two-completed-pi-rounds)
separate.

**Retain stock and retire both alternatives from active comparison.**
Packing saved 10.406 ms in conversion plus overhead but post to output
rose 0.895 ms. Combined saved 10.927 ms in that bucket and 7.123 ms
end to end while bus time rose 7.987 ms. Neither showed a meaningful
practical gain. Fewer calls and less packing work are real advantages,
but CPU savings under load remain unmeasured. They do not justify owning
pixel layout, controller framing or the combined path’s private bus access.
Keep the isolated probe and tests for reproducibility. No production change.

## GPIO disposition

Retain the deployed [reader](../../clonker/controls/gpio.py) provisionally.
After four busy passes it can yield once in eligible verified RUN with
space for 64 more events within 256, preserving touched pins and predictions.
No sample commits at yield. Selector activity, mismatch or rearm blocks
extension. Exhaustion still invalidates. [102 pipe tests](102_REFLEXES.md#software-verification)
support the safety rationale. All three runs used this same reader.

No scheduling benefit established. During ordinary future use collect
yield causes, successful verifications versus pass-limit losses, recovery
and pressure counts, batch sizes, release balance and loop/input tails
per comparable workload and exposure against pre-102 evidence. Check for
stale commands or missed input. No observed yields would tell us little.
A causal claim needs matched reader comparisons under actual pressure.
No decoder adjustment or separate campaign proposed.

## What can run faster?

[Installed hardware](../../docs/HARDWARE.md) and [donor evidence](005_HARDWARE_REUSE.md)
identify a 1.3-inch 128×64 SH1106 at 0x3c. Donor firmware requested
400 kHz. That supports feasibility, without identifying the breakout
revision, actual donor clock, level shifting or harness margin. Only the
OLED is documented on header I²C1 (BCM2 SDA, BCM3 SCL labelled SCK).
Controls use separate GPIO. The battery board stays disconnected.
Confirm by tracing both wires and checking clients and ownership below.
An unregistered target can be invisible in sysfs. Do not scan.

[SH1106 datasheet](https://github.com/Charly16091976/Sh1106_datasheet/blob/main/SH1106.pdf)
pp. 36 and 43 and [UM10204 Fast-mode](https://www.nxp.com/docs/en/user-guide/UM10204.pdf)
give the checks at the panel.

* Controller supports up to 400 kHz. Confirm PCB identity, module rating,
  circuit and any other target before trial. Use common ground, 3.3 V
  supply and pull-ups, never 5 V on Pi pins. Verify actual logic rail
  VDD1 (1.65–3.5 V) and translation. For direct 3.3 V logic require
  high ≥2.64 V and low ≤0.66 V at the chip, no high above VDD1.
  SDA ACK low ≤0.4 V at 3 mA for VDD1 >2 V. Check both ends.
* Owner historical VCC–SCK ≈3.064 kΩ, VCC–SDA ≈3.060 kΩ,
  SCK–SDA ≈20.02 kΩ. These do not fit a simple pair of 3 kΩ
  resistors to one rail. Keep separate from [085 post-transfer](085_SURGERY.md#owner-results)
  SDA–SCL 3.059 kΩ. In-circuit paths and measurement topology matter.
  Two 10 kΩ pulls could explain 20.02 kΩ across isolated lines.
  With nominal Pi 1.8 kΩ pulls that would give 1.53 kΩ per line,
  about 1.9 mA at 0.4 V. Confirm before relying on this model.
* At 3.3 V nominal minimum pull-up (3.3−0.4)/3 mA ≈967 Ω.
  For a passive RC line, 30–70% rise ≈0.8473 R C. At 300 ns maximum,
  1.53 kΩ permits about 231 pF, 3.06 kΩ about 116 pF. Include wiring,
  inputs, board, probe and tolerances. Absolute per-line limit 400 pF.
  Check **both** rise and fall from 20 + 0.1 Cb to 300 ns (Cb in pF)
  on both lines. Resistance alone proves no timing margin.
* Require SCL low ≥1.3 µs, high ≥0.6 µs, data setup ≥100 ns, hold
  0–0.9 µs, START hold, repeated START setup and STOP setup ≥0.6 µs,
  bus free ≥1.3 µs. A symmetric 400 kHz period gives only 1.25 µs
  per half. Verify actual thresholds, ACKs and timing with an oscilloscope
  at the module during writes. A logic analyzer can count clocks and gaps.
  Successful frames alone cannot qualify the bus.

## Clock and latency

[Platform](../../docs/PLATFORM.md) records Zero 2 W Rev 1.0, **Trixie**
13.8 arm64, 6.18.65+rpt-rpi-v8. The [installed OS](https://www.raspberrypi.com/documentation/computers/config_txt.html)
uses /boot/firmware/config.txt. The [firmware parameter](https://github.com/raspberrypi/firmware/blob/master/boot/overlays/README)
`i2c_arm_baudrate` changes the entire ARM bus on reboot.
The [downstream bcm2835 driver](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/i2c/busses/i2c-bcm2835.c)
reads clock-frequency at probe and requests an exclusive rate. It rounds
parent/request up to an even divisor (250 MHz example gives 626 and
399.36 kHz). Check the installed binding and matching kernel source if
different. Device tree shows the request, clock debugfs the derived rate
if exposed, and SCL periods within bytes the effective wire rate.
Measure several bursts, excluding idle gaps. Expect about 10 then 2.5 µs.

[Stock trace](101_TAMING.md#output-decision) and [pins](../../requirements.txt)
use Pillow 13.0.0, luma.oled 3.16.0, luma.core 2.6.0 and smbus2 0.6.1
through i2c-dev. Eight command blocks and eight native page writes cost
8 × (5 + 130) × 9 = 9,720 clocks for an awake changed frame.
Ideal 97.2 → 24.3 ms. If the extra 48.838 ms stays fixed, expect
73.138 ms SMBus. If all measured bus time scales, about 36.5 ms.
Subtracting the same savings from stock post to output suggests roughly
115 or 78 ms respectively. These are scenarios, no bounds or predictions
of visible inversion duration. Medians are independent. Driver gaps,
coalescing, pixel matches and waiting behind a write can change the mix.
The 100 ms start interval may dominate sustained updates. Keep the
[independent worker and protection](../../docs/ARCHITECTURE.md#independent-oled),
including four seconds from successful alert presentation, feedback and
diagnostic defaults unchanged.

## One conditional owner comparison

**Stay at 100 kHz pending electrical review and explicit owner approval
for the edit, reboots and isolated test.** If module support, clients,
timing verification or recovery access remain unresolved, stop here.
This supersedes the tentative 100 bus trial. No deployment needed.

1. Use direct USB wall power, DFRobot disconnected, released RUN 1.
   Arrange safe probe access with power off, no powered wiring changes.
   Have offline boot-partition recovery available. Run the entire
   [100 read-only SSH preflight](100_WAKES.md#termius-after-separate-approval)
   through the sysfs listing only, in a fresh tmux session. Require the
   clean deployed SHA above, pinned venv, exclusive free GPIO and panel,
   correct mux, no competing clients, 100000 Hz and one effective
   [081 setting](081_NERVES.md#owner-closeout). Also run before and after.

```bash
cat /etc/os-release
dpkg-query -W "linux-image-$(uname -r)"
readlink -e /sys/bus/i2c/devices/i2c-1/../driver
cat /sys/bus/i2c/devices/i2c-1/name
od -An -tu4 --endian=big /sys/bus/i2c/devices/i2c-1/of_node/clock-frequency
sudo grep -i 'i2c.*div' /sys/kernel/debug/clk/clk_summary
```

Use these parent driver and name paths if the older preflight lacks
/sys/class/i2c-adapter. Clock summary is optional if unavailable. Resolve OS or driver discrepancies
first. Inspect sections and included files for overrides. Only after all
gates, with no previous backup, run once.

```bash
f=/boot/firmware/config.txt
test ! -e "$f.before103" && test "$(grep -cx 'dtparam=i2c_arm=on' "$f")" = 1 &&
sudo cp "$f" "$f.before103" &&
sudo sed -i 's/^dtparam=i2c_arm=on$/dtparam=i2c_arm=on,i2c_arm_baudrate=400000/' "$f" &&
sudo diff -u "$f.before103" "$f"
```

2. Require exactly that one replacement (diff status 1). Run `sudo reboot`.
   Reconnect by SSH, recreate tmux and repeat preflight expecting 400000.
   Stop and restore on discrepancy. Capture the first stock writes for
   scope review before gestures. Stop for out-of-spec signals.

3. Card 1 only. Enter **USB-ISOLATED → mark → log → report → quit**,
   one per line, no deadline for any token. Wait for Loopback only,
   stock, 100 ms and RUN / Den before mark. Use the same app directory.

```bash
cd ~/clonker-20000/app
umask 077
sudo unshare --net -- sh -ec '
  ip link set lo up
  exec setpriv --reuid="$1" --regid="$2" --init-groups --no-new-privs \
    env HOST_NET="$3" "$4" -B -m engineering.probes.operate_100 --ms 100 --transfer stock
' sh "$(id -un)" "$(id -gn)" "$(readlink /proc/self/ns/net)" "$PWD/../venv/bin/python"
echo "exit $?"
```

After mark alternate Home and Back five times each about a second apart.
Watch ordinary text and inverted admission return to normal. Fast
completion may coalesce inversion. Hold Down about one second while
turning Volume three clicks each way, then release. Scroll Custom both
ways briefly without pressing. Travel briskly 1→3→1. Let Den settle.
Use log to verify balanced Down and concurrent MVUP/MVDOWN, latest
selection and no scroll or travel traffic. Compare report counts, SMBus
and post-output medians against 146.038 and 187.662 ms. Save tails,
conversion, governor, loop, Volume, yields and losses privately.
Post-output measures software completion, including matched frames where
tracked. Judge visible speed separately.

Stop immediately with quit or Ctrl-C for wrong traffic, missing release,
inhibition, corruption, flashing, responsiveness regression, any transfer
error, retry or worker fault. Weak edges can produce NACK, EIO or timeout.
A retry can hide a failure and a blocked ioctl can delay exit.
Require zero errors/retries, Stopped early, shutdown status and shell exit
0, dark panel and released devices (repeat fuser and line checks).
Record shutdown seconds. Never start a second instance.

### Restore after the trial or any failure

After stopping, check the diff again. Only reverse the single approved
change. Preserve unrelated edits if any and resolve manually before reboot.

```bash
f=/boot/firmware/config.txt
sudo diff -u "$f.before103" "$f"
```

```bash
f=/boot/firmware/config.txt
sudo cp "$f.before103" "$f" && sudo cmp "$f.before103" "$f" && sudo reboot
```

If SSH is unavailable, use local console or restore config.txt from
config.txt.before103 on the offline boot partition after safe shutdown.
Reconnect and repeat preflight at 100000. Confirm normal display on next
approved use. Keep 100 kHz pending review even if this comparison succeeds.
