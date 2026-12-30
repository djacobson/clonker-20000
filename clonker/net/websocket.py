# The Clonker 20000
# clonker/net/websocket.py
# Clonker Designed by David Jacobson

"""Single-owner direct WebSockets. Deadlines use loop.time() seconds.

No proxies, redirects, automatic pings or retries. A send reports local
completion only. Leave the scope on failure or cancellation. Never log
frames, peer reasons or exception text from the underlying protocol.
"""

import asyncio
from contextlib import asynccontextmanager
from enum import Enum
import logging
import math
import ssl
import sys

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus, WebSocketException
from websockets.protocol import State
from websockets.uri import parse_uri

from clonker.net import evidence
from clonker.system import diagnostic_catalog as catalog
from clonker.system.diagnostics import emit, incident


class Failure(Exception):
    def __init__(self, stage, kind, code=None):
        self.stage, self.kind, self.code = stage, kind, code
        super().__init__(stage, kind, code)


class _Direct(connect):
    def process_redirect(self, exc):
        return exc


# Even application-wide DEBUG must never turn on wire traces.
_silent = logging.Logger(__name__)
_silent.disabled = True


async def _bounded(channel, stage, deadline, operation, *args):
    if not math.isfinite(deadline):
        raise ValueError("Expected finite deadline")
    try:
        if asyncio.get_running_loop().time() >= deadline:
            raise TimeoutError
        async with asyncio.timeout_at(deadline):
            return await operation(*args)
    except (OSError, WebSocketException) as exc:
        if isinstance(exc, TimeoutError):
            failure = Failure(stage, "timeout")
        elif isinstance(exc, ssl.SSLCertVerificationError):
            failure = Failure(stage, "certificate", exc.verify_code)
        elif isinstance(exc, ssl.SSLError):
            failure = Failure(stage, "tls", exc.errno)
        elif isinstance(exc, InvalidStatus):
            failure = Failure(stage, "upgrade", exc.response.status_code)
        elif isinstance(exc, ConnectionClosed):
            failure = Failure(stage, "closed", int(exc.rcvd.code) if exc.rcvd else 1006)
        elif isinstance(exc, OSError):
            failure = Failure(stage, "io", evidence.errno(exc))
        else:
            failure = Failure(stage, "protocol")
        channel.failure = (*evidence.action(), channel.number, stage, failure.kind,
                           evidence.kind(exc), failure.code, deadline)
        failure.fingerprint = channel.failure
        normal = failure.kind == "closed" and failure.code in (1000, 1001)
        report = emit if normal else incident
        report(catalog.WS_FAILED, *channel.failure)
        raise failure from None


class Cleanup(Enum):
    PENDING = "pending"
    RETIRED = "retired"
    ABORTED = "aborted"
    UNRESOLVED = "unresolved"


class Channel:
    def __init__(self, connection):
        self.number = evidence.number()
        self.failure = None
        self._ws = connection
        self._cleanup = Cleanup.PENDING

    @property
    def cleanup(self):
        """Local retirement evidence, independent of the peer close code."""
        return self._cleanup

    @property
    def is_open(self):
        return self._ws.state is State.OPEN

    @property
    def close_code(self):
        return self._ws.close_code

    @property
    def closed_normally(self):
        # websockets 16 close() absorbs ConnectionClosed. Even after a 1000
        # frame, a timeout waiting for TCP shutdown is recorded in recv_exc.
        return self.close_code == 1000 and self._ws.recv_exc is None

    async def send(self, message, deadline):
        if not isinstance(message, (str, bytes)):
            raise TypeError("Expected text or bytes")
        await _bounded(self, "send", deadline, self._ws.send, message)

    async def receive(self, deadline):
        return await _bounded(self, "receive", deadline, self._ws.recv)


async def _close(ws):
    try:
        async with asyncio.timeout(.65):
            await ws.close()
            await ws.wait_closed()
    except Exception:
        ws.transport.abort()
        return await _aborted(ws)
    return Cleanup.RETIRED


