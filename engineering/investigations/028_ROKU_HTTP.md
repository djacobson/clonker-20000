# 028 — Physical Roku ordinary HTTP investigation

**Closed December 26, 2026.** [Owner runbook](028_ROKU_RUNBOOK.md).
Question for each device — can the [ordinary client](../../docs/NETWORKING_API.md#ordinary-asynchronous-http)
consume all three ECP responses and actually reuse connections over the
Pi Wi-Fi to wired Ethernet path? No adapter or production policy changes.

## Method and interpretation

- [Standalone probe](../probes/roku_028.py) uses one public Session at a
  time. Only the three fixed query GETs are possible. Accept 2xx and the
  corresponding XML root with child content for device-info. No logging of
  bodies, app lists or equipment identity. Stop on first failed exchange or
  validation error. Always attempt owner close. Never replay. Inspect
  failure, phase, trace, error, possible_send and cleanup together. A
  transport completion may fail validation or shutdown. Compare planned
  with successes plus failures to see work skipped.
- Performance uses device-info only, 1–30 exchanges (default ten), with
  optional spaced delay 50–2000 ms. The 250 ms default models discrete
  user input. Independent pairs test 250/500/750/1500/2000 ms at default
  retention. Separate investigative owners use 35 s retention for
  2/5/10/30 s gaps to reduce interference from client expiry. Measured gaps
  include validation and scheduling. No production defaults change.
- Generations count attempts. Connections count fresh operations reaching
  send start (evidence of establishment, possibly an undercount on early
  failure). Reuses count actual selection of a retained generation, even
  if the exchange fails. Neither proves peer receipt. Retirement records
  are read after shutdown. One-shot, idle and explicit are client decisions.
  Connection close tokens signal peer intent. A peer retirement can also
  reflect EOF framing or immediate unavailability. Stale describes detection
  before reuse. Neither label establishes a remote timer, exact FIN time
  or cause. Preserve the [025 association caveat](../assignments/025_ORDINARY_HTTP.md#results-and-limits).
- HTTP/1.1 follows from transport acceptance. Response exposes no version
  field, raw status line, exact wire head size, trailers or interim headers.
  Normalized field bytes sum name, colon-space, value and CRLF per parsed
  field. Selected headers are arrays when present. Body bytes exclude
  chunk framing and may be partial on failure. Rejected responses may
  expose only operation evidence. Stop there without private inspection.
- Successful latency uses Operation elapsed including observed cleanup,
  excluding XML validation. Median, nearest-rank p95 and maximum follow
  [026](026_PI_HTTP.md) (p95 equals maximum for ten). Wall and process CPU
  include waits, validation and shutdown, excluding JSON output. CPU percent
  uses one core. Unlike loopback the peer runs elsewhere. Linux snapshots
  bracket each series or pair and miss peaks. A rescheduled 10 ms callback
  samples delay and can have zero samples on short runs. No speed or CPU gates.

## Cloud verification

Linux CPython 3.12.14, httpcore 1.0.9, ephemeral IPv4 loopback only.
From repository root with dependencies installed and local bind permission:

```bash
PYTHONPATH=.:engineering/probes timeout 100 python -B -W error::ResourceWarning -m unittest -v qualify_025 qualify_028
```

15 existing HTTP and 8 [CLI simulation tests](../probes/qualify_028.py)
passed in 59.440 s. Confirmed bounds, GET request lines, response privacy,
ten fresh vs one retained connection for ten requests, seven connections
across default pairs and four across extended pairs. Wrong XML, HTTP 403,
read timeout and refusal stopped without replay. Reports showed baseline
FD counts, zero other tasks and no pending recovery. An initial immediate
silent close yielded peer where the fixture expected stale. Delaying closure
80 ms into a 250 ms gap exercised stale. Explicit close yielded peer.
The existing surplus fixture again returned 403 on persistent follow-up.
No physical behavior inferred.

## Owner qualification

December 26, 2026. Owner observations on Raspberry Pi Zero 2 W, CPython
3.13.5, existing deployment checkout and venv, application commit
`292735300fd9f1a7cedd36a518d56d787acdea0b`. Codex did not run these trials.

| Stage | Den Ultra 4850 | Sunroom Ultra 4670X |
|---|---:|---:|
|Endpoint verification|3/3|3/3|
|One-shot|10/10|10/10|
|Persistent burst|10/10|10/10|
|Persistent spaced 250 ms|10/10|10/10|
|Client idle expiration|10/10|10/10|
|Extended retention|8/8|8/8|
|Total|51/51|51/51|

All 102 GETs succeeded. No cleanup failures, unresolved recovery, outstanding
tasks at stage completion or observed descriptor leakage. FD snapshots 7 → 7.

|Metric|Den one-shot|Den burst|Den spaced|Sunroom one-shot|Sunroom burst|Sunroom spaced|
|---|---:|---:|---:|---:|---:|---:|
|Median ms|24.90|18.50|21.29|31.82|24.82|23.37|
|Maximum ms|57.33|65.63|58.43|65.00|59.89|61.18|
|CPU ms|165.59|125.11|141.87|168.23|121.67|140.93|
|CPU %|53.90|49.59|5.63|45.63|40.25|5.54|
|Connections|10|1|1|10|1|1|
|Reuses|0|9|9|0|9|9|

Spaced loop delay median/p95/max in ms was 0.127/0.909/21.63 Den and
0.126/0.853/21.62 Sunroom. Both had elevated first-exchange latency.
Cause remains open.

|Retention|Requested gap|Den second ms|Sunroom second ms|Both|
|---|---:|---:|---:|---|
|1 s|250 ms|19.36|23.45|Reuse|
|1 s|500 ms|14.71|28.01|Reuse|
|1 s|750 ms|19.89|21.68|Reuse|
|1 s|1500 ms|36.99|31.11|Idle retirement, fresh|
|1 s|2000 ms|39.49|33.47|Idle retirement, fresh|
|35 s investigative|2 s|21.11|21.88|Reuse|
|35 s investigative|5 s|41.23|37.18|Stale retirement, fresh|
|35 s investigative|10 s|36.80|35.70|Stale retirement, fresh|
|35 s investigative|30 s|35.13|36.95|Stale retirement, fresh|

All six stale retirements succeeded without losing an exchange. Neither
peer expiration threshold nor cause is established. Keep provisional
one-second retention. No demonstrated need to change shared HTTP or pursue
pipelining. GETs establish no POST reliability, indefinite resource
stability, battery consumption or integrated responsiveness.
