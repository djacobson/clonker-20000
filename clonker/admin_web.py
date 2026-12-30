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
import secrets

from aiohttp import web

from clonker.actions import next_invocation
from clonker.system import diagnostic_catalog as events, diagnostics
from clonker.devices import lg_webos
from clonker.net.websocket import Failure
from clonker.config_json import MAX_CONFIG_BYTES
from clonker.devices.device_types import DEVICE_TYPES

PORT = 9090
ENVELOPE = MAX_CONFIG_BYTES + 1024
PAGES = {"/": "index.html", "/remote.html": "remote.html"}
PAIR = {"/api/pair/" + op for op in ("begin", "status", "take", "cancel")}
REPORTS = {"/api/diagnostics/" + slot: slot for slot in ("capture", "latest", "1", "2", "3")}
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


class Pairing:
    """One visit-local, expiring handoff. Only take returns a credential."""

    def __init__(self, endpoint, requests=None):
        self.requests = requests
        self.graph = requests.active if requests else None
        self.owner = lg_webos.Ownership()
        self.retiring = self.graph is not None
        self.token = secrets.token_urlsafe()
        self.status = dict(state="connecting", session=self.token, responses=[],
                           instructions="Approve the request using your LG remote.")
        self.key = None
        self.deadline = None
        if self.graph:
            self.tasks = self.graph.router.begin_pairing(self.graph.dispatcher, endpoint)
        self.task = asyncio.create_task(self.run(endpoint))
        self.task.add_done_callback(self._release)
        self.timer = asyncio.get_running_loop().call_later(60, self.cancel)

    def waiting(self, deadline):
        self.deadline = deadline
        self.status["responses"].append("Pairing request sent.")
        self.status.update(state="waiting")

    async def run(self, endpoint):
        try:
            if self.graph:
                try:
                    await self.graph.router.retire_target(self.tasks)
                except BaseException:
                    self.requests._fatal()
                    raise
                finally:
                    self.retiring = False
                if not self.token:
                    return
            report = self.status["responses"].append
            self.key = await lg_webos.pair(endpoint, self.waiting, report, owner=self.owner)
            report("Temporary connection retired.")
            self.status.update(state="approved")
        except lg_webos.RegistrationError as exc:
            self.status.update(state="failed", error=str(exc))
        except Failure as exc:
            state = "timed_out" if exc.kind == "timeout" else "failed"
            if exc.stage == "close":
                reason = "Pairing retirement failed"
            elif exc.kind == "certificate":
                reason = "TLS verification failed"
            elif exc.kind == "tls":
                reason = "TLS handshake failed"
            elif exc.stage == "open":
                reason = "Connection failed"
            else:
                reason = "Transport failed"
            code = "" if exc.code is None else f" {exc.code}"
            self.status.update(state=state, error=f"{reason} ({exc.stage} {exc.kind}{code})")
        except TimeoutError:
            self.status.update(state="timed_out")
        except Exception:
            self.status.update(state="failed", error="Pairing unavailable")

    def _release(self, task):
        if self.graph and task.done():
            if self.owner.unresolved:
                diagnostics.incident(events.PAIR_UNRESOLVED, len(self.owner.unresolved))
                self.requests._fatal()
                self.graph = None  # Keep the dispatcher fenced through shutdown.
            elif not self.token:
                self.graph.router.end_pairing(self.graph.dispatcher)
                self.graph = None

    def cancel(self):
        if not self.token:
            return
        self.timer.cancel()
        self.token = self.key = None
        if not self.retiring:
            self.task.cancel()
        self._release(self.task)

    async def close(self):
        self.cancel()
        # A disconnected HTTP handler must not interrupt protected retirement.
        await asyncio.wait((self.task,))
        self._release(self.task)

    def report(self):
        remaining = (self.deadline or 0) - asyncio.get_running_loop().time()
        return dict(self.status, key_available=self.key is not None,
                    remaining_ms=max(0, int(remaining * 1000)))


