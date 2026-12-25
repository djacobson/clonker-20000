# Networking Library API Guide

## Persistent TCP

Use [Session](#session) for ordinary nonblocking streams. Choose [NativeSession](#nativesession) when an adapter needs explicit socket call policies. Both use Linux IPv4 TCP. The caller owns framing, reply validation, pacing and recovery.

### Session

**Default** · `from clonker.net.tcp import Session` · `Session()` creates a disconnected session.

Give one owner exclusive control. Call `begin`, service until connected, then admit one write at a time. Continue servicing between writes to collect unsolicited data and detect disconnects. Use `with Session() as s` or retire explicitly in cleanup. Context exit retires without suppressing exceptions.

All times are finite seconds on the `time.monotonic()` clock. Pass absolute targets such as `monotonic() + 2.0` for a two-second budget.

| Call | Contract and return |
|---|---|
| `begin(endpoint, deadline)` | Supply `(numeric_ipv4_string, port)` with integer port 1–65535 and a future deadline. Returns the connect record, possibly already complete. No DNS. The same endpoint returns the existing record without extending pending deadlines or probing liveness. A valid different endpoint retires the old stream first. |
| `start_write(data, deadline)` | Requires an established idle stream, nonempty immutable `bytes` and a future deadline. Returns a pending write record. Only `service` sends. |
| `service(until=0)` | Poll once, immediately by default. Wait at most until the earlier poll target or pending deadline, subject to millisecond rounding and scheduling. Returns one incoming `bytes` chunk (up to 4096 bytes) or `None`, even when progress occurred. Reads first on joint readiness, then attempts up to 65536 bytes of output. |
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

Both records expose `started`, `deadline`, `ended` (initially `None`) and `outcome` (`"pending"`, `"complete"`, `"failed"` or `"cancelled"`). Write statistics start with `requested` payload bytes, zero `accepted` bytes, zero send `calls` and zero `longest_send` duration in seconds. These counters stay zero for connect.

**Completion means local byte acceptance.** Even a failed operation can have accepted some or all bytes. Only protocol evidence can confirm remote execution. There is no automatic replay.

#### Deadlines and failures

- Progress and expiry checks require caller turns. Reaching `until` alone leaves the connection usable. Enforce reply timeouts separately once writes finish. Cancel between turns with `retire()`. Cancellation cannot retract accepted bytes.
- Invalid ports, payloads and nonfinite times raise `ValueError`. Invalid address text can raise `OSError`. Wrong types can raise `TypeError`. Already expired new requests raise `TimeoutError` before admission. Input validation leaves existing work intact.
- Missing sockets for service or snapshot and invalid write or transfer states raise `RuntimeError`. Snapshot system errors propagate directly.
- Pending deadline expiry (including on reuse), setup and service failures mark pending work failed, retire and re-raise. Handle `TimeoutError`, `EOFError` (peer FIN) and socket `OSError` including `ConnectionError`. Inspect exception notes for phase and operation context (9001) or close failure (9002). Inspect saved records before deciding whether to reconnect.

### NativeSession

**Supported optional** · `from clonker.net.tcp_native import NativeSession` · `NativeSession(mode="nonblocking")`

Inherits the full [Session](#session) contract. The constructor selects the policy for connect, receive and ordinary sends. `start_write(data, deadline, *, mode=None)` returns the same write record type. A keyword override covers every send for that write, including partial sends. Omit it or pass `None` on the next write to resume the constructor policy. Reads always use the session policy.

| Mode | Behavior inside a socket call |
|---|---|
| `"nonblocking"` | Native nonblocking I/O. A pending connect progresses through service. Would-block on read or send yields to another turn. |
| `"blocking"` | True native blocking. **A call can stall indefinitely, preventing cooperative cancellation, deadline enforcement and other work by the owner.** Readiness can go stale. |
| Positive `float` ≤ 2147483.647 | CPython waits synchronously on a nonblocking descriptor. Each call's timeout in seconds is capped by any remaining pending budget, including reads during writes. |

Invalid modes (including integer timeouts) raise `ValueError` before admission. Blocking and timeout connects run inside `begin`. Polling is separate from native calls. Even `service(0)` can wait inside one, and `until` cannot interrupt it. Reusable exits restore nonblocking mode, including for transfer. Native timeout or mode change failure retires the stream and propagates the error (including possible `RuntimeError`). If restoration fails after the final send, the write can still show `"complete"`. Note 9001 includes that write record. Secondary close notes (9002) include the exception class and OS error text when available.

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
