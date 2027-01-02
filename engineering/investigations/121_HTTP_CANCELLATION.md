# Chapter 21 · Assignment 121 — The Monster Keeps Its Word

**Follow-up.** Investigation merged. [Assignment 122](../assignments/122_RELIABLE.md)
supersedes the original pause and deployment instructions. Qualification
and acceptance remain open. The record below describes the investigation
at the time. Use commit 70a88f1 for the original diagnostic assertions.

**Under investigation · owner review.** Keep [120](../assignments/120_LET_TCP_BE_TCP.md)
paused. Its approved 1.5 s Roku allowance still needs qualification.
Main 960c8a5 includes #129 (engineering only). The ordinary HTTP module
and requirements match deployed 574444d. Use the owner-verified Pi and
household baseline in 120. No appliance access or production changes.

**Confirmed on cloud loopback.** The pinned writer can start a POST after
Session publishes unsent and retires its generation. AnyIO suppresses
overlapping cancellation. Clonker independently lets that surviving writer
authorize a send. Either tested intervention prevents this particular
contradiction. Neither by itself proves the stronger physical write invariant.

## One observed execution

[Session](../../clonker/net/http.py), CPython 3.12.14, AnyIO 4.14.2,
0.5 s connect, live case, first repetition. Monotonic microseconds from
trial start, rounded. Line tracing perturbs latency. Times mark Python
events, not packet departure or equipment execution.

|µs|Observation and source interpretation|
|---:|---|
|1522|Independent writer in httpcore connect trace. Session waits via asyncio.wait, which does not cancel the writer on caller cancellation.|
|2666–2671|Backend child has live stream. Probe calls caller.cancel() and returns stream without yielding. AnyIO try_connect stores the winner, cancels the group and signals its event. The group host is the writer.|
|2846|CancelledError reaches Session.request at line 320.|
|2865–2877|Line 344 reads possible_send false. HTTP_CANCELLED publishes connect_tcp / CancelledError / unsent. Writer unfinished.|
|2901–2938|_retire moves connection to _retiring, marks operation retiring and cleanup pending. At 2908 line 223 requests writer cancellation. Task.cancelling() is now 2. No await from snapshot through detachment and cancel.|
|2990–3014|Writer receives scope-labelled CancelledError in event.wait (connect_tcp line 257), enters task-group exit. No separate native exception arrives.|
|3111–3154|Group waits for child completion under a shield after interruption, re-raises cancellation internally, then returns True from exit. One outstanding request remains. A cancellation count alone does not inject another exception.|
|3202|connect_tcp.complete. AnyIO returned the stream to httpcore's backend, now wrapped and held by _connect. AsyncHTTPConnection installs AsyncHTTP11Connection before delegating to HTTP/1.1.|
|4518–4524|send_request_headers.started passes deadline check and sets possible_send true. The detached connection is still reachable inside the running exchange.|
|4914|First asyncio transport.write entry, 92 bytes. The peer later yields exactly one complete empty-body POST.|
|5481–34127|Waiting for response, then external awaiter observes caller cancellation with cleanup pending. Publication preceded write, caller completion followed write.|
|87563–89089|Separate read timeout interrupts receive. Writer leaves at 88622. Cleanup waits for writer, closes connection and settles. Peer drained to EOF by 89089.|

The failure tuple and failure_phase remain frozen while trace, phase,
possible_send and potentially primary/status continue changing. The later
true flag falsifies the earlier guarantee. Cleanup settlement cannot repair
a published recorder event. The generation number only advances at a fresh
open. Detachment and recovery_required fence admission, not the existing
writer. No replay, duplicate, send beyond the original total deadline or
persistent leak observed in that execution.

## Upstream distinction

