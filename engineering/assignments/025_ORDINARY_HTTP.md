# 025 — Ordinary asynchronous HTTP

**Implemented against merged #30. Cloud loopback only.** [Session](../../clonker/net/http.py)
uses direct httpcore 1.0.9 with retries zero and HTTP/1.1 on the application
asyncio loop. [API, example and provisional limits](../../docs/NETWORKING_API.md#ordinary-asynchronous-http).
No change to TCP, adapters, dispatcher, recorder, deployment or equipment.
Pipelining, server, TLS and WebSocket work remain separate.

## Reconciliation

- [017 history](../investigations/017_HTTP_LIBRARY_INVESTIGATION.md) supports
  the one-second lease and 500 ms inactivity scale. The approved two seconds
  allows more total time than the historical 1.5 s. Both modes now require
  terminal framing. Status policy and compensating releases stay with adapters.
  The approved 8 KiB final head and 64 KiB body leave room above older 4 KiB
  caps. The 4 KiB request head and 16 KiB upload accommodate the small
  historical commands. Validate actual sizes and latency before device policy.
- [018 comparisons](../investigations/018_HTTP_COMPARATIVE_EXPERIMENTS.md)
  and [019 ownership](../investigations/019_HTTP_CONNECTION_OWNERSHIP.md)
  favor direct ownership. No pool reservation or queue. Request size checks
  precede library serialization. Response limits apply after normalization or
  chunk delivery. h11 can normalize duplicate lengths and httpcore hides
  interim heads and trailers. Repeated 103s exercise the absolute time limit.
  No preventive parser memory ceiling or interim count limit. A close-delimited
  body ends at EOF, so a plausible early EOF cannot prove completeness.
- Public trace identifies connect, send, headers, body and release phases.
  Conservatively mark possible transmission on send start. Reject a traced
  send failure even if core returns an early final. Preserve bounded class,
  cause and errno without raw messages. No native byte counts.
- [020 supervision](../investigations/020_APPLICATION_EXECUTION_ARCHITECTURE.md)
  informed the retained cleanup task. Fence synchronously before requesting
  writer cancellation. Observe termination before explicit whole-owner close.
  Only confirmed closure releases the fence. The 500 ms observation budget
  limits waiting, with overdue work still owned. A second cancellation can
  end observation earlier. A close error leaves a permanent local fence.
  Callers must retain unresolved owners and avoid parallel replacement.
  No system escalation or guarantee against a stalled loop or process exit.

## Reproduce from repository root

Non-interactive, ephemeral IPv4 loopback only. Linux with /proc required.
Use a disposable venv. The [pins](../../requirements.txt) include only
httpcore's asyncio installation and dependencies for Python 3.12/3.13.

```sh
python3 -m venv /tmp/http025env
. /tmp/http025env/bin/activate
python -m pip install -r requirements.txt
python -m pip check
export PYTHONPATH=.:engineering/probes
timeout 40 python -B -W error::ResourceWarning -m unittest -v qualify_025
timeout 120 python -B -m unittest qualify_010 qualify_011 qualify_014 qualify_015 qualify_022 qualify_023
```

## Results and limits

Linux x86_64 CPython 3.12.14. Sandbox denied sockets on the first TCP attempt.
With loopback permission the existing TCP and simulated Denon suites passed
78/78 in 15.060 s in the cloud runtime. Fresh venv install and pip check
passed. The guide example returned 200 with two arrivals on one connection.
[HTTP qualification](../probes/qualify_025.py) passed 15/15 three times in
1.823, 1.784 and 1.766 s in the fresh venv.

- Reused 019 wire fixtures. Asserted peer request order/counts, independent
  owners, framing and discard integrity, fresh replacement, expiry, refused
  overlap, slow progress and inactivity. Filled a Linux listen backlog and
  raised the upload cap to 16 MiB for write pressure. Upload arrivals count
  headers and a 4096-byte prefix. Ordinary arrivals include the whole request.
  Verified cancellation during upload, partial headers/body and response
  release. Gated writer unwind and close, repeated cancellation and injected
  close error test supervision. These injections do not establish natural
  library stalls. Real timing and kernel buffer sizes can change fault setup.
- Each churn run asserted 100 successes and 20 losses on 20 connections,
  exactly 120 arrivals and stable sampled descriptors (8 before and after).
  Teardown checked peer drain and no other live tasks. Observed successful
  exchange median 1.76–2.08 ms and maximum 5.69–7.09 ms across runs under
  unittest asyncio debug. Short samples cannot establish leak freedom,
  sustained memory stability, target latency or power cost.
- Junk can surface at the next parse. A co-written valid extra 403 reached
  the persistent follow-up in all three runs. One-shot follow-ups returned
  200. The test allows segmentation-dependent persistent outcomes. Expiry
  cannot prove clean parser buffers or exclude delayed finals. No quiet delay,
  private parser access or claim of authenticated response association.

## Later qualification, subject to separate authorization

1. **Non-interactive Pi loopback.** Start with one run of the commands above
   on a reviewed checkout in an isolated environment. Check ARM installation,
   backpressure, deadlines, cleanup tails, descriptors, RSS, CPU and loop lag
   before increasing repetitions to three. Keep equipment disconnected from
   the test path.
2. **Non-interactive physical read-only HTTP.** After Pi review, prepare a
   guarded probe for one confirmed endpoint and an approved harmless query
   such as Roku GET /query/device-info. Start with one disposable query and
   two sequential queries, adjustable down to one each. Verify expected
   status and device identity locally without logging identifiers. Stop on
   mismatch or uncertainty. Record generations, size, latency and closure.
3. **Non-interactive physical idle expiry.** On the same approved endpoint,
   do one pair of read-only queries separated by 1.5 seconds, adjustable to
   two pairs. Confirm fresh generation and retire explicitly. No command
   replay, state changes or live execution command in this assignment.

Interactive controls and state-changing tests require later design and approval.
