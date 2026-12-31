# 094 — The Monster Regains Its Grip

## Owner evidence

093-A passed on the Zero 2 W, clean app/main synchronized with origin/main
at `5546da9`. All 89 checks passed in 2.459 s. In 093-B startup and
admission were correct, all 13 buttons produced the expected press,
release and [BCM mapping](../../clonker/controls/pins.py), and Up showed
250 ms held. Between Skip Forward and Power the monitor twice printed
`Controls inhibited` then `Controls enabled` without a room or CONFIG
change. Volume BCM 5/11 showed two +1 clockwise then two −1
counterclockwise detents. The monitor ended with

```text
GPIO loss: pass limit. Resetting controls.
GPIO /dev/gpiochip0: sustained GPIO backlog
```

David made an ordinary two-detent Custom Action movement before checking
Termius. No Custom Action line appeared. Failure could have started after
Volume or during that movement. The monitor returned to the shell.

## Source comparison at 5546da9

[Rhythm](../probes/rhythm.py) and the [permanent reader](../../clonker/controls/gpio.py)
share the scheduling defect. Compare the original permanent code
[here](https://github.com/djacobson/clonker-20000/blob/5546da9/clonker/controls/gpio.py).

| Boundary | 092 | 093 |
|---|---|---|
| Ownership | One asyncio owner, fd callback only sets an Event. Clear before draining, yield after, wait on event or earliest deadline. | Same, local Event. No guide service, boundary wakes or guide deadlines. A wake during the yield can cause an extra turn. |
| Drain | Four passes, each reads at most 64 ready edges. Retry if still readable or a notification races the grouped snapshot. | Same. Inline inspection replaces trace and batch counters. |
| Integrity | Per-line modulo 2³² continuity, seed time through post-read monotonic time inclusive. Global gaps and repeats diagnostic only. Also check guide GO time. | Same line and seed checks, no GO boundary or global accounting. Invalidate immediately on bad edge instead of after batch. Both retain line history. |
| Prediction | Retry first quiet disagreement within the same budget. Second invalidates and seeds from the quiet snapshot. | Same. Loss callback replaces trace and individual loss cancellations. Seed prints baseline in monitor. |
| Guards | Discarded snapshots retain selector veto. Room and RUN/CONFIG guards 50 ms, held watch 50 ms. Room 1 assigned. | Same monitor policy via caller IDs. Explicit pending room deadline replaces synthetic room edge. Adds hold and suppression observations, skips unchanged encoder samples. |
| Failure | No decoder means due zero. Four consecutive turns ending unseeded raise. | Identical. No guaranteed settling time. |

Trace removal, guide removal and synchronous monitor output can change
timing. Their contribution on the Pi is unknown. Neither implementation
requires 256 events to exhaust a turn. One new edge during each of four
snapshots suffices. Even a first mismatch on pass four can exhaust it.
Only the first invalidation of a live decoder emits loss. With no decoder,
prediction is inactive and any unraced drained snapshot would reseed and
reset the count. Thus the next three turns also exhausted on continued
readiness or races. A line gap could indicate missed events, but neither
the pass limit nor the final exception proves kernel overflow. Scheduling
latency, a short contact burst and persistent activity remain possible.
There is no evidence identifying a wiring fault or the responsible pin.

## Gate observations

A repeated CONFIG report in RUN, transient assertion, multiple room reports,
a room repeat on a retry, or selector motion seen only in a discarded
snapshot can veto even if final contacts match. Open or overlapping rooms
retain the prior stable room. Returning to that room can reopen admission
without a room event. Only one unchanged room report on a verified first
pass in eligible RUN bypasses veto. CONFIG always takes priority. Reseeding
also prints inhibition, accompanied by a baseline. The two pairs alone
cannot distinguish causes. Monitor gate closures now identify CONFIG or
room activity. Stable selection and veto rules are unchanged.

## Correction and verification

After exhaustion only, detach the readiness callback and asynchronously
wait 30 ms before an unconditional turn. This gives each retry one existing
button debounce interval as a settling allowance, an engineering choice
initially unverified on the Pi. Three waits give roughly 90 ms plus scheduling and
processing before terminal failure. Readiness cannot accelerate retries
or spin the loop. Queued events can accumulate during the pause. Input
is already invalid, so discard travel, update line history, mute held
buttons and require fresh stability after reseeding. No replay. Cancellation
still releases the request. Observe the last pass cause and retry number,
reseed or terminal error. A successful seed resets consecutive failures,
so intermittent losses remain visible individually.

Portable suite from repository root, 93 passed on Python 3.12.14.

```sh
python3 -m unittest engineering.probes.test_gpio_090 engineering.probes.test_replay_089 engineering.probes.test_gpio_lab engineering.probes.test_gpio_086 engineering.probes.test_controls engineering.probes.test_grouped
```

Pipe tests cover 257 queued reports, a finite eight-race burst across
spaced turns with Up held, sixteen continuous races through shutdown,
cancellation while readable, selector transients, idle and release.
These establish software behavior only.

## Owner closeout

**094-A — PASS.** David deployed merge
`599c0a78052e5491e9cf72c6421c7e294a334c97` on the physical Pi. With a
clean `main` checkout, all 93 portable regression tests passed in 2.778 s.

**093-B — Demonstrated controls.** Across the monitor sessions David
verified press and release on all 13 pushbuttons, Up hold recognition,
Volume in both directions, room selector transitions, unassigned-room
inhibition, CONFIG priority, restored RUN admission and clean shutdown.
The earlier unexpected inhibition pairs and terminal acquisition
exhaustion remain part of the [owner evidence](#owner-evidence).

**Custom Action rotation — accepted exception.** During final confirmation
there were two separate pass-limit losses. Each reported `queue still ready`
on the last pass, recovered on the first scheduled retry, reseeded the
controls and restored admission. The monitor reported only one
counterclockwise Custom Action detent during the exercise. Ctrl-C shut
it down cleanly. Neither kernel overflow nor encoder failure is established.

David traced the encoder wiring and confirmed correct mapping, secure
connections at both ends and secure common ground. Keep this encoder
provisionally. Occasional selection inaccuracies are acceptable. Defer
replacement or soldering until actual use warrants it. Limit investigation
to [production resilience](../../docs/ARCHITECTURE.md#production-resilience).
No further exploratory rotary campaign.
