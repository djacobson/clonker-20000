# 090 — The Monster Finds Its Rhythm

Chapter 14 • engineering prototype • **physical qualification open**.

[089](089_LISTENING.md) found more signed travel in grouped samples on
the same drains than in either live candidate. Its fast hand counts
remain uncertain. This [reader](../probes/rhythm.py) and
[standalone probe](../probes/gpio_090.py) test that proposal live only
when the owner runs them. No production, everyday monitor, boot,
dependency, device, network or OLED changes. Keep [085](085_SURGERY.md)
suspended pending review.

## Owner procedure after review, merge and deployment approval

Allow about 5–8 minutes plus independent counting and any retries.
Use Termius on clonker-pizero, direct USB wall power, battery board
disconnected, production and monitor stopped. Leave wiring untouched.
Select Room 1 and RUN, release all pushes and rest both knobs at natural
click stops. Any stable AB is allowed. Use a second observer or an
independent recording if needed to verify the movement before confirmation.

Type uppercase tokens followed by Return. **No human response deadlines.**

1. **READY** confirms preflight before opening GPIO.
2. **READY** arms the numbered exercise after quiet verification.
   **SKIP** omits it. Wait for **GO** and the repeated instruction.
3. Perform only the requested movement. Rest a second and type **DONE**.
   Keep all controls still during count entry and result review.
4. For nonzero targets enter the independently observed signed physical
   count before seeing decoded counts. Examples include **+2**, **-2**,
   **+24**, **-24**, **+1**, **-1**. Range -99 through +99 with an
   explicit sign, zero as **+0**, no leading zeros. If unsure, use
   **RETRY** or **SKIP** here instead. A missing phase activity warning
   appears immediately. Exercises 1 and 4 go straight to comparison.
5. Review signed outputs, phases, residuals, Up and warnings. **ACCEPT**
   records the result including failures. For zero targets ACCEPT also
   attests the specified exercise was performed correctly. **RETRY**
   preserves the evidence and repeats from step 2. **SKIP** preserves
   the attempt and advances. Realign only when explicitly invited after
   RETRY or refused arming. The realignment window closes at the next
   READY or SKIP. Other activity outside GO requires review and can
   prevent arming. Restore the specified setup and follow the prompt.
6. **STOP** at any prompt, Ctrl-C or EOF ends early. Wait for the saved
   path. An acquisition exception also leaves a partial report.

Deploy using **Clonker - Deploy**. Verify a clean main at the reviewed
merge or approved successor before launching. Stop on a discrepancy.

```sh
~/clonker-20000/bin/deploy.sh &&
git -C ~/clonker-20000/app status -sb &&
git -C ~/clonker-20000/app log -1 --oneline
```

Proposed temporary Termius snippet **Clonker - GPIO Rhythm**.

```sh
cd ~/clonker-20000/app && ../venv/bin/python -m engineering.probes.gpio_090
```

### Movement card

| # | Control | Signed target | Movement |
|---|---|---:|---|
| 1 | All | 0 | DO NOT TOUCH ANY CONTROLS for at least three seconds |
| 2 | Volume | +2 | Two slow clockwise clicks |
| 3 | Volume | -2 | Two slow counterclockwise clicks |
| 4 | Volume | 0 | Ease clockwise within one click and return to the same stop |
| 5 | Volume | +24 nominal | One marked clockwise turn at comfortable fast speed |
| 6 | Volume and Up | -24 nominal | Same speed counterclockwise, press and release Up once mid-turn |
| 7 | Custom Action | +1 | One slow clockwise click without pushing |
| 8 | Custom Action | -1 | One slow counterclockwise click without pushing |

For 4, feel the resistance before the next click and reverse before
crossing it. Multiple clicks out and back can send commands even at zero
net count. A motion too small to change phase leaves this exercise open.

For 5 and 6, choose an existing visible landmark on the knob and a
stationary reference on the case **before READY**. Note the exact start
angle at a click. After GO watch it leave and return to that angle once
in the requested direction, without overshoot or corrective reversal.
During 6 use your free hand and leave several clicks on either side of
the entire Up tap. Both encoders are nominally 24 clicks per turn.
Verify clicks independently, for example by counting a slow marked turn
before arming and witnessing the identical full span, or reviewing an
independent recording. An approximate fast hand count cannot settle
accuracy. If the mark, span or count is ambiguous retry or skip.