async def _aborted(ws):
    async with asyncio.timeout(.25):
        await ws.wait_closed()
    return Cleanup.ABORTED


# Independent outer bound if a close operation suppresses its own timeout.
_RETIRE_LIMIT = 1.0


async def _wait_retirement(task, deadline):
    """Wait without forwarding cancellation or resetting the absolute limit.

    The owner checks task.done(), accounts for survivors and only then
    propagates caller cancellation. asyncio.wait never joins on timeout.
    """
    interrupted = False
    clock = asyncio.get_running_loop().time
    while not task.done() and (remaining := deadline - clock()) > 0:
        try:
            await asyncio.wait((task,), timeout=remaining)
        except asyncio.CancelledError:
            interrupted = True
    return interrupted


def _collect(task):
    if not task.cancelled():
        task.exception()


async def _retire(channel, operation):
    worker = asyncio.create_task(operation)
    deadline = asyncio.get_running_loop().time() + _RETIRE_LIMIT
    interrupted = await _wait_retirement(worker, deadline)
    if not worker.done():
        channel._unresolved_worker = worker
        worker.add_done_callback(_collect)
        channel._cleanup = Cleanup.UNRESOLVED
    elif worker.cancelled() or worker.exception() is not None:
        channel._cleanup = Cleanup.UNRESOLVED
    else:
        channel._cleanup = worker.result()
    if channel.cleanup is Cleanup.UNRESOLVED or channel._ws.state is not State.CLOSED:
        channel._cleanup = Cleanup.UNRESOLVED
    if channel.cleanup is Cleanup.RETIRED:
        code = channel.close_code
        emit(catalog.WS_CLOSE, channel.number, channel.cleanup.value,
             int(code) if isinstance(code, int) else None)
    elif channel.cleanup is Cleanup.UNRESOLVED:
        incident(catalog.WS_WARNING, "unresolved", channel.number)
    if interrupted:
        raise asyncio.CancelledError


@asynccontextmanager
async def open_channel(uri, deadline, *, context=None, server_hostname=None):
    """Yield a direct channel. Supply TLS options only for verified WSS."""
    target = parse_uri(uri)
    if target.user_info is not None:
        raise ValueError("Unexpected credentials")
    options = {}
    if target.secure:
        if context is not None:
            if not context.check_hostname or context.verify_mode != ssl.CERT_REQUIRED:
                raise ValueError("Verified context required")
            options["ssl"] = context
        if server_hostname is not None:
            if not server_hostname.strip():
                raise ValueError("Empty identity")
            options["server_hostname"] = server_hostname
    elif context is not None or server_hostname is not None:
        raise ValueError("TLS requires WSS")

    opening = _Direct(uri, proxy=None, compression=None, ping_interval=None,
                      logger=_silent, open_timeout=None, close_timeout=.4,
                      max_size=8192, max_queue=4, write_limit=8192, **options)
    channel = Channel(None)
    started = asyncio.get_running_loop().time()
    try:
        ws = await _bounded(channel, "open", deadline, lambda: opening)
    except BaseException as error:
        # websockets 16 aborts failed HTTP handshakes without waiting for
        # connection_lost. No protocol exists yet on a failed TCP/TLS dial.
        if hasattr(opening, "connection"):
            channel._ws = opening.connection
            error.channel = channel
            try:
                await _retire(channel, _aborted(opening.connection))
                if channel.cleanup is Cleanup.ABORTED:
                    emit(catalog.WS_CLOSE, channel.number, channel.cleanup.value, None)
            except asyncio.CancelledError as interrupted:
                interrupted.channel = channel
                raise
        raise

    channel._ws = ws
    emit(catalog.WS_OPEN, *evidence.action(), channel.number, asyncio.get_running_loop().time() - started)
    try:
        yield channel
    finally:
        primary = sys.exception()
        await _retire(channel, _close(ws))
        if channel.cleanup is Cleanup.ABORTED:
            incident(catalog.WS_WARNING, "aborted", channel.number)
        if channel.cleanup is not Cleanup.RETIRED and primary is None:
            raise Failure("close", channel.cleanup.value, ws.close_code)
