# 115 — The Monster Has a Twitch

**Both encoders independently reached global pass limit.** Production
#118 (41a7fc6) restored by owner. No evidence warrants replacing either
encoder or changing the kernel. Next test is lab only.

## Owner evidence from clonker-pizero

| Run | Pass setting | Rotary edges | Global inhibitions |
|---|---:|---:|---:|
| 1 | 4 | 282 | 1 |
| 2 | 4 | 408 | 0 |
| 3 | 5 | 928 | 0 |
| 4 | 4 | 615 | 1 |
| 5 | 5 | 1093 | 0 |

No reported per-line gaps. Manual gestures varied. Neither five-pass
run exceeded three passes, so neither exercised the extra allowance.
Changing passes also scales the event budget. No rate comparison.
The five original `~/twitch-*` files remain on the Pi. Analysis uses
the owner's summaries. The earlier eight production inhibitions in
~59 seconds remain unattributed.

* Run 1, Volume A (BCM 5), gesture unknown. Reads 5, 1, 2, 2, 2.
  Queue still ready twice, snapshot race twice, then queue still ready
  on continuation. All 12 on one line, touched 32. RUN back in 84.404645 ms.
* Run 4, Custom B (BCM 22). Repeated ready queue, then continuation
  snapshot race. Touched 4194304. RUN back in 84.671297 ms.
* Both had first, second, discontinuities and selectors zero, timing None.
  A touched mask describes the consumed prefix. The unread tail could
  include a selector, release or sequence gap. A raced snapshot cannot
  settle that question. Neither overflow nor a trustworthy final state
  follows from these traces.

Zero 2 W, Raspberry Pi OS Lite Debian 13.8 Trixie, aarch64 SMP PREEMPT
6.18.65+rpt-rpi-v8. Both environments Python 3.13.5, gpiod 2.6.0,
reported API 2.3.2. System libgpiod/tools 2.2.1-2+deb13u1. Root gpioinfo
confirmed active-low, pull-up, both edges and no reported debounce on
/dev/gpiochip0. Volume A/B/push 5/11/9, Custom 10/22/27. Standalone
clonker-svc could import but couldn't open the chip. The unit supplies
supplementary groups. Service and development lab worked. No permission
changes or inventory rerun needed.

### Why directions can repeat

