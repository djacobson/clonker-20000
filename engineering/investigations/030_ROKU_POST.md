# 030 — Controlled Roku POST and native holds

**Simulation complete. Physical POST pending.** [Owner runbook](030_ROKU_RUNBOOK.md).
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
