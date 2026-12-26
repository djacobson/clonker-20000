# The Clonker 20000
# clonker/config_json.py
# Clonker Designed by David Jacobson

"""Clonker 10000 v5 wire format, independent of storage and adapter support.

Return fresh, mutable editor data in canonical field order. Only JSON
input/output is byte bounded. Recipe import can compact a parsed document.
"""

import json
import math
import re

CONFIG_VERSION = 5
MAX_CONFIG_BYTES = 256 * 1024
ROOM_IDS = ("room-1", "room-2", "room-3")
DEVICE_IDS = ("device-1", "device-2", "device-3")
ACTION_IDS = (
    "volume-up", "volume-down", "mute-toggle",
    "nav-up", "nav-down", "nav-left", "nav-right",
    "select", "back", "home", "play-pause",
    "skip-back", "skip-forward", "power-toggle",
)
TOGGLES = ("power-toggle", "mute-toggle")

# Disabled Apple TV and Fire TV entries have no v5 command schema.
HTTP_KINDS = ("http", "wake-on-lan")
DEVICE_KINDS = {
    "generic-http": HTTP_KINDS,
    "denon": HTTP_KINDS,
    "roku": HTTP_KINDS,
    "lg-webos": ("ssap", "pointer", "wake-on-lan"),
}
COMMAND_VALUE = {
    "http": "path", "ssap": "uri", "pointer": "button", "wake-on-lan": "mac",
}


def _fields(obj, expected, where):
    if not isinstance(obj, dict) or obj.keys() != set(expected):
        raise ValueError(f"Invalid fields at {where}")


def _text(value, limit, where):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"Invalid text at {where}")
    return value


def _name(value, limit, where):
    name = _text(value, limit, where).strip()
    if not name:
        raise ValueError(f"Blank name at {where}")
    return name


def _endpoint(value, where, *, broadcast=False):
    if not broadcast and value == "":
        return value
    if not isinstance(value, str):
        raise ValueError(f"Invalid endpoint at {where}")
    host, sep, port = value.partition(":")
    if sep and (broadcast or not re.fullmatch("[0-9]+", port)
                or not 1 <= int(port) <= 65535):
        raise ValueError(f"Invalid port at {where}")
    parts = host.split(".")
    if len(parts) != 4 or any(not re.fullmatch("[0-9]{1,3}", part)
                              or int(part) > 255 for part in parts):
        raise ValueError(f"Invalid IPv4 at {where}")
    return value


def _device(data, where):
    kind = data.get("type") if isinstance(data, dict) else None
    if not isinstance(kind, str) or kind not in DEVICE_KINDS:
        raise ValueError(f"Invalid device type at {where}")
    fields = ("type", "endpoint")
    if kind == "lg-webos":
        fields += ("client_key",)
    _fields(data, fields, where)
    device = dict(type=kind, endpoint=_endpoint(data["endpoint"], where))
    if kind == "lg-webos":
        device["client_key"] = _text(data["client_key"], 512, where)
    return device


def _payload(value):
    if isinstance(value, dict) and all(isinstance(k, str) for k in value):
        return {k: _payload(value[k]) for k in sorted(value)}
    if isinstance(value, list):
        return [_payload(v) for v in value]
    if value is None or type(value) in (str, bool, int):
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise ValueError("Invalid SSAP payload value")


def _command(data, device, where, *, fundamental=None):
    kind = data.get("kind") if isinstance(data, dict) else None
    if kind not in DEVICE_KINDS[device["type"]]:
        raise ValueError(f"Incompatible command at {where}")

    if kind == "http":
        _fields(data, ("kind", "method", "path"), where)
        path = _text(data["path"], 512, where)
        if data["method"] not in ("GET", "POST") or (path and not path.startswith("/")):
            raise ValueError(f"Invalid HTTP command at {where}")
        command = dict(kind=kind, method=data["method"], path=path)

    elif kind == "ssap":
        fields = ("kind", "uri", "payload") if "payload" in data else ("kind", "uri")
        _fields(data, fields, where)
        uri = _text(data["uri"], 512, where)
        if uri and not re.fullmatch(r"ssap://\S+", uri):
            raise ValueError(f"Invalid SSAP URI at {where}")
        command = dict(kind=kind, uri=uri)
        if "payload" in data:
            if not uri or not isinstance(data["payload"], dict):
                raise ValueError(f"Invalid SSAP payload at {where}")
            command["payload"] = _payload(data["payload"])

    elif kind == "pointer":
        _fields(data, ("kind", "button"), where)
        button = _text(data["button"], 64, where)
        if not re.fullmatch("[A-Z0-9_-]*", button):
            raise ValueError(f"Invalid pointer button at {where}")
        command = dict(kind=kind, button=button)

    else:  # Wake-on-LAN carries its own destination.
        _fields(data, ("kind", "mac", "broadcast", "port"), where)
        if fundamental not in (None, "power-toggle"):
            raise ValueError(f"Wake-on-LAN requires power-toggle at {where}")
        mac = _text(data["mac"], 17, where)
        if mac and not re.fullmatch("([a-fA-F0-9]{2}:){5}[a-fA-F0-9]{2}", mac):
            raise ValueError(f"Invalid MAC at {where}")
        port = data["port"]
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError(f"Invalid Wake-on-LAN port at {where}")
        address = _endpoint(data["broadcast"], where, broadcast=True)
        command = dict(kind=kind, mac=mac.upper(), broadcast=address, port=port)

    if fundamental is None and not command[COMMAND_VALUE[kind]]:
        raise ValueError(f"Blank recipe command at {where}")
    return command


