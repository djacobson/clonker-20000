# The Clonker 20000
# clonker/net/tcp.py
# Clonker Designed by David Jacobson

"""Single-owner Linux TCP. Drive service even while idle. No retries or DNS."""

import errno
import fcntl
import math
import os
import select
import socket
import struct
import termios
from dataclasses import dataclass
from enum import IntEnum
from time import monotonic

from clonker.net import evidence
from clonker.system import diagnostic_catalog as catalog
from clonker.system.diagnostics import emit, incident


class Diagnostic(IntEnum):
    """TCP error catalog. Permanent IDs shared with probe 009."""

    TCP_OPERATION_FAILED = 9001  # Setup, service or deadline failure
    TCP_CLOSE_FAILED = 9002  # One close attempt failed


@dataclass
class Operation:
    """Latest attempt per direction. Times are monotonic seconds."""

    started: float
    deadline: float
    requested: int = 0
    accepted: int = 0
    calls: int = 0
    longest_send: float = 0
    outcome: str = "pending"
    ended: float | None = None

    def finish(self, outcome):
        self.ended = monotonic()
        if outcome == "complete" and self.ended >= self.deadline:
            raise TimeoutError("TCP completion after deadline")
        self.outcome = outcome


def _validate_time(value):
    if not math.isfinite(value):
        raise ValueError("finite monotonic time required")


