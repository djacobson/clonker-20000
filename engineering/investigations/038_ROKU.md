# 038 — Production Roku ECP

Baseline 43cf38b (PR #43). [Adapter](../../clonker/devices/roku.py) ·
[router](../../clonker/device_router.py) · [qualification](../probes/qualify_038.py).
Cloud loopback and injected faults only. No deployment or equipment contact.

## Final source review

Reviewed all 770 lines of [original roku.py](https://github.com/djacobson/clonker-10000/blob/c908b67f390159556c0a7476a84d5857f9ce0511/firmware/clonker/devices/roku.py)
at c908b67, including dormant switches, synchronous branches, owner
resumption, reset paths and snapshot fields. Cross-checked original
devices/device_adapters.py, controls/physical.py and the hold recovery,
keyup retry, volume, inertia and keepalive labs. [029](029_ROKU_TRANSFER.md)
remains the detailed inventory. No additional product command or owner
conflict surfaced. Three implementation details deserve emphasis.

- The direct tap helper trusts its caller on action family. Only the
  coordinator supplies both guards. Preserve both at preparation, including
  remapped keys and both toggle branches. Keep literal command identity
  distinct from DE-001 effects. A Custom VolumeDown keypress stays a
  keypress and still resets mute prediction on acceptance.
- A resumed button down can fail without marking release pending. The
  old caller's global cancellation supplied this protection. Handle
  possible transmission locally for both records, even after peer close.
  Conversely, transport evidence now allows us to forget a proven unsent
  down without issuing an unrelated up.
- The old explicit button up sets pending before testing the busy slot
  and honors an existing retry deadline. Preserve that gate across every
  entry including close, where the synchronous original bypassed it.
  Retain first observations separately from cumulative adaptive samples.

## Disposition

**Preserve** the [protocol rules](../../docs/PROTOCOLS.md#linux-roku-ecp),
v5 and editor metadata, independent UDP wake, acceptance-relative waits,
room and slot history, original key capture, timer origins and retry
limits. [028](028_ROKU_HTTP.md) and [030](030_ROKU_POST.md) support
provisional one-second reuse and sequential POST. Only Sunroom covered
all POST stages. Neither a reply nor a successful close proves motion stopped.

**Adapt** the singleton to [endpoint ownership](../../docs/ARCHITECTURE.md#roku-ownership).
The router scans configured Roku endpoints before preparing routes so
a Generic HTTP alias encountered first uses the same owner. No ordinary
queue outside dispatch. An asyncio lock covers the exchange and evidence
capture. The next deadline schedules one independent worker. A waiting
reversal shields that worker and retains its unsent detent through retries.
A failed up leaves the other record eligible. During shutdown at most
three attempts per remaining key use Session deadlines plus paced waits.
A persistent fence prevents sending and raises with outstanding records.
An abandoned key is retained in unknown state, reported to the loop and
raised at close. Require independent equipment recovery and process
replacement. Never republish over an unresolved owner.

**Retain experimentally** internal discrete keypress and adaptive options.
Adaptive uses per-item admission nanoseconds. For positive interval d,
floor 3d/2 and subtract floor((80,000,000 − d)² / 100,000,000) below
80 ms. Clamp to 60–200 ms. First, missing or non-increasing observations
return 100 ms. Replace the previous sample even on regression. Reset
gesture history on retirement. Only service time sets the extended
deadline. No estimator in fixed mode.

**Retire** cooperative request signatures, transient versus persistent
selector tables, global type barriers, synchronous wrappers and idle poll
shortcuts. Keep bounded owner starts, extensions, reversals, attempt
counts, last release (key, attempt, deadline, lateness), last failed up,
adaptive extrema and live records. Inspect Session.last, last_failure
and last_retirement alongside dispatcher failure and cleanup records.
Defer Flight Recorder, input edges, editor and activation.

## Qualification

From repository root with Python 3.12.14 and loopback access, no tokens
or operator response deadlines.

```sh
python -B -m unittest -v engineering.probes.qualify_038
PYTHONPATH=.:engineering/probes python -B -W error::ResourceWarning -m unittest -v qualify_010 qualify_011 qualify_014 qualify_015 qualify_022 qualify_023 qualify_025 qualify_028 qualify_030 qualify_031 qualify_033 qualify_034 qualify_035 qualify_036 qualify_037 qualify_038
```

- Preliminary fixture check `python -B -m unittest engineering.probes.qualify_036.Routing.test_noop_and_deferred_adapters`
  errored at sandbox socket creation (1 test, 0.007 s), passed with
  loopback enabled (1/1, 0.011 s). Two old unsupported-route tests now
  use LG pointer HOME in place of the newly supported Roku Home. All
  previous assertions and deadlines remain intact.
- Focused development run 18/20 in 9.185 s. Two timeouts. The 503 peer
  omitted body framing and the independence fixture aliased Denon to
  the gated Roku endpoint. Shutdown reported abandonment during teardown
  of the malformed fixture. Added Content-Length and separated endpoints.
  Repeat 20/20 in 4.776 s.
- Expanded focused run 24/24 in 5.379 s. First combined 226/226 in
  96.598 s. One asyncio slow-task diagnostic in
  qualify_022.Qualification.test_owner_shutdown (101 ms).
- Final focused 25/25 in 5.371 s after adding the original service-clock
  fallback when no admission timestamp reaches the adapter. The estimator
  itself handles absent samples independently.
- Final combined 227/227 in 97.399 s. No slow-task diagnostics in the
  final runs. No Python warnings or ResourceWarnings observed in any run.

### Coverage and limits

The mixed historical recipe drives real prepared commands, Controls,
Dumb Queue, dispatcher, router and loopback HTTP, UDP and Denon TCP.
The LG starter is validated only. The eight-place saturation case held
the down reply for 120 ms, accepted eight distinct tickets in order,
rejected the ninth immediately and produced one down, seven local
extensions and one timed up. This measures bounded synthetic admission,
not sustained rotary skid. Controlled origins and due times exercise
caps. Real paced retries and peer gates exercise priority, reversal,
empty-queue cleanup, cancellation, delayed and permanently failed
retirement, abandonment and shutdown. The latter fault closes the
actual socket before injecting failure. A real unrecoverable writer
requires external intervention.

Keep [037](037_SYNTHETIC_CONTROLS.md)'s intermittent Denon
`qualify_023.Poll.test_decline_restore` evidence (201/202, then 20/20
isolated and 202/202 combined). No claim that the cause is resolved.

039 owns press-first promotion, boundary ordering, release admission,
re-press gating and original gesture capture. 040 needs integrated
Pi Zero load, mixed Denon/Roku response and lateness measurements,
safe owner-observed motion, implicit unmute, reversal and stop checks.
Editor/Test Remote, activation and hardware inputs remain outside this
qualification. No owner decision blocks adapter review.

## PR #44 focused follow-up

Reviewed 27955c8. After queue retirement the dispatcher had no item to
cancel, leaving an accepted button down until explicit up or the 30 s
cap. Global Dispatcher.cancel() now invokes an optional synchronous
executor cancel_holds() hook even with zero outstanding items. Each
Roku owner marks both captured keys due and arms existing maintenance.
The dispatcher still owns all ordinary work.

| Boundary | Responsibility |
| --- | --- |
| Before possible transmission | Cancel pending work or forget a proven unsent down. |
| Possible send without completed reply | Preserve uncertainty and compensate on the captured endpoint. Never replay down. |
| Complete down followed by cancellation during retirement | Preserve acceptance and any cleanup error. Keep the release due through the fence. |
| Waiting for reversal or release | Cancellation spares the independent worker. Repeated requests preserve paced retries. |
| Established volume or button, including after room change | Global cancellation requests both ups ahead of waiting traffic after the current exchange. Queue join alone cannot confirm them. |
| Selective cancellation or ordinary destination failure | No global hook. Each owner retains its existing maintenance and compensates its own uncertain down. |
| Shutdown | Dispatcher close initiates global cancellation. Router close joins maintenance, drains bounded retries and reports unresolved state. |

039 must clear pending promotions on global cancellation and prevent
a still-depressed input from immediately recreating a cancelled hold.
Keep original-target release and re-press gating through input changes.

**DE-001.** Roku classification now depends only on exact POST VolumeUp
or VolumeDown keypress paths. The configured key determines direction.
Accepted managed starts, extensions, discrete presses and literal recipe
steps reconcile mute. Arbitrary POST, near misses and GET remain literal
without resetting history. Denon and Generic HTTP retain existing policy.
No shared-contract change was required for classification.

**Pi Zero engineering selection.** In the qualification harness construct
one router per trial using the prepared config. Wire the dispatcher and
close both as in the [router example](../../docs/ARCHITECTURE.md#device-router).
Choose one construction below. No JSON or editor setting changes.

```python
router = DeviceRouter(config)                       # native hold, fixed 100 ms
router = DeviceRouter(config, roku_adaptive=True)  # adaptive hold extensions
router = DeviceRouter(config, roku_discrete=True)  # one keypress per detent
```

Options apply to every Roku endpoint. Discrete mode has no hold to extend.
The focused suite exercises both via construction, including the service
clock fallback, and checks the fixed default.

**Follow-up qualification.** Ran the two commands in [Qualification](#qualification)
above once each, in order, on cloud loopback. Focused 30/30 in 5.908 s.
Combined 232/232 in 96.808 s. No failures, errors, Python warnings or
ResourceWarnings. One combined asyncio slow-task diagnostic in
`qualify_022.Qualification.test_owner_shutdown` (101 ms). No assertions
or deadlines relaxed. The 037 intermittent Denon timing finding remains
unresolved. No Pi or live equipment testing, input promotion or physical
release confirmation.
