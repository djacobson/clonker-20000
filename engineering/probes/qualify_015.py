"""Exercise the owner probe only against ephemeral loopback listeners."""
import contextlib
import io
import socket
import subprocess
import sys
import threading
import time
import unittest
from unittest.mock import patch

from engineering.probes import denon_015 as probe

A, B = "127.0.0.1", "127.0.0.2"


class PeerFixture(unittest.TestCase):
    def setUp(self):
        self.output = io.StringIO()
        self.enterContext(contextlib.redirect_stdout(self.output))
        self.commands = []
        self.approvals = []
        self.prompts = []

    def trial(self, *args):
        t = probe.Trial(probe.options([A, "--window", ".12", "--idle", ".1", *args]))
        return t

    def peer(self, address, scripts):
        server = socket.create_server((address, 0))
        self.addCleanup(server.close)
        server.settimeout(3)
        errors = []

        def serve():
            try:
                for script in scripts:
                    with server.accept()[0] as sock:
                        sock.settimeout(3)
                        with sock.makefile("rb") as stream:
                            for parts in script:
                                data = stream.read(1)
                                while data and not data.endswith(b"\r"):
                                    more = stream.read(1)
                                    if not more:
                                        break
                                    data += more
                                self.commands.append((address, data))
                                for part in parts:
                                    sock.sendall(part)
                                    time.sleep(.005)
                            self.assertEqual(stream.read(1), b"", "unexpected extra command")
            except Exception as exc:
                errors.append(exc)

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()

        def check():
            thread.join(4)
            self.assertFalse(thread.is_alive())
            if errors:
                raise errors[0]

        self.addCleanup(check)
        return server.getsockname()[1]

    def drive(self, t, scripts, second=None, decline=None):
        ports = {A: self.peer(A, scripts)}
        if second:
            ports[B] = self.peer(B, second)
        original = t.select
        t.select = lambda address: original(address, ports[str(address)])
        def confirm(prompt, token):
            self.prompts.append(prompt)
            self.approvals.append(token)
            if token == decline:
                raise probe.Uncertain("declined")
        t.confirm = confirm
        try:
            t.run()
        finally:
            self.assertIsNone(t.s.endpoint)
            self.assertIsNone(t.d.pending)


