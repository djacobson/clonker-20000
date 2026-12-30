# 081 — Inspecting the Monster’s Nerves

Chapter 14 · Documentation only. ChatGPT review and David’s approval
must precede platform changes or active tests. Keep the Zero unwired
and donor intact. [080](080_MAPPING.md) merged in PR #85 at
`e85eabd5e28049a5f914116a4451cf8b4c2027c6`. Its complete
[transfer sheet](080_MAPPING.md#transfer-sheet-for-review), revised owner
decisions, [standalone monitor](080_MAPPING.md#standalone-control-monitor)
before application use and [separate transplant gate](080_MAPPING.md#gates-and-targeted-qualification)
stand. No wiring, deployment or equipment control authorized.

## Owner evidence, read-only 081-A and 081-B

* Raspberry Pi Zero 2 W Rev 1.0, Debian GNU/Linux 13 (Trixie),
  ARM64/aarch64, Linux 6.18.65+rpt-rpi-v8, Python 3.13.5.
* /dev/gpiochip0 is pinctrl-bcm2835 with 54 lines. gpiochip4 links
  to gpiochip0. Offsets 0–27 match BCM and were inputs, unclaimed
  in pinmux. No current conflict observed for the 21 proposed controls.
  BCM0–8 and 15 read high, 9–14 and 16–27 low. These samples establish
  neither pull configuration nor safety during boot, restart or halt.
  Retain 080’s unloaded pad and bias checks before grounding anything.
* No SPI nodes, serial device symlinks or loaded serial-getty units.
  Kernel arguments still include `console=ttyS0,115200 console=tty1`.
  Leave console routing and spare BCM14/15/21 alone. Keep BCM0/1 reserved.
  Review applicable Zero sections, [all] resets and includes in firmware
  order. Other model filters do not automatically apply. Retain
  `dtparam=audio=on` and `dtoverlay=vc4-kms-v3d`. Neither entry alone
  demonstrates a header claim. Recheck PWM/PCM and SPI mux after reboot.
* Owner belongs to gpio, i2c and spi. Only i2c-2 in sysfs, no
  /dev/i2c-* nodes, BCM2/3 plain inputs. Bus 2 cannot substitute for
  header I²C1. Group membership alone cannot prove device access.
* System gpiod CLI, libgpiod3 and Debian python3-libgpiod report 2.2.1.
  Python distribution metadata reports gpiod 2.2.0. Record each layer
  separately. System GPIO v2 is already present. Also gpiozero 2.0.1,
  lgpio 0.2.2.0 and smbus2 0.4.3. No luma.oled, luma.core, Pillow
  or i2cdetect.
* Clonker Dev Shell in `~/clonker-20000/dev` ran
  `~/clonker-20000/venv/bin/python3` 3.13.5 with base prefix /usr.
  Neither gpiod nor smbus2 imports there. Isolation explains the
  discrepancy without a broken system installation.

## Recommendation

Keep the existing isolated venv. [Development](../../docs/DEVELOPMENT.md#pi-development-and-deployment-l13)
uses one environment for dev and app, so changes affect both. The documented
Pi-local bin/deploy.sh checks and fast-forwards app/main without launching
it. Its source is outside this checkout. Do not rely on deploy to provision
or roll back dependencies. [requirements.txt](../../requirements.txt)
pins application dependencies separately. Leave it unchanged for this
standalone proposal. Carry accepted versions into normal pinning when
integrating hardware.

Using system-site-packages would reuse native, distro-maintained GPIO
and SMBus packages and avoid building them if wheels disappeared.
It would also expose unrelated system modules to both trees, allow local
pins to shadow distro versions and couple reproducibility to APT updates.
OLED dependencies would still need provisioning. Prefer one explicit
wheel set and unchanged shell snippets. The PyPI GPIO binding brings
its own native library by default, so test it independently of the CLI.

Public PyPI release metadata lists CPython 3.13 manylinux aarch64
wheels for [gpiod](https://pypi.org/project/gpiod/2.6.0/#files),
[Pillow](https://pypi.org/project/pillow/13.0.0/#files) and
[cbor2](https://pypi.org/project/cbor2/6.3.0/#files), and universal
Python wheels for [luma.oled](https://pypi.org/project/luma.oled/3.16.0/),
[luma.core](https://pypi.org/project/luma.core/2.6.0/) and
[smbus2](https://pypi.org/project/smbus2/0.6.1/).
Use SH1106 with Pillow and core’s I²C interface over smbus2/i2c-dev.
Core requires cbor2 but SPI and GPIO extras are optional. Skip them.
Confirm resolution on the actual interpreter. If wheels fail, stop and
review distro reuse before adding compilers, Python headers or image
development libraries. No APT changes, scans or OS upgrades proposed.

## Proposed owner sequence

Run blocks separately in Bash after approval. Stop on errors or drift.
Keep app and monitor stopped. No application launch or deployment.

### 1. Read-only baseline

```bash
cd ~/clonker-20000/dev && source ../venv/bin/activate
python3 -c 'import sys; print(sys.executable, sys.version, sys.base_prefix)'
grep include-system-site-packages ../venv/pyvenv.cfg
python3 -m pip check
python3 -m pip list --local
cat /boot/firmware/config.txt /etc/modules
grep -R -E 'i2c[-_]dev' /etc/modules-load.d /usr/lib/modules-load.d
ls -l /dev/gpiochip* /sys/bus/i2c/devices/
gpioinfo -c gpiochip0
pinctrl get 0-27
```

Expect isolation (false), the recorded interpreter and free inputs.
No grep match for i2c-dev is acceptable. Review included files and any
existing bus settings. Resolve discrepancies before continuing.

### 2. Resolver preview and installation

Preview may fetch metadata or wheels but changes no installed packages.
Keep the same shell. Require all six absent at baseline and only those
six proposed as additions. Save the output for rollback.

```bash
packages=(gpiod==2.6.0 luma.oled==3.16.0 luma.core==2.6.0 Pillow==13.0.0 smbus2==0.6.1 cbor2==6.3.0)
python3 -m pip install --dry-run --only-binary=:all: "${packages[@]}"
```

Install only after checking the preview. No reboot for Python.

```bash
python3 -m pip install --only-binary=:all: "${packages[@]}"
```

### 3. Configure header I²C1

Use one effective `dtparam=i2c_arm=on` in /boot/firmware/config.txt.
Uncomment an applicable line or add under the final [all] section
(create that section if needed). Avoid duplicates and speed overrides.
First confirm both pre081 backup and clonker-081.conf are absent. Keep a fresh backup and inspect the diff (exit 1 means differences).

```bash
sudo cp -n /boot/firmware/config.txt /boot/firmware/config.txt.pre081
sudoedit /boot/firmware/config.txt
sudo diff -u /boot/firmware/config.txt.pre081 /boot/firmware/config.txt
```

Stop before editing if the backup already exists. Only if i2c-dev is
modular and lacks persistent loading, add this one line in a new file
(check `modinfo -F filename i2c-dev` first, skip built-in support).

```bash
echo i2c-dev | sudo tee /etc/modules-load.d/clonker-081.conf
```

Reboot once for firmware and module loading, then reconnect via SSH.

```bash
sudo reboot
```

### 4. Read-only verification

```bash
cd ~/clonker-20000/dev && source ../venv/bin/activate
python3 -m pip check
python3 - <<'PY'
import gpiod, smbus2, cbor2, PIL, luma.core, luma.oled
from luma.core.interface.serial import i2c
from luma.oled.device import sh1106
from gpiod.line_request import LineRequest
from importlib.metadata import version
for m in (gpiod, smbus2, cbor2, PIL, luma.core, luma.oled):
    print(m.__file__)
for name in ('gpiod','smbus2','cbor2','Pillow','luma.core','luma.oled'):
    print(name, version(name))
print(gpiod.request_lines, gpiod.LineSettings, LineRequest.fd)
PY
ls -l /dev/i2c-1 /dev/gpiochip*
test -r /dev/i2c-1 && test -w /dev/i2c-1 && echo accessible
cat /sys/bus/i2c/devices/i2c-1/name
od -An -tu4 --endian=big /sys/bus/i2c/devices/i2c-1/of_node/clock-frequency
pinctrl get 0-27
gpioinfo -c gpiochip0
```

Require the pinned venv imports, accessible adapter 1, SDA1 on BCM2,
SCL1 on BCM3 and unchanged free control mux. Expect default 100000 Hz.
Investigate missing clock evidence or deviations. Device tree reports
configuration only. Start at 100 kHz for margin. Before later 400 kHz
consideration confirm module rating, 3.3 V pull-ups including parallel
board pulls, low-level sink margin and measured rise times with actual
cable capacitance (Standard-mode ≤1000 ns, Fast-mode ≤300 ns).
Require clean transfers and measured refresh benefit under separate
approval. No OLED transaction or speed increase here.

### 5. Active standalone GPIO check, unwired only

This temporarily claims inputs. Run as owner after verifying chip identity
and availability. Leave bias as found. No prompts, output drive, edge
stimulus or wait for activity.

```bash
python3 - <<'PY'
import gpiod
from gpiod.line import Direction, Edge
pins = tuple(i for i in range(4, 28) if i not in (14, 15, 21))
settings = gpiod.LineSettings(direction=Direction.INPUT, edge_detection=Edge.BOTH)
for attempt in range(2):
    with gpiod.request_lines("/dev/gpiochip0", consumer="clonker-081",
                             config={pins: settings}) as request:
        values = request.get_values()
        assert request.fd >= 0 and len(values) == len(pins) == 21
        print(request.fd, dict(zip(pins, values)))
PY
gpioinfo -c gpiochip0
```

Require both grouped reads, successful reacquisition after context exit
and no remaining claims. Stop on busy lines, permissions or API errors.
This cannot establish edge fidelity, bias, gestures or wiring safety.

### Rollback

In Dev Shell remove only additions confirmed against the saved baseline
(adjust for partial installation). Check dependencies again.

```bash
python3 -m pip uninstall luma.oled luma.core Pillow cbor2 smbus2 gpiod
python3 -m pip check
```

If configured, restore the backup only after confirming no intervening
edits (otherwise undo just the I²C edit with sudoedit). Remove the module
file only if created here. Reboot for platform rollback and repeat step 1,
checking the original mux, adapter inventory and absence of /dev/i2c-*.

```bash
sudo cp /boot/firmware/config.txt.pre081 /boot/firmware/config.txt
sudo rm /etc/modules-load.d/clonker-081.conf
sudo reboot
```
