# The Clonker 20000
# clonker/devices/lg_webos.py
# Clonker Designed by David Jacobson

"""LG control registration and explicit, temporary CONFIG pairing.

Bind one Adapter to one prepared device per configuration generation.
Cancel and join its caller before replacement. No retries, commands,
credential persistence or pairing fallback. A registered socket belongs
only to its context. Pairing returns a key only after socket retirement.
"""

import asyncio
from contextlib import asynccontextmanager
from ipaddress import IPv4Address
from itertools import count
import json
from pathlib import Path
import re
import ssl

from clonker.net.websocket import open_channel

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
