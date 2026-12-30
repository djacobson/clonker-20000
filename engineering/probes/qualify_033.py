"""Offline v5 qualification with sanitized Clonker 10000 starter recipes."""

import json
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from tempfile import TemporaryDirectory

from engineering.probes.catalog_capture import capture
from clonker import config_json as wire, device_config as runtime

FIXTURES = Path(__file__).with_name("fixtures")
LG = FIXTURES / "david-lg-webos-starter.json"
MIXED = FIXTURES / "david-roku-denon-starter.json"


def recipe(path=LG):
    return json.loads(path.read_text(encoding="utf-8"))


class Schema(unittest.TestCase):
    def test_published_recipes(self):
        for path, revision in ((LG, "b84d9322"), (MIXED, "a2354e43")):
            with self.subTest(path=path):
                data = recipe(path)
                self.assertEqual(runtime.load(path), runtime.prepare(data))
                compact = wire.to_json(data)
                self.assertEqual(wire.from_json(compact), data)
                self.assertEqual(wire.revision(data), revision)
                self.assertEqual(wire.to_json(json.loads(compact)), compact)

    def test_json_byte_boundary(self):
        self.assertEqual(wire.MAX_CONFIG_BYTES, 262144)
        data = recipe()
        payload = {"large": ""}
        data["rooms"]["room-1"]["actions"]["volume-up"]["command"]["payload"] = payload
        payload["large"] = "x" * (wire.MAX_CONFIG_BYTES - len(wire.to_json(data).encode()))
        text = wire.to_json(data)
        self.assertEqual(len(text.encode()), wire.MAX_CONFIG_BYTES)
        self.assertEqual(wire.from_json(text.encode()), data)
        self.assertEqual(wire.from_json(text), data)
        self.assertRaises(ValueError, wire.from_json, text.encode() + b" ")
        self.assertRaises(ValueError, wire.from_json, text.replace("x", "é", 1))
        self.assertRaises(ValueError, wire.from_json, b"\xff")
        payload["large"] += "x"
        self.assertRaises(ValueError, wire.to_json, data)

    def test_normalization(self):
        data = recipe()
        room = data["rooms"].pop("room-1")
        data["rooms"]["room-1"] = room
        room["name"] = " Den "
        room["custom_actions"][0]["name"] = " Picture "
        room["actions"]["power-toggle"]["on_command"]["mac"] = "02:ab:cd:00:00:00"
        result = wire.validate_config(data)
        self.assertEqual(list(result["rooms"]), ["room-1", "room-2"])
        den = result["rooms"]["room-1"]
        self.assertEqual(den["name"], "Den")
        self.assertEqual(den["custom_actions"][0]["name"], "Picture")
        self.assertEqual(den["actions"]["power-toggle"]["on_command"]["mac"],
                         "02:AB:CD:00:00:00")
        self.assertEqual(room["name"], " Den ")

    def test_invalid_fields_and_values(self):
        data = recipe()
        room = data["rooms"]["room-1"]
        device = room["devices"]["device-1"]
        actions = room["actions"]
        wake = actions["power-toggle"]["on_command"]
        custom = room["custom_actions"][0]
        steps = custom["steps"]
        for obj, key, values in (
            (data, "version", [4, 5.0, True]),
            (data, "rooms", [{}, {"room-4": room}]),
            (room, "name", [" ", "x" * 41]),
            (room, "custom_actions", [[custom, custom]]),
            (device, "client_key", [None, "x" * 513]),
            (device, "endpoint", ["a", "256.0.0.1", "1.2.3.4:0", "1.2.3.4:65536"]),
            (room["devices"]["device-2"], "type", ["apple-tv", "fire-tv", "unknown"]),
            (actions["nav-up"], "target", ["device-4", "device-2"]),
            (actions["nav-up"], "command", [wake, {"kind": "unknown"}]),
            (actions["nav-up"]["command"], "button", ["up", "UP ", "X" * 65]),
            (steps[0]["command"], "uri", ["", "ssap://", "ssap://a b", "/audio"]),
            (steps[0]["command"], "payload", [[], {1: True}, {"x": float("nan")}]),
            (wake, "port", [True, 0, 65536]),
            (wake, "mac", ["aa:bb", "02:00:00:00:00:GG"]),
            (wake, "broadcast", ["", "1.2.3.4:9"]),
            (custom, "id", ["", "-a", "a-", "A", "x" * 41]),
            (custom, "steps", [[], steps * 3]),
            (steps[0], "wait_after_ms", [-1, True, 60001]),
            (steps[-1], "wait_after_ms", [1]),
            (steps[-1]["command"], "button", [""]),
        ):
            original = obj[key]
            for value in values:
                with self.subTest(key=key, value=value):
                    obj[key] = value
                    self.assertRaises(ValueError, wire.validate_config, data)
            obj[key] = original

    def test_exact_keys(self):
        data = recipe()
        self.assertRaises(ValueError, wire.validate_config, dict(data, revision="abc"))
        room = data["rooms"]["room-1"]
        del room["actions"]["home"]
        self.assertRaises(ValueError, wire.validate_config, data)

    def test_limits_and_independent_toggle_methods(self):
        data = recipe(MIXED)
        room = data["rooms"]["room-1"]
        toggle = room["actions"]["power-toggle"]
        toggle["off_command"]["method"] = "GET"
        steps = room["custom_actions"][0]["steps"]
        steps[0]["wait_after_ms"] = 60000
        room["devices"]["device-1"]["client_key"] = "x" * 512
        den = runtime.prepare(data).rooms["room-1"]
        power = den.actions["power-toggle"]
        self.assertEqual(power.on_command.data["method"], "POST")
        self.assertEqual(power.off_command.data["method"], "GET")
        self.assertEqual(den.custom_actions[0].steps[0].wait_after_ms, 60000)
        self.assertNotIn("x" * 512, repr(den))

    def test_http(self):
        data = recipe(MIXED)
        command = data["rooms"]["room-1"]["actions"]["nav-up"]["command"]
        for method, path in (("PUT", "/"), ("GET", "relative"), ("POST", "/" * 513)):
            command.update(method=method, path=path)
            self.assertRaises(ValueError, wire.validate_config, data)


