# 084 — Giving the Monster a Face

Independent review candidate for ChatGPT and David. [082-A](../../docs/DEVELOPMENT.md#schrödingers-switches)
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
Use the room as fallback, explicit short command expiry and protected
errors. The third line illustrates D45 progress, uncertain delivery and
unattempted work. Wording and two/four-second durations are provisional.
Movie done describes simulated local completion only. DAVID SENT ME has
no diagnostic effect. System sleep, actual result mapping and hookup wait.

Reviewed luma.oled 3.16.0 sh1106 and luma.core 2.6.0 device and serial
sources. The driver clears and shows on construction and owns page offset
and full-frame encoding. Its base registers cleanup at interpreter exit.
Override that callback to avoid late bus access, explicitly hide and close
the managed smbus2 interface on the worker, including release on failed
construction. A terminal fault needs a new instance. No automatic reopen
loop. Ordinary publishers remain independent of output health.

## Verification and limits

CPython 3.13 in Cloud, 11/11 [focused tests](../probes/test_display.py)
including 1,000 updates behind a gated transfer, final pixels, error hold,
retry, cancellation during a write and single-thread ownership. Ran the
whole timed demo with a fake device and checked missing --hardware exits
before opening. Existing regression 596/596 across invocations. The broad
run passed 574 cases with three loader errors. Adding engineering/probes
to the import path resolved sibling imports in qualify_010, 011 and 022,
which passed all 22 cases. Reproduction from root with dependencies available
and local loopback enabled

```sh
PYTHONPATH=engineering/probes python3.13 -m unittest engineering/probes/test_*.py $(grep -l unittest engineering/probes/qualify_*.py)
```

Cloud used installed Pillow 11.1.0 and made existing pure Python networking
packages visible to 3.13 from the shared 3.12 site directory. No installs.
The Pi's pinned Pillow 13 and luma/smbus2 execution remain untested.

[Future owner procedure and stop conditions](../../docs/DEVELOPMENT.md#standalone-oled)
require [electrical preflight and separate transplant approval](080_MAPPING.md#gates-and-targeted-qualification).
Leave the donor installed. Verify 3.3 V supply, return, pull-ups, continuity,
boot safety and BCM2 SDA (3), BCM3 SCL (5) before approved powered work.
Target 1.3-inch 128×64 SH1106 at 0x3C on /dev/i2c-1, unchanged 100 kHz.
Check offset, readability, blanking, release and actual transfer and final
selection latency. Later measure with slow peers during integration.
400 kHz needs separate electrical review and measured benefit.
