# 028 — Physical Roku ordinary HTTP investigation

**Cloud simulation verified. Physical results pending** for Den Ultra 4850
and Sunroom Ultra 4670X. [Owner runbook](028_ROKU_RUNBOOK.md) after merge.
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
