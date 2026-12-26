# 030 — Controlled Roku POST and native holds

**Closed December 26, 2026. Owner completed physical POST.** [Owner runbook](030_ROKU_RUNBOOK.md).
[029](029_ROKU_TRANSFER.md#proposed-qualification-sequence-separate-authorization-required)
supplies the reference gestures. [028](028_ROKU_HTTP.md#owner-qualification)
supports trying sequential reuse with provisional one-second retention.
No production changes, pipelining, queue or dispatcher.

## Trial design

[Probe](../probes/roku_030.py) runs one fixed sequence per terminal
confirmation. One Session owns the original numeric endpoint throughout.
Every POST carries zero bytes and drains the framed response. Compare
Right/Left pairs on fresh versus persistent connections. Separate warm
second operations from cold starts. For approved repeats group by model,
stage and reuse, report n, median and maximum elapsed milliseconds.
Inspect selected headers, received length, generation and retirement after
shutdown. Only stale on the first operation and a new generation on the
second demonstrate the stale path. A peer close or continued reuse is
a different result. The 35 s idle override applies only to this trial.

Times are loop seconds. due is synthetic intent or timer deadline,
admitted the probe call, started Session admission, returned the end
of observed operation including cleanup. late_ms measures admission
relative to due, including release or reversal waits. possible_send and
trace supply transmission evidence. The public API exposes neither exact
wire-send time nor an isolated final-byte timestamp. A complete 2xx
cannot prove action, repeat, mute state or stop. Preserve the
[extra-final caveat](../assignments/025_ORDINARY_HTTP.md#results-and-limits).

## Limits and release handling

- Short probe-only budgets constrain delayed acknowledgements. Skip
  promotion if serviced 100 ms or more late. Navigation holds for 300 ms
  after down success. Volume starts its 100 ms brake at acknowledgement.
  Two synthetic extensions reset it from service time, never after expiry
  or beyond 250 ms from acknowledgement. Reversal demands the opposite
  direction at +50 ms and drops it if the old release takes the demand
  to age 100 ms or more. No physical feel or repeat rate inferred.
- Capture endpoint and key before sending down. On interruption or
  uncertain down attempt matching up immediately when ownership permits.
  Require completed successful up before opposite down. Only proven
  pre-send release failures permit another attempt (500 ms then 2 s,
  three total). Any release error ends the trial even after recovery.
  Never replay an ambiguous up, tap or down. A retirement fence prevents
  new sends. Keep the owner for final close observation. Inspect errors,
  holds[].unresolved and recovery_required independently. An unresolved
  hold requires manual checks even when cleanup succeeds.
- Cancellation is cooperative. A stalled loop, process death, lost link
  or failed release can leave a key active beyond every software deadline.
  Neither closing a socket nor receiving HTTP success establishes release.
  Keep independent controls available. Leave integrated scheduling,
  long holds, physical input and DE-001 history reconciliation for later.

## Cloud validation

Linux CPython 3.12.14, httpcore 1.0.9. Sandbox denied socket creation
initially. With local socket permission, run from repository root
(non-interactive, ephemeral loopback only):

```bash
export PYTHONPATH=.:engineering/probes
timeout 110 python -B -W error::ResourceWarning -m unittest -v qualify_025 qualify_028
timeout 35 python -B -W error::ResourceWarning -m unittest -v qualify_030
```

Existing suites passed 23/23 in 58.929 s. Existing surplus fixture
returned 200 fresh and 403 reused. [POST simulations](../probes/qualify_030.py)
passed 14/14 in 11.974 s including delayed acknowledgement, natural
idle expiry, simulated FIN, denied status, missing down/up replies,
cancellation during down and release, refusal through three defensive
attempts, injected retirement failure and confirmation rejection.
No regression observed in this scope. No deployment or equipment contact.

## Owner qualification — December 26, 2026

David ran these trials on a Raspberry Pi Zero 2 W with CPython 3.13.5,
clean main at `8e2b7ce28da0eb7f5a926c68feb351b5eddb2d08`, existing
deployment checkout and virtual environment. Dependency verification
succeeded. Local simulated POST passed 14/14 in 14.321 s with no observed
resource warnings. These are owner reports throughout.

Den Ultra 4850 covered Home only. Sunroom Ultra 4670X covered all 15
scheduled stages plus repeated navigation and demand extension. The
original room split was deliberate. Den volume went directly to Denon
over TCP. Sunroom used Roku HTTP with HDMI-CEC forwarding to Denon and
was chosen for the original Roku volume experiments.

| Trial (Sunroom unless marked) | Response latencies in order (ms) |
|---|---|
| Den Home | 90.17 |
| Home | 91.51 |
| Right | 94.62 |
| Left | 95.55 |
| Fresh pair | 95.67, 49.49 |
| Persistent burst | 133.52, 96.53 |
| Persistent spaced | 94.71, 35.29 |
| Normal idle expiration | 90.57, 47.60 |
| Extended stale detection | 95.79, 56.88 |
| Navigation hold | 71.86, 12.43 |
| Navigation hold repeat | 63.30, 11.68 |
| Press-first promotion | 95.10, 9.14, 11.02 |
| Fixed volume braking | 70.12, 10.65 |
| Demand extension | 64.62, 9.01 |
| Demand extension repeat | 65.08, 11.62 |
| Direction reversal | 68.37, 8.87, 7.65, 8.04 |
| Mute | 88.54 |
| Implicit unmute | 93.62 |

All 33 reported POST exchanges succeeded (135/135 including 028 GETs).
No ordinary replay, cleanup failure, unresolved hold or recovery need
reported. A mistyped confirmation returned to the shell without a JSON
execution report. The subsequent correctly authorized trial succeeded.

Fresh used two connections. Burst and spaced each reused one connection
once. Normal retention retired after the 1.5 s gap. Extended retention
detected a stale connection after 5 s and established a fresh one before
the next POST.

- Both 300 ms holds moved right once each. Release ran 0.86 and 0.87 ms
  late. Press-first promotion moved right twice, with promotion 0.91 ms
  late and release 0.68 ms late. Earlier paired movements lacked separate
  confirmation. Exact native repeat thresholds remain unknown.
- Fixed 100 ms braking showed LG volume feedback. Acknowledgement to
  release admission was about 100.74 ms. Extensions took about 201.00
  and 201.40 ms, with release 0.38 and 0.48 ms late. Each used two
  exchanges for three synthetic demands. The repeat showed an indirect
  0.5 dB decrease from −26.0 to −26.5 dB.
- Reversal returned exactly to its starting −26.0 dB in 245.59 ms total.
  One connection, three reuses, both holds resolved at HTTP level.
  David physically confirmed mute and implicit unmute by an ordinary
  VolumeDown keypress on this CEC route. Dispatcher history remains open.

Keep shared HTTP unchanged. Sequential reuse sufficed without pipelining.
Retain provisional one-second retention and 250 ms navigation promotion,
fixed 100 ms volume braking, local extensions and release before reversal.
Firmware versions were unavailable. Full coverage applies only to Sunroom.
Queue integration, mixed traffic, rotary feel, battery performance and
indefinite resource stability remain unqualified.
