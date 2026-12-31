"""Optional read-only evidence, plus exclusive v2 line requests."""

import gzip
import os
from pathlib import Path
import platform
import subprocess

from clonker.controls import gpio
from . import INPUTS, UP, FILTER

NA = "unavailable"


def read(name):
    try:
        return Path(name).read_bytes().decode(errors="replace").strip("\0\n").replace("\0", " ")
    except OSError:
        return NA


def command(*args):
    try:
        return subprocess.check_output(args, timeout=3, stderr=subprocess.DEVNULL,
                                       text=True).strip() or NA
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return NA


def matching(data, keys):
    return "\n".join(line for line in data.splitlines() if any(k in line for k in keys)) or NA


def fingerprint(info):
    release = platform.release()
    info.update(model=read("/proc/device-tree/model"), os=read("/etc/os-release"),
                kernel=read("/proc/version"), release=release, python=platform.python_version(),
                commit=command("git", "rev-parse", "HEAD"), CPUs=os.cpu_count() or NA,
                cpu=matching(read("/proc/cpuinfo"), ["Revision", "Hardware", "model name"]),
                memory=matching(read("/proc/meminfo"), ["MemTotal", "MemAvailable"]),
                package=command("dpkg-query", "-W", "-f=${Package} ${Version} ${source:Package} ${source:Version}",
                                "linux-image-" + release),
                reference=("version only" if release.split("+")[0].split("-")[0] == "6.18.65"
                           else "no release match") + " for stable_20261127, source identity unconfirmed",
                compatible=read("/proc/device-tree/compatible"),
                controller=read("/proc/device-tree/aliases/gpio"),
                irq=matching(read("/proc/interrupts"), ["gpio", "pinctrl", "clonker"]),
                threads=matching(command("ps", "-e", "-o", "comm="), ["irq/"]),
                mux=command("pinctrl", "get", "0-27"))
    if info["controller"] == NA:
        info["controller"] = read("/proc/device-tree/aliases/gpio0")
    info["driver compatible"] = NA
    if info["controller"].startswith("/"):
        info["controller status"] = read("/proc/device-tree" + info["controller"] + "/status")
        info["driver compatible"] = read("/proc/device-tree" + info["controller"] + "/compatible")
    config = read("/boot/config-" + release)
    if config == NA:
        config = read("/boot/firmware/config-" + release)
    if config == NA:
        try:
            with gzip.open("/proc/config.gz", "rt") as f:
                config = f.read()
        except (OSError, EOFError, UnicodeError):
            pass
    info["timer/threading"] = matching(config, ["CONFIG_HZ=", "IRQ_FORCED_THREADING", "CONFIG_PREEMPT"])
    import gpiod
    info["gpiod"] = getattr(gpiod, "__version__", NA)
    info["threadirqs boot flag"] = (NA if read("/proc/cmdline") == NA else
                                   "threadirqs" in read("/proc/cmdline").split())
    with gpiod.Chip(gpio.CHIP) as chip:
        info["chip"] = str(chip.get_info())
        for pin in INPUTS:
            line = chip.get_line_info(pin)
            info[f"BCM{pin}"] = str(line)
            if line.used or line.direction != gpiod.line.Direction.INPUT:
                raise RuntimeError(f"BCM{pin} claimed or output. Stop and review ownership.")


def acquire(mode):
    from datetime import timedelta
    import gpiod
    from gpiod.line import Bias, Clock, Direction, Edge

    if mode == "A":
        return gpio.acquire()
    config = {}
    for p in (UP,) if mode == "B" else INPUTS:
        config[p] = gpiod.LineSettings(
            direction=Direction.INPUT, bias=Bias.PULL_UP, active_low=True,
            edge_detection=Edge.BOTH, event_clock=Clock.MONOTONIC,
            debounce_period=timedelta(milliseconds=5 if mode == "C" and p in FILTER else 0))
    return gpiod.request_lines(gpio.CHIP, consumer="clonker-lab", config=config)