class Visit:
    def __init__(self, requests, settings, port=PORT):
        self.requests = requests
        self.address, self.network, names = settings
        self.port = port
        self.hosts = {f"{name}:{port}" for name in names}
        self.handlers = 0
        self.downloading = False
        self.pair = None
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
        try:
            if self.pair:
                await self.pair.close()
        finally:
            await self.runner.cleanup()

    async def pairing(self, path, data):
        pair = self.pair
        if path.endswith("/begin"):
            if data.keys() != {"type", "endpoint", "revision"} or data["type"] != "lg-webos":
                raise ValueError
            if not isinstance(data["endpoint"], str):
                raise ValueError
            try:
                lg_webos.destination(data["endpoint"])
            except ValueError:
                return error(400, "Use LG IPv4 with port 3000 (WS) or 3001 (WSS)")
            if data["revision"] != self.requests.active.candidate.revision:
                return error(409, "Check configuration revision")
            if pair or (self.requests.saving and not self.requests.saving.done()):
                return error(409, "Pairing or save in progress")
            self.pair = Pairing(data["endpoint"], self.requests)
            return web.json_response(self.pair.report())

        if data.keys() != {"session"} or not isinstance(data["session"], str):
            raise ValueError
        if not pair or data["session"] != pair.token:
            return error(409, "No active pairing session")
        if path.endswith("/status"):
            return web.json_response(pair.report())
        if path.endswith("/take"):
            if not pair.key:
                return error(409, "No key available")
            result = {"client_key": pair.key}
            pair.cancel()
        else:
            await pair.close()
            result = {"state": "cancelled"}
        if self.pair is pair:
            self.pair = None
        return web.json_response(result)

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
        if self.requests.admin is not self:
            if self.requests.deadline is not None:
                return error(503, "Controller shutting down")
            if not self.requests.accepting:
                return error(503, "Configuration replacement in progress")
            return error(503, "CONFIG visit ended")
        if self.handlers >= 8:
            return error(503, "Administration unavailable")
        download = request.rel_url.raw_path in REPORTS
        if download and self.downloading:
            return error(503, "Diagnostic download busy")
        if download:
            self.downloading = True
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
            if download:
                self.downloading = False

    async def report(self, request, slot):
        if request.method != ("POST" if slot == "capture" else "GET"):
            return error(405, "Method unavailable")
        if request.body_exists:
            return error(400, "Expected empty body")
        try:
            async with asyncio.timeout(5):
                data = await self.requests.reports.download(slot)
        except FileNotFoundError:
            return error(404, "No such incident")
        except Exception:
            return error(503, "Diagnostics unavailable")
        if self.requests.admin is not self:
            return error(503, "CONFIG visit ended")
        return web.Response(body=data, content_type="text/plain", charset="utf-8", headers={
            "Content-Disposition": f'attachment; filename="clonker-{slot}.txt"',
        })

    async def route(self, request):
        path = request.rel_url.raw_path
        if (path not in PAGES and path not in PAIR and path not in REPORTS
                and path not in ("/api/config", "/api/action")):
            return error(404, "Unknown route")
        if request.query_string and path != "/api/action":
            return error(400, "Unexpected parameters")
        if "Content-Encoding" in request.headers:
            return error(415, "Encoded bodies unsupported")
        if path in REPORTS:
            return await self.report(request, REPORTS[path])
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
                return self.action(request)
            return await self.submit(request, path)
        return error(405, "Method unavailable")

    def action(self, request):
        """From handle's visit check through submit, never yield the loop."""
        def reject(code, message):
            identity = self.requests.identity
            diagnostics.emit(events.REMOTE_REJECTED, next_invocation(),
                             identity.activation_sequence, identity.active_revision, message)
            return error(code, message)

        # The keys view can collapse repeated parameters.
        if len(request.query) != 2 or set(request.query) != {"action", "room"}:
            return reject(400, "Expected exactly one room and one action")
        revisions = request.headers.getall("X-Clonker-Revision", [])
        if len(revisions) != 1 or not re.fullmatch("[0-9a-f]{8}", revisions[0]):
            return reject(400, "Expected one valid X-Clonker-Revision")
        saving = self.requests.saving
        if saving is not None and not saving.done():
            return reject(503, "Configuration save in progress")

        graph = self.requests.active
        if revisions[0] != graph.candidate.revision:
            return reject(409, "Configuration changed. Reload the remote.")
        room_id = request.query["room"]
        action_id = request.query["action"]
        room = graph.candidate.config.rooms.get(room_id)
        if room is None:
            return reject(400, "Unknown room")
        dispatcher = graph.dispatcher
        try:
            ticket = dispatcher.submit(action_id, room_id=room_id, source="remote")
        except ValueError:
            return error(400, "Unknown or incomplete action")
        except OverflowError:
            return error(429, "Queue full. Action rejected.")
        except RuntimeError:
            if self.pair:
                return error(503, "Destination unavailable during LG pairing")
            return error(503, "Dispatcher unavailable")

        # Custom Actions must be configured to reach this point. A toggle
        # may have a blank current direction and a configured opposite one.
        fundamental = room.actions.get(action_id)
        queued = ticket is not None
        return web.json_response({
            "ok": True, "status": "queued" if queued else "noop",
            "room": room_id, "room_name": room.name, "action": action_id,
            "configured": fundamental is None or fundamental.configured,
            "queue_depth": dispatcher.status()["outstanding"],
            "message": ("Accepted into queue. Equipment execution unconfirmed."
                        if queued else "No operation. Nothing queued for this action."),
        })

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
            if self.pair and self.pair.token is None and self.pair.task.done():
                self.pair = None
            if path in PAIR:
                return await self.pairing(path, data)
            if self.pair:
                return error(409, "Close pairing before saving")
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