Compare [pinned sockets](https://github.com/agronholm/anyio/blob/4.14.2/src/anyio/_core/_sockets.py)
and [asyncio scopes](https://github.com/agronholm/anyio/blob/4.14.2/src/anyio/_backends/_asyncio.py)
with [4.17 sockets](https://github.com/agronholm/anyio/blob/4.17.0/src/anyio/_core/_sockets.py)
and [asyncio](https://github.com/agronholm/anyio/blob/4.17.0/src/anyio/_backends/_asyncio.py).
Both fixes appear in [4.16.0 release notes](https://github.com/agronholm/anyio/blob/4.17.0/docs/versionhistory.rst).

* [#1214](https://github.com/agronholm/anyio/issues/1214). The pinned
  CancelScope.__exit__ removes its own requests with uncancel and can
  suppress the single scope-labelled exception asyncio delivers for two
  overlapping requests. TaskGroup.__aexit__ tries to preserve native
  exceptions, but sees only scope labels here. New code records the entry
  cancelling count and refuses suppression if the residual exceeds it.
  In the equivalent B trace, count 2 after detach, group propagated at
  2573 µs, force-close visible, connect failed, writer cancelled. In the
  exit variant caller.cancel runs *inside* group exit after the first
  exception. Count reached 3 in A and fell to 1 on suppression.
* [#1364](https://github.com/agronholm/anyio/issues/1364) reports an outer
  scope interrupting exit with a winner still owned by connect_tcp. The
  new except BaseException calls aclose_forcefully on that winner before
  re-raising. Pinned code only clears errors there. In A the handoff
  succeeds, so exceptional cleanup would not run. In B and D cancellation
  escapes and cleanup matters because httpcore never receives the stream.
  EOF supports closure. We did not independently reproduce the issue's
  outer-scope leak or bisect individual patches.
* [httpcore 1.0.9](https://github.com/encode/httpcore/tree/1.0.9/httpcore/_async)
  accepts AnyIO >=4,<5 with its asyncio extra. 4.17 drops Python 3.10,
  supports both tested interpreters and requires typing_extensions >=4.16.0
  below 3.15, including the Pi's 3.13 where the current pin omits it.
  SocketStream.send also changes scheduling. Pinned code checkpoints before
  write. New code checks cancellation, can wait for backpressure and can
  checkpoint after write instead. Requalify both scheduling and packaging.

## Reproduction and results

[Probe](../probes/http_121.py), dedicated Linux process, numeric loopback,
kernel 6.18.64. From repository root with uv and the two interpreters
available, use fresh disposable environments outside the checkout.

```sh
set -e
scratch=$(mktemp -d)
for py in 3.12.14 3.13.5; do
  count=10
  if [ "$py" = 3.13.5 ]; then count=5; fi
  for v in 4.14.2 4.17.0; do
    envdir="$scratch/$py-$v"
    uv venv --python "$py" "$envdir"
    uv pip install --python "$envdir/bin/python" "anyio==$v" httpcore==1.0.9 \
      h11==0.16.0 certifi==2026.10.19 idna==3.18 'typing_extensions==4.16.0; python_version < "3.13"'
    "$envdir/bin/python" -m engineering.probes.http_121 "$count" > "$envdir.jsonl"
  done
done
```

3.12 used pip in venv, 3.13 used uv. Both 3.12 environments and
3.13 prospective resolved typing_extensions 4.16.0. Pinned 3.13 had
none. No sniffio. First repetition adds exception and line tracing.
Each cell below covers 30 trials per case (both 0.5 and 1.5 s budgets,
15 per budget). All 1,560 matched assertions, including expected failures
of the invariant. Same outcomes across budgets and interpreters.
A/B use ordinary transport with pinned/new AnyIO. C/D add a probe-only
retirement veto just before the existing send-start callback, pinned/new.
U = unsent, ? = uncertain, digit = complete POSTs before recovery.

|Cancellation barrier or injection|A|B|C|D|
|---|---|---|---|---|
|before writer enters exchange, pending kernel open behind full queue (each)|U0|U0|U0|U0|
|live child return, group exit entry (each)|**U1**|U0|U0|U0|
|headers before authorization, cancellation propagated|U0|U0|U0|U0|
|swallowed before authorization by probe|**U1**|**U1**|U0|U0|
|same with op.deadline moved to now|U0|U0|U0|U0|
|authorized then suspended before write|?0|?0|?0|?0|
|late, probe swallows cancellation after authorization|?1|?1|?1|?1|
|guarded, same plus synchronous veto at transport.write|?0|?0|?0|?0|
|sent immediately after write, waiting for headers, second cancel during retirement (each)|?1|?1|?1|?1|

The synthetic suppression cases intentionally catch cancellation at a
barrier. They test independence, not frequency or another observed library
bug. Expired tests the actual trace deadline branch in A/B with concurrent
external cancellation, not natural timer ordering. Total stays 2 s in
ordinary trials. Read and cleanup shortened to 80 and 30 ms to separate
caller return from writer settlement. The peer withholds the first reply.
Every nonempty first request matched exactly (port varies), for example

```python
b'POST /test HTTP/1.1\r\nHost: 127.0.0.1:42653\r\nAccept-Encoding: identity\r\nContent-Length: 0\r\n\r\n'
```

All callers propagated cancellation. For live and exit, A returned pending
and writer eventually failed via read timeout. B/C/D returned closed with
cancelled writer. Repeated cancellation left cleanup pending at caller
return in every retirement trial. The probe checks blocked admission while
pending, writer settlement, generation 1 closed, EOF on connected peers
(pending drains only the filler), then exactly one distinct /next on
generation 2, HTTP 200 and EOF. Zero extra live tasks and zero descriptor
delta sampled after 5 ms before cyclic collection in every trial. No
ResourceWarnings recorded through forced GC. Counts cannot exclude transient
ownership gaps, descriptor substitution, later warnings or other schedules.
No physical traffic, Pi timing, reuse, payload fragmentation or load claims.

## Recommendation for separate authorization

1. In reusable Session, reuse op.retirement as the irreversible veto.
   On every header/body send start reject retirement before any mutation,
   check the absolute deadline and mark possible_send in the same
   non-yielding turn. Preserve the original failure and distinguish a veto
   from a native failure. Keep publication and marking retirement contiguous
   with no await, preferably mark revoked before reporting. No extra sleep,
   lock, retry or healthy-path wait. Keep the generation fence and independent
   cleanup. The trace check sufficed for all tested unsent contradictions.
2. Once authorized, retain uncertain absent a timely complete response,
   even if no bytes are observed. Preserve the existing completed-writer
   exception. If authorization cannot be excluded or revoked, publish
   unsent only after confirmed settlement with no possible send. Otherwise
   report uncertain within budget and keep replacement fenced. Waiting
   alone cannot prevent a send.
3. For the stronger **no new write after retirement** requirement, late
   demonstrates why trace alone is insufficient. Require a final synchronous
   retirement and deadline check adjacent to each actual enqueue after any
   yield. Guarded proves placement for this injected cancellation only.
   An async wrapper around AnyIO send still leaves its internal checkpoints.
   Do not ship the private monkeypatch. First investigate a supported
   stream/transport boundary with synchronous write and owned flow control
   or a proven synchronous abort on retirement. If unavailable, seek design
   approval before changing backend. Already queued bytes cannot be recalled.
   Qualify the upstream upgrade separately for propagation and ownership.
   No tested configuration establishes all guarantees generally.

## Qualification gates

After authorization, turn contradiction cases into zero-byte regression
requirements. Test real coincident timers in both orders, paused writes,
split POST body, stale and reused generations, cancellation after complete
response, close failure and prolonged retirement. Verify exact bytes and
timestamps at each enqueue, no replay, cleanup ownership and recorder
phase, generation, delivery and final result. Repeat on isolated development
Pi with resolved packages and compare healthy latency. Follow
[120's remaining plan](../assignments/120_LET_TCP_BE_TCP.md#still-required-if-authorized-to-resume)
for command ordering, aliases, managed volume release on the captured target
and rapid Home pairs before reconsidering the allowance. Preserve
[HTTP ownership](../decisions/APPLICATION_ARCHITECTURE.md#http-ownership-and-scope),
[041 cancellation](041_CANCELLATION.md) and [Roku POST](030_ROKU_POST.md).

[119 and Capture 18](119_HTTP_RESILIENCE.md) stand. No causal link established
among household timeouts, rapid Home indications, GPIO recovery, this race
or #1364. Keep GPIO analysis, retention experiments, native retries and
Runtime Reset deferred. No runtime, dependency or deployment approval implied.