def _assignment(data, devices, where, action_id=None):
    commands = ("on_command", "off_command") if action_id in TOGGLES else ("command",)
    fields = ("target", *commands)
    if action_id is None:
        fields += ("wait_after_ms",)
    _fields(data, fields, where)
    target = data["target"]
    if target not in DEVICE_IDS:
        raise ValueError(f"Invalid target at {where}")
    result = {"target": target}
    for key in commands:
        result[key] = _command(data[key], devices[target], f"{where}.{key}",
                               fundamental=action_id)
    return result


def _custom_actions(items, devices, room_id):
    if not isinstance(items, list) or len(items) > 16:
        raise ValueError(f"Invalid Custom Actions in {room_id}")
    seen = set()
    actions = []
    for index, item in enumerate(items):
        where = f"{room_id}.custom_actions[{index}]"
        _fields(item, ("id", "name", "steps"), where)
        key = _text(item["id"], 40, where)
        if (not re.fullmatch("[a-z0-9-]+", key) or key.startswith("-")
                or key.endswith("-") or key in seen):
            raise ValueError(f"Invalid or duplicate ID at {where}")
        seen.add(key)
        name = _name(item["name"], 60, where)
        steps = item["steps"]
        if not isinstance(steps, list) or not 1 <= len(steps) <= 16:
            raise ValueError(f"Invalid steps at {where}")

        normalized = []
        for i, step in enumerate(steps):
            location = f"{where}.steps[{i}]"
            result = _assignment(step, devices, location)
            wait = step["wait_after_ms"]
            if type(wait) is not int or not 0 <= wait <= 60000:
                raise ValueError(f"Invalid wait at {location}")
            result["wait_after_ms"] = wait
            normalized.append(result)
        if normalized[-1]["wait_after_ms"]:
            raise ValueError(f"Final wait must be zero at {where}")
        actions.append(dict(id=key, name=name, steps=normalized))
    return actions


def validate_config(data):
    """Normalize a parsed v5 document without modifying the caller's data."""
    _fields(data, ("version", "rooms"), "root")
    if type(data["version"]) is not int or data["version"] != CONFIG_VERSION:
        raise ValueError("Unsupported configuration version")
    source = data["rooms"]
    if not isinstance(source, dict) or not source or source.keys() - set(ROOM_IDS):
        raise ValueError("Invalid rooms")

    rooms = {}
    for key in ROOM_IDS:
        if key not in source:
            continue
        room = source[key]
        _fields(room, ("name", "devices", "actions", "custom_actions"), key)
        name = _name(room["name"], 40, key)
        _fields(room["devices"], DEVICE_IDS, f"{key}.devices")
        devices = {d: _device(room["devices"][d], f"{key}.{d}") for d in DEVICE_IDS}
        _fields(room["actions"], ACTION_IDS, f"{key}.actions")
        actions = {
            a: _assignment(room["actions"][a], devices, f"{key}.{a}", a)
            for a in ACTION_IDS
        }
        custom = _custom_actions(room["custom_actions"], devices, key)
        rooms[key] = dict(name=name, devices=devices, actions=actions, custom_actions=custom)
    return dict(version=CONFIG_VERSION, rooms=rooms)


def _bounded(contents):
    if len(contents) > MAX_CONFIG_BYTES:
        raise ValueError("Configuration exceeds byte limit")
    return contents


def from_json(contents):
    """Decode bounded UTF-8 bytes or text and validate the persisted schema."""
    if isinstance(contents, str):
        contents = contents.encode("utf-8")
    if not isinstance(contents, bytes):
        raise ValueError("Expected JSON text or bytes")
    try:
        return validate_config(json.loads(_bounded(contents).decode("utf-8")))
    except RecursionError as exc:
        raise ValueError("Configuration nested too deeply") from exc


def to_json(data):
    """Validate and serialize in canonical v5 order."""
    text = json.dumps(validate_config(data), separators=(",", ":"))
    _bounded(text.encode("utf-8"))
    return text


def revision(data):
    """Historical FNV-1a editor revision over canonical UTF-8 JSON."""
    value = 2166136261
    for byte in to_json(data).encode("utf-8"):
        value = ((value ^ byte) * 16777619) & 0xFFFFFFFF
    return f"{value:08x}"
