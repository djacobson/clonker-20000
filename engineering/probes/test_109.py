"""Process boundary for inspection-required exits. No hardware or service access."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from clonker import main


# Use real signal registration, loop shutdown and console cleanup in a child.
# Only replace the application workload, before any graph or hardware starts.
WORKLOAD = """
import asyncio
import sys
from clonker import main

case = sys.argv.pop()

async def workload(path, requests, factory):
    loop = asyncio.get_running_loop()
    if case == "late":
        async def pending():
            try:
                await asyncio.Event().wait()
            finally:
                requests._fatal()
        task = asyncio.create_task(pending())
        await asyncio.sleep(0)
        return 1
    if case != "ordinary":
        requests._fatal()
    if case == "console":
        original = main.diagnostics.console.close
        def close():
            original()
            raise OSError("canary")
        main.diagnostics.console.close = close
    if case == "exit":
        raise SystemExit(1)
    if case == "cleanup":
        raise RuntimeError("canary")
    if case in ("ordinary", "loop"):
        loop.call_exception_handler({"exception": RuntimeError()})
    return 0

main._run = workload
raise SystemExit(main.main())
"""


class ProcessExit(unittest.TestCase):
    def test_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "absent.json")
            for args, expected in [(["--help"], 0), (["--config", path], 1),
                                   (["--config", "relative"], 2)]:
                with self.subTest(args=args):
                    child = subprocess.run([sys.executable, "-m", "clonker.main", *args],
                                           capture_output=True, timeout=10)
                    self.assertEqual(child.returncode, expected, child.stderr)

    def test_inspection_precedence(self):
        self.assertEqual(main.EXIT_INSPECT, 42)
        for case in ("ordinary", "protective", "loop", "cleanup", "console", "exit", "late"):
            with self.subTest(case=case):
                child = subprocess.run([sys.executable, "-c", WORKLOAD,
                                        "--config", "/unused", case],
                                       capture_output=True, timeout=10)
                expected = 1 if case == "ordinary" else main.EXIT_INSPECT
                self.assertEqual(child.returncode, expected, child.stderr)
                self.assertNotIn(b"canary", child.stderr)
                if case != "ordinary":
                    self.assertIn(b"INSPECT", child.stderr)
