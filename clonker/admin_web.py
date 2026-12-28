# The Clonker 20000
# clonker/admin_web.py
# Clonker Designed by David Jacobson

"""One trusted IPv4 CONFIG visit on the application loop.

Only Requests owns saves and publishes graphs. A disconnected handler may
disappear at any await. Check visit identity again before using live state.
No device transport, forwarded identities or user-selected file paths.
"""

import asyncio
from ipaddress import IPv4Address, IPv4Network
import json
import logging
import os
from pathlib import Path
import re

from aiohttp import web

from clonker.config_json import MAX_CONFIG_BYTES
from clonker.devices.device_types import DEVICE_TYPES

PORT = 9090
ENVELOPE = MAX_CONFIG_BYTES + 1024
PAGES = {"/": "index.html", "/remote.html": "remote.html"}
PAIR = {"/api/pair/" + op for op in ("begin", "status", "take", "cancel")}
OUTCOMES = {
    "invalid": (400, "Invalid v5 configuration or canonical size exceeds 256 KiB."),
    "revision": (409, "Stale revision. Export edits and reload."),
    "conflict": (409, "Configuration conflict. Export edits and inspect disk before restart."),
    "busy": (503, "Save in progress. Check the active revision before saving."),
    "failed": (500, "Save failed. Check controller storage and permissions."),
    "uncertain": (503, "Persistence uncertain. Inspect storage and reload before saving."),
    "inactive": (503, "Saved to disk but inactive. Inspect controller and restart."),
    "unchanged": (200, "No changes to save."),
    "saved": (200, "Configuration saved and activated."),
}
# Parser diagnostics can include raw request fragments.
_parser_log = logging.Logger("clonker.private.http")
_parser_log.disabled = True


