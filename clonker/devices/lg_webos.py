# The Clonker 20000
# clonker/devices/lg_webos.py
# Clonker Designed by David Jacobson

"""LG commands, control registration and explicit, temporary CONFIG pairing.

Bind one Adapter to one prepared device per configuration generation.
A session owns one authenticated reader and at most one maintained pointer.
Use absolute loop deadlines. Button completion is local only. Never retry.
Pairing returns a key only after socket retirement.
"""

import asyncio
from collections.abc import Mapping
from contextlib import AsyncExitStack, asynccontextmanager, contextmanager, nullcontext
from ipaddress import IPv4Address
from itertools import count
import json
import math
from pathlib import Path
import re
import ssl
import sys

from clonker.net import evidence
from clonker.system import diagnostic_catalog as catalog
from clonker.system.diagnostics import emit, incident

from clonker.net.websocket import (
    Cleanup, Failure, _RETIRE_LIMIT, _collect, _wait_retirement, open_channel,
)

ANCHOR = Path(__file__).with_name("lg_ssg.pem")
HOSTNAME = "LGE TV SSG"
WS_PORT = 3000
WSS_PORT = 3001
SETUP = 8
APPROVAL = 45
_sequence = count(1)

_permissions = [
    "LAUNCH", "CONTROL_AUDIO", "CONTROL_INPUT_TV", "CONTROL_INPUT_TEXT",
    "CONTROL_MOUSE_AND_KEYBOARD", "CONTROL_POWER", "READ_RUNNING_APPS",
    "READ_INPUT_DEVICE_LIST",
]
_extended = [*_permissions[:2], "CONTROL_INPUT_MEDIA", *_permissions[2:]]
_BASIC = {
    "manifestVersion": 1, "appVersion": "1.0",
    "appId": "com.clonker.webos.test", "appName": "Clonker webOS Test",
    "permissions": _permissions,
}
_EXTENDED = {
    "manifestVersion": 1, "appVersion": "1.0", "permissions": _extended,
    "signed": {
        "created": "20140509", "appId": "com.lge.test", "vendorId": "com.lge",
        "localizedAppNames": {"": "Clonker webOS Test"},
        "localizedVendorNames": {"": "Clonker"},
        "permissions": _extended, "serial": "2f930e2d2cfe083771f68e4fe7bb07",
    },
}


def _trust():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cafile=str(ANCHOR))
    ctx.verify_flags |= ssl.VERIFY_X509_STRICT | ssl.VERIFY_X509_PARTIAL_CHAIN
    ctx.hostname_checks_common_name = True
    return ctx


def destination(endpoint):
    host, colon, port = endpoint.partition(":")
    if colon and port not in (str(WS_PORT), str(WSS_PORT)):
        raise ValueError("Invalid LG port")
    return str(IPv4Address(host)), int(port) if colon else WS_PORT


class RegistrationError(Exception):
    """Fixed, credential-free reason."""


class Rejected(RegistrationError):
    """Stop further registration on this owner until operator review."""


def valid_key(value):
    if (not isinstance(value, str) or not value.strip() or len(value) > 512
            or value == "PASTE_OR_PAIR_CLIENT_KEY_HERE" or not value.isprintable()):
        raise RegistrationError("Invalid client key")
    return value