class Snapshot(unittest.TestCase):
    def test_selection_and_shared_targets(self):
        config = runtime.prepare(recipe(MIXED))
        room = config.rooms["room-1"]
        self.assertEqual(room.name, "Den")
        movie, music = room.custom_actions[:2]
        self.assertEqual((movie.name, music.name), ("Movie", "Music"))
        self.assertTrue(movie.configured)
        home, quick = movie.steps
        self.assertEqual((home.wait_after_ms, quick.wait_after_ms), (3000, 0))
        self.assertIs(home.device, room.actions["nav-up"].device)
        self.assertIs(quick.device, room.devices["device-2"])
        self.assertIs(quick.device, room.actions["volume-up"].device)
        self.assertEqual(quick.data["path"], "/goform/formiPhoneAppDirect.xml?MSQUICK1")
        self.assertFalse(any(a.configured for a in config.rooms["room-3"].actions.values()))
        self.assertNotIn("room-3", runtime.prepare(recipe()).rooms)

    def test_missing_endpoint_and_blank_command(self):
        data = recipe(MIXED)
        room = data["rooms"]["room-1"]
        room["devices"]["device-2"]["endpoint"] = ""
        room["actions"]["nav-up"]["command"]["path"] = ""
        room["actions"]["power-toggle"]["on_command"]["path"] = ""
        den = runtime.prepare(data).rooms["room-1"]
        self.assertFalse(den.actions["nav-up"].configured)
        self.assertFalse(den.actions["volume-up"].configured)
        self.assertTrue(den.actions["power-toggle"].configured)
        movie = den.custom_actions[0]
        self.assertFalse(movie.configured)
        self.assertEqual([s.configured for s in movie.steps], [True, False])

    def test_wake_without_endpoint(self):
        data = recipe()
        room = data["rooms"]["room-1"]
        room["devices"]["device-1"]["endpoint"] = ""
        wake = room["actions"]["power-toggle"]["on_command"]
        room["custom_actions"][0]["steps"] = [
            dict(target="device-1", command=wake, wait_after_ms=0)
        ]
        den = runtime.prepare(data).rooms["room-1"]
        power = den.actions["power-toggle"]
        self.assertTrue(power.configured)
        self.assertTrue(power.on_command.configured)
        self.assertFalse(power.off_command.configured)
        self.assertTrue(den.custom_actions[0].configured)
        wake["mac"] = ""
        self.assertRaises(ValueError, runtime.prepare, data)
        room["custom_actions"] = []
        self.assertFalse(runtime.prepare(data).rooms["room-1"].actions["power-toggle"].configured)

    def test_nested_payload_and_snapshot_ownership(self):
        data = recipe()
        room = data["rooms"]["room-1"]
        command = room["actions"]["volume-up"]["command"]
        command["payload"] = {"items": [{"z": 1, "a": True}]}
        original = wire.revision(data)
        command["payload"]["items"][0] = {"a": True, "z": 1}
        self.assertEqual(wire.revision(data), original)
        config = runtime.prepare(data)
        accepted = config.rooms["room-1"].actions["volume-up"]
        items = accepted.data["payload"]["items"]
        with self.assertRaises(TypeError):
            items[0]["z"] = 2
        with self.assertRaises(TypeError):
            items[0] = {}
        with self.assertRaises(TypeError):
            config.rooms["room-1"] = None
        with self.assertRaises(FrozenInstanceError):
            accepted.device.endpoint = ""
        command["payload"]["items"][0]["z"] = 3
        room["devices"]["device-1"]["endpoint"] = ""
        replacement = runtime.prepare(data).rooms["room-1"].actions["volume-up"]
        self.assertIsNot(accepted.device, replacement.device)
        self.assertFalse(replacement.configured)
        self.assertTrue(accepted.configured)
        self.assertEqual(items[0]["z"], 1)
        self.assertNotEqual(wire.revision(data), original)


class Startup(unittest.TestCase):
    def test_candidate_validation_and_precedence(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            backup = path.with_suffix(".json.bak")
            older = path.with_suffix(".json.bak.old")
            older.write_bytes(LG.read_bytes())
            backup.write_text(wire.to_json(recipe(MIXED)))
            at_limit = LG.read_bytes().ljust(wire.MAX_CONFIG_BYTES)
            path.write_bytes(at_limit)
            self.assertNotIn("room-3", runtime.load(path).rooms)
            with capture("storage"):
                for bad in (b"{", b"{}", b"\xff", at_limit + b" "):
                    path.write_bytes(bad)
                    self.assertIn("room-3", runtime.load(path).rooms)
                    self.assertEqual(path.read_bytes(), bad)
                path.unlink()
                backup.write_text('{"version":4,"rooms":{}}')
                self.assertNotIn("room-3", runtime.load(path).rooms)
                self.assertFalse(path.exists())
                self.assertEqual(older.read_bytes(), LG.read_bytes())
                older.unlink()
                self.assertRaises(RuntimeError, runtime.load, path)
