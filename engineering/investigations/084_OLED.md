# 084 — Giving the Monster a Face

[PR #88](https://github.com/djacobson/clonker-20000/pull/88) review candidate. [082-A](../../docs/DEVELOPMENT.md#schrödingers-switches)
is closed on the installed PR #87 merge. No new Zero work.

## Direct donor review

Reviewed [Clonker 10000 at c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67).
Paths below are under firmware/clonker unless noted.

* main.py gates the optional OLED on physical controls. Initialize dark,
  announce CLONKER / READY!, announce CONFIG / MODE and RUN / MODE on
  transitions. Skip polling during system sleep. Log init or poll failure
  and continue without output. Panel idle is distinct from system sleep.
* device_config.py allows 40-character room and 60-character action names.
  controls/physical.py resets selection on room change, shows ROOM n over
  the name and wraps through configured actions locally. Empty lists get
  NO CUSTOMS. Selection shows the name alone. Run inverts that name on
  successful dispatch until changed, reset or asleep. No general recipe
  completion or partial-delivery screen. actions.py reports predicted mute
  after success. Navigation, POW!, PLAY/PAUSE, sleep, reboot and repeated
  volume feedback illustrate why short replaceable labels and activity
  renewal matter. Failures generally went to logging.
* display/oled.py and tests in firmware/tests/{hardware/test_oled.py,
  system/test_oled_rendering.py} confirm the SH1106 setup and simulated
  RAM, power and inversion checks. See [pixel details](080_MAPPING.md#what-the-original-actually-does)
  in the mapping investigation. A centered 5×7 alphabet, 6-pixel heading
  pitch and 12-pixel body pitch give 21 and ten cells with generous vertical
  separation. The last dirty request wins. Idle off at 15 seconds was the
  expiry mechanism. Partial pages and hardware inversion reduced traffic.
* docs/DEVELOPMENT_HISTORY.md (“The OLED receives some TLC”) reports about
  66% less sampled heap drawdown and 27% less elapsed time with reusable
  buffers. The TCP problem recurred. Those findings support keeping local
  feedback cheap without implying OLED causation or Linux performance.

## Linux choices

[Architecture and lifecycle](../../docs/ARCHITECTURE.md#independent-oled)
describe the public operations and worker. Splitting the old poller into
display/__init__.py (state and scheduling), render.py (pure frames) and
oled.py (synchronous panel) leaves demo.py as the only hardware caller.
No application, queue, adapter, configuration or GPIO acquisition required.
The opener imports the shared address only on hardware opt-in.

Keep the centered uppercase presentation and inverted acceptance. Use
Pillow's bundled scalable font, measured bounds and ellipsis instead of
fixed glyphs, custom faces, bit expansion or page buffers. DE-002 adds
the originating room even on selection. Keep global messages separate.
Owner review restored persistence for ordinary commands and inverted
admission until replacement or 15-second idle blanking. The demo holds
Mute on and inverse Movie beyond two seconds. Only an explicitly timed
Ready falls back to the room. The third line illustrates D45 progress,
uncertain delivery and unattempted work. Evaluate wording on the panel.
Movie done describes simulated local completion only. DAVID SENT ME has
no diagnostic effect. System sleep, actual result mapping and hookup wait.

Keep one important overlay. The latest alert can supersede another alert
immediately, even during protection. A distinct publication starts its own
four-second hold on successful output, including identical visible pixels.
Frame identity prevents a late write from acknowledging its replacement.
Changes under the same alert require no redraw. On dismissal use the latest
relevant ordinary state, accounting for explicit expiry and idle time.

Internal REFRESH spaces update starts by 100 ms including layout and bus
time. A simulated 250 ms write allows the next pending update immediately
on return. Leave tuning for wired measurements. No editor control.

Reviewed luma.oled 3.16.0 sh1106 and luma.core 2.6.0 device and serial
sources. The driver clears and shows on construction and owns page offset
and full-frame encoding. Its base registers cleanup at interpreter exit.
Override that callback to avoid late bus access, explicitly hide and close
the managed smbus2 interface on the worker, including release on failed
construction. A terminal fault needs a new instance. No automatic reopen
loop. Ordinary publishers remain independent of output health. Keep the
error and retry count observable. Default shutdown absorbs display faults,
while the wired demo checks during operation and after cleanup, treating
even a recovered retry as a qualification failure. An in-flight synchronous
write can delay both fault observation and worker exit indefinitely.

## Verification and limits

CPython 3.13 in Cloud passed 21/21 portable [focused tests](../probes/test_display.py).
Coverage includes 1,000 updates behind a gated write, final pixels,
persistence, overlapping and identical alerts, timing, cancellation during
a write, single-thread ownership and strict versus optional failure paths.
Ran the timed demo with fake hardware. All 596 existing regression tests passed in one run.
Reproduce both groups from root with dependencies available and loopback enabled

```sh
PYTHONPATH=engineering/probes python3.13 -m unittest engineering/probes/test_*.py $(grep -l unittest engineering/probes/qualify_*.py)
```

Cloud used installed Pillow 11.1.0 and made existing pure Python networking
packages visible to 3.13 from the shared 3.12 site directory. No installs.
The separate [unwired Pi entry point](../../docs/DEVELOPMENT.md#unwired-zero-qualification)
adds an installed-stack case. Cloud returned exit 1 as expected for missing
smbus2. The fake bus checks the injected SMBus block-write path.

## 084-A owner closeout

David used Clonker - Deploy in Termius after PR #88 merged. Fast-forward
from `de20d6a` to `8258078f64ccdd0ede89b85a19599bf41e31b8bc`,
main synchronized with origin/main and tree clean. The [installed command](../../docs/DEVELOPMENT.md#unwired-zero-qualification)
passed all 22 tests in 2.527 seconds, final `OK`, in the actual Zero 2 W
venv with the pinned stack including simulated SMBus SH1106 exercise.
No actual I²C transactions. Donor undisturbed. No further unwired runs.

One nonfatal upstream warning at `luma/oled/device/init.py` line 199
for future dependency review only. Leave packages and warning intact.

> Image.Image.getdata is deprecated and will be removed in Pillow 14 (2027-10-15). Use get_flattened_data instead.

Physical transfers and panel behavior were outside 084-A.

## 084-B — Physical OLED PASS

David ran the complete [standalone demonstration](../../docs/DEVELOPMENT.md#wired-demonstration)
on the installed SH1106 using the permanent Termius snippet `Clonker - OLED Demo`.

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m clonker.display.demo --hardware
```

The demo reported no errors or retries, printed `Stopped.` and returned
to the shell. David said it worked perfectly and preferred the larger
fonts on both lines. Rendering felt slightly slower than Clonker 10000
but responsiveness was perfectly acceptable. No comparative timing was measured.

Retain the independent OLED worker, 100 ms refresh governor and 100 kHz
I²C bus (0x3C on /dev/i2c-1). Optional later tuning could evaluate a
shorter refresh interval and, after electrical qualification, 400 kHz
I²C. Measure actual responsiveness before drawing performance conclusions.
