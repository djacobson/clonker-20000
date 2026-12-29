"""Owner-only saved Picture Cycles. Read 072 before use."""

import argparse
import asyncio
from contextlib import AsyncExitStack, redirect_stdout
import gc
from ipaddress import IPv4Address
import logging
import os
from pathlib import Path
import sys
import tempfile
import time

import aiohttp

from clonker import admin_web, config_json, main
from clonker.actions import Outcome
from clonker.controls import Controls
from clonker.devices import lg_webos, roku
from clonker.devices.denon_async import Receiver
from clonker.net.websocket import Cleanup
from .den_tls import owners
from .discover_lg import observe
from .qualify_053 import resources, ticker
from .qualify_054 import Monitor
from .qualify_lg import LAN, TARGETS, profile

ROOT = Path.home() / "clonker-20000/lgqual"
PRIVATE = ROOT / "private"
pause = asyncio.sleep
PORT = 18072
URL = f"http://127.0.0.1:{PORT}"
LAN_SETTINGS = admin_web.settings("127.0.0.1", "127.0.0.0/8")
log = logging.getLogger("dance")


def require(condition):
    if not condition:
        raise RuntimeError("Qualification gate failed")


def private(path):
    for item in (path.parent, path):
        stat = item.lstat()
        require(not item.is_symlink() and stat.st_uid == os.getuid()
                and not stat.st_mode & 0o077)
    require(path.is_file() and stat.st_size <= config_json.MAX_CONFIG_BYTES)
    return path.read_bytes()


def plan(config, endpoint):
    destination = endpoint.host, endpoint.port
    match, = ((key, room, device) for key, room in config.rooms.items()
              for device in room.devices.values()
              if device.type == "lg-webos" and device.endpoint
              and lg_webos.destination(device.endpoint) == destination)
    room_id, room, device = match
    lg_webos.valid_key(device.client_key)
    action, = (a for a in room.custom_actions if a.name.strip().casefold() == "picture cycle")
    require(action.configured and action.id not in room.actions)
    buttons = []
    for step in action.steps:
        require(step.device == device and step.configured)
        data = step.data
        if data["kind"] == "ssap":
            require(data["uri"] == "ssap://system.launcher/launch" and
                    data.get("payload") == {"id": "com.webos.app.quicksettings"})
            name = "QUICK"
        else:
            require(data["kind"] == "pointer" and data["button"] in
                    ("MENU", "UP", "DOWN", "LEFT", "RIGHT", "ENTER", "BACK"))
            name = data["button"]
        buttons.append(name)
    require("RIGHT" in buttons and buttons[-1] in ("MENU", "BACK"))
    return room_id, action, destination


async def confirm(token, seconds=120):
    await observe(token, float("inf"), seconds)


def check_links(retained):
    for session, pointer in retained.values():
        require(session.active and session.pointer is pointer and pointer.is_open)


