"""Loopback-only webOS scenarios. All keys, decisions and faults are synthetic."""

import asyncio
import json
import logging
from contextlib import AsyncExitStack, asynccontextmanager
from itertools import count

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed
from websockets.protocol import State

from .qualify_lg import Endpoint, budget, open_ws, owned

POINTER = "ssap://com.webos.service.networkinput/getPointerInputSocket"
STATUS = "ssap://audio/getStatus"
KEY = "synthetic-only"
GENERATIONS = count(1)

_WS_MANIFEST = {
    "manifestVersion": 1,
    "appVersion": "1.0",
    "appId": "com.clonker.webos.test",
    "appName": "Clonker webOS Test",
    "permissions": [
        "LAUNCH",
        "CONTROL_AUDIO",
        "CONTROL_INPUT_TV",
        "CONTROL_INPUT_TEXT",
        "CONTROL_MOUSE_AND_KEYBOARD",
        "CONTROL_POWER",
        "READ_RUNNING_APPS",
        "READ_INPUT_DEVICE_LIST",
    ],
}
_WSS_MANIFEST = {
    "manifestVersion": 1,
    "appVersion": "1.0",
    "signed": {
        "created": "20140509",
        "appId": "com.lge.test",
        "vendorId": "com.lge",
        "localizedAppNames": {"": "Clonker webOS Test"},
        "localizedVendorNames": {"": "Clonker"},
        "permissions": [
            "LAUNCH",
            "CONTROL_AUDIO",
            "CONTROL_INPUT_MEDIA",
            "CONTROL_INPUT_TV",
            "CONTROL_INPUT_TEXT",
            "CONTROL_MOUSE_AND_KEYBOARD",
            "CONTROL_POWER",
            "READ_RUNNING_APPS",
            "READ_INPUT_DEVICE_LIST",
        ],
        "serial": "2f930e2d2cfe083771f68e4fe7bb07",
    },
    "permissions": [
        "LAUNCH",
        "CONTROL_AUDIO",
        "CONTROL_INPUT_MEDIA",
        "CONTROL_INPUT_TV",
        "CONTROL_INPUT_TEXT",
        "CONTROL_MOUSE_AND_KEYBOARD",
        "CONTROL_POWER",
        "READ_RUNNING_APPS",
        "READ_INPUT_DEVICE_LIST",
    ],
}


class Peer:
    def __init__(self, decision="approve"):
        self.decision = decision
        self.buttons = asyncio.Queue()
        self.requests = asyncio.Queue()
        self.parent = self.child = None
        self.pointer_url = None
        self.target = "/pointer?opaque=private"
        self.registrations = 0
        self.uris = []
        self.messages = []
        self.discoveries = asyncio.Queue()
        self.targets = []
        self.registered = False

    @asynccontextmanager
    async def run(self, tls=None, *, host="127.0.0.1", **options):
        if host not in ("127.0.0.1", "127.0.0.2"):
            raise ValueError("Loopback only")
        # TLS-only inspection deliberately closes before an HTTP request.
        logger = logging.getLogger("lg.simulator")
        async with serve(
            self.handle,
            host,
            0,
            logger=logger,
            ssl=tls,
            ping_interval=None,
            close_timeout=0.4,
            **options,
        ) as server:
            port = server.sockets[0].getsockname()[1]
            self.endpoint = Endpoint("wss" if tls else "ws", host, port)
            self.pointer_url = self.endpoint.origin + self.target
            yield self

    async def handle(self, ws):
        try:
            self.targets.append(ws.request.path)
            if ws.request.path == self.target and self.registered:
                self.child = ws
                async for button in ws:
                    self.buttons.put_nowait(button)
                return
            self.parent = ws
            async for data in ws:
                msg = json.loads(data)
                rid = msg["id"]
                if msg["type"] == "request":
                    self.uris.append(msg["uri"])
                    self.messages.append(msg)
                if msg["type"] == "register":
                    self.registrations += 1
                    p = msg["payload"]
                    pair = p["forcePairing"]
                    extended = pair or self.endpoint.scheme == "wss"
                    expected = _WSS_MANIFEST if extended else _WS_MANIFEST
                    valid = (
                        p["manifest"] == expected
                        and p["pairingType"] == "PROMPT"
                        and (
                            "client-key" not in p
                            if pair
                            else p.get("client-key") == KEY
                        )
                    )
                    if not valid or self.decision == "refuse":
                        await self.reply(rid, "error")
                        continue
                    if pair or self.decision == "prompt":
                        await self.reply(rid, pairingType="PROMPT")
                    if self.decision in ("timeout", "prompt"):
                        continue
                    self.registered = True
                    await self.reply(
                        "wrong" if self.decision == "wrong" else rid,
                        "registered",
                        **{"client-key": KEY},
                    )
                elif not self.registered:
                    await self.reply(rid, "error")
                elif msg["uri"] == POINTER:
                    if self.decision == "manual":
                        self.discoveries.put_nowait(rid)
                        continue
                    await self.reply(rid, socketPath=self.pointer_url)
                else:
                    self.requests.put_nowait(rid)
        except ConnectionClosed:
            pass
        finally:
            if ws is self.parent:
                self.registered = False

    async def reply(self, rid, kind="response", **payload):
        msg = {"type": kind, "payload": payload}
        if rid is not None:
            msg["id"] = rid
        await self.parent.send(json.dumps(msg))


