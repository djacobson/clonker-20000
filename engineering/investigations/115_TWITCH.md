# 115 — The Monster Has a Twitch

**First finding.** Five single-edge reads can be enough. In the
[host test](../probes/test_twitch.py), consecutive alternating Custom A
events with a sixth waiting produced global pass limit. Quiet after five
verified successfully. This models arrivals between calls, not a six-edge
backlog (which can fit in one read). No overflow needed. The owner's
eight inhibitions in ~59 s across seven recoveries don't identify a line.
Recorder retention and GPIO queue integrity are independent.

## First catch on clonker-pizero

Owner verified Zero 2 W, Debian 13.8 Trixie and deployed #118 at 41a7fc6.
Run this read-only block **while production is healthy**. Keep the output.
It reads chip metadata without requesting lines. Compare the development
binding with production before testing. Stop on a version discrepancy.

```bash
(
cd / || exit
uname -srvm
systemctl show clonker.service -p ActiveState -p SubState -p MainPID -p NRestarts
dpkg-query -W 'libgpiod*' gpiod 2>/dev/null
"$HOME/clonker-20000/venv/bin/python" -IB -c 'import sys,gpiod; print("dev",sys.version,gpiod.__version__)'
sudo -u clonker-svc /opt/clonker/.venv/bin/python -IB - <<'PY'
import sys, inspect, gpiod
from gpiod import _ext
print(sys.executable, sys.version, gpiod.__version__, _ext.__file__)
for module in (gpiod, _ext):
    for name in ('api_version', '__api_version__', 'version_string'):
        value = getattr(module, name, None)
        if value is not None:
            print(name, value() if callable(value) else value)
for f in (gpiod.request_lines, gpiod.LineSettings, gpiod.LineRequest.read_edge_events):
    print(f.__name__, inspect.signature(f))
with gpiod.Chip('/dev/gpiochip0') as chip:
    info = chip.get_info()
    print(info)
    for pin in range(info.num_lines):
        line = chip.get_line_info(pin)
        if line.consumer == 'clonker':
            print(line)
PY
)
```

Use an existing Termius tmux shell. No confirmation tokens or deadlines.
**GO** means begin. **STOP** means hands off immediately. The probe exits
after RUN returns or one second after loss. **Ctrl-C** finishes without
waiting for a twitch. No other input. Keep power stable, release controls,
let actions and saves finish and close other monitors. Room 1, RUN.

Fetch only the experiment into a temporary directory. Leave the development
checkout and deployed release untouched. Run blocks individually.

```bash
cd ~/clonker-20000/app &&
git fetch origin assignment-115 &&
lab=$(mktemp -d) &&
git archive FETCH_HEAD clonker engineering/probes | tar -xC "$lab" &&
cd "$lab" &&
~/clonker-20000/venv/bin/python -Bm engineering.probes.gpio_lab.twitch --help
```