async def cycle(requests, client, target, retained, label):
    room, action, destination = target
    graph = requests.active
    dispatcher = graph.dispatcher
    owner = graph.router._lg[destination]
    requests.control(Controls.select, room)
    for _ in range(len(dispatcher.room.custom_actions)):
        if requests.control(Controls.scroll, 0).id == action.id:
            break
        requests.control(Controls.scroll, 1)
    else:
        raise RuntimeError("Selection mismatch")
    remote = requests.actual == main.CONFIG
    if remote:
        async with client.get(URL + "/api/config", allow_redirects=False) as response:
            require(response.status == 200 and
                    (await response.json())["revision"] == graph.candidate.revision)
    await confirm(label)
    check_links(retained)
    previous = retained.get(destination)
    require(owner._session is (previous[0] if previous else None))

    results = []
    start = time.monotonic()

    def feedback(op, result):
        results.append((op.step, result.outcome))
        log.info("step=%s elapsed_ms=%.2f outcome=%s", op.step,
                 (time.monotonic() - start) * 1000, result.outcome.name)

    dispatcher._feedback = feedback
    if remote:
        async with client.post(URL + "/api/action", params=dict(room=room, action=action.id),
                               headers={"Origin": URL, "X-Clonker-Revision":
                                        graph.candidate.revision}, allow_redirects=False) as response:
            require(response.status == 200 and (await response.json())["status"] == "queued")
    else:
        require(requests.control(Controls.run_selected) is not None)
    await asyncio.wait_for(dispatcher.join(), 30)
    require(results == list(enumerate([Outcome.ACCEPTED] * len(action.steps)))
            and dispatcher.last_failure is None and not dispatcher.status()["outstanding"])
    session = owner._session
    pair = session, session.pointer
    require(session.active and session.pointer.is_open and (not previous or previous == pair))
    print(label, requests.actual, len(results), "accepted steps",
          round((time.monotonic() - start) * 1000), "ms", "reused" if previous else "cold")
    log.info("%s total_ms=%.2f", label, (time.monotonic() - start) * 1000)
    await confirm("ADVANCED", 60)
    retained[destination] = pair
    check_links(retained)


async def traffic(receiver, player, count):
    start = time.monotonic_ns()
    try:
        require(receiver.idle_error is None)
        await receiver.send("MV?", start)
        require(receiver.command.outcome == "complete")
    finally:
        receiver.finish()
    log.info("MV? local ms=%.2f", (time.monotonic_ns() - start) / 1e6)
    for _ in range(count):
        start = time.monotonic()
        result = await player.execute("GET", b"/query/active-app", None)
        log.info("Roku ms=%.2f outcome=%s cause=%s", 1000 * (time.monotonic() - start),
                 result.outcome.name, result.error)
        require(result.outcome is Outcome.ACCEPTED)
        await pause(.5)


async def workload(requests, plans, mixed, stage):
    retained = {}
    async with AsyncExitStack() as stack:
        client = await stack.enter_async_context(aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=5)))
        if mixed:
            await confirm("MIX-READS")
            receiver = Receiver(mixed[0])
            stack.push_async_callback(receiver.close)
            player = roku.Roku((mixed[1], 8060), requests.active.router._request, lambda: None)
            stack.push_async_callback(player.close)
        for number in range(1, 5 if mixed else 2):
            mode = main.CONFIG if number % 2 else main.RUN
            stage.update(round=number, mode=mode)
            requests.request_mode(mode)
            async with asyncio.timeout(10):
                while requests.actual != mode or (mode == main.CONFIG and not requests.admin):
                    await asyncio.sleep(.02)
            if number == 4:
                stage.update(phase="extended idle")
                print("30 minute idle. Return for Sunroom then Den.", flush=True)
                await pause(1800)
            for name, target in plans.items():
                stage.update(room=name, phase="before")
                if mixed:
                    if number == 3 and name == "den":
                        await pause(40)
                    check_links(retained)
                    require(requests.accepting)
                    await traffic(receiver, player, 9 if name == "den" else 1)
                stage.update(phase="cycle")
                label = f"{TARGETS[name][0]}-{number}"
                await cycle(requests, client, target, retained, label)
                log.info("confirmed %s resources=%s queue=%s", label, resources(),
                         requests.active.dispatcher.status())
        if mixed:
            require(receiver.idle_error is None)


class Timing:
    """Aggregate 053 samples online so the probe doesn't grow with idle time."""
    count = over = maximum = 0

    def append(self, value):
        self.count += 1
        self.over += value > .1
        self.maximum = max(self.maximum, value)


class PrivateMonitor(Monitor):
    def tick(self, stage, gap):
        with redirect_stdout(self.stream):
            if time.monotonic() >= self.next_sample:
                print(stage, "threads", len(os.listdir("/proc/self/task")))
            super().tick(stage, gap)


