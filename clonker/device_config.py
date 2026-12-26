# The Clonker 20000
# clonker/device_config.py
# Clonker Designed by David Jacobson

"""Prepare independent immutable v5 snapshots for startup and dispatch.

Targets belong to this snapshot. Accepted work can retain a command and
its device through room or configuration changes. Configured means static
data is present, independent of authentication, reachability or routing.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from clonker import config_json
from clonker.system.storage import read_validated


@dataclass(frozen=True, slots=True)
class Device:
    id: str
    type: str
    endpoint: str
    client_key: str | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class Command:
    device: Device
    data: Mapping[str, object]
    configured: bool
    wait_after_ms: int = 0


@dataclass(frozen=True, slots=True)
class Toggle:
    on_command: Command
    off_command: Command

    @property
    def configured(self):
        return self.on_command.configured or self.off_command.configured


@dataclass(frozen=True, slots=True)
class CustomAction:
    id: str
    name: str
    steps: tuple[Command, ...]
    configured: bool


@dataclass(frozen=True, slots=True)
class Room:
    name: str
    devices: Mapping[str, Device]
    actions: Mapping[str, Command | Toggle]
    custom_actions: tuple[CustomAction, ...]


@dataclass(frozen=True, slots=True)
class Config:
    rooms: Mapping[str, Room]


def _freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    return value


def _room(room):
    devices = {key: Device(key, **data) for key, data in room["devices"].items()}

    def command(item, key="command"):
        device = devices[item["target"]]
        data = item[key]
        kind = data["kind"]
        present = bool(data[config_json.COMMAND_VALUE[kind]])
        configured = present and (kind == "wake-on-lan" or bool(device.endpoint))
        return Command(device, _freeze(data), configured, item.get("wait_after_ms", 0))

    actions = {}
    for key, item in room["actions"].items():
        if key in config_json.TOGGLES:
            actions[key] = Toggle(command(item, "on_command"), command(item, "off_command"))
        else:
            actions[key] = command(item)

    custom = []
    for item in room["custom_actions"]:
        steps = tuple(command(step) for step in item["steps"])
        configured = all(step.configured for step in steps)
        custom.append(CustomAction(item["id"], item["name"], steps, configured))

    return Room(room["name"], MappingProxyType(devices), MappingProxyType(actions),
                tuple(custom))


def _prepare(normalized):
    rooms = {key: _room(room) for key, room in normalized["rooms"].items()}
    return Config(MappingProxyType(rooms))


def prepare(data):
    """Validate a parsed document and detach all runtime data from it."""
    return _prepare(config_json.validate_config(data))


def load(path):
    """Read and prepare a bounded primary or backup without activating it."""
    return read_validated(path, config_json.MAX_CONFIG_BYTES,
                          lambda raw: _prepare(config_json.from_json(raw)))