def _unique(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError
    return result


# Pairing sends no stored credential. Never forward whole messages, exception
# text, structured dumps or descriptions containing credential material.
_SPACE_LABEL = r"(?:client[\s_-]*key|password|passphrase|secret|token|authorization|api[ _-]?key)"
_CREDENTIAL_LABEL = rf"(?:{_SPACE_LABEL}|basic|bearer|credential|cookie|\bkey)"
_CREDENTIAL_FIELD = re.compile(_CREDENTIAL_LABEL + r"$", re.I)
_SENSITIVE = re.compile(
    rf"""{_CREDENTIAL_LABEL}["'\s]*[:=]"""
    rf"|{_SPACE_LABEL}\s+\S"
    r"|basic\s+[A-Za-z0-9+/]{8,}|bearer\s|cookie|://|[A-Za-z0-9_+/=-]{32,}", re.I
)


def _description(msg, body):
    fields = (msg, body) if isinstance(body, dict) else (msg,)
    code = next((d["errorCode"] for d in fields if "errorCode" in d), None)
    if type(code) not in (str, int) or not re.fullmatch(r"-?[0-9]{1,10}", str(code)):
        code = None
    detail = next((d[k] for d in fields for k in ("error", "errorText", "errorMessage")
                   if isinstance(d.get(k), str) and d[k].strip()), "")
    if any(isinstance(value, str) and value and value in detail
           for d in fields for name, value in d.items()
           if _CREDENTIAL_FIELD.search(name.strip())):
        detail = "[redacted]"
    detail = "".join(c if c.isprintable() else " " for c in detail).strip()
    if "{" in detail or "}" in detail or _SENSITIVE.search(detail):
        detail = "[redacted]"
    if code is not None and not re.match(rf"{code}(?![0-9])", detail):
        detail = f"{code} {detail}".rstrip()
    return detail if len(detail) <= 256 else detail[:255] + "…"


def _reject(msg, body, progress):
    if not progress:
        raise Rejected("Registration rejected")
    reason = "Registration rejected by LG."
    if msg.get("type") == "error":
        reason = "LG reported a registration error."
    detail = _description(msg, body)
    if detail:
        progress("LG response: " + detail)
    raise Rejected(reason)


async def _register(channel, rid, secure, key, deadline, waiting, progress):
    pairing = key is None
    payload = {
        "forcePairing": pairing, "pairingType": "PROMPT",
        "manifest": _EXTENDED if pairing or secure else _BASIC,
    }
    if not pairing:
        payload["client-key"] = key
    await channel.send(json.dumps(dict(id=rid, type="register", payload=payload)), deadline)
    if pairing:
        deadline = asyncio.get_running_loop().time() + APPROVAL
        waiting(deadline)

    # One outstanding request on a fresh socket. Older sets may omit id.
    for _ in range(4):
        raw = await channel.receive(deadline)
        try:
            if not isinstance(raw, str):
                raise ValueError
            msg = json.loads(raw, object_pairs_hook=_unique)
        except (ValueError, RecursionError):
            raise RegistrationError("Malformed registration") from None
        if not isinstance(msg, dict) or msg.get("id", rid) != rid:
            raise RegistrationError("Unexpected registration")
        kind = msg.get("type")
        body = msg.get("payload", {})
        if kind == "error":
            _reject(msg, body, progress)
        if not isinstance(body, dict):
            raise RegistrationError("Malformed payload")
        if body.get("returnValue", True) is not True:
            _reject(msg, body, progress)
        if kind == "registered":
            if pairing:
                if progress:
                    progress("Registration successful.")
                acquired = valid_key(body.get("client-key"))
                if progress:
                    progress("Client key received.")
                return acquired
            if body.get("client-key", key) != key:
                raise Rejected("Changed client key")
            return
        if kind != "response" or body.get("pairingType") != "PROMPT":
            raise RegistrationError("Unexpected response")
        if not pairing:
            raise Rejected("Pairing required")
    raise RegistrationError("Too many responses")


@asynccontextmanager
async def _connection(endpoint, key, waiting=None, progress=None, owner=None):
    host, port = destination(endpoint)
    secure = port == WSS_PORT
    deadline = asyncio.get_running_loop().time() + SETUP
    options = {}
    if secure:
        async with asyncio.timeout_at(deadline):
            options.update(context=await asyncio.to_thread(_trust), server_hostname=HOSTNAME)
    uri = f"{'wss' if secure else 'ws'}://{host}:{port}/"
    rid = f"clonker-{next(_sequence)}"
    async with _owned(owner, "parent", uri, deadline, options) as channel:
        if progress:
            progress("TLS verified. WSS connected." if secure else "WS connected.")
        emit(catalog.LG_CHANNEL, "parent", rid, channel.number)
        try:
            acquired = await _register(channel, rid, secure, key, deadline, waiting, progress)
        except RegistrationError as error:
            if owner is not None:
                owner.registration_failure = (
                    *evidence.action(), rid, "registration", "not started",
                    evidence.kind(error), None, deadline)
                incident(catalog.LG_PRIMARY, *owner.registration_failure)
            raise
        yield channel, rid, acquired
    # A pairing key is provisional until both the peer and TCP close cleanly.
    if key is None and not channel.closed_normally:
        raise RegistrationError(f"Pairing retirement failed (peer code {channel.close_code})")


async def pair(endpoint, waiting, progress=None, *, owner=None):
    """Explicit operator request only. Report approval deadline and optional safe progress."""
    async with _connection(endpoint, None, waiting, progress, owner) as (_, _, acquired):
        return acquired


@asynccontextmanager
async def _owned(owner, role, uri, deadline, options):
    channel = None
    try:
        async with open_channel(uri, deadline, **options) as channel:
            if owner is not None:
                owner.cleanup[role] = Cleanup.PENDING
            yield channel
    finally:
        if channel is None:
            error = sys.exception()
            channel = getattr(error, "channel", None)
            if owner is not None and isinstance(error, Failure) and hasattr(error, "fingerprint"):
                owner.transport_failure = error.fingerprint
        if owner is not None and channel is not None:
            if channel.failure:
                owner.transport_failure = channel.failure
            owner.cleanup[role] = channel.cleanup
            if channel.cleanup not in (Cleanup.RETIRED, Cleanup.ABORTED):
                owner._unresolved[role] = channel


async def _join(owner, task, role, deadline):
    """Latch ownership before returning an error or propagating cancellation."""
    interrupted = await _wait_retirement(task, deadline)
    error = None
    if not task.done():
        owner._unresolved[role] = task
        error = SessionError("Owner unresolved")
    elif not task.cancelled():
        error = task.exception()
    if interrupted:
        raise asyncio.CancelledError
    return error


class Ownership:
    """Retain cleanup evidence even when cancellation masks a close failure."""

    def __init__(self):
        self.failure = self.transport_failure = None
        self.registration_failure = self.reader_failure = None
        self.cleanup = {}
        self._unresolved = {}

    @property
    def unresolved(self):
        return tuple(self._unresolved)


class Adapter(Ownership):
    def __init__(self, device):
        if device.type != "lg-webos":
            raise ValueError("Expected LG device")
        super().__init__()
        self._device = device
        self._busy = False
        self._rejected = False
        self.generation = None

    @asynccontextmanager
    async def registered(self):
        if self._unresolved:
            raise SessionError("Retirement unresolved")
        if self._busy:
            raise RuntimeError("LG busy")
        if self._rejected:
            raise Rejected("Review client key")
        self._busy = True
        try:
            device = self._device
            key = valid_key(device.client_key)
            async with _connection(device.endpoint, key, owner=self) as (ws, rid, _):
                self.generation = rid
                try:
                    yield ws
                finally:
                    self.generation = None
        except Rejected:
            self._rejected = True
            raise
        finally:
            self._busy = False

    async def _serve(self, deadline, ready, action):
        evidence.bind(*action)
        try:
            async with self.registered() as channel:
                if ready.cancelled():
                    return
                session = _Session(self, channel, self.generation, self._device.endpoint, deadline)
                evidence.bind(None, None)  # Reader lifetime is independent of setup.
                ready.set_result(session)
                try:
                    await session.read()
                finally:
                    session.invalidate()
                    await session.stop()
        finally:
            if not ready.done():
                ready.set_result(None)

    @asynccontextmanager
    async def session(self, deadline):
        """Keep both roles available until loss, scope exit or absolute limit."""
        _check_time(deadline)
        async with self._scope(deadline) as session:
            yield session

    @asynccontextmanager
    async def _scope(self, deadline, *, retained=False):
        ready = asyncio.get_running_loop().create_future()
        task = asyncio.create_task(self._serve(deadline, ready, evidence.action()))
        # Also retrieve a late failure if the session exits before this task.
        task.add_done_callback(_collect)
        try:
            async with nullcontext() if retained else asyncio.timeout_at(deadline):
                session = await asyncio.shield(ready)
                if session is None:
                    await task
                    raise SessionError("Registration stopped")
                session.check(deadline)
                yield session
        finally:
            primary = sys.exception()
            if not ready.done():
                ready.cancel()
                task.cancel()
            elif ready.result() is not None:
                ready.result().invalidate()
            # Subordinate stop and parent transport retirement are sequential.
            limit = asyncio.get_running_loop().time() + _JOIN_LIMIT + _RETIRE_LIMIT
            error = await _join(self, task, "reader", limit)
            if primary is None and isinstance(error, Exception):
                raise error


_POINTER = "ssap://com.webos.service.networkinput/getPointerInputSocket"
_CAPACITY = 8
_JOIN_LIMIT = 2  # Includes the child transport close and protective abort.
# Explicit child policy independent of the configured parent port.
_POINTER_PORTS = {"ws": 3000, "wss": 3001}


class Transmission:
    """Delivery evidence for a single command. Never implies visible state."""
    outcome = "not started"
    stage = "registration"
    generation = request_id = None
    failure = None

    def fingerprint(self, owner, error, deadline):
        if self.failure is None:
            code = error.code if isinstance(error, Failure) else evidence.errno(error)
            self.failure = owner.failure = (*evidence.action(), self.generation, self.stage,
                                            self.outcome, evidence.kind(error), code, deadline)
            cancelled = isinstance(error, asyncio.CancelledError)
            report = emit if cancelled and self.outcome != "uncertain" else incident
            report(catalog.LG_PRIMARY, *self.failure)


class SessionError(Exception):
    """Fixed reason only. A request failure never authorizes replay."""


def _check_time(deadline):
    if not math.isfinite(deadline):
        raise ValueError("Expected finite deadline")
    if deadline <= asyncio.get_running_loop().time():
        raise TimeoutError


def _valid_target(target):
    # ASCII RFC 3986 path/query. An empty query marker is lost on upgrade.
    return (target.startswith("/") and target.partition("?")[1:] != ("?", "")
            and re.fullmatch(r"[a-zA-Z0-9._~!$&'()*+,;=:@%/?-]+", target) is not None
            and not re.search(r"%(?![0-9a-fA-F]{2})", target))


def _pointer_uri(value, host, secure):
    scheme = "wss" if secure else "ws"
    prefix = f"{scheme}://{host}:{_POINTER_PORTS[scheme]}"
    if isinstance(value, str) and value.startswith(prefix) and _valid_target(value[len(prefix):]):
        return value
    raise SessionError("Invalid pointer destination")


def _invalid_constant(value):
    raise ValueError


class _Session:
    """One registered generation. Only the reader consumes parent messages."""

    def __init__(self, owner, channel, generation, endpoint, deadline):
        self.owner = owner
        self._channel = channel
        self.generation = generation
        self.deadline = deadline
        self.host, port = destination(endpoint)
        self.secure = port == WSS_PORT
        self.writer = asyncio.Lock()
        self.pending = {}
        self.admitted = self.ignored = 0
        self.active = True
        self.attempt = None

        # Wait for adapter work to finish, never for the surrounding caller
        # (which may itself own the session scope).
        self.operations = {}
        self.fenced = {}
        self.reader = asyncio.current_task()
        self.pointer = None
        self.maintenance = None
        self.maintenance_failures = 0
        self.sending = None
        self.last_use = self.parent_activity = self.pointer_activity = None
        self.unsolicited = 0

    @contextmanager
    def _operation(self):
        task = asyncio.current_task()
        if task in self.operations:
            raise SessionError("Nested operation")
        done = asyncio.Event()
        self.operations[task] = done
        try:
            yield
        except asyncio.CancelledError:
            if task in self.fenced and task.cancelling() == 1:
                task.uncancel()
                raise SessionError(self.fenced[task]) from None
            raise
        finally:
            self.fenced.pop(task, None)
            self.operations.pop(task)
            done.set()

    async def stop(self):
        deadline = asyncio.get_running_loop().time() + _JOIN_LIMIT
        try:
            async with asyncio.timeout_at(deadline):
                for done in tuple(self.operations.values()):
                    await done.wait()
            if self.maintenance:
                await self._stop_child(deadline)
                if not self.maintenance.done():
                    raise SessionError("Maintenance unresolved")
        except (TimeoutError, asyncio.CancelledError) as error:
            self.owner._unresolved["operations"] = self
            if isinstance(error, asyncio.CancelledError):
                raise
            raise SessionError("Operations unresolved") from None

    async def _stop_child(self, deadline=None):
        worker = self.maintenance
        self.pointer = None
        if not worker.done() and not worker.cancelling():
            worker.cancel()
        if deadline is None:
            deadline = asyncio.get_running_loop().time() + _JOIN_LIMIT
        try:
            await _join(self.owner, worker, "maintenance", deadline)
        finally:
            # An unfinished discovery may still hold borrowed writer admission.
            if not worker.done():
                self.invalidate()

    def invalidate(self):
        if not self.active:
            return
        self.active = False
        # Do not strand an idle receiver if another operation refuses to stop.
        if self.pointer is not None:
            self.pointer = None
            self.maintenance.cancel()
        current = asyncio.current_task()
        if current is not self.reader:
            self.reader.cancel()
        for task in self.operations:
            if task is not current and not task.cancelling():
                self.fenced[task] = "Parent retired"
                task.cancel()
        for ticket in self.pending.values():
            if not ticket.done():
                ticket.set_result(None)

    def check(self, deadline):
        _check_time(min(deadline, self.deadline))
        if not self.active or not self._channel.is_open:
            raise SessionError("Parent retired")

    def _invalid_message(self, cause):
        self.owner.reader_failure = (None, None, self.generation, "parent read",
                                     None, cause, None, self.deadline)
        incident(catalog.LG_PRIMARY, *self.owner.reader_failure)

    async def read(self):
        try:
            while self.active:
                raw = await self._channel.receive(self.deadline)
                self.parent_activity = asyncio.get_running_loop().time()
                if not isinstance(raw, str):
                    self._invalid_message("binary")
                    break
                msg = json.loads(raw, object_pairs_hook=_unique, parse_constant=_invalid_constant)
                if not isinstance(msg, dict):
                    self._invalid_message("non-object")
                    break
                rid = msg.get("id")
                ticket = self.pending.get(rid) if isinstance(rid, str) else None
                if ticket is None or ticket.done():
                    self.ignored += 1
                    continue
                body = msg.get("payload")
                if (msg.get("type") != "response" or "socketPath" in msg
                        or "returnValue" in msg or "error" in msg or "errorCode" in msg
                        or not isinstance(body, dict) or "error" in body or "errorCode" in body
                        or body.get("returnValue", True) is not True):
                    body = None
                ticket.set_result(body)
        except asyncio.CancelledError:
            if self.active:
                raise
        except Failure:
            pass  # The channel already recorded the native cause.
        except (ValueError, RecursionError) as error:
            self._invalid_message(evidence.kind(error))
        finally:
            self.invalidate()

    async def request(self, uri, deadline, *, payload=None, receipt=None):
        if payload is not None and not isinstance(payload, Mapping):
            raise ValueError("Expected SSAP object")
        if receipt is not None and (type(receipt) is not Transmission or receipt.outcome != "not started"):
            raise ValueError("Expected fresh transmission")
        if uri == _POINTER:
            raise ValueError("Use scoped discovery")
        with self._operation():
            return await self._request(uri, deadline, payload=payload, receipt=receipt)

    async def _request(self, uri, deadline, *, locked=False, payload=None, receipt=None):
        """Reserve before sending. Only the requester retires its ticket."""
        _check_time(deadline)
        self.check(deadline)
        if self.admitted >= _CAPACITY:
            raise SessionError("SSAP capacity")
        self.admitted += 1
        rid = f"{self.generation}-{next(_sequence)}"
        try:
            async with asyncio.timeout_at(deadline):
                async with nullcontext() if locked else self.writer:
                    self.check(deadline)
                    ticket = asyncio.get_running_loop().create_future()
                    self.pending[rid] = ticket
                    request = dict(id=rid, type="request", uri=uri)
                    if payload is not None:
                        # Validated v5 snapshots freeze nested objects as mapping proxies.
                        request["payload"] = dict(payload)
                    message = json.dumps(request, default=dict, allow_nan=False)
                    if receipt is not None:
                        receipt.request_id = rid
                        receipt.outcome = "uncertain"
                    try:
                        await self._channel.send(message, deadline)
                        self.parent_activity = asyncio.get_running_loop().time()
                        if uri != _POINTER:
                            self.last_use = self.parent_activity
                    except BaseException as error:
                        if receipt is not None:
                            receipt.fingerprint(self.owner, error, deadline)
                        # Transmission uncertain. Fence this parent before unlocking.
                        self.invalidate()
                        raise
                if receipt is not None:
                    receipt.stage = "SSAP response"
                body = await ticket
                self.check(deadline)
                if body is None:
                    if receipt is not None:
                        receipt.outcome = "failed"
                    raise SessionError("SSAP request failed")
                if receipt is not None:
                    receipt.outcome = "accepted"
                return body
        finally:
            self.pending.pop(rid, None)
            self.admitted -= 1

    @asynccontextmanager
    async def child(self, deadline):
        """Controlled discovery and one direct upgrade. No retained endpoint."""
        with self._operation():
            async with self._child(deadline) as channel:
                yield channel

    @asynccontextmanager
    async def _child(self, deadline, ready=None):
        if self.owner._unresolved:
            raise SessionError("Retirement unresolved")
        if self.attempt is not None:
            raise SessionError("Pointer busy")
        attempt = self.attempt = next(_sequence)
        try:
            body = await self._request(_POINTER, deadline, locked=ready is not None)
            uri = _pointer_uri(body.get("socketPath"), self.host, self.secure)
            options = {}
            if self.secure:
                async with asyncio.timeout_at(deadline):
                    options.update(context=await asyncio.to_thread(_trust), server_hostname=HOSTNAME)
            self.check(deadline)
            if ready is not None and ready.cancelled():
                raise SessionError("Pointer retired")
            async with _owned(self.owner, "pointer", uri, deadline, options) as child:
                self.check(deadline)
                emit(catalog.LG_CHANNEL, "pointer", self.generation, child.number)
                if self.attempt != attempt or not child.is_open:
                    raise SessionError("Pointer retired")
                yield child
        finally:
            self.attempt = None

    async def _maintain(self, ready, deadline, action):
        """Own the child scope from discovery through the last local write."""
        evidence.bind(*action)
        try:
            async with self._child(deadline, ready) as child:
                if ready.cancelled():
                    return
                self.pointer = child
                evidence.bind(None, None)
                ready.set_result(child)
                try:
                    while self.active:
                        await child.receive(self.deadline)
                        self.pointer_activity = asyncio.get_running_loop().time()
                        self.unsolicited += 1
                finally:
                    self.pointer = None
                    if self.sending:
                        task, finished = self.sending
                        if not task.cancelling():
                            # The pointer reader can lose the socket mid-write.
                            # Stop just that sender so a healthy parent can
                            # still handle SSAP requests.
                            self.fenced[task] = "Pointer retired"
                            task.cancel()
                        await finished.wait()
        except Failure:
            if not ready.done():
                raise
        finally:
            if not ready.done():
                ready.set_result(None)

    def _collected(self, worker):
        if not worker.cancelled() and worker.exception() is not None:
            self.maintenance_failures += 1

    async def _prepare(self, deadline):
        self.check(deadline)
        if self.pointer is not None and self.pointer.is_open:
            return self.pointer
        if self.maintenance and not self.maintenance.done():
            raise SessionError("Pointer retiring")
        # The caller holds the fair writer through setup. The child task
        # borrows that admission for discovery and owns all child reads.
        ready = asyncio.get_running_loop().create_future()
        worker = self.maintenance = asyncio.create_task(
            self._maintain(ready, deadline, evidence.action()))
        worker.add_done_callback(self._collected)
        try:
            child = await asyncio.shield(ready)
            if child is None:
                await worker
                raise SessionError("Pointer unavailable")
            self.check(deadline)
            if child is not self.pointer or not child.is_open:
                raise SessionError("Pointer retired")
            return child
        except BaseException:
            ready.cancel()
            await self._stop_child()
            raise

    async def prepare(self, deadline):
        """Establish readiness only. No button is scheduled."""
        _check_time(deadline)
        with self._operation():
            async with asyncio.timeout_at(deadline), self.writer:
                await self._prepare(deadline)

    async def button(self, name, deadline, *, receipt=None):
        """Return local completion. Inspect the operation receipt on interruption."""
        if receipt is None:
            receipt = Transmission()
        if type(receipt) is not Transmission or receipt.outcome != "not started":
            raise ValueError("Expected fresh transmission")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Z0-9_-]{1,64}", name):
            raise ValueError("Invalid button")
        _check_time(deadline)
        with self._operation():
            async with asyncio.timeout_at(deadline), self.writer:
                receipt.stage = "pointer preparation"
                child = await self._prepare(deadline)
                receipt.stage = "button send"
                finished = asyncio.Event()
                self.sending = asyncio.current_task(), finished
                try:
                    receipt.outcome = "uncertain"
                    await child.send(f"type:button\nname:{name}\n\n", deadline)
                    self.last_use = self.pointer_activity = asyncio.get_running_loop().time()
                    receipt.outcome = "local"
                    return receipt
                except BaseException as error:
                    receipt.fingerprint(self.owner, error, deadline)
                    finished.set()
                    self.sending = None
                    await self._stop_child()
                    raise
                finally:
                    self.sending = None
                    finished.set()


