# Networking Library API Guide

## Persistent TCP

Use [Session](#session) for ordinary nonblocking streams. Choose [NativeSession](#nativesession) when an adapter needs explicit socket call policies. Both use Linux IPv4 TCP. The caller owns framing, reply validation, pacing and recovery.

For example, the [Denon adapter](PROTOCOLS.md#linux-denon-avr) owns its
Session. Use `Denon()` for immediate eligibility or
`Denon(adaptive_pacing=True)` for historical spacing. In either case
continue servicing through idle and pacing. See the [loopback examples](../engineering/probes/qualify_014.py)
in `test_default_unpaced` and `test_burst`.

### Session

**Default** · `from clonker.net.tcp import Session` · `Session()` creates a disconnected session.

Give one owner exclusive control. Call `begin`, service until connected, then admit one write at a time. Continue servicing between writes to collect unsolicited data and detect disconnects. Use `with Session() as s` or retire explicitly in cleanup. Context exit retires without suppressing exceptions.

All times are finite seconds on the `time.monotonic()` clock. Pass absolute targets such as `monotonic() + 2.0` for a two-second budget.

| Call | Contract and return |
|---|---|
| `begin(endpoint, deadline)` | Supply `(numeric_ipv4_string, port)` with integer port 1–65535 and a future deadline. Returns the connect record, possibly already complete. No DNS. The same endpoint returns the existing record without extending pending deadlines or probing liveness. A valid different endpoint retires the old stream first. |
| `start_write(data, deadline)` | Requires an established idle stream, nonempty immutable `bytes` and a future deadline. Returns a pending write record. Only `service` sends. |
| `service(until=0)` | Poll once, immediately by default. Wait at most until the earlier poll target or pending deadline, subject to millisecond rounding and scheduling. Returns one incoming `bytes` chunk (up to 4096 bytes) or `None`, even when progress occurred. Reads first on joint readiness, then attempts up to 65536 bytes of output. |
| `fileno() -> int` | Borrow solely for readiness while connecting or established. Raises `RuntimeError` without a socket. Session retains ownership. Never duplicate, wrap, communicate, change flags or modes, or close. Disarm before service or mutation. |
| `snapshot()` | Returns Linux `(TCP_INFO state byte, queued input bytes, outstanding output bytes)` for the owned socket. |
| `take()` | Requires an established idle stream. Detaches and returns the nonblocking socket. The caller now owns and must close it. |
| `retire(primary=None)` | Cancels pending work, discards unsent bytes, detaches and attempts one close without waiting for peer shutdown. Safe to repeat. Returns `None`. Pass an active exception as `primary` to attach a close error as a note instead of raising it separately. |

Treat these attributes and operation records as read-only.

| Attribute | Meaning |
|---|---|
| `endpoint`, `connected` | Owned address or `None`, and whether the owned socket finished connecting. A silent peer may already be gone. |
| `pending` | Active connect or write record, otherwise `None`. |
| `connect`, `write` | Latest records or `None`. They survive detachment. A fresh connection resets write history. Keep references before replacement. |
| `received`, `last_receive` | Total bytes read and most recent read time since fresh begin, initially zero and `None`. |

For a detached scalar summary after a turn, read
`(session.generation, session.writes, session.partial_writes, session.max_send)`.
Generation identifies a connection attempt across sessions. Totals span
the session lifetime. Writes count finished attempts including cancellation,
partials count incomplete nonempty prefixes and max_send is the longest
individual send in seconds across finished attempts. Inspect `session.failure`
and `session.close_failure` separately using the
[catalog](../clonker/system/diagnostic_catalog.py) field order for 9001 and 9002.
Either is None until observed. A later success keeps this evidence.

Both records expose `started`, `deadline`, `ended` (initially `None`) and `outcome` (`"pending"`, `"complete"`, `"failed"` or `"cancelled"`). Write statistics start with `requested` payload bytes, zero `accepted` bytes, zero send `calls` and zero `longest_send` duration in seconds. These counters stay zero for connect.

**Completion means local byte acceptance.** Even a failed operation can have accepted some or all bytes. Only protocol evidence can confirm remote execution. There is no automatic replay.

#### Deadlines and failures

- Progress and expiry checks require caller turns. Reaching `until` alone leaves the connection usable. Enforce reply timeouts separately once writes finish. Cancel between turns with `retire()`. Cancellation cannot retract accepted bytes.
- Invalid ports, payloads and nonfinite times raise `ValueError`. Invalid address text can raise `OSError`. Wrong types can raise `TypeError`. Already expired new requests raise `TimeoutError` before admission. Input validation leaves existing work intact.
- Missing sockets for service or snapshot and invalid write or transfer states raise `RuntimeError`. Snapshot system errors propagate directly.
- Pending deadline expiry (including on reuse), setup and service failures mark pending work failed, retire and re-raise. Handle `TimeoutError`, `EOFError` (peer FIN) and socket `OSError` including `ConnectionError`. Inspect exception notes for phase and operation context (9001) or close failure (9002). Inspect saved records before deciding whether to reconnect.

### Readiness

**Supported optional asyncio integration** · `Readiness(session, mode="EVENT", *, active=.002, idle=.050)` from `clonker.net.tcp_async`. Use plain Session only. Keep NativeSession standalone or separately owned off-loop, including per-write overrides. Select once per owner at initialization. EVENT is the default for the future Linux application. Pass mode="POLL" for engineering comparisons and troubleshooting. Both drive the same nonblocking Session, which also works without asyncio. Its positive intervals in seconds trade idle detection delay for fewer turns. The defaults are starting points.

One task owns the session, helper and descriptor interests. Await `wait(limit=None, *, idle=False)` directly. It returns the winning monotonic timestamp after disarming. EVENT watches established reads and pending writes or connects. POLL uses active cadence for pending work and expected replies, idle cadence only when requested without TCP work. Both clip to the pending deadline and any earlier absolute owner limit. Pass the minimum applicable reply, inactivity, retention and eligibility time. Recheck clocks on every return. Only service enforces TCP expiry.

Publish work or cancellation intent on the loop then call `wake()`. Signals coalesce even before waiting. Inspect owner state after **every** wake, including readiness and timers. Never service, mutate, transfer, retire or replace during a wait. No other watchers. Cancel and join the owner before loop shutdown. Cancellation of wait alone leaves TCP untouched. Retire through the owner on abandonment and retain original records. Stop on registration errors. A cleanup failure requires resolving selector ownership before reuse.

This single exchange sends once to an echo peer. A persistent owner continues idle waits and framing between commands. Give other work a turn between immediate continuations.

```python
from time import monotonic
from clonker.net.tcp import Session
from clonker.net.tcp_async import Readiness

async def echo_once(endpoint, mode="EVENT"):
    with Session() as s:
        ready = Readiness(s, mode)
        end = monotonic() + 2
        s.begin(endpoint, end)
        while s.pending:
            s.service(0)
            if s.pending:
                await ready.wait()
        op = s.start_write(b"ping", end)
        reply = b""
        while s.pending or len(reply) < 4:
            reply += s.service(0) or b""
            if monotonic() >= end:
                raise TimeoutError("echo")
            if s.pending or len(reply) < 4:
                await ready.wait(end)
        return op, reply
```

`ready.mode` reports selection. `ready.counts` tracks signals, winning owner/read/write/timer wakes, readiness and timer callbacks, stale tickets and registration or cleanup failures. No routine recorder traffic.

### NativeSession

**Supported optional** · `from clonker.net.tcp_native import NativeSession` · `NativeSession(mode="nonblocking")`

Inherits the full [Session](#session) contract. The constructor selects the policy for connect, receive and ordinary sends. `start_write(data, deadline, *, mode=None)` returns the same write record type. A keyword override covers every send for that write, including partial sends. Omit it or pass `None` on the next write to resume the constructor policy. Reads always use the session policy.

| Mode | Behavior inside a socket call |
|---|---|
| `"nonblocking"` | Native nonblocking I/O. A pending connect progresses through service. Would-block on read or send yields to another turn. |
| `"blocking"` | True native blocking. **A call can stall indefinitely, preventing cooperative cancellation, deadline enforcement and other work by the owner.** Readiness can go stale. |
| Positive `float` ≤ 2147483.647 | CPython waits synchronously on a nonblocking descriptor. Each call's timeout in seconds is capped by any remaining pending budget, including reads during writes. |

Invalid modes (including integer timeouts) raise `ValueError` before admission. Blocking and timeout connects run inside `begin`. Polling is separate from native calls. Even `service(0)` can wait inside one, and `until` cannot interrupt it. Reusable exits restore nonblocking mode, including for transfer. Native timeout or mode change failure retires the stream and propagates the error (including possible `RuntimeError`). If restoration fails after the final send, the write can still show `"complete"`. Note 9001 includes that write record. Secondary close notes (9002) include the exception class and errno. Notes omit endpoint and OS error text.

### Runnable loopback examples

Run each block independently from the repository root with Linux CPython 3.11+ (for example, pipe the block to `timeout 10s python3 -`). Each creates its own local peer on an ephemeral port. The tiny fixed exchanges let both ends take turns in one thread.

#### Default persistent TCP

The peer echoes each request. Collect chunks across service turns and check the echo separately from the write result.

```python
import socket
from time import monotonic
from clonker.net.tcp import Session

with socket.create_server(("127.0.0.1", 0)) as server, Session() as s:
    server.settimeout(2)
    address = server.getsockname()
    connection = s.begin(address, monotonic() + 2)
    while s.pending:
        s.service(connection.deadline)
    assert connection.outcome == "complete"

    peer, _ = server.accept()
    with peer:
        peer.settimeout(2)
        for payload in (b"one", b"two"):
            reused = s.begin(address, monotonic() + 2)
            assert reused is connection
            write = s.start_write(payload, monotonic() + 2)
            reply = bytearray()
            while s.pending:
                reply.extend(s.service(write.deadline) or b"")
            assert write.outcome == "complete"
            assert write.accepted == len(payload)

            request = peer.recv(len(payload), socket.MSG_WAITALL)
            assert request == payload
            peer.sendall(request)
            limit = monotonic() + 2
            while len(reply) < len(payload):
                if monotonic() >= limit:
                    raise TimeoutError("missing echo")
                reply.extend(s.service(limit) or b"")
            assert reply == payload
            print(write.outcome, bytes(reply))
        s.retire()
```

#### Optional native TCP

An illustrative adapter uses a short positive timeout for discrete commands and nonblocking sends for high-frequency repeats. This selects or qualifies no Denon policy. The peer checks all three bytes on a single accepted socket.

```python
import socket
from time import monotonic
from clonker.net.tcp_native import NativeSession

with socket.create_server(("127.0.0.1", 0)) as server, NativeSession(mode=0.2) as s:
    server.settimeout(2)
    connection = s.begin(server.getsockname(), monotonic() + 2)
    while s.pending:
        s.service(connection.deadline)
    assert connection.outcome == "complete"

    peer, _ = server.accept()
    with peer:
        peer.settimeout(2)
        for category, data in [("press", b"P"), ("repeat", b"R"), ("release", b"U")]:
            deadline = monotonic() + 2
            if category == "repeat":
                write = s.start_write(data, deadline, mode="nonblocking")
            else:
                write = s.start_write(data, deadline)
            while s.pending:
                s.service(deadline)  # This peer sends no replies.
            assert write.outcome == "complete"
            print(category, write.accepted)
        received = peer.recv(3, socket.MSG_WAITALL)
        assert received == b"PRU"
```

## Ordinary asynchronous HTTP

One-shot and sequential persistent sessions passed standalone loopback
qualification in the cloud and on the [Raspberry Pi Zero 2 W](../engineering/investigations/026_PI_HTTP.md#owner-qualification).
The owner also qualified [read-only Roku HTTP](../engineering/investigations/028_ROKU_HTTP.md#owner-qualification)
on two physical models. See also [owner POST trials](../engineering/investigations/030_ROKU_POST.md). The [production Roku owner](ARCHITECTURE.md#roku-ownership)
uses one persistent Session per endpoint, with one-second idle expiry,
complete 2xx responses and discard mode. Its [loopback qualification](../engineering/probes/qualify_038.py)
covers shared aliases and release priority. Use the [router lifecycle](ARCHITECTURE.md#device-router)
for application commands. Opening a parallel Session bypasses that ownership.
Session retirement and equipment release have independent outcomes.

Install with `python -m pip install -r requirements.txt` in a virtual environment.
Use one `clonker.net.http.Session(endpoint, *, persistent=False, limits=Limits(), on_retired=None)`
per numeric IPv4 and integer port on its running asyncio loop. The default closes
after every exchange. Select persistence for sequential reuse with a trusted peer.
Keep the session until cleanup finishes. This example takes a caller-owned session
and uses synthetic loopback routes.

```python
from clonker.net.http import Session

async def exercise(session: Session):
    reply = await session.request("GET", b"/data")
    if reply.status != 200:
        return reply.status
    ack = await session.request("POST", b"/data", b"abc", discard=True)
    return ack.status

async def trial(session):
    try:
        return await exercise(session)
    finally:
        await session.aclose()
```

- `await session.request(method, target, body=b"", *, discard=False)` accepts
  GET without a body or POST with bytes. Supply an already escaped ASCII path
  starting with / and optional query as bytes. The transport supplies Host,
  identity encoding preference and POST length. No retries, cookies, redirects,
  compression, upgrade, TLS or pipelining.
- `Response` has integer `status`, parsed `headers` as a tuple of byte pairs
  and byte `body` (None when discarded). Both policies drain and check framing
  even on discard. Status acceptance belongs to the caller. HTTP/1.1 only.
  Supports length, chunked, bodyless and EOF framing. EOF prevents reuse.
- `Limits` takes positive seconds for `total=2` from admission, `connect=.5`,
  `read=.5`, `write=.5`, `idle=1` and separate `cleanup=.5`. Phase timeouts
  cannot extend the absolute deadline. Scheduling and cleanup can delay return.
  A one-shot timer retires idle connections. Reuse also checks library state.
- Byte limits are `request_head=4096` including request line, `request_body=16384`,
  `response_head=8192` including normalized final status line and
  `response_body=65536`. Requests are checked before transmission. Caller
  buffers, parsed fields and each incoming chunk already exist when checked.
  Applicable declared sizes are checked before accumulation. httpcore handles
  interim responses and trailers internally. Only time and library parser
  safeguards apply there, with no independent count or aggregate byte guarantee.
- Invalid inputs raise ValueError, overlap or wrong loop RuntimeError. Expect
  httpcore transport/protocol exceptions, TimeoutError for the total budget and
  normal asyncio cancellation. After failure or cancellation, retirement waits
  for writer termination then closes the connection. `await session.aclose()`
  retires current resources or observes pending cleanup again. A later request
  can open a fresh generation. During cleanup or after failed close,
  `recovery_required` blocks new requests with `RetirementError`. Preserve the
  owner and original target even if shutdown is interrupted. A failed close
  requires external resolution. Preserve primary exceptions if shutdown also fails.
- Optional `on_retired` is a synchronous, no-argument loop callback after
  successful retirement, including idle expiry. For example, construct
  `Session(endpoint, persistent=True, on_retired=dispatcher.wake)`.
  Schedule a readiness check there. The request itself may still be busy.
  Failed retirement keeps the fence and sends no availability notification.
- Inspect `endpoint`, `generation`, `last`, `last_retirement` and `last_failure` as read-only.
  Operation records include owner-local number, generation, reuse, loop times,
  elapsed seconds including observed cleanup, status, received body bytes,
  outcome, phase, trace, error and possible_send. Events 9101 and 9102 mark
  exchange failure and cancellation. Retirement reason, cleanup, overdue,
  cleanup_elapsed and cleanup_error may update later. A complete exchange can
  still have failed cleanup. Never infer native byte acceptance or remote execution.
  A failed send may have taken effect.
- On the owning loop, `stats = session.statistics()` gives a detached
  summary. Inspect `stats["failure"]` (9101/9102 field order) alongside
  `stats["failure_budget"]` (generation, deadline seconds, status at failure).
  Compare with `stats["cleanup"]` and `stats["fenced"]` for current recovery.
  The latest retirement can belong to a later operation.
- The exchange must finish validation **and stream exit** strictly before
  the absolute deadline. `validated_at` is the loop time at that check.
  A late waiter cannot invalidate a timely success. Cancellation still
  propagates and retires the generation. If the writer already returned
  successfully when cancellation is handled, `outcome` remains `"complete"`
  even with event 9102. No grace period is given to unfinished work.
  Check the current attempt by identity against the previous `last`.
  For example, the [router](../clonker/device_router.py) treats a new
  complete 2xx as accepted and a complete 503 as failed. With incomplete
  evidence, cancellation before possible send is cancelled and interruption
  after possible send is uncertain, even with status 200. Never replay it.
  Retirement permanently revokes new header and body send authorization.
  An unsent operation cannot subsequently start sending. An authorized
  write may still enqueue after retirement if cancellation is suppressed.
  Authorization and final validation both require time left on the clock.
  Inspect cleanup independently and respect cancellation of subsequent work.
- Expiry cannot detect all buffered or delayed surplus replies. A persistent
  exchange can consume an earlier extra final. One-shot isolates later calls
  without authenticating the current response.

## Wake-on-LAN

[send(mac, destination)](../clonker/net/wake_on_lan.py) takes validated
v5 colon-separated hex and a numeric IPv4 address and integer port.
Use canonical decimal IPv4. For a local UDP test listener on port 9009,

```python
from clonker.net.wake_on_lan import send

send("02:03:04:05:06:07", ("127.0.0.1", 9009))
```

One temporary nonblocking broadcast-enabled socket sends six FF bytes
and sixteen copies of the MAC. Success returns None. Socket errors,
including backpressure, propagate without retry. No reply or wake check.

## Configuration HTTP

[Visit](../clonker/admin_web.py) belongs to the application. For example,
inside an async function with an absolute private configuration path

```python
from clonker import admin_web, main

requests = main.Requests(main.CONFIG)
lan = admin_web.settings("127.0.0.1", "127.0.0.0/8")
status = await main.run(path, requests, lambda: admin_web.Visit(requests, lan))
```

Arrange for another callback on this loop to call `requests.shutdown()`.
See the [browser probe](../engineering/probes/browser_048.py) and
[production CLI](PLATFORM.md#administrative-access). The factory supplies
a new start/close pair per visit, even after bind failure. Only
`requests.admin is visit` admits work. The application owns signal
handling, graph publication and save settlement.

GET / opens the editor. GET /remote.html opens the live Test Remote. GET /api/config
returns v5 plus revision, device_types and filesystem_writable. For a
same-origin JSON POST to /api/config send only version, rooms and the
loaded revision. Do not submit the GET metadata. Only saved and unchanged
indicate active success. Never replay an unanswered save. Preserve drafts
and reload to check the revision. See [contracts and limits](../engineering/investigations/048_ADMINISTRATIVE_HTTP.md).

### LG pairing

Use the editor's **Pair** button only when ready for a TV prompt.
Review the device and endpoint first. Cancel leaves the field untouched.
On approval choose **Use Client Key**, then **Save** and verify refresh.
A successful registration establishes no command permissions.

For a trusted same-origin client use JSON POSTs up to 512 bytes.
Begin with `/api/pair/begin` and exactly `type` (`lg-webos`), `endpoint`
(IPv4 with optional port) and `revision` from the editor. This excludes
control of that host across rooms, cancels
affected recipes and retires the saved owner before contacting the
requested destination. Test Remote returns HTTP 503 for affected
submissions through handoff or discard. Other destinations remain usable.
After take the browser holds a draft. Commands still use the saved
snapshot until a changed Save activates the replacement.
Omitted port or explicit 3000
selects plaintext WS. Explicit 3001 requires verified WSS. Other LG
ports fail before connection. The key becomes available only after
registration supplies it and the channel closes normally. Keep
the opaque returned `session` private. Supply only that field to the
following routes.

| Route | Effect |
|---|---|
| `/api/pair/status` | Poll once per second while connecting or waiting. Check state, remaining_ms and key_available. No raw frames. |
| `/api/pair/take` | Once approved, returns client_key once and ends the session. Apply only to the unchanged original device. |
| `/api/pair/cancel` | Retire and discard, including failed or timed_out sessions. |

An outstanding session blocks Save. Only one session per visit, 45 s
for TV approval, 60 s total. On a conflict check the current revision
and session. On lost responses do not automatically repeat begin or
take. Never include credentials in logs. See [controlled examples](../engineering/probes/test_registration.py).

### Test Remote

Use the same trusted IPv4 peer, Host and matching HTTP Origin as the editor.
Load GET /api/config and retain its revision with the displayed rooms.
Send exactly one room and one action and no body. Supply exactly one
`X-Clonker-Revision` header containing the eight lowercase hexadecimal
digits from that GET, without quotes. This content token can collide.
It provides neither authentication nor a visit ID.

Example from the [loopback probe](../engineering/probes/qualify_049.py),
with the page's own origin and a configured action. Each call can control
equipment. Invoke once per deliberate press.

```js
async function pressHome(config) {
    const response = await fetch("/api/action?room=room-1&action=home", {
        method: "POST", headers: {"X-Clonker-Revision": config.revision},
        redirect: "error", signal: AbortSignal.timeout(3000)
    });
    return [response.status, await response.json()];
}
```

| HTTP | JSON and meaning |
|---|---|
| 200 | `ok: true`, `status: "queued"` for a ticket or `"noop"` for local blank handling. Both include room, room_name, action, configured, queue_depth (outstanding) and message |
| 400 | Missing, malformed or repeated parameters or revision, unknown room, unknown or incomplete action |
| 403 | Untrusted request |
| 409 | Revision changed. Disable commands until a fresh configuration loads |
| 413 / 415 | Unexpected body / unsupported encoding |
| 429 | Queue full. No admission |
| 503 | Visit ended, handler limit, pending save, replacement, shutdown or unavailable dispatcher. Check CONFIG and reload |

Application errors carry an `error` string. Parser failures and listener
teardown may yield no JSON. Treat an unreadable or lost reply as unknown.
Never retry automatically. Check equipment before another deliberate press.

Configured describes static assignments. A toggle with one blank branch
can be configured yet return noop. With outstanding work, direction may
resolve later. IDs matching Fundamental Actions always resolve there first.
A ticket promises no adapter support, transmission or equipment result.
See [admission evidence](../engineering/investigations/049_TEST_REMOTE.md).

## Direct WebSockets

On a transport fault, `channel.failure` retains the safe 9201 fields
from before translation. For example, `channel.failure[3:7]` gives stage,
kind, original exception class name and numeric code when present.
Inspect `channel.cleanup` separately after scope exit.

Use `clonker.net.websocket.open_channel(uri, deadline, *, context=None,
server_hostname=None)` on the application loop. One coroutine owns the
connection through scope exit. Use finite absolute loop times. For example,
against a local echo server accepting one message per connection,

```python
import asyncio
from clonker.net.websocket import open_channel

async def echo(uri, **tls):
    deadline = asyncio.get_running_loop().time() + 2
    async with open_channel(uri, deadline, **tls) as channel:
        await channel.send("hello", deadline)
        assert await channel.receive(deadline) == "hello"
    assert channel.close_code == 1000
```

Pass `ws://127.0.0.1:8765/` for a local plain peer. With WSS, default
verification uses system roots and the URI host. For a private service use
`await echo("wss://127.0.0.1:8765/", context=verified_context,
server_hostname="echo.example")` with a trusted issuer and matching test
certificate. Both options require WSS. The supplied context must require
certificates and check hostnames. The override affects SNI and verification,
leaving routing and HTTP authority unchanged. Use a numeric address for
fixed routing. No redirects, credentials in URLs, proxies, compression,
periodic client pings or retries. Protocol handling includes automatic pong.
Incoming messages limited to 8192 bytes, frame queue high water 4, write
high water 8192 bytes.

Send text or bytes. Receive returns text or bytes. `is_open` is a snapshot.
After exiting the scope, `channel.closed_normally` requires peer close
code 1000 and no recorded transport error. Check it only after successful
scope exit. A close timeout can leave `close_code` at 1000.
Local send completion cannot establish delivery. Exit on failure or
cancellation. Do not replay uncertain sends. `Failure` exposes `stage`,
`kind` and optional numeric `code` (verification, HTTP, socket or close).
Handle invalid arguments separately. Cancellation propagates through
protected retirement. Close uses an independent 650 ms budget including
the library's 400 ms timer, then abort with up to 250 ms for drain.
A one-second outer wait covers both phases if the worker ignores its
deadline. Repeated cancellation cannot restart this wait. A surviving
worker remains attached to the channel with sticky `Cleanup.UNRESOLVED`,
even if it finishes later. Keep that channel for ownership review and
block replacement. Cleanup failure alone preserves the operation error.

Read-only `channel.cleanup` starts at `Cleanup.PENDING`. After the protected
worker finishes, `RETIRED` means local closure confirmed on the ordinary
path, including abnormal peer closure. `ABORTED` confirms local closure
after the protective abort path. `UNRESOLVED` blocks replacement. A failed
or cancelled HTTP upgrade can expose the allocated channel as
`error.channel` for cleanup inspection only. TCP/TLS dial failures before
allocation have no such channel. Check the outcome even on exceptions.
Operation owners must also finish before reuse.

```python
from clonker.net.websocket import Cleanup, open_channel

async def bounded_send(uri, message, deadline, report):
    channel = None
    try:
        async with open_channel(uri, deadline) as channel:
            await channel.send(message, deadline)
    except BaseException as error:
        channel = channel or getattr(error, "channel", None)
        raise
    finally:
        if channel is not None:
            report(channel.cleanup, channel.closed_normally)
```

Supply a non-raising reporter. For example, block replacement on
`cleanup in (Cleanup.PENDING, Cleanup.UNRESOLVED)`. See
[retirement cases](../engineering/probes/test_lifecycle.py) and
[loopback examples](../engineering/probes/test_registration.py)
for echo, redirect refusal and private service identity.
