# The Clonker 20000
# clonker/net/http.py
# Clonker Designed by David Jacobson

"""Single-loop, single-owner ordinary HTTP/1.1 over numeric IPv4.

Consume the final response even when discarding its body. Never replay.
Cancellation propagates even when an in-budget exchange already completed.
The adapter owns status policy, release obligations and endpoint selection.
Keep the owner until retirement completes. A stalled writer or failed close
blocks replacement. Public httpcore state cannot exclude buffered surplus.
"""

import asyncio
import math
from dataclasses import dataclass
from ipaddress import IPv4Address

import httpcore

from clonker.net import evidence
from clonker.system import diagnostic_catalog as catalog
from clonker.system.diagnostics import emit, incident


class RetirementError(RuntimeError):
    """The generation remains fenced. Inspect last and recovery_required."""


@dataclass(frozen=True, slots=True)
class Limits:
    total: float = 2
    connect: float = .5
    read: float = .5
    write: float = .5
    idle: float = 1
    cleanup: float = .5
    request_head: int = 4096
    request_body: int = 16384
    response_head: int = 8192
    response_body: int = 65536

    def __post_init__(self):
        for n in (self.total, self.connect, self.read, self.write, self.idle, self.cleanup):
            if type(n) not in (float, int) or not math.isfinite(n) or n <= 0:
                raise ValueError("positive finite seconds required")
        for n in (self.request_head, self.request_body, self.response_head, self.response_body):
            if type(n) is not int or n < 0:
                raise ValueError("nonnegative integer byte limits required")


@dataclass(slots=True)
class Operation:
    """Latest exchange. Retirement evidence may update after return."""

    number: int
    started: float
    deadline: float
    generation: int = 0
    reused: bool = False
    phase: str = "acquire"
    trace: str = ""
    possible_send: bool = False
    send_failed: bool = False
    status: int | None = None
    received: int = 0
    validated_at: float | None = None
    elapsed: float = 0
    outcome: str = "pending"
    error: str = ""
    failure_phase: str = ""
    event: int = 0  # 9101 exchange failure, 9102 cancellation
    retirement: str = ""
    cleanup: str = ""
    cleanup_error: str = ""
    overdue: bool = False
    cleanup_started: float = 0
    cleanup_elapsed: float = 0
    primary: tuple | None = None


@dataclass(frozen=True, slots=True)
class Response:
    status: int
    headers: tuple[tuple[bytes, bytes], ...]
    body: bytes | None


def _error(exc):
    # Avoid retaining traceback graphs, peer text or request targets.
    cause = exc.__cause__ or exc.__context__
    detail = evidence.kind(exc)
    if cause:
        detail += " from " + evidence.kind(cause)
    return f"{detail} errno={evidence.errno(exc)}"[:128]


def _check_head(response, limits):
    """Check normalized final fields. Return applicable length and close policy."""
    status = response.status
    ext = response.extensions
    if ext["http_version"] != b"HTTP/1.1" or not 200 <= status <= 599:
        raise httpcore.RemoteProtocolError("expected HTTP/1.1 final")
    size = 17 + len(ext.get("reason_phrase", b""))
    length = None
    chunked = close = False
    for name, value in response.headers:
        size += len(name) + len(value) + 4
        if size > limits.response_head:
            raise httpcore.RemoteProtocolError("response head limit")
        name = name.lower()
        if name == b"content-length":
            if not value.isdigit() or len(value) > 20:
                raise httpcore.RemoteProtocolError("invalid length")
            length = int(value)
        elif name == b"transfer-encoding":
            if chunked or value.lower() != b"chunked":
                raise httpcore.RemoteProtocolError("unsupported transfer coding")
            chunked = True
        elif name == b"content-encoding" and value.lower() != b"identity":
            raise httpcore.RemoteProtocolError("unsupported content coding")
        elif name == b"connection":
            tokens = [v.strip().lower() for v in value.split(b",")]
            if b"upgrade" in tokens:
                raise httpcore.RemoteProtocolError("unsupported upgrade")
            close |= b"close" in tokens
    if size > limits.response_head:
        raise httpcore.RemoteProtocolError("response head limit")
    if chunked and length is not None:
        raise httpcore.RemoteProtocolError("ambiguous framing")
    if status == 204 and (length is not None or chunked):
        raise httpcore.RemoteProtocolError("framed 204")
    if status in (204, 304):
        return 0, close
    if length is not None and length > limits.response_body:
        raise httpcore.RemoteProtocolError("declared body limit")
    return length, close or (length is None and not chunked)