class Rejected(Exception):
    pass


def result(msg):
    payload = msg.get("payload", {})
    if msg["type"] == "error" or payload.get("returnValue") is False:
        raise Rejected
    return payload


class Session:
    """One generation. Admission returns local handoff and a separate reply future."""

    def __init__(self, endpoint, context):
        if endpoint.host != "127.0.0.1":
            raise PermissionError
        self.endpoint, self.context = endpoint, context
        self.generation = next(GENERATIONS)
        self.ids = count(1)
        self.pending = {}
        self.ignored = 0
        self.stack = None
        self.active = False
        self.child = None
        self.lock = asyncio.Lock()

    @asynccontextmanager
    async def start(self, deadline, key=KEY):
        async with AsyncExitStack() as stack:
            if self.stack is not None:
                raise RuntimeError("spent generation")
            self.stack = stack
            async with budget(deadline):
                self.parent = await stack.enter_async_context(
                    owned(open_ws(self.endpoint, self.context), "parent")
                )
                pair = key is None
                extended = pair or self.endpoint.scheme == "wss"
                payload = {
                    "forcePairing": pair,
                    "pairingType": "PROMPT",
                    "manifest": _WSS_MANIFEST if extended else _WS_MANIFEST,
                }
                if not pair:
                    payload["client-key"] = key
                await self.parent.send(
                    json.dumps({"type": "register", "id": "reg", "payload": payload})
                )
                while True:
                    msg = json.loads(await self.parent.recv())
                    if msg.get("id") != "reg":
                        raise Rejected
                    data = result(msg)
                    if msg["type"] == "registered":
                        break
                    if not pair or data.get("pairingType") != "PROMPT":
                        raise Rejected
                returned = data.get("client-key")
                if pair and (not isinstance(returned, str) or not returned):
                    raise Rejected
            self.active = True
            reader = asyncio.create_task(self.read())
            try:
                yield returned if pair else None
            finally:
                self.retire()
                reader.cancel()
                await asyncio.wait({reader}, timeout=0.3)
                if not reader.done():
                    raise RuntimeError("reader unresolved")
                if not reader.cancelled():
                    reader.result()

    def retire(self):
        self.active = False
        for future in self.pending.values():
            future.cancel()
        self.pending.clear()

    async def read(self):
        try:
            async for raw in self.parent:
                msg = json.loads(raw)
                rid = msg.get("id")
                future = self.pending.pop(rid, None) if isinstance(rid, str) else None
                if not self.active or future is None or future.done():
                    self.ignored += 1
                else:
                    future.set_result(msg)
        except ConnectionClosed:
            pass
        finally:
            unexpected = self.active
            self.retire()
            if unexpected and self.child is not None:
                self.child.transport.abort()

    def check(self):
        if not self.active or self.parent.state != State.OPEN:
            raise ConnectionError

    async def send(self, deadline, uri=STATUS):
        async with budget(deadline), self.lock:
            self.check()
            if len(self.pending) >= 8 or (uri == POINTER and self.pending):
                raise BlockingIOError
            rid = f"{self.generation}-{next(self.ids)}"
            future = asyncio.get_running_loop().create_future()
            self.pending[rid] = future
            try:
                await self.parent.send(
                    json.dumps({"type": "request", "id": rid, "uri": uri})
                )
            except BaseException:
                self.retire()
                raise
            return asyncio.get_running_loop().time(), rid, future

    async def receive(self, ticket, deadline):
        _, rid, future = ticket
        if not rid.startswith(f"{self.generation}-"):
            raise Rejected
        try:
            async with budget(deadline):
                msg = await future
                self.check()
                if msg["type"] != "response":
                    raise Rejected
                return result(msg)
        finally:
            self.pending.pop(rid, None)

    async def pointer(self, deadline):
        if self.child is not None:
            raise RuntimeError
        ticket = await self.send(deadline, POINTER)
        data = await self.receive(ticket, deadline)
        path = self.endpoint.validate(data["socketPath"])
        async with budget(deadline):
            self.child = await self.stack.enter_async_context(
                owned(open_ws(self.endpoint, self.context, path), "child")
            )
            self.check()

    async def button(self, name, deadline):
        async with budget(deadline), self.lock:
            self.check()
            try:
                await self.child.send(f"type:button\nname:{name}\n\n")
            except BaseException:
                self.retire()
                raise
            return asyncio.get_running_loop().time()