class Commands:
    """One dispatcher group. The dispatcher serializes calls and drains before close."""

    def __init__(self, device):
        self.adapter = Adapter(device)
        self._stack = AsyncExitStack()
        self._session = None

    def statistics(self):
        s = self._session
        return dict(generation=self.adapter.generation, active=bool(s and s.active),
                    pending=len(s.pending) if s else 0, pointer=bool(s and s.pointer),
                    ignored=s.ignored if s else 0, unsolicited=s.unsolicited if s else 0,
                    maintenance_failures=s.maintenance_failures if s else 0,
                    last_use_s=s.last_use if s else None, failure=self.adapter.failure,
                    parent_activity_s=s.parent_activity if s else None,
                    pointer_activity_s=s.pointer_activity if s else None,
                    transport_failure=self.adapter.transport_failure,
                    registration_failure=self.adapter.registration_failure,
                    reader_failure=self.adapter.reader_failure,
                    unresolved=self.adapter.unresolved,
                    cleanup={k: v.value for k, v in self.adapter.cleanup.items()})

    async def execute(self, data, receipt):
        loop = asyncio.get_running_loop()
        started = loop.time()
        deadline = started + SETUP
        reused = self._session is not None and self._session.active
        pointer_reused = bool(reused and data["kind"] == "pointer"
                              and self._session.pointer and self._session.pointer.is_open)
        try:
            await self._execute(data, receipt, deadline)
        except BaseException as error:
            if not isinstance(error, RegistrationError):
                receipt.fingerprint(self.adapter, error, deadline)
            raise
        finally:
            emit(catalog.LG_COMMAND, *evidence.action(), receipt.generation, reused,
                 pointer_reused,
                 receipt.outcome, loop.time() - started)

    async def _execute(self, data, receipt, deadline):
        async with asyncio.timeout_at(deadline):
            if self._session is None or not self._session.active:
                await self.close()
                # No idle expiry. Only the passive readers use the finite transport
                # ceiling. Setup and every command have their own absolute limits.
                self._session = await self._stack.enter_async_context(
                    self.adapter._scope(sys.float_info.max, retained=True))
            if self.adapter.unresolved:
                raise SessionError("Retirement unresolved")
            receipt.generation = self._session.generation
            receipt.stage = data["kind"]
            if data["kind"] == "pointer":
                await self._session.button(data["button"], deadline, receipt=receipt)
            else:
                await self._session.request(data["uri"], deadline,
                                            payload=data.get("payload"), receipt=receipt)

    async def close(self):
        self._session = None
        await self._stack.aclose()
        if self.adapter.unresolved:
            raise SessionError("Retirement unresolved")
