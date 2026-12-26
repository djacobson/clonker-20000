"""Guarded asyncio trials against ephemeral loopback receivers only."""
import asyncio
import contextlib
import io
import os
import socket
import threading
import time
import unittest
from unittest.mock import patch

from engineering.probes import denon_015 as probe, qualify_015 as standalone

A = standalone.A
MV = (b"MV45\r",)


class Event(standalone.PeerFixture):
    mode = "EVENT"

    def trial(self, *args):
        return super().trial("--mode", self.mode, *args)

    # Exercise the same safety assertions under each scheduling policy.
    test_read_only_reuse = standalone.Qualification.test_read_only_reuse
    test_switch = standalone.Qualification.test_switch
    test_missing = standalone.Qualification.test_missing
    test_guard_display = standalone.Qualification.test_guard_display
    test_ambiguous_baseline = standalone.Qualification.test_ambiguous_baseline
    test_no_compensation = standalone.Qualification.test_no_compensation
    test_decline_restore = standalone.Qualification.test_decline_restore
    test_no_terminal = standalone.Qualification.test_no_terminal

    def test_native_rejected(self):
        for policy in probe.POLICIES[1:]:
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                self.trial("--policy", policy, "--stage", "pair")

    def test_idle_report(self):
        t = self.trial()
        # Send unsolicited status during idle after the second reply.
        def parts():
            yield b"MV45\r"
            time.sleep(.15)
            yield b"MUON\r"

        self.drive(t, [[MV, parts(), MV]])
        log = self.output.getvalue()
        self.assertLess(log.index("idle 0.1s"), log.index("rx b'MUON'"))
        self.assertLess(log.index("rx b'MUON'"), log.rindex("MV? input"))
        self.assertGreater(t.ready.counts["read" if self.mode == "EVENT" else "timer"], 0)

    def test_pacing(self):
        for stage, n, low in (("pair", 1, b"MV445\r"), ("burst", 3, b"MV435\r")):
            t = self.trial("--stage", stage)
            records = []
            start = t.d.start

            def capture(*args, **kwargs):
                records.append(start(*args, **kwargs))
                return records[-1]

            with patch.object(t.d, "start", capture):
                self.drive(t, [[MV] + [()]*n + [(low,)] + [()]*n + [MV]])
            self.assertEqual(self.approvals[-4:], [stage, "MVDOWN", "MVUP", "RESTORED"])
            self.assertEqual([cmd for _, cmd in self.commands[-len(records):]],
                             [b"MV?\r"] + [b"MVDOWN\r"]*n + [b"MV?\r"]
                             + [b"MVUP\r"]*n + [b"MV?\r"])
            self.assertEqual(len(t.connections), 1)
            for op in records:
                self.assertGreaterEqual(op.write.started, op.eligible)
            if n == 3:
                for x, y, z in (records[1:4], records[5:8]):
                    self.assertEqual(y.observed_ns - x.observed_ns, 20_000_000)
                    self.assertEqual(z.observed_ns - y.observed_ns, 20_000_000)
                    self.assertAlmostEqual(y.eligible - x.write.ended, .050)
                    self.assertAlmostEqual(z.eligible - y.write.ended, .025)

    def test_cancel_wait(self):
        t = self.trial("--stage", "burst")
        wait = t.ready.wait
        cancelled = []
        first_down = None

        async def interrupt(*args, **kwargs):
            nonlocal first_down
            op = t.d.pending
            # The query may still gate the first step. Cancel only the next one.
            if op and op.name == "MVDOWN" and first_down is None:
                first_down = op
            if (op and op.name == "MVDOWN" and op is not first_down
                    and op.eligible > probe.monotonic()):
                cancelled.append(op)
                asyncio.get_running_loop().call_soon(asyncio.current_task().cancel)
            return await wait(*args, **kwargs)

        with patch.object(t.ready, "wait", interrupt), self.assertRaises(asyncio.CancelledError):
            self.drive(t, [[MV, ()]])
        self.assertEqual(cancelled[0].outcome, "cancelled")
        self.assertIsNone(cancelled[0].write)
        # PeerFixture joins the reader with a timeout and checks for extra bytes.
        self.doCleanups()
        self.assertEqual(self.commands, [(A, b"MV?\r"), (A, b"MVDOWN\r")])

    def test_disconnect(self):
        t = self.trial()
        # Explicitly close the accepted connection after the first query.
        with socket.create_server((A, 0)) as listener:
            listener.settimeout(2)
            select = t.select
            t.select = lambda address: select(address, listener.getsockname()[1])
            send = t.send

            def drop(name):
                result = send(name)
                with listener.accept()[0] as peer:
                    peer.settimeout(1)
                    self.assertEqual(peer.recv(4, socket.MSG_WAITALL), b"MV?\r")
                return result

            with patch.object(t, "send", drop), self.assertRaises(EOFError):
                t.run()
        self.assertIsNone(t.s.endpoint)
        self.assertEqual(len(t.connections), 1)

    def test_prompt(self):
        self.check_prompt(False)

    def test_unexpected_during_prompt(self):
        self.check_prompt(True)

    def check_prompt(self, unexpected):
        t = self.trial("--stage", "pair")
        prompted = threading.Event()

        def parts():
            yield MV[0]
            if unexpected:
                self.assertTrue(prompted.wait(2))
                yield b"MV46\r"

        port = self.peer(A, [[parts()]])
        select = t.select
        t.select = lambda address: select(address, port)
        reader, writer = os.pipe()
        with (os.fdopen(reader) as stdin, os.fdopen(writer, "w") as feed,
              patch.object(probe.sys, "stdin", stdin),
              patch.object(stdin, "isatty", return_value=True)):
            feed.write("pair\n")
            feed.flush()
            original = t.confirm

            def confirm(prompt, token):
                if token == "MVDOWN" and unexpected:
                    prompted.set()
                elif token == "MVDOWN":
                    feed.write("decline\n")
                    feed.flush()
                original(prompt, token)

            t.confirm = confirm
            reason = "unexpected volume" if unexpected else "approval absent"
            with self.assertRaisesRegex(probe.Uncertain, reason):
                t.run()
        if not unexpected:
            self.assertGreater(t.ready.counts["signals"], 0)
        self.assertEqual(self.commands, [(A, b"MV?\r")])
        self.assertIsNone(t.s.endpoint)


class Poll(Event):
    mode = "POLL"


if __name__ == "__main__":
    unittest.main(verbosity=2)
