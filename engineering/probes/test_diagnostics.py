"""Local production diagnostics regression. No equipment or network."""

import asyncio
import fcntl
import logging
import os
import subprocess
import sys
import unittest
from io import StringIO
from threading import Event, get_ident
from types import SimpleNamespace
from unittest.mock import patch

from clonker import main
from clonker.net.tcp import Diagnostic
from clonker.system import diagnostic_catalog as catalog, diagnostics as d


class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.ring = d.FlightRecorder()
        self.enterContext(patch.object(d, "recorder", self.ring))
        self.enterContext(patch.object(d, "console", None))

    def test_dictionary(self):
        definitions = [v for v in vars(catalog).values() if isinstance(v, catalog.Definition)]
        self.assertCountEqual(definitions, catalog.DEFINITIONS)
        self.assertEqual(len(definitions), len(catalog.CATALOG))
        self.assertEqual({k: v.symbol for k, v in catalog.CATALOG.items()}, {
            9001: "TCP_OPERATION_FAILED", 9002: "TCP_CLOSE_FAILED",
            9101: "HTTP_EXCHANGE_FAILED", 9102: "HTTP_CANCELLED",
            9003: "TCP_CONNECTED",
            9004: "TCP_WRITE",
            9005: "TCP_RETIRED",
            9103: "HTTP_RESULT",
            9104: "HTTP_RETIREMENT",
            9105: "HTTP_START",
            9201: "WS_FAILED",
            9202: "WS_OPEN",
            9203: "WS_CLOSE",
            9204: "WS_WARNING",
            9301: "LG_CHANNEL",
            9302: "LG_COMMAND",
            9303: "LG_PRIMARY",
            9304: "ROKU_RELEASE",
            9305: "DENON_FAILED",
            20001: "MODE_REQUESTED", 20002: "MODE_ACTIVE",
            20003: "SHUTDOWN_REQUESTED", 20004: "CONTROL_PHASE",
            20101: "ACTION_REQUEST",
            20102: "ADMISSION",
            20103: "DISPATCH",
            20104: "OPERATION",
            20105: "INTERRUPTED",
            20106: "CLEANUP_FAILED",
            20107: "CONTINUE",
            20108: "TERMINAL",
            20109: "STOP",
            20110: "CONTROL_INPUT",
            20111: "ROUTE",
            20112: "LG_RECEIPT",
            20113: "LG_FAULT",
            20114: "LG_CLEANUP",
            20115: "LG_RETIRE_FAILED",
            20116: "PAIR_UNRESOLVED",
            20117: "FILE_REJECTED",
            20118: "TEMP_CLEANUP",
            20119: "REMOTE_REJECTED",
            20120: "CONTROL_CLOSED",
            20121: "RECOVERED_WRITE",
            20122: "TERMINAL_OBSERVER_FAILED",
            20123: "ACQUISITION",
            20124: "LOCAL_CORRECTION",
            20005: "BOOT_UNAVAILABLE",
            20006: "EDITOR_LIMIT",
            20007: "IDENTITY",
            20008: "PREPARE_FAILED",
            20009: "SAVE_FAILED",
            20010: "SAVE_STATUS",
            20011: "INSPECT",
            20012: "ADMIN_OVERDUE",
            20013: "ADMIN_START_FAILED",
            20014: "RETIRE_OVERDUE",
            20015: "IDLE_FAILED",
            20016: "APPLICATION_FAILED",
            20017: "ADMIN_CLEANUP_FAILED",
            20018: "SETTLEMENT_FAILED",
            20019: "SAVE_OVERDUE",
            20020: "RETIRE_FAILED",
            20021: "ADMIN_UNVERIFIED",
            20022: "LATE_WRITE",
            20023: "WRITER_UNRESOLVED",
            20024: "LOOP_FAILED",
            20025: "CONSOLE_UNAVAILABLE",
            20026: "OLED_FAILED",
        })
        for note in Diagnostic:
            self.assertEqual(catalog.CATALOG[note].symbol, note.name)
        for event in definitions:
            self.assertIs(getattr(catalog, event.symbol), event)
            self.assertTrue(event.owner)
            self.assertLessEqual(len(event.fields), d.MAX_FIELDS)
            self.assertEqual(len(set(event.fields)), len(event.fields))
            self.assertTrue(event.template % event.fields)

    def test_history(self):
        for i in range(4096):
            d.emit(catalog.CONTROL_PHASE, i)
        before = self.ring.snapshot()
        d.emit(catalog.SHUTDOWN_REQUESTED)
        after = self.ring.snapshot()
        self.assertEqual(self.ring.overwrites, 1)
        self.assertEqual(before[1:], after[:-1])
        self.assertEqual(after[-1].sequence, 4097)
        self.assertEqual(before[0].args, (0,))
        self.assertLessEqual(before[0].time_ns, after[-1].time_ns)
        with self.assertRaises(AttributeError):
            after[0].args = ()

    def test_bounds_and_capture_failure(self):
        d.emit(catalog.CONTROL_PHASE, "é" * 64)
        for value in ([], object(), "é" * 65, "\ud800", 2**64):
            d.emit(catalog.CONTROL_PHASE, value)
        d.emit(catalog.MODE_ACTIVE, "run")
        d.emit(None)
        with patch.object(d, "monotonic_ns", side_effect=RuntimeError):
            main.Requests()
        self.assertEqual(self.ring.rejected, 8)
        self.assertEqual(len(self.ring.snapshot()), 1)

    def test_fallbacks(self):
        self.assertIn("Unknown", d.render(d.Record(1, 0, 999, ())))
        self.assertIn("Cannot render", d.render(d.Record(1, 0, 20002, ())))

    def test_filter_and_timestamp(self):
        output = StringIO()
        d.console = d.Console(stream=output)
        d.emit(catalog.CONTROL_PHASE, "press")
        main.Requests()
        d.console.close()
        phase, request = self.ring.snapshot()
        self.assertEqual(d.render(phase), "Control phase=press")
        self.assertNotIn("press", output.getvalue())
        self.assertIn(f"{request.time_ns} ns", output.getvalue())
        self.assertEqual(output.getvalue().count("Requested mode=run"), 1)

    def test_stalled_console(self):
        entered, release = Event(), Event()
        caller = get_ident()
        threads = []

        class Slow(StringIO):
            def write(self, message):
                threads.append(get_ident())
                entered.set()
                release.wait(2)
                return super().write(message)

        output = Slow()
        d.console = d.Console(logging.DEBUG, 1, output)
        try:
            d.emit(catalog.CONTROL_PHASE, "press")
            self.assertTrue(entered.wait(1))
            for _ in range(10):
                d.emit(catalog.SHUTDOWN_REQUESTED)
            self.assertEqual(d.console.dropped, 9)
            self.assertEqual(len(self.ring.snapshot()), 11)
            self.assertEqual(self.ring.rejected, 0)
        finally:
            release.set()
            d.console.close()
        self.assertNotIn(caller, threads)
        self.assertIn("Control phase=press", output.getvalue())

    def test_exit_with_full_stderr(self):
        # Keep the Linux pipe open and unread through interpreter shutdown.
        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, read_fd)
        self.addCleanup(os.close, write_fd)
        size = fcntl.fcntl(write_fd, fcntl.F_GETPIPE_SZ)
        self.assertEqual(os.write(write_fd, b"x" * size), size)
        child = """
import logging
from clonker.system import diagnostic_catalog as events, diagnostics as d

logging.basicConfig(level=logging.INFO)
d.console = d.Console()
d.emit(events.SHUTDOWN_REQUESTED)
d.console.close()
assert d.console._thread.is_alive()
print("join returned", flush=True)
"""
        result = subprocess.run([sys.executable, "-c", child], stderr=write_fd,
                                stdout=subprocess.PIPE, timeout=3, check=True)
        self.assertEqual(result.stdout, b"join returned\n")

    def test_broken_console(self):
        output = StringIO()
        output.close()
        d.console = d.Console(stream=output)
        main.Requests()
        main.Requests()
        d.console.close()
        self.assertEqual(d.console.errors, 2)
        self.assertEqual(self.ring.sequence, 2)

    def test_providers(self):
        providers = d.Providers()
        providers.register("bad", lambda: 1 / 0)
        providers.register("good", lambda: self.ring.sequence)
        with self.assertRaises(ValueError):
            providers.register("good", int)
        main.Requests()
        bad, good = providers.sample()
        self.assertEqual(bad[2:], (None, "ZeroDivisionError"))
        self.assertEqual(good[2:], (1, None))

    def test_graph_continuity(self):
        async def cycle():
            requests = main.Requests()
            modes = asyncio.create_task(main._modes(requests, None))
            await asyncio.sleep(0)
            for revision, mode in (("aaaaaaaa", main.CONFIG), ("bbbbbbbb", main.RUN)):
                requests._publish(SimpleNamespace(candidate=SimpleNamespace(revision=revision)))
                requests.request_mode(mode)
                await asyncio.sleep(0)
                self.assertEqual(requests.actual, mode)
            requests.shutdown()
            await modes

        asyncio.run(cycle())
        self.assertEqual([d.render(r) for r in self.ring.snapshot()
                          if r.number != catalog.IDENTITY.number], [
            "Requested mode=run", "Actual mode=run admin=unavailable",
            "Requested mode=config", "Actual mode=config admin=unavailable",
            "Requested mode=run", "Actual mode=run admin=unavailable",
            "Shutdown requested"])