async def run(path, candidate, plans, mixed, stream):
    baseline = owners()
    stage = {"phase": "startup"}
    log.info("baseline %s", resources())
    samples = {"gap": Timing(), "late": Timing()}
    observer = PrivateMonitor(light=False)
    observer.stream = stream
    gc.callbacks.append(observer.collection)
    requests = main.Requests(main.CONFIG)
    clock = asyncio.create_task(ticker(samples, stage, observer))
    app = asyncio.create_task(main.run(path, requests,
                                      lambda: admin_web.Visit(requests, LAN_SETTINGS, PORT)))
    try:
        async with asyncio.timeout(10):
            while not requests.admin:
                require(not app.done())
                await asyncio.sleep(.02)
        graph = requests.active
        require(graph.candidate.document == candidate.document)
        require(all(dest in graph.router._lg for _, _, dest in plans.values()))
        execute = graph.router.execute

        async def measured(operation):
            start = time.monotonic()
            try:
                return await execute(operation)
            finally:
                log.info("step=%s router_ms=%.2f", operation.step,
                         1000 * (time.monotonic() - start))

        graph.router.execute = measured
        log.info("startup %s", resources())
        await workload(requests, plans, mixed, stage)
        require(requests.active is graph and not clock.done())
    finally:
        stage.update(phase="shutdown")
        requests.shutdown()
        status = await app
        clock.cancel()
        await asyncio.gather(clock, return_exceptions=True)
        gc.callbacks.remove(observer.collection)
        await asyncio.sleep(.2)
        restored = baseline == owners()
        gaps = samples["gap"]
        print("exit", status, "restored", restored, "ticks", gaps.count,
              "max gap/late ms", *(round(seq.maximum * 1000, 3)
                                   for seq in samples.values()),
              ">100ms", gaps.over, "elapsed s",
              round(time.monotonic() - observer.start))
        log.info("drain %s", resources())
        require(status == 0 and restored)
    for _, _, destination in plans.values():
        cleanup = graph.router._lg[destination].adapter.cleanup
        require(cleanup == dict(parent=Cleanup.RETIRED, pointer=Cleanup.RETIRED))
    print("Parent and pointer retired per target")


def launch():
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=(*TARGETS, "mixed"))
    args = parser.parse_args()
    require(sys.stdin.isatty() and sys.stdout.isatty())
    os.umask(0o077)
    directory = Path(tempfile.mkdtemp(prefix="dance-", dir=ROOT))
    print("Private diagnostics", directory.name)
    with (directory / "details").open("w", buffering=1) as stream:
        logging.basicConfig(stream=stream, level=logging.INFO, format="%(asctime)s %(message)s")
        logging.getLogger("clonker.device_router").setLevel(logging.DEBUG)
        try:
            source = private(PRIVATE / "060/config.json")
            candidate = main._candidate(source)
            plans = {}
            for name in TARGETS if args.case == "mixed" else [args.case]:
                plans[name] = plan(candidate.config, profile(name, PRIVATE))
                print(name, "validated", len(plans[name][1].steps), "steps")
            mixed = None
            if args.case == "mixed":
                avr, player = private(PRIVATE / "dance-hosts").decode("ascii").split()
                mixed = avr, player
                require(all(any(IPv4Address(host) in net for net in LAN) for host in mixed))
                require(len({avr, player, *(p[2][0] for p in plans.values())}) == 4)
            with tempfile.TemporaryDirectory(dir=directory) as temp:
                path = Path(temp) / "config.json"
                path.write_bytes(source)
                asyncio.run(run(path, candidate, plans, mixed, stream))
        except (Exception, KeyboardInterrupt) as error:
            log.error("stopped %s", type(error).__name__, exc_info=True)
            sys.exit(f"STOP {type(error).__name__}. Inspect privately. No retry.")
    print("Observed", args.case, "complete. Review diagnostics.")


if __name__ == "__main__":
    launch()
