# The Clonker 20000
# clonker/device_router.py
# Clonker Designed by David Jacobson

"""Execute prepared commands for one snapshot and one Dispatcher.

Construct on the running loop, bind wake to Dispatcher.wake before admission
and close after draining the dispatcher. Only the dispatcher orders work.
Each HTTP endpoint and each receiver has one owner across all rooms.
Main enables saved LG destinations. Standalone probes can restrict them to loopback.
"""

import asyncio
from dataclasses import dataclass
from itertools import count

from clonker.actions import Outcome, Policy, Result
from clonker.device_config import Toggle
from clonker.devices import denon, lg_webos, roku
from clonker.devices.denon_async import Receiver
from clonker.net import evidence, http, wake_on_lan
from clonker.system import diagnostic_catalog as events
from clonker.system.diagnostics import emit, incident

_owners = count(1)


@dataclass(frozen=True, slots=True)
class _Route:
    policy: Policy
    lg: lg_webos.Commands | None = None
    disabled: str | None = None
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


def _lg_owners(config, loopback):
    """Fail closed by host before constructing any command owners."""
    devices = {}
    blocked = {}
    for room in config.rooms.values():
        for device in room.devices.values():
            if device.type != "lg-webos" or not device.endpoint:
                continue
            # Normalize only to detect collisions. Never dial a repaired address.
            host = _host(device.endpoint.partition(":")[0])
            if loopback and host not in ("127.0.0.1", "127.0.0.2"):
                raise ValueError("LG control restricted to loopback")
            try:
                endpoint = lg_webos.destination(device.endpoint)
                lg_webos.valid_key(device.client_key)
            except ValueError:
                blocked[host] = "Invalid LG endpoint"
                continue
            except lg_webos.RegistrationError:
                blocked[host] = "Invalid LG credential"
                continue
            previous, alias = devices.setdefault(host, (endpoint, device))
            if previous != endpoint or alias.client_key != device.client_key:
                if loopback:
                    raise ValueError("Conflicting LG destinations")
                blocked[host] = "Conflicting LG aliases"
    return {endpoint: lg_webos.Commands(device)
            for host, (endpoint, device) in devices.items() if host not in blocked}, blocked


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
                 roku_adaptive=False, roku_discrete=False, lg_loopback=False, lg_control=False):
        self._config = config  # Keep command identities alive for the route table.
        self._closed = False
        self._lg, self._blocked = {}, {}
        if lg_control or lg_loopback:
            self._lg, self._blocked = _lg_owners(config, lg_loopback)
        self._owner_ids = {owner: next(_owners) for owner in self._lg.values()}
        self._pairing = None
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

    def statistics(self, component):
        if component == "lg":
            return tuple(dict(owner=self._owner_ids[o], **o.statistics()) for o in self._lg.values())
        owners = {"denon": self._receivers, "http": self._http, "roku": self._roku}
        return tuple(o.statistics() for o in owners[component].values() if o)

    def begin_pairing(self, dispatcher, endpoint):
        host, _ = lg_webos.destination(endpoint)
        if self._closed or self._pairing is not None:
            raise RuntimeError("Router unavailable")

        def matches(command):
            device = command.device
            return (device.type == "lg-webos" and device.endpoint
                    and _host(device.endpoint.partition(":")[0]) == host)

        tasks = dispatcher.exclude(matches)
        self._pairing = host
        return tasks

    async def retire_target(self, tasks):
        await asyncio.gather(*tasks, return_exceptions=True)
        for endpoint, owner in self._lg.items():
            if endpoint[0] == self._pairing:
                await self._close_lg(owner)

    def end_pairing(self, dispatcher):
        dispatcher.release_exclusion()
        self._pairing = None

    def _retired(self):
        if self.wake is not None and not self._closed:
            self.wake()

    def _prepare(self, command, key, aliases, port, pacing, mode):
        device, data = command.device, command.data
        if data["kind"] == "wake-on-lan":
            destination = _host(data["broadcast"]), data["port"]
            return _Route(Policy(("wol", data["mac"])), destination=destination)
        if device.type == "lg-webos" and (self._lg or self._blocked):
            host = _host(device.endpoint.partition(":")[0])
            if host in self._blocked:
                return _Route(Policy(("lg", host)), disabled=self._blocked[host])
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

    def observe_volume(self, command, admitted):
        route = self._routes.get(id(command))
        if route and route.receiver and route.native in ("MVUP", "MVDOWN"):
            route.receiver.observe(route.native, admitted)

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
        invocation = getattr(operation.ticket, "invocation", None)
        step = operation.step if operation.step is not None else 0
        emit(events.ROUTE, invocation, step)
        token = evidence.bind(invocation, step)
        try:
            return await self._execute(operation, invocation, step)
        finally:
            evidence.reset(token)

    async def _execute(self, operation, invocation, step):
        if self._closed:
            raise RuntimeError("Router closed")
        command = operation.command
        route = self._routes[id(command)]
        if operation.promotion:
            if not self.button_target(command):
                raise ValueError("Unsupported promotion")
            return await route.owner.button_down(route.native, operation.ticket)
        if route.lg or route.disabled:
            return await self._execute_lg(operation, route)
        if route.receiver:
            try:
                await route.receiver.send(route.native, int(operation.admitted_at * 1e9))
            except (Exception, asyncio.CancelledError) as error:
                attempt = route.receiver.command
                write = attempt.write if attempt else None
                # Service can fail after TCP has recorded a complete write.
                if write is not None and write.outcome == "complete":
                    emit(events.RECOVERED_WRITE, invocation, step, type(error).__name__)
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

    async def _execute_lg(self, operation, route):
        receipt = lg_webos.Transmission()
        cause = None
        try:
            if route.disabled:
                receipt.stage = "configuration"
                cause = route.disabled
                result = Result(Outcome.FAILED, ValueError(route.disabled))
            else:
                await route.lg.execute(operation.command.data, receipt)
                result = Result(Outcome.ACCEPTED)
        except (Exception, asyncio.CancelledError) as error:
            # Never retain an arbitrary exception or its traceback in dispatcher feedback.
            cause = type(error).__name__
            safe = (asyncio.CancelledError() if isinstance(error, asyncio.CancelledError)
                    else lg_webos.SessionError(type(error).__name__))
            result = _interrupted(safe, receipt.outcome == "uncertain")
        invocation = getattr(operation.ticket, "invocation", None)
        owner = self._owner_ids.get(route.lg)
        emit(events.LG_RECEIPT if result.outcome is Outcome.ACCEPTED else events.LG_FAULT,
             invocation, operation.step or 0, owner, receipt.stage, receipt.generation,
             receipt.request_id, receipt.outcome, cause)
        if route.lg and cause:
            self._cleanup_snapshot(route.lg, invocation)
        return result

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

    def _cleanup_snapshot(self, owner, invocation):
        for role, state in owner.adapter.cleanup.items():
            emit(events.LG_CLEANUP, invocation, self._owner_ids[owner], role, state.value)

    async def _close_lg(self, owner):
        try:
            await owner.close()
        except BaseException:
            incident(events.LG_RETIRE_FAILED, self._owner_ids[owner], len(owner.adapter.unresolved))
            raise
        finally:
            self._cleanup_snapshot(owner, None)

    async def close(self):
        """After dispatcher.close(), retire all owners even if one fails."""
        self._closed = True
        results = await asyncio.gather(
            *(self._close_lg(owner) for owner in self._lg.values()),
            *(r.close() for r in self._receivers.values()),
            *(owner.close() for owner in self._roku.values() if owner),
            *(s.aclose() for ep, s in self._http.items() if ep not in self._roku),
            return_exceptions=True)
        errors = [r for r in results if isinstance(r, BaseException)]
        if errors:
            raise BaseExceptionGroup("Router shutdown", errors)
