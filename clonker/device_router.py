# The Clonker 20000
# clonker/device_router.py
# Clonker Designed by David Jacobson

"""Execute prepared commands for one snapshot and one Dispatcher.

Construct on the running loop, bind wake to Dispatcher.wake before admission
and close after draining the dispatcher. Only the dispatcher orders work.
Each HTTP endpoint and each receiver has one owner across all rooms.
LG WebSocket routing is opt-in for loopback qualification only.
"""

import asyncio
from dataclasses import dataclass

from clonker.actions import Outcome, Policy, Result
from clonker.device_config import Toggle
from clonker.devices import denon, lg_webos, roku
from clonker.devices.denon_async import Receiver
from clonker.net import http, wake_on_lan


@dataclass(frozen=True, slots=True)
class _Route:
    policy: Policy
    lg: lg_webos.Commands | None = None
    receiver: Receiver | None = None
    native: str | None = None
    session: http.Session | None = None
    target: bytes | None = None
    owner: roku.Roku | None = None
    destination: tuple[str, int] | None = None


def _host(address):
    # v5 permits zero-padded decimal octets. Avoid OS octal interpretation.
    return ".".join(str(int(part)) for part in address.split("."))


def _endpoint(value):
    address, _, port = value.partition(":")
    return _host(address), int(port or 80)


def _commands(room):
    for key, action in room.actions.items():
        if isinstance(action, Toggle):
            yield key, action.on_command
            yield key, action.off_command
        else:
            yield key, action
    for recipe in room.custom_actions:
        for step in recipe.steps:
            yield None, step


def _interrupted(error, possible):
    if possible:
        return Result(Outcome.UNCERTAIN, error)
    if isinstance(error, asyncio.CancelledError):
        return Result(Outcome.CANCELLED)
    return Result(Outcome.FAILED, error)


def _response(status):
    if 200 <= status < 300:
        return Result(Outcome.ACCEPTED)
    return Result(Outcome.FAILED, RuntimeError(f"HTTP {status}"))


