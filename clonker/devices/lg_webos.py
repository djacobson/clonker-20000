# The Clonker 20000
# clonker/devices/lg_webos.py
# Clonker Designed by David Jacobson

"""LG control registration and explicit, temporary CONFIG pairing.

Bind one Adapter to one prepared device per configuration generation.
Cancel and join its caller before replacement. No retries, button commands,
credential persistence or pairing fallback. A registered socket belongs
only to its context. The session scope transfers receive ownership to
one SSAP reader. Nest controlled child use inside that scope and join all
callers before replacement. Pairing returns a key only after socket retirement.
"""

import asyncio
from contextlib import asynccontextmanager
from ipaddress import IPv4Address
from itertools import count
import json
import math
from pathlib import Path
import re
import ssl

from clonker.net.websocket import Failure, open_channel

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


def _key(value):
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
                acquired = _key(body.get("client-key"))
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
async def _connection(endpoint, key, waiting=None, progress=None):
    host, port = destination(endpoint)
    secure = port == WSS_PORT
    deadline = asyncio.get_running_loop().time() + SETUP
    options = {}
    if secure:
        async with asyncio.timeout_at(deadline):
            options.update(context=await asyncio.to_thread(_trust), server_hostname=HOSTNAME)
    uri = f"{'wss' if secure else 'ws'}://{host}:{port}/"
    rid = f"clonker-{next(_sequence)}"
    async with open_channel(uri, deadline, **options) as channel:
        if progress:
            progress("TLS verified. WSS connected." if secure else "WS connected.")
        acquired = await _register(channel, rid, secure, key, deadline, waiting, progress)
        yield channel, rid, acquired
    # A pairing key is provisional until both the peer and TCP close cleanly.
    if key is None and not channel.closed_normally:
        raise RegistrationError(f"Pairing retirement failed (peer code {channel.close_code})")


async def pair(endpoint, waiting, progress=None):
    """Explicit operator request only. Report approval deadline and optional safe progress."""
    async with _connection(endpoint, None, waiting, progress) as (_, _, acquired):
        return acquired


class Adapter:
    def __init__(self, device):
        if device.type != "lg-webos":
            raise ValueError("Expected LG device")
        self._device = device
        self._busy = False
        self._rejected = False
        self.generation = None

    @asynccontextmanager
    async def registered(self):
        if self._busy:
            raise RuntimeError("LG busy")
        if self._rejected:
            raise Rejected("Review client key")
        self._busy = True
        try:
            device = self._device
            async with _connection(device.endpoint, _key(device.client_key)) as (ws, rid, _):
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

    @asynccontextmanager
    async def session(self, deadline):
        """Transfer reads after registration until the caller's absolute limit."""
        _check_time(deadline)
        async with asyncio.timeout_at(deadline):
            async with self.registered() as channel:
                session = _Session(channel, self.generation, self._device.endpoint, deadline)
                reader = asyncio.create_task(session.read())
                try:
                    yield session
                finally:
                    session.invalidate()
                    reader.cancel()
                    await asyncio.gather(reader, return_exceptions=True)


_POINTER = "ssap://com.webos.service.networkinput/getPointerInputSocket"
_CAPACITY = 8
# No physical destination has a reviewed pointer port yet.
_POINTER_PORTS = {}


class SessionError(Exception):
    """Fixed reason only. A request failure never authorizes replay."""


def _check_time(deadline):
    if not math.isfinite(deadline):
        raise ValueError("Expected finite deadline")
    if deadline <= asyncio.get_running_loop().time():
        raise TimeoutError


def _pointer_uri(value, host, secure):
    scheme = "wss" if secure else "ws"
    prefix = f"{scheme}://{host}:"
    if isinstance(value, str) and value.startswith(prefix):
        port, slash, suffix = value[len(prefix):].partition("/")
        target = slash + suffix
        # ASCII RFC 3986 path/query. An empty query marker is lost on upgrade.
        if (re.fullmatch(r"[1-9][0-9]{0,4}", port) and int(port) <= 65535
                and int(port) in _POINTER_PORTS.get((host, scheme), ())
                and slash and target.partition("?")[1:] != ("?", "")
                and re.fullmatch(r"[a-zA-Z0-9._~!$&'()*+,;=:@%/?-]+", target)
                and not re.search(r"%(?![0-9a-fA-F]{2})", target)):
            return prefix + port + target
    raise SessionError("Invalid pointer destination")


def _invalid_constant(value):
    raise ValueError


class _Session:
    """One registered generation. Only the reader consumes parent messages."""

    def __init__(self, channel, generation, endpoint, deadline):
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

    def invalidate(self):
        self.active = False
        self.attempt = None
        for ticket in self.pending.values():
            if not ticket.done():
                ticket.set_result(None)

    def check(self, deadline):
        _check_time(min(deadline, self.deadline))
        if not self.active or not self._channel.is_open:
            raise SessionError("Parent retired")

    async def read(self):
        try:
            while self.active:
                raw = await self._channel.receive(self.deadline)
                if not isinstance(raw, str):
                    break
                msg = json.loads(raw, object_pairs_hook=_unique, parse_constant=_invalid_constant)
                if not isinstance(msg, dict):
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
        except (Failure, ValueError, RecursionError):
            pass
        finally:
            self.invalidate()

    async def request(self, uri, deadline):
        if uri == _POINTER:
            raise ValueError("Use scoped discovery")
        return await self._request(uri, deadline, drain=False)

    async def _request(self, uri, deadline, *, drain):
        """Reserve before sending. Only the requester retires its ticket."""
        _check_time(deadline)
        self.check(deadline)
        if self.admitted >= _CAPACITY:
            raise SessionError("SSAP capacity")
        self.admitted += 1
        rid = f"{self.generation}-{next(_sequence)}"
        try:
            async with asyncio.timeout_at(deadline):
                async with self.writer:
                    if drain and self.pending:
                        # asyncio.wait leaves earlier requests intact on cancellation.
                        await asyncio.wait(tuple(self.pending.values()))
                    self.check(deadline)
                    ticket = asyncio.get_running_loop().create_future()
                    self.pending[rid] = ticket
                    message = json.dumps(dict(id=rid, type="request", uri=uri))
                    try:
                        await self._channel.send(message, deadline)
                    except BaseException:
                        # Transmission uncertain. Fence this parent before unlocking.
                        self.invalidate()
                        raise
                body = await ticket
                self.check(deadline)
                if body is None:
                    raise SessionError("SSAP request failed")
                return body
        finally:
            self.pending.pop(rid, None)
            self.admitted -= 1

    @asynccontextmanager
    async def child(self, deadline, *, _overlap=False):
        """Controlled discovery and one direct upgrade. No retained endpoint."""
        if self.attempt is not None:
            raise SessionError("Pointer busy")
        attempt = self.attempt = next(_sequence)
        try:
            body = await self._request(_POINTER, deadline, drain=not _overlap)
            uri = _pointer_uri(body.get("socketPath"), self.host, self.secure)
            options = {}
            if self.secure:
                async with asyncio.timeout_at(deadline):
                    options.update(context=await asyncio.to_thread(_trust), server_hostname=HOSTNAME)
            self.check(deadline)
            async with open_channel(uri, deadline, **options) as child:
                self.check(deadline)
                if self.attempt != attempt or not child.is_open:
                    raise SessionError("Pointer retired")
                yield child
        finally:
            self.attempt = None