class Session:
    """One fixed endpoint on the running loop. Call aclose at shutdown.

    Optional synchronous on_retired() signals successful retirement,
    including idle expiry. Recheck readiness before scheduling work.
    """

    def __init__(self, endpoint, *, persistent=False, limits=Limits(), on_retired=None):
        host, port = endpoint
        if type(host) is not str or type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("numeric IPv4 and port required")
        if not isinstance(limits, Limits):
            raise ValueError("Limits required")
        if type(persistent) is not bool:
            raise ValueError("boolean persistence required")
        self.endpoint = (str(IPv4Address(host)), port)
        self.persistent = persistent
        self._on_retired = on_retired
        self.limits = limits
        self.last = self.last_failure = self.last_retirement = None
        self.owner_id = evidence.number()
        self.failure = self.failure_budget = None
        self.reuses = 0
        self.generation = 0
        self._loop = asyncio.get_running_loop()
        self._busy = self._failed = False
        self._connection = self._timer = self._cleanup = None
        self._owner = self._retiring = None

    @property
    def recovery_required(self):
        return self._failed or self._cleanup is not None

    def statistics(self):
        op = self.last
        retired = self.last_retirement
        return dict(owner=self.owner_id, generation=self.generation, reuses=self.reuses,
                    retained=self._connection is not None, busy=self._busy,
                    fenced=self.recovery_required, failure=self.failure,
                    failure_budget=self.failure_budget,
                    operations=op.number if op else 0, phase=op.phase if op else None,
                    status=op.status if op else None, elapsed_s=op.elapsed if op else None,
                    retirement=retired.retirement if retired else None,
                    cleanup=retired.cleanup if retired else None,
                    overdue=retired.overdue if retired else False,
                    cleanup_error=retired.cleanup_error if retired else None)

    def _admit(self):
        if self._loop is not asyncio.get_running_loop() or self._busy:
            raise RuntimeError("wrong loop or overlapping HTTP operation")

    def _prepare(self, method, target, body):
        if type(method) is not str or method not in ("GET", "POST"):
            raise ValueError("GET or POST required")
        if type(body) is not bytes or (method == "GET" and body):
            raise ValueError("GET or POST with bytes required")
        if len(body) > self.limits.request_body:
            raise ValueError("request body limit")
        if (type(target) is not bytes or len(target) > self.limits.request_head
                or not target.startswith(b"/") or b"#" in target
                or any(c < 33 or c > 126 for c in target)):
            raise ValueError("bounded ASCII origin-form target required")
        host, port = self.endpoint
        headers = [(b"Host", f"{host}:{port}".encode()), (b"Accept-Encoding", b"identity")]
        if method == "POST":
            headers.append((b"Content-Length", str(len(body)).encode()))
        if not self.persistent:
            headers.append((b"Connection", b"close"))
        size = len(method) + len(target) + 14 + sum(len(k) + len(v) + 4 for k, v in headers)
        if size > self.limits.request_head:
            raise ValueError("request head limit")
        return httpcore.URL(scheme=b"http", host=host.encode(), port=port, target=target), headers

    def _retire(self, reason, writer=None):
        if self._timer:
            self._timer.cancel()
            self._timer = None
        self._retiring, self._connection = self._connection, None
        op = self.last_retirement = self._owner
        op.retirement = reason
        op.cleanup = "pending"
        op.cleanup_started = self._loop.time()
        if writer and not writer.done():
            writer.cancel()
        self._cleanup = self._loop.create_task(self._finish(writer))
        self._cleanup.add_done_callback(self._settled)
        self._alarm = self._loop.call_later(self.limits.cleanup, self._overdue, self._cleanup, op)

    @staticmethod
    def _overdue(task, op):
        if not task.done():
            op.overdue = True

    async def _finish(self, writer):
        # A cancelled observer must never propagate cancellation to this task.
        if writer:
            await asyncio.wait({writer})
            if not writer.cancelled():
                writer.exception()
        await self._retiring.aclose()

    def _retirement_event(self, op):
        report = incident if op.cleanup == "failed" else emit
        report(catalog.HTTP_RETIREMENT, self.owner_id, op.number, op.generation,
             op.retirement, op.cleanup, op.cleanup_error or None, op.overdue, op.cleanup_elapsed)

    def _settled(self, task):
        self._alarm.cancel()
        op = self._owner
        op.cleanup_elapsed = self._loop.time() - op.cleanup_started
        op.overdue |= op.cleanup_elapsed > self.limits.cleanup
        if task.cancelled() or task.exception():
            op.cleanup = "failed"
            op.cleanup_error = "CancelledError" if task.cancelled() else _error(task.exception())
            self.last_failure = op
            self._cleanup = None
            self._failed = True
            self._retirement_event(op)
            return  # Keep the fence even if the library already reports CLOSED.
        self._retiring = None
        op.cleanup = "closed"
        self._retirement_event(op)
        self._cleanup = None
        if self._on_retired is not None:
            self._on_retired()  # Signal availability even after autonomous idle expiry.

    async def _observe(self, timeout):
        if self._cleanup is not None:
            await asyncio.wait({self._cleanup}, timeout=timeout)
        if self.recovery_required:
            raise RetirementError("HTTP retirement unconfirmed")

    async def aclose(self):
        """Retire or reobserve pending retirement without cancelling its task."""
        self._admit()
        self._busy = True
        try:
            if self._connection:
                self._retire("explicit")
            await self._observe(self.limits.cleanup)
        finally:
            self._busy = False

    async def request(self, method, target, body=b"", *, discard=False):
        """Run once. Cancellation propagates even after timely completion.

        A possible send without a complete result leaves delivery uncertain.
        Check this attempt's outcome before interpreting its status.
        """
        self._admit()
        if self.recovery_required:
            raise RetirementError("HTTP retirement unconfirmed")
        if type(discard) is not bool:
            raise ValueError("boolean discard required")
        start = self._loop.time()
        url, headers = self._prepare(method, target, body)
        op = Operation(self.last.number + 1 if self.last else 1, start, start + self.limits.total)
        self.last = op
        self._busy = True
        writer = None
        try:
            if self._timer:
                self._timer.cancel()
                self._timer = None
            if self._connection and self._stale():
                self._retire("stale")
                await self._observe(min(self.limits.cleanup, op.deadline - self._loop.time()))
            if self._loop.time() >= op.deadline:
                raise TimeoutError("HTTP deadline")
            op.reused = self._connection is not None
            if not op.reused:
                self.generation += 1
                self._connection = httpcore.AsyncHTTPConnection(
                    url.origin, keepalive_expiry=self.limits.idle, retries=0)
            self._owner = op
            op.generation = self.generation
            self.reuses += op.reused
            emit(catalog.HTTP_START, *evidence.action(), self.owner_id, op.number,
                 op.generation, op.reused, op.deadline)
            writer = self._loop.create_task(self._exchange(op, method, url, headers, body, discard))
            await asyncio.wait({writer}, timeout=op.deadline - self._loop.time())
            if not writer.done():
                raise TimeoutError("HTTP deadline")
            result, close = writer.result()
            if not self.persistent or close or self._stale():
                self._retire("one-shot" if not self.persistent else "peer")
            else:
                self._timer = self._loop.call_later(self.limits.idle, self._retire, "idle")
            op.outcome = "complete"
        except BaseException as exc:
            self.last_failure = op
            op.failure_phase = op.phase
            op.error = _error(exc)
            cancelled = isinstance(exc, asyncio.CancelledError)
            event = catalog.HTTP_CANCELLED if cancelled else catalog.HTTP_EXCHANGE_FAILED
            op.event = event.number
            op.outcome = "cancelled" if cancelled else "failed"
            reason = op.outcome
            if self._connection:
                # Snapshot before retirement can yield. Never wait for a reply
                # after cancellation or mistake a parsed head for completion.
                if (cancelled and writer is not None
                        and writer.done() and not writer.cancelled() and writer.exception() is None):
                    op.outcome = "complete"
                # Revoke and detach before publishing delivery. Cancellation
                # alone may be swallowed during connection handoff.
                self._retire(reason, writer)
            delivery = ("response" if op.outcome == "complete" else
                        "uncertain" if op.possible_send else "unsent")
            primary = op.primary or (op.failure_phase, evidence.kind(exc), evidence.errno(exc))
            self.failure = (*evidence.action(), self.owner_id, op.number, *primary, delivery)
            self.failure_budget = op.generation, op.deadline, op.status
            report = emit if cancelled and delivery != "uncertain" else incident
            report(event, *self.failure)
            if op.retirement:
                # A lost response can hide a successful keypress. Retire the
                # connection for the next command without replaying this one.
                try:
                    await self._observe(self.limits.cleanup)
                except RetirementError as error:
                    exc.add_note(str(error))
            raise
        else:
            await self._observe(self.limits.cleanup)
            return result
        finally:
            op.elapsed = self._loop.time() - start
            emit(catalog.HTTP_RESULT, *evidence.action(), self.owner_id, op.number,
                 op.generation, op.outcome, op.status, op.elapsed)
            self._busy = False

    def _stale(self):
        conn = self._connection
        return conn.is_closed() or not conn.is_available() or conn.has_expired()

    async def _exchange(self, op, method, url, headers, body, discard):
        if self._loop.time() >= op.deadline:
            raise TimeoutError("HTTP deadline")

        async def trace(name, info):
            # No yield between the veto and authorization. A resumed
            # writer must never invalidate an earlier unsent report.
            if ".send_request_" in name and name.endswith(".started"):
                if op.retirement:
                    raise asyncio.CancelledError("HTTP operation retired")
                if self._loop.time() >= op.deadline:
                    raise TimeoutError("HTTP deadline before send")
                # Authorization does not prove transmission. If the writer suppresses
                # cancellation, it may still enqueue bytes after retirement, so
                # delivery remains uncertain without a response.
                op.possible_send = True
            if name.endswith("response_closed.started") and op.trace.endswith("receive_response_body.complete"):
                op.phase = "response_closed"
            if "response_closed" not in name:
                op.trace = name
                op.phase = name.split(".")[1]
            # A failed send may be followed by response processing or stream
            # cleanup. Preserve the first native failure without retaining exc.
            if name.endswith(".failed") and op.primary is None:
                error = info.get("exception")
                if isinstance(error, Exception):
                    op.primary = op.phase, evidence.kind(error), evidence.errno(error)
            if ".send_request_" in name and name.endswith(".failed"):
                op.send_failed = True

        limits = self.limits
        extensions = {"trace": trace, "timeout": {
            "connect": limits.connect, "read": limits.read, "write": limits.write}}
        data = bytearray()
        async with self._connection.stream(
            method, url, headers=headers, content=body if method == "POST" else None,
            extensions=extensions,
        ) as response:
            op.status = response.status
            if op.send_failed:
                raise httpcore.WriteError("send failed before final response")
            length, close = _check_head(response, limits)
            async for chunk in response.aiter_stream():
                op.received += len(chunk)
                if op.received > limits.response_body or (response.status == 205 and op.received):
                    raise httpcore.RemoteProtocolError("response body limit")
                if not discard:
                    data.extend(chunk)
            if length is not None and op.received != length:
                raise httpcore.RemoteProtocolError("length mismatch")
            result = Response(response.status, tuple(response.headers), None if discard else bytes(data))

        # Include stream exit in the budget, exclude waiter scheduling latency.
        op.validated_at = self._loop.time()
        if op.validated_at >= op.deadline:
            raise TimeoutError("HTTP deadline")
        return result, close