In the Raspberry Pi 6.18 branch (reference source, exact running build
unconfirmed), [BCM interrupt handling](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/pinctrl/bcm/pinctrl-bcm2835.c#L433-L457)
uses status bits and level checks. In the ordinary unfiltered
[GPIO v2 path](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/gpio/gpiolib-cdev.c#L768-L835),
the hard IRQ normally timestamps and numbers the request. A thread later
reads the logical level to classify a both-edge event, advances the line
counter and queues it. Fast contact reversals can coalesce or leave the
same sampled level twice. Across lines, thread completion can differ from
IRQ order. Compare per-line sequences in delivery order. Do not sort by
global number or insert inferred edges.

A logical rise means active (physical low). The binding delivers event
records. Reader assigns the predicted level, never toggles blindly.
Only verified A/B samples advance travel. Repeats alone neither add
steps nor prove electrical failure. The lab counts consecutive same-line,
same-direction reports with adjacent sequence numbers and minimum signed
timestamp delta separately from gaps. Negative deltas deserve inspection.
Continuous numbering cannot exclude transitions missed before numbering.

## Next experiment — one bounded recheck

[Recheck](../probes/gpio_lab/recheck.py) intercepts the actual production
pass-limit invalidation on the lab reader instance only. Baseline
`catch_twitch` remains available. Use `--recheck` for this round.

1. Only after the ordinary continuation fails from readiness or a race
   on one rotary phase in eligible RUN. Reject a pending deadline, live
   or muted button (including Shift), rearm, quarantine, mismatch or gap.
   Reserve 64 events inside the original 256. Freeze decoding and yield
   once through listen. No polling loop or extra sleep.
2. Give the same Reader **one** more verification pass. Require normal
   sequence/timestamp checks, a quiet queue and agreement across all 21
   levels. Restrict touches to that pair plus Up as a navigation witness.
   Cap age from the earlier of turn start and oldest edge at 5 ms through
   snapshot. This experimental acceptance bound is neither a debounce
   setting nor a scheduler guarantee.
3. On success discard the affected pair's partial travel and silently
   seed its A/B. Possible cost is a lost detent. Keep other history,
   advance Up through normal debounce and restore normal reader hooks.
   No outstanding Shift is eligible for rescue. A busy sixth pass, stale
   sample, changed scope or integrity failure falls back globally. Existing
   source error and pressure protections remain. No new dispatch path.

[Deterministic tests](../probes/test_twitch.py) reproduce both vetoes,
using run 1 batch sizes and representative single reads for run 4.
The tail is synthetic. With a quiet tail and Up, verification at a
scripted +0.5 ms preserves a partial turn on the other knob, completes
exactly one healthy step on subsequent movement and emits one Up
press/release without a suspect step. Sustained readiness ends at pass
six. Tests also cover races, gap, stale data, mismatch, CONFIG, room,
push, live gesture, budget and repeated directions. These timings are
inputs to a model. Physical latency and production load remain open.

| Approach | Trade-off |
|---|---|
| More passes | More synchronous work and possibly more buffered events consumed. No new safety evidence from runs 3/5. |
| Bounded recheck | One yield and a verified shared snapshot can avoid global reseed for a transient burst. All new decisions still wait during verification. |
| Mask a pair on the shared request | Can reset travel after verification. Cannot silence its queue traffic or prove selectors are current under sustained noise. |
| Separate requests per rotary pair plus authoritative buttons/selectors | Independent queues and budgets could sustain healthy service. Requires fair fd scheduling, separate decoder baselines, selector checks around commits, ownership and gesture cancellation across streams. Extra wakeups, reads and ordering races need review before implementation. |

Keep global containment for uncertain shared state. A genuinely isolated
pair could rejoin from a verified A/B without repeating room stability.
Changing the 30 ms retry alone leaves the 50 ms selector guard and lost
gesture. Neither interval was shortened. No guarantee of uninterrupted
navigation or Volume under sustained shared pressure.

## Short Termius round

Use tmux. No typed confirmations or response deadlines. **GO** means
begin. **VERIFIED** means stop turning and tap Up once, then release
to finish. **STOP** means hands off and wait for exit. On loss the
probe watches RUN for up to one second. **Ctrl-C** finishes at any time.
Keep power stable, let saves and actions finish, close other monitors.
Room 1, RUN, buttons released.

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
catch_twitch --recheck
```

Turn Volume a few clicks each way and ease around a partial detent.
If still quiet, do the same on Custom. No simultaneous holds. Stop
after one short round. No GO or busy GPIO means inspect and never force
ownership. Keep the file and share the gesture and `cat "$log"`.
Look for baseline exhausted, verification delay, oldest age, travel and
one Up press/release, or the fallback cause and RUN time. “Not exercised”
is inconclusive. Do not keep hunting. A manual Up tap checks service
after verification only.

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
A debounce argument doesn't prove hardware support. Read size doesn't measure FIFO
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
  scheduling fits both ~84.5 ms lab recoveries. Renewed activity or another
  retry could extend that to the earlier 90–127 ms.
  Exact contributions unknown. Shift stays cancelled until a fresh press.

The [probe](../probes/gpio_lab/twitch.py) reuses lab names and taps actual
listen, Reader and Recovery. The older lab compares shadow decoders and
[rhythm](../probes/rhythm.py) has a separate reader. Here all rooms are
assigned, outputs go only to memory, and source errors end the run without
application reopen. No equipment, private configuration or application
load. Tracing adds timing overhead. Compare acquisition outputs only.

The last 12 turns through loss or verification and eight subsequent
turns show read counts,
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

Replacement would require evidence such as repeatable excess chatter
or dropouts following a component after controlling wiring and input path.