After successful help output, stop production. Require inactive, success
and exit 0. On failure use [inspection](../../docs/APPLIANCE.md#process-recovery-and-inspection).

```bash
sudo systemctl stop clonker.service &&
systemctl show clonker.service -p ActiveState -p Result -p ExecMainStatus
```

```bash
catch_twitch() {
  [ "$(systemctl is-active clonker.service)" = inactive ] || return 1
  log=$(mktemp "$HOME/twitch-XXXXXX") || return 1
  echo "$log"
  ~/clonker-20000/venv/bin/python -Bu -m engineering.probes.gpio_lab.twitch "$@" | tee -i "$log"
}
catch_twitch
```

1. Turn Custom a few clicks each way. Ease into a partial detent and
   reverse slowly near the boundary. Pause between gestures.
2. Press straight down, hold briefly and release. Repeat with one Up tap
   during the hold. Compare the same motions on Volume.
3. Stop at the first incident. If quiet after this short round use Ctrl-C.
   Share the gesture, inventory and `cat "$log"`. No GO or a busy request
   means stop and check setup. Never force line ownership.

After review, repeat with `catch_twitch` in this shell. Each file is separate.
If tiny continuous reads dominate, compare the same motion once with
`catch_twitch --passes 5`. This process-only change also scales the derived
event budget and pressure threshold in passes. Compare small batches well
below budget, retries, verification, output and travel. A silent run alone
proves nothing. Leave debounce and bias unchanged.

After probe exit release all controls, return to RUN and restore immediately.

```bash
cd ~/clonker-20000/app
sudo systemctl start clonker.service
sleep 5
systemctl show clonker.service -p ActiveState -p SubState -p UnitFileState -p Result -p NRestarts
```

Require active/running, enabled, success, zero restarts and normal room
display. Inspect unexpected results. On disconnect reattach tmux and
finish the probe before starting the unit. No enablement change needed.

## What to look for

[Reader.turn](../../clonker/controls/gpio.py) uses one v2 request for 21
active-low pull-up inputs, both logical edges, monotonic clock, no kernel
debounce requested and default kernel buffer. Requirements pin gpiod 2.6.0.
The installed API, kernel and live line flags await inventory. A debounce
argument doesn't prove hardware support. Read size doesn't measure FIFO
capacity. No driver defect established.

* One pass polls without blocking, reads at most 64 if ready, validates
  per-line numbering and timestamps and updates predictions. Still ready
  skips sampling. Otherwise it reads all levels and polls again. Readiness
  now discards the snapshot. A first quiet prediction mismatch also retries.
* Four unsuccessful passes normally exhaust the turn. In eligible RUN
  with decoder, no rearm, selector touch or quiet disagreement and at most
  192 events consumed, yield once and try one final pass with retained
  predictions and touches. No deadlines advance on unverified input.
  Scheduling can change which check sees arrivals.
* No consistent shared sample means room, CONFIG and outstanding gestures
  cannot safely advance independently. Existing [recovery](../../clonker/controls/recovery.py)
  can isolate identical quiet mismatches confined to one button or pair on
  passes one and two without selector activity. Busy drains lack that proof.
  Gaps or invalid timestamps invalidate separately. Repeated pressure,
  losses or four consecutive exhausted turns can escalate to source error.
* Exhaustion suspends fd watching for 30 ms, retries, seeds held buttons
  silently and requires 50 ms room stability. About 80 ms minimum plus
  scheduling, renewed activity or another retry fits the reported 90–127 ms.
  Exact contributions unknown. Shift stays cancelled until a fresh press.

The [probe](../probes/gpio_lab/twitch.py) reuses lab names and taps actual
listen, Reader and Recovery. The older lab compares shadow decoders and
[rhythm](../probes/rhythm.py) has a separate reader. Here all rooms are
assigned, outputs go only to memory, and source errors end the run without
application reopen. No equipment, private configuration or application
load. Tracing adds timing overhead. Compare acquisition outputs only.

Last 12 turns through loss and last eight recovery turns show read counts,
first six edges plus last and gaps per batch (ns, BCM, logical edge,
line then global sequence), active pins, prediction differences before
masking, retries and residual travel. Omitted pins in snapshots are inactive.
Readiness after a read or snapshot explains each marked retry. A quiet diff
can explain another pass. Evidence masks use bit BCM. Global numbering was
irregular in prior work. A line gap shows missing sequence numbers, without
identifying FIFO eviction. Continuous numbers cannot exclude physical edges
never reported. Check Up press/release versus loss and re-enable times.

## Why the Pico could tolerate it

[Clonker 10000 at c908b67](https://github.com/djacobson/clonker-10000/tree/c908b67/firmware/clonker)
main.py targets 1 ms cooperative physical polls. controls/physical.py scans
selectors, buttons then encoders. encoders.py reads two digitalio pull-ups
sequentially, without an edge FIFO. Both implementations accumulate four
signed transitions, cancel reversals and clear partial travel on a two-bit
jump. Linux feeds verified grouped snapshots, not every queued edge.
Pico buttons.py polls active-low pull-ups with 30 ms knob debounce.
Linux also debounces pushes for 30 ms, **after** raw acquisition. Short
excursions between Pico polls can vanish or cost a step without imposing
a shared drain deadline. Electrical equivalence remains unmeasured.

Compare Custom 10/22 and push 27 with Volume 5/11 and push 9. Brief
alternation near motion on both supports ordinary bounce. Sustained
one-sided chatter at rest or during a steady hold implicates that circuit.
Phase edges on straight pushes suggest shaft coupling. Check wiring,
ground and bias before blaming contacts. Correlated unrelated lines merit
electrical checks. Large batches with old timestamps suggest delayed
service. Repeated readiness with tiny contiguous reads favors sensitivity
to timing. Preserve global protection until independent selector and
healthy-input verification is demonstrable. Shorter waits alone cannot
restore unseen travel or invalid gestures.

**Replacement inconclusive.** Recommend replacement if repeatable excess
noise or dropouts follow the component after wiring and input path are
controlled. Software containment remains worth evaluating independently.