def settings(address, subnet, hostname=None):
    """Validate explicit private addresses, including a loopback test option."""
    ip = IPv4Address(address)
    network = IPv4Network(subnet)
    if not any(network.subnet_of(IPv4Network(block)) for block in
               ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8")):
        raise ValueError("Expected a private IPv4 LAN or loopback subnet")
    if ip not in network or (network.prefixlen < 31 and
                             ip in (network.network_address, network.broadcast_address)):
        raise ValueError("Bind address must be a host on the trusted subnet")
    names = {str(ip)}
    if hostname:
        if len(hostname) > 253 or not all(re.fullmatch(
                r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label)
                for label in hostname.split(".")):
            raise ValueError("Invalid administrative hostname")
        names.add(hostname.lower())
    return str(ip), network, names


def error(status, message):
    response = web.json_response({"error": message}, status=status)
    response.force_close()
    return response


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return result


async def protect(request, response):
    response.headers.update({
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
        "X-Frame-Options": "DENY",
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'none'; connect-src 'self'",
    })


def writable(path):
    return os.access(path.parent, os.W_OK | os.X_OK) and not (
        os.statvfs(path.parent).f_flag & os.ST_RDONLY)


class Visit:
    def __init__(self, requests, settings, port=PORT):
        self.requests = requests
        self.address, self.network, names = settings
        self.port = port
        self.hosts = {f"{name}:{port}" for name in names}
        self.handlers = 0
        app = web.Application(client_max_size=ENVELOPE)
        app.on_response_prepare.append(protect)
        app.router.add_route("*", "/{path:.*}", self.handle)
        self.runner = web.AppRunner(
            app, access_log=None, logger=_parser_log, handler_cancellation=True,
            shutdown_timeout=1, keepalive_timeout=5, lingering_time=0,
            auto_decompress=False, max_line_size=8192, max_field_size=8192,
            max_headers=64, read_bufsize=16384)

    async def start(self):
        root = Path(__file__).with_name("www")
        self.pages = {route: await asyncio.to_thread((root / name).read_bytes)
                      for route, name in PAGES.items()}
        await self.runner.setup()
        await web.TCPSite(self.runner, self.address, self.port, backlog=16).start()

    async def close(self):
        await self.runner.cleanup()

    def allowed(self, request):
        peer = request.transport and request.transport.get_extra_info("peername")
        hosts = request.headers.getall("Host", [])
        if not peer or IPv4Address(peer[0]) not in self.network or len(hosts) != 1:
            return False
        host = hosts[0].lower()
        origins = request.headers.getall("Origin", [])
        return host in self.hosts and (
            (not origins and request.method == "GET") or
            origins == ["http://" + host])

    async def handle(self, request):
        if not self.allowed(request):
            return error(403, "Untrusted request")
        if self.requests.admin is not self or self.handlers >= 8:
            return error(503, "Administration unavailable")
        self.handlers += 1
        try:
            response = await self.route(request)
            # Count backpressured writes against admission too. The save
            # itself has independent application deadlines.
            try:
                async with asyncio.timeout(5):
                    await response.prepare(request)
                    await response.write_eof()
            except TimeoutError:
                if request.transport is not None:
                    request.transport.abort()
                raise ConnectionResetError from None
            return response
        finally:
            self.handlers -= 1

    async def route(self, request):
        path = request.rel_url.raw_path
        if path not in PAGES and path not in PAIR and path not in ("/api/config", "/api/action"):
            return error(404, "Unknown route")
        if request.query_string and (path != "/api/action" or
                sorted(request.query.keys()) != ["action", "room"]):
            return error(400, "Unexpected parameters")
        if "Content-Encoding" in request.headers:
            return error(415, "Encoded bodies unsupported")
        if request.method == "GET":
            if request.body_exists:
                return error(400, "Unexpected body")
            if path in PAGES:
                return web.Response(body=self.pages[path], content_type="text/html", charset="utf-8")
            if path == "/api/config":
                try:
                    can_write = await asyncio.to_thread(writable, self.requests.path)
                except OSError:
                    can_write = False
                if self.requests.admin is not self:
                    return error(503, "Configuration unavailable")
                # A competing save may still be checking disk before it
                # closes admission. Don't verify its outgoing revision.
                saving = self.requests.saving
                if saving is not None and not saving.done():
                    return error(503, "Save in progress. Check again after it finishes.")
                active = self.requests.active.candidate
                return web.json_response(dict(active.document, revision=active.revision,
                                              filesystem_writable=can_write, device_types=DEVICE_TYPES))
        elif request.method == "POST" and path not in PAGES:
            if path == "/api/action":
                if request.body_exists:
                    return error(413, "Expected empty body")
                return error(501, "Test Remote commands unavailable")
            return await self.submit(request, path)
        return error(405, "Method unavailable")

    async def submit(self, request, path):
        if (request.content_type != "application/json" or
                len(request.headers.getall("Content-Type", [])) != 1 or
                (request.charset or "utf-8").lower() != "utf-8"):
            return error(415, "Expected UTF-8 JSON")
        limit = 512 if path in PAIR else ENVELOPE
        if (request.content_length or 0) > limit:
            return error(413, "Request too large")
        try:
            async with asyncio.timeout(5):
                body = bytearray()
                async for chunk in request.content.iter_chunked(8192):
                    if len(body) + len(chunk) > limit:
                        return error(413, "Request too large")
                    body.extend(chunk)
            if self.requests.admin is not self:
                return error(503, "Visit ended")
            data = json.loads(body.decode("utf-8"), object_pairs_hook=unique)
            if not isinstance(data, dict):
                raise ValueError
            if path in PAIR:
                if path.endswith("/begin"):
                    if data.keys() != {"type", "endpoint"} or not all(
                            isinstance(v, str) and v for v in data.values()):
                        raise ValueError
                    return error(501, "Pairing unavailable. Enter the client key manually.")
                if data.keys() != {"session"} or not isinstance(data["session"], str):
                    raise ValueError
                return error(409, "No active pairing session")
            if data.keys() != {"version", "rooms", "revision"}:
                raise ValueError
            revision = data.pop("revision")
            if not isinstance(revision, str) or len(revision.encode("utf-8")) > 1024:
                raise ValueError
            raw = json.dumps(data, ensure_ascii=False, allow_nan=False,
                             separators=(",", ":")).encode("utf-8")
        except TimeoutError:
            return error(408, "Body timeout")
        except (ValueError, RecursionError):
            return error(400, "Invalid editor request")
        if len(raw) > MAX_CONFIG_BYTES:
            return error(413, "Configuration exceeds 256 KiB")
        result = await self.requests.save(self, revision, raw)
        code, message = OUTCOMES[result.status]
        return web.json_response({
            "status": result.status, "revision": result.revision,
            "saved": result.saved, "active": result.status in ("saved", "unchanged"),
            "message" if code == 200 else "error": message,
        }, status=code)