Retrieve the printed private JSON by Termius SFTP from
`~/clonker-20000/runtime/rhythm-<UTC>.json` including incomplete runs.
Keep it outside Git. Check status, released and any release_error first.

## Design and interpretation

* Production acquire requests all inputs once with active-low pull-ups,
  raw both-edge events and monotonic time. One asyncio GPIO fd reader
  shares the loop with terminal input. Up to four passes of at most 64
  events each precede a fairness yield. Discard raced snapshots. A
  persistent backlog invalidates the decoder and four failed turns stop
  acquisition. Idle has no periodic wake. Explicit exercise boundaries
  go through the same acquisition task. READY requires 100 ms quiet
  within a 600 ms verification window. The owner clears fractional travel
  at the observed AB while preserving verified selector and button state.
  DONE closes the window on the owner's drain and flags less than 100 ms
  of rest. Late pre-GO timestamps invalidate the attempt. These are
  software boundaries, subject to scheduling and terminal display delay.
* Unsigned line counters survive reseeds. Global discontinuities and
  redundant reports count diagnostically. Compare the latest reported
  endpoints with the grouped sample, retry one mismatch. Persistent
  disagreement, line loss or stale/pre-baseline or future time cancels
  demand, discards CONFIG and requires a fresh uncontested baseline.
  I/O errors terminate. A full cycle between samples can be invisible
  even with consecutive counters and matching endpoints.
* Production Encoder samples adjacent phases immediately, cancels
  fractional reversals and resets only the affected pair on a diagonal.
  Production Buttons and Decoder.advance validate quiet levels after
  30 ms (10 ms navigation release). A 50 ms deadline while stable
  buttons are down detects a lost final release even with no further
  input. Other samples do not postpone that deadline. The earliest
  pending timer wins, a watch read leaves ordinary debounce intact and
  supervision ends at stable release or invalidation. Startup holds stay
  muted until stable release. No native hold owner,
  promotion, dispatcher or service exists here.
* Selector activity vetoes the drain, clears travel and cancels live
  pushes against original room tags. Require 50 ms stable one-hot Room 1
  (the probe's only eligible room). Preserve prior assignment through
  ambiguity. CONFIG activity revokes prior privilege and resets gesture
  progress. Assertion and return to RUN each require 50 ms quiet.
  The veto covers the entire drain validating the last selector deadline,
  including overlapping room and CONFIG transitions.
* Each attempt keeps changed phases (monotonic ns, volume/scroll, AB as
  integer), outputs and anomaly counters. Evidence lists stop at 1024
  entries each and the session at 32 attempts. Outside activity is
  separate from explicit realignment evidence attached to the preceding
  attempt. Unexpected outside activity prevents a clean result even if
  the knobs return to the same phases. Report formatting follows release. CPU seconds divided by
  elapsed seconds gives the fraction of one core including operator wait.
  Peak RSS in KiB covers the process. max_turn_ns includes drain, checks,
  sampling and decoding. Rotary latency_ns measures completing turn start
  to software emission with median, nearest-rank P95 and max per attempt.
  button_ns gives kind, monotonic emission and time since validating turn
  start, excluding the preceding quiet interval. Missing outputs have no
  latency. None measures physical contact-to-command delay.

Require exact independently confirmed counts by direction, no other
outputs, witnessed partial departure and return without any detent,
one ordered Up pair between Volume outputs, no unexplained loss,
ambiguity, residual travel or unresolved input. Compare missed, excess
and opposite separately. Overlap evidence cannot prove continuous hand
movement. A retry, skip or failed attempt requires review even if a later
attempt matches. A clean confirmed run still requires owner review.
If verified fast turns lose cycles, retain the failed evidence and compare
sample spacing, races and peak turns. Next investigate Linux rotary-encoder
relative events via evdev for the affected pair under separate approval,
including reversal and loss behavior. No polling, threads or driver changes.

## Portable verification

```sh
python -m unittest engineering.probes.test_gpio_090 engineering.probes.test_replay_089 engineering.probes.test_gpio_lab engineering.probes.test_gpio_086 engineering.probes.test_controls
```

72 tests passed on CPython 3.12.14, including 22 focused tests using
synthetic levels and pipe fakes. No Pi binding, physical speed, hardware
latency, installed performance or deployment verified.