class Session:
    """One connection attempt or established stream, at most one pending write.

    Inspect connect and write records as read-only. Keep a reference across
    replacement if needed. Retirement cancels pending work and drops its bytes.
    Use as a context manager or explicitly retire before discarding.
    """

    def __init__(self):
        self.owner_id = evidence.number()
        self.generation = 0
        self.connections = self.writes = self.partial_writes = 0
        self.short_sends = self.close_failures = 0
        self.max_send = 0.0
        self.failure = self.close_failure = None
        self._sock = None
        self.endpoint = None
        self.connect = self.write = None
        self._data = None
        self.last_receive = None
        self.received = 0

    @property
    def connected(self):
        return self._sock is not None and self.connect.outcome == "complete"

    @property
    def pending(self):
        if self._sock is None:
            return None
        if not self.connected:
            return self.connect
        return self.write if self._data is not None else None

    def fileno(self) -> int:
        """Borrow for readiness only. No socket raises RuntimeError.

        Never close, duplicate, wrap, change modes or do I/O through it.
        Remove observers before service or mutation, including transfer.
        """
        if self._sock is None:
            raise RuntimeError("no socket")
        return self._sock.fileno()

    def snapshot(self):
        """Explicit Linux TCP state byte, queued input and outstanding output."""
        if self._sock is None:
            raise RuntimeError("no socket")

        def queue(request):
            return struct.unpack("i", fcntl.ioctl(self._sock, request, bytes(4)))[0]

        state = self._sock.getsockopt(socket.IPPROTO_TCP, socket.TCP_INFO, 1)[0]
        return state, queue(termios.FIONREAD), queue(termios.TIOCOUTQ)

    def begin(self, endpoint: tuple[str, int], deadline: float):
        """Reuse identical endpoint without extending pending deadlines.

        A different endpoint cancels even an unfinished write. No suffix follows.
        """
        host, port = endpoint
        socket.inet_pton(socket.AF_INET, host)
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("invalid TCP port")
        _validate_time(deadline)
        if deadline <= monotonic():
            raise TimeoutError("expired setup request")
        if self.endpoint == (host, port):
            try:
                self._check()
            except TimeoutError as error:
                self._fail(error, "reuse")
                raise
            return self.connect
        self.retire()
        self.endpoint = (host, port)
        self.generation = evidence.number()
        self.connect = Operation(monotonic(), deadline)
        self.write = self.last_receive = None
        self.received = 0
        try:
            self._sock = socket.socket()
            self._sock.setblocking(False)
            self._check()
            code = self._connect_ex()
            if code not in (0, errno.EINPROGRESS, errno.EINTR):
                raise OSError(code, os.strerror(code))
            self._check()
            if not code:
                self._connected()
            return self.connect
        except BaseException as error:
            self._fail(error, "connect")
            raise

    def _connected(self):
        self.connect.finish("complete")
        self.connections += 1
        emit(catalog.TCP_CONNECTED, *evidence.action(), self.owner_id, self.generation,
             self.connect.ended - self.connect.started)

    def _record_write(self):
        op = self.write
        self.writes += 1
        self.partial_writes += 0 < op.accepted < op.requested
        self.max_send = max(self.max_send, op.longest_send)
        emit(catalog.TCP_WRITE, *self._write_action, self.generation, self._reused,
             op.accepted, op.requested, op.outcome, op.ended - op.started)

    def _require_idle(self):
        if not self.connected or self.pending:
            raise RuntimeError("established connection with no pending write required")

    def start_write(self, data: bytes, deadline: float):
        """Admit immutable bytes. Only service transmits them."""
        self._require_idle()
        if not isinstance(data, bytes) or not data:
            raise ValueError("nonempty bytes required")
        _validate_time(deadline)
        now = monotonic()
        if deadline <= now:
            raise TimeoutError("expired write request")
        # Cleanup can cancel this write after the router leaves its action.
        self._write_action = evidence.action()
        self._reused = self.write is not None
        self.write = Operation(now, deadline, len(data))
        self._data = memoryview(data)
        return self.write

    def _check(self):
        op = self.pending
        if op and monotonic() >= op.deadline:
            raise TimeoutError("TCP deadline expired")

    def service(self, until: float = 0) -> bytes | None:
        """Poll once, or wait up to absolute 'until'. Return one chunk or None.

        An earlier pending deadline wins and expires the connection. A caller
        wake time alone never retires it. Read before writing on joint readiness.
        """
        if self._sock is None:
            raise RuntimeError("no socket")
        _validate_time(until)
        phase = "poll"
        try:
            events = select.POLLIN if self.connected else 0
            if self.pending:
                events |= select.POLLOUT
                until = min(until, self.pending.deadline)
            poll = select.poll()
            poll.register(self._sock, events)
            self._check()
            # Round up to Linux poll milliseconds and stay within signed int.
            wait_ms = min(2_147_483_647, max(0, until - monotonic()) * 1000)
            ready = poll.poll(math.ceil(wait_ms))
            self._check()
            if not ready:
                return None
            mask = ready[0][1]
            if not self.connected:
                phase = "connect"
                code = self._sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                if code:
                    raise OSError(code, os.strerror(code))
                if not mask & select.POLLOUT:
                    raise ConnectionError("unexpected connect event")
                self._check()
                self._connected()
                return None

            chunk = None
            if mask & (select.POLLIN | select.POLLERR | select.POLLHUP):
                phase = "receive"
                try:
                    chunk = self._recv()
                except BlockingIOError:
                    pass
                if chunk == b"":
                    raise EOFError("peer FIN")
                if chunk:
                    self.last_receive = monotonic()
                    self.received += len(chunk)
                self._check()
            if mask & select.POLLOUT and self._data is not None:
                phase = "send"
                self._send()
            return chunk
        except BaseException as error:
            self._fail(error, phase)
            raise

    def _connect_ex(self):
        return self._sock.connect_ex(self.endpoint)

    def _recv(self):
        return self._sock.recv(4096)

    def _send(self):
        op = self.write
        op.calls += 1
        start = monotonic()
        try:
            count = self._sock.send(self._data[op.accepted:op.accepted + 65536])
        except BlockingIOError:
            count = None
        finally:
            op.longest_send = max(op.longest_send, monotonic() - start)
        if count == 0:
            raise ConnectionError("zero send")
        if count:
            # Account for bytes before checking the deadline. A late send
            # can leave a prefix on the wire even if this operation fails.
            op.accepted += count
            if op.accepted < op.requested:
                self.short_sends += 1
        self._check()
        if op.accepted == op.requested:
            op.finish("complete")
            self._data = None
            self._record_write()

    def _fail(self, error, phase):
        op = self.pending
        if phase == "connect":
            op = self.connect
        if op:
            op.finish("failed")
        elif phase == "send":
            # Native mode restoration can fail after the last byte.
            op = self.write
        delivery = "unsent" if op else None
        if op and op.accepted:
            delivery = "local" if op.outcome == "complete" else "uncertain"
        self.failure = (*evidence.action(), self.generation, phase, evidence.kind(error),
                        evidence.errno(error), op.deadline if op else None, delivery)
        incident(catalog.TCP_OPERATION_FAILED, *self.failure)
        diagnostic = Diagnostic.TCP_OPERATION_FAILED
        error.add_note(f"{diagnostic.value} {diagnostic.name} {phase=} "
                       f"at={monotonic()} generation={self.generation} operation={op} "
                       f"received={self.received} last_receive={self.last_receive}")
        self.retire(error)

    def take(self):
        """Transfer the idle nonblocking socket exactly once."""
        self._require_idle()
        sock, self._sock = self._sock, None
        self.endpoint = None
        return sock

    def retire(self, primary=None):
        """Cancel and detach before one close. Never wait for peer shutdown."""
        if self.pending and self.pending.outcome == "pending":
            self.pending.finish("cancelled")
        if self._data is not None:
            self._record_write()
        sock, self._sock = self._sock, None
        self.endpoint = self._data = None
        if sock is not None:
            try:
                sock.close()
            except OSError as cleanup:
                self.close_failures += 1
                self.close_failure = self.generation, evidence.kind(cleanup), evidence.errno(cleanup)
                incident(catalog.TCP_CLOSE_FAILED, *self.close_failure)
                diagnostic = Diagnostic.TCP_CLOSE_FAILED
                note = f"{diagnostic.value} {diagnostic.name} at={monotonic()} errno={self.close_failure[-1]}"
                if primary is None:
                    cleanup.add_note(note)
                    raise
                primary.add_note(f"{note} cleanup={evidence.kind(cleanup)}")

            else:
                emit(catalog.TCP_RETIRED, self.generation, self.received)

    def __enter__(self):
        return self

    def __exit__(self, kind, error, traceback):
        self.retire(error)