class Qualification(PeerFixture):
    def test_formats(self):
        for line, value in [(b"MV05", 5), (b"MV005", .5), (b"MV455", 45.5),
                            (b"MV80", 80), (b"MV98", 98), (b"MV99", None),
                            (b"MV451", None), (b"MVMAX 80", None), (b"Z2MV45", None)]:
            self.assertEqual(probe.volume(line), value)

    def test_read_only_reuse(self):
        t = self.trial()
        self.drive(t, [[(b"MUON\rMVMAX 80\rMV4", b"55\r"), (b"MV45\r",), (b"MV45\r",)]])
        self.assertEqual(self.commands, [(A, b"MV?\r")] * 3)
        self.assertEqual(len(t.connections), 1)
        self.assertEqual(t.a.volume_display, "both")
        self.assertIn("rx b'MV455' −34.5 dB (45.5 absolute)\n", self.output.getvalue())
        with self.assertRaises(RuntimeError):
            t.send("MVUP")

    def test_volume_display(self):
        for mode, start, low in [
            ("relative", "−34.5 dB", "−35.0 dB"),
            ("absolute", "45.5", "45.0"),
            ("both", "−34.5 dB (45.5 absolute)", "−35.0 dB (45.0 absolute)"),
        ]:
            with self.subTest(mode=mode):
                t = self.trial("--stage", "pair", "--volume-display", mode)
                self.drive(t, [[(b"MV455\r",), (), (b"MV45\r",), (), (b"MV455\r",)]])
                self.assertIn(f"rx b'MV455' {start}\n", self.output.getvalue())
                self.assertIn(f"baseline {start}\n", self.output.getvalue())
                self.assertEqual(self.prompts[-3:], [
                    f"Panel {start} verified, approve 1 x MVDOWN? Expected {low}",
                    f"Panel {low} verified, approve 1 x MVUP? Expected {start}",
                    f"Panel restored to {start}?",
                ])

    def test_guard_display(self):
        for mode, limits in [
            ("relative", "−75.0 dB to −20.0 dB"),
            ("absolute", "5.0 to 60.0"),
            ("both", "−75.0 dB (5.0 absolute) to −20.0 dB (60.0 absolute)"),
        ]:
            with self.subTest(mode=mode):
                t = self.trial("--stage", "pair", "--volume-display", mode)
                with patch.object(t, "query", return_value=60.5), self.assertRaises(
                        probe.Uncertain) as error:
                    t.steps()
                self.assertIn(f"outside probe guard ({limits})", str(error.exception))

    def test_switch(self):
        t = self.trial("--stage", "switch", "--second", B)
        script = [(b"MV46\r",)]
        self.drive(t, [script, script], [script])
        self.assertEqual(self.commands, [(addr, b"MV?\r") for addr in (A, B, A)])
        self.assertEqual(len(t.connections), 3)

    def test_missing(self):
        with self.assertRaisesRegex(probe.Uncertain, "no numeric"):
            self.drive(self.trial(), [[(b"MVMAX 75\rMUOFF\r",)]])

    def test_ambiguous_baseline(self):
        with self.assertRaisesRegex(probe.Uncertain, "multiple"):
            self.drive(self.trial("--stage", "pair"), [[(b"MV45\rMV46\r",)]])

    def test_no_compensation(self):
        with self.assertRaisesRegex(probe.Uncertain, "unexpected"):
            self.drive(self.trial("--stage", "pair"), [[(b"MV45\r",), (b"MV46\r",)]])
        self.assertEqual(self.commands[-1], (A, b"MVDOWN\r"))

    def test_steps(self):
        for stage, count, low in [("pair", 1, b"MV445\r"), ("burst", 3, b"MV435\r")]:
            t = self.trial("--stage", stage, "--policy", "volume-timeout")
            send = t.s.start_write
            with patch.object(t.s, "start_write", wraps=send) as writes:
                self.drive(t, [[(b"MV45\r",)] + [()] * count + [(low,)]
                               + [()] * count + [(b"MV45\r",)]])
            self.assertEqual([call.kwargs.get("mode") for call in writes.call_args_list],
                             [None] + [.05]*count + [None] + [.05]*count + [None])
            self.assertEqual(self.approvals[-4:], [stage, "MVDOWN", "MVUP", "RESTORED"])
            self.assertEqual([cmd for _, cmd in self.commands[-(3+2*count):]],
                             [b"MV?\r"] + [b"MVDOWN\r"]*count + [b"MV?\r"]
                             + [b"MVUP\r"]*count + [b"MV?\r"])

    def test_custom(self):
        t = self.trial("--stage", "MUON", "--custom", "--policy", "discrete-timeout")
        with patch.object(t.s, "start_write", wraps=t.s.start_write) as writes:
            self.drive(t, [[(b"MUON\r",)]])
        self.assertEqual(writes.call_args.kwargs, {"mode": .05})
        self.assertEqual(self.approvals, ["MUON", "VERIFIED"])
        self.assertEqual(self.commands, [(A, b"MUON\r")])

    def test_no_terminal(self):
        with patch.object(probe.sys.stdin, "isatty", return_value=False):
            for stage in ("pair", "burst", *probe.DISCRETE):
                t = self.trial("--stage", stage)
                with self.assertRaises(probe.Uncertain):
                    t.run()
                self.assertIsNone(t.s.connect)

    def test_interrupt(self):
        t = self.trial("--policy", "native")
        with patch.object(t, "turn", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                t.run()
        self.assertIsNone(t.d.pending)
        self.assertIsNone(t.d.endpoint)
        self.assertIn("cancelled", self.output.getvalue())

    def test_decline_restore(self):
        with self.assertRaisesRegex(probe.Uncertain, "declined"):
            self.drive(self.trial("--stage", "pair"),
                       [[(b"MV45\r",), (b"MV445\r",), (b"MV445\r",)]],
                       decline="MVUP")
        self.assertEqual(self.commands, [(A, b"MV?\r"), (A, b"MVDOWN\r"), (A, b"MV?\r")])

    def test_disconnect(self):
        t = self.trial()
        with socket.create_server((A, 0)) as server:
            server.settimeout(2)
            t.select(A, server.getsockname()[1])
            t.send("MV?")
            with server.accept()[0] as peer:
                self.assertEqual(peer.recv(4, socket.MSG_WAITALL), b"MV?\r")
            with self.assertRaises(EOFError):
                t.observe(.2)
            self.assertIsNone(t.s.endpoint)
            t.d.close()

    def test_blocking_worker_requires_approval(self):
        result = subprocess.run([sys.executable, "-Bm", "engineering.probes.denon_015",
                                 A, "--policy", "discrete-blocking"],
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=3)
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"interactive terminal required", result.stdout)

    def test_options(self):
        for args in [("--volume-display", "invalid"), ("--window", "nan"), ("--idle", "301"), ("--custom",),
                     ("--stage", "switch", "--second", A), ("--policy", "volume-blocking")]:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.trial(*args)


if __name__ == "__main__":
    unittest.main()