class DeviceRouter:
    def __init__(self, config, *, denon_port=23, adaptive_pacing=False, mode="EVENT",
                 roku_adaptive=False, roku_discrete=False, lg_loopback=False):
        self._config = config  # Keep command identities alive for the route table.
        self._closed = False
        self._lg = {}
        keys = {}
        self._http = {}
        self._roku = {}
        self._roku_options = dict(adaptive=roku_adaptive, discrete=roku_discrete)
        self._groups = {}
        self._receivers = {}
        self.wake = None
        # Discover aliases across all rooms before the first command chooses an owner.
        aliases = {}
        for room in config.rooms.values():
            for device in room.devices.values():
                if lg_loopback and device.type == "lg-webos" and device.endpoint:
                    endpoint = lg_webos.destination(device.endpoint)
                    if endpoint[0] != "127.0.0.1":
                        raise ValueError("LG control restricted to loopback")
                    if keys.setdefault(endpoint, device.client_key) != device.client_key:
                        raise ValueError("Conflicting LG credentials")
                    if endpoint not in self._lg:
                        self._lg[endpoint] = lg_webos.Commands(device)
                if device.type == "roku" and device.endpoint:
                    self._roku[_endpoint(device.endpoint)] = None
                if device.type == "denon" and device.endpoint:
                    endpoint = _endpoint(device.endpoint)
                    aliases[endpoint] = ("denon", endpoint[0])

        self._routes = {
            id(command): self._prepare(command, key, aliases, denon_port, adaptive_pacing, mode)
            for room in config.rooms.values()
            for key, command in _commands(room) if command.configured
        }

    def _retired(self):
        if self.wake is not None and not self._closed:
            self.wake()

    def _prepare(self, command, key, aliases, port, pacing, mode):
        device, data = command.device, command.data
        if data["kind"] == "wake-on-lan":
            destination = _host(data["broadcast"]), data["port"]
            return _Route(Policy(("wol", data["mac"])), destination=destination)
        if device.type == "lg-webos" and self._lg:
            endpoint = lg_webos.destination(device.endpoint)
            volume = data.get("uri") in ("ssap://audio/volumeUp", "ssap://audio/volumeDown")
            return _Route(Policy(("lg", endpoint), volume), lg=self._lg[endpoint])
        if device.type not in ("generic-http", "denon", "roku"):
            return _Route(Policy())

        endpoint = _endpoint(device.endpoint)
        host = endpoint[0]
        group = aliases.get(endpoint, endpoint)
        volume = key in ("volume-up", "volume-down")
        if device.type == "denon":
            context = "custom" if key is None else "fundamental"
            native = denon.route(context, data["method"], data["path"])
            if native:
                if group not in self._receivers:
                    self._receivers[group] = Receiver(
                        host, port=port, adaptive_pacing=pacing, mode=mode)
                policy = Policy(group, native in ("MVUP", "MVDOWN"))
                return _Route(policy, receiver=self._receivers[group], native=native)

        if endpoint not in self._http:
            if endpoint in self._roku:
                owner = roku.Roku(endpoint, self._request, self._retired, **self._roku_options)
                self._roku[endpoint] = owner
                session = owner.session
            else:
                session = http.Session(endpoint, persistent=True, on_retired=self._retired)
            self._http[endpoint] = session
            self._groups.setdefault(group, []).append(session)
        native = None
        if device.type == "roku":
            native = roku.recognize(key, data["method"], data["path"])
            volume = roku.volume_adjustment(data["method"], data["path"])
        return _Route(Policy(group, volume), native=native, owner=self._roku.get(endpoint),
                      session=self._http[endpoint],
                      target=data["path"].encode("utf-8", "surrogatepass"))

    def button_target(self, command):
        route = self._routes.get(id(command))
        if route and route.owner and route.native in roku.BUTTONS:
            return route.owner

    def policy(self, operation):
        if not operation.command.configured:
            return Policy()  # Selective cancellation can inspect a blank toggle branch.
        return self._routes[id(operation.command)].policy

    def ready(self, operation):
        route = self._routes[id(operation.command)]
        if route.owner and not route.owner.ready(route.native):
            return False
        group = route.policy.group
        receiver = self._receivers.get(group)
        if receiver and receiver.fenced:
            return False
        return not any(s.recovery_required for s in self._groups.get(group, ()))

    async def execute(self, operation):
        if self._closed:
            raise RuntimeError("Router closed")
        command = operation.command
        route = self._routes[id(command)]
        if operation.promotion:
            if not self.button_target(command):
                raise ValueError("Unsupported promotion")
            return await route.owner.button_down(route.native, operation.ticket)
        if route.lg:
            receipt = lg_webos.Transmission()
            try:
                await route.lg.execute(command.data, receipt)
            except (Exception, asyncio.CancelledError) as error:
                return _interrupted(error, receipt.outcome == "uncertain")
            return Result(Outcome.ACCEPTED)
        if route.receiver:
            try:
                await route.receiver.send(route.native, int(operation.admitted_at * 1e9))
            except (Exception, asyncio.CancelledError) as error:
                attempt = route.receiver.command
                write = attempt.write if attempt else None
                # Service can fail after TCP has recorded a complete write.
                if write is not None and write.outcome == "complete":
                    return Result(Outcome.ACCEPTED)
                return _interrupted(error, write is not None and write.accepted > 0)
        elif route.owner:
            return await route.owner.execute(command.data["method"], route.target, route.native,
                                             int(operation.admitted_at * 1e9))
        elif route.session:
            return await self._request(route.session, command.data["method"], route.target)
        elif route.destination:
            wake_on_lan.send(command.data["mac"], route.destination)
        else:
            raise NotImplementedError(f"No runtime adapter for {command.device.type}")
        return Result(Outcome.ACCEPTED)

    @staticmethod
    async def _request(session, method, target):
        previous = session.last
        try:
            # Idle expiry can win the turn between selection and task entry.
            if session.recovery_required:
                await session.aclose()
            response = await session.request(method, target, discard=True)
        except (Exception, asyncio.CancelledError) as error:
            attempt = session.last
            if attempt is previous:
                return _interrupted(error, False)
            if attempt.outcome == "complete":
                # Cancellation or overdue retirement after a complete response.
                return _response(attempt.status)
            return _interrupted(error, attempt.possible_send)
        return _response(response.status)

    async def cleanup(self, operation, result):
        route = self._routes[id(operation.command)]
        if route.receiver:
            route.receiver.finish()
        if route.session and route.session.recovery_required:
            raise http.RetirementError("HTTP owner remains fenced")

    def cancel_holds(self):
        """Signal all established holds, including those in other rooms."""
        for owner in self._roku.values():
            if owner:
                owner.cancel_holds()

    async def close(self):
        """After dispatcher.close(), retire all owners even if one fails."""
        self._closed = True
        results = await asyncio.gather(
            *(owner.close() for owner in self._lg.values()),
            *(r.close() for r in self._receivers.values()),
            *(owner.close() for owner in self._roku.values() if owner),
            *(s.aclose() for ep, s in self._http.items() if ep not in self._roku),
            return_exceptions=True)
        errors = [r for r in results if isinstance(r, BaseException)]
        if errors:
            raise BaseExceptionGroup("Router shutdown", errors)
