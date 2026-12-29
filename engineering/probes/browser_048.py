"""Optional headless Chromium qualification. Pass historical www path for comparison."""

import asyncio
from contextlib import AsyncExitStack
import json
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

from playwright.async_api import async_playwright, expect

from clonker import admin_web, main
from clonker.net.websocket import Failure
from engineering.probes.qualify_033 import LG, MIXED
from engineering.probes.qualify_046 import until
from engineering.probes.simulated_lg import Peer, KEY


async def delayed_refresh(page):
    """Hold each real response until Chromium confirms the fieldset lock."""
    waiting = asyncio.Queue()

    async def hold(route):
        response = await route.fetch()
        release = asyncio.Event()
        await waiting.put((route.request.method, release))
        await release.wait()
        await route.fulfill(response=response)

    save = page.locator("#save-config")
    await page.route("**/api/config", hold, times=2)
    await save.click()
    for expected in ("POST", "GET"):
        method, release = await asyncio.wait_for(waiting.get(), 5)
        try:
            assert method == expected
            await expect(save).to_be_disabled()
            await expect(page.locator("#export")).to_be_enabled()
            await expect(page.get_by_label("Room Name").first).to_have_value("Test α")
            for selector in (".room input", ".device select", "div.action select",
                             "details.action input:not([readonly])", "#import-recipe", "#recipe-file"):
                await expect(page.locator(selector).first).to_be_disabled()
            for label in ("Add step", "Pair", "Remove room"):
                await expect(page.get_by_text(label, exact=True).first).to_be_disabled()
            assert not await page.locator("#editor :is(input,select,textarea,button):enabled").count()
        finally:
            release.set()


async def concurrent_save(page, url, changed):
    """Pause a real application-owned save before it checks the disk."""
    api = url + "api/config"
    current = await (await page.request.get(api)).json()
    form = {key: current[key] for key in ("version", "rooms", "revision")}
    if changed:
        form["rooms"]["room-1"]["name"] = "Another client"
    entered, release = asyncio.Event(), asyncio.Event()
    original = main.Requests._save

    async def pause(owner, raw):
        entered.set()
        await release.wait()
        return await original(owner, raw)

    name = page.get_by_label("Room Name").first
    save = page.locator("#save-config")
    check = page.locator("#check-revision")
    status = page.locator("#save-status")
    await name.fill("Local draft")
    methods = []

    def record(request):
        if request.url == api:
            methods.append(request.method)

    page.on("request", record)
    with patch.object(main.Requests, "_save", pause):
        other = asyncio.create_task(page.request.post(api, data=form, headers={"Origin": url[:-1]}))
        try:
            await asyncio.wait_for(entered.wait(), 5)
            await save.click()
            await expect(status).to_contain_text("Save in progress")
            await expect(save).to_be_disabled()
            await check.click()
            await expect(status).to_contain_text("Revision not verified")
            await expect(save).to_be_disabled()
        finally:
            release.set()
            result = await (await other).json()
    assert result["status"] == ("saved" if changed else "unchanged")
    await expect(save).to_be_disabled()
    await check.click()
    if changed:
        await expect(status).to_contain_text("Configuration changed")
        await expect(save).to_be_disabled()
        async with page.expect_download() as download:
            await page.locator("#export").click()
        draft = json.loads((await (await download.value).path()).read_bytes())
        assert draft["rooms"]["room-1"]["name"] == "Local draft"
    else:
        await expect(status).to_contain_text("Revision unchanged")
        await expect(save).to_be_enabled()
    await expect(name).to_have_value("Local draft")
    page.remove_listener("request", record)
    assert methods == ["POST", "GET", "GET"]
    await page.reload()
    await expect(name).to_have_value(form["rooms"]["room-1"]["name"])


async def exercise(browser, history, peer):
    page = await browser.new_page(viewport={"width": 820, "height": 1180})
    page.set_default_timeout(5000)
    dialogs = []

    async def accept(dialog):
        dialogs.append(dialog.message)
        await dialog.accept()

    page.on("dialog", accept)
    url = "http://127.0.0.1:9090/"
    status = page.locator("#save-status")
    save = page.locator("#save-config")
    name = page.get_by_label("Room Name").first
    if history:
        output = Path(tempfile.mkdtemp(prefix="compare-"))
        print("Room screenshots", output)
        await page.route(url, lambda route: route.fulfill(path=history / "index.html"))
        await page.route("**/api/clock", lambda route: route.fulfill(json={}))
        await page.goto(url)
        await expect(save).to_be_enabled()
        original = await page.locator(".room").first.bounding_box()
        await page.locator(".room").first.screenshot(path=output / "historical-room.png")
        await page.unroute_all()
    await page.goto(url)
    await expect(save).to_be_enabled()
    if history:
        current = await page.locator(".room").first.bounding_box()
        for key in ("width", "height"):
            assert original[key] == current[key]
        await page.locator(".room").first.screenshot(path=output / "ported-room.png")
    pair = page.get_by_role("button", name="Pair", exact=True).first
    output = page.locator("#pair-output")
    progress = page.locator("#pair-status")
    cancel = page.locator("#pair-cancel")
    use = page.locator("#pair-use")
    original_key = await page.get_by_label("Client key").first.input_value()
    detail = "401 </textarea><script>window.injected=true</script> & TV"

    async def reject(rid, kind, **payload):
        await peer.parent.send(json.dumps(dict(id=rid, type="error", error=detail)))

    peer.decision = "refuse"
    with patch.object(peer, "reply", reject):
        await pair.click()
        await expect(progress).to_contain_text("failed")
        await expect(output).to_have_value(
            "WS connected.\nPairing request sent.\nLG response: " + detail
            + "\nLG reported a registration error.")
        assert not await page.evaluate("window.injected")
        await expect(use).to_be_disabled()
        await cancel.click()

    # Inject boundary failures without changing any channel deadlines.
    for failure, expected in (
        (Failure("open", "timeout"), "Connection failed (open timeout)"),
        (Failure("close", "timeout"), "Pairing retirement failed (close timeout)"),
        (TimeoutError(), ""),
    ):
        with patch.object(admin_web.lg_webos, "pair", side_effect=failure):
            await pair.click()
            await expect(progress).to_contain_text("timed out")
            await expect(output).to_have_value(("Pairing timed out.\n" + expected).rstrip())
            await expect(use).to_be_disabled()
            await cancel.click()

    peer.decision = "timeout"
    with patch.object(admin_web.lg_webos, "APPROVAL", .2):
        await pair.click()
        await expect(progress).to_contain_text("timed out")
        await expect(output).to_have_value(
            "WS connected.\nPairing request sent.\nPairing timed out.\n"
            "Transport failed (receive timeout)")
        await expect(use).to_be_disabled()
        await cancel.click()

    await pair.click()
    await expect(progress).to_contain_text("Waiting for approval")
    await cancel.click()
    await expect(progress).to_have_text("Cancelling pairing...")
    await expect(page.locator("#pair-dialog")).not_to_be_visible()
    await expect(page.get_by_label("Client key").first).to_have_value(original_key)

    peer.decision = "approve"
    await pair.click()
    await expect(progress).to_contain_text("successful")
    assert (await output.input_value()).splitlines() == [
        "WS connected.", "Pairing request sent.", "Registration successful.",
        "Client key received.", "Temporary connection retired.",
    ]
    await cancel.click()
    await save.click()
    await expect(status).to_contain_text("No changes")
    await expect(page.locator("#export").locator("..")).to_contain_text("device credentials")
    dialogs.clear()
    await name.fill("")
    async with page.expect_download():
        await page.locator("#export").click()
    assert len(dialogs) == 1 and "manual recovery" in dialogs[0]
    dialogs.clear()
    await name.fill("Test α")
    await pair.click()
    await use.click()
    await expect(page.get_by_label("Client key").first).to_have_value(KEY)
    async with page.expect_download() as download:
        await page.locator("#export").click()
    exported = json.loads((await (await download.value).path()).read_bytes())
    assert not dialogs
    assert set(exported) == {"version", "rooms"}
    assert exported["rooms"]["room-1"]["name"] == "Test α"
    await delayed_refresh(page)
    await expect(status).to_contain_text("saved and activated")
    await expect(name).to_have_value("Test α")
    await page.locator("#recipe-file").set_input_files(MIXED)
    await expect(page.locator(".room")).to_have_count(3)
    await save.click()
    await expect(status).to_contain_text("saved and activated")
    await page.locator('a[href="/remote.html"]').click()
    await page.locator("#room").select_option("room-3")
    await page.locator("[data-action=home]").click()
    await expect(page.locator("#status")).to_contain_text("No operation")
    await page.locator('a[href="/"]').click()
    await expect(save).to_be_enabled()

    await concurrent_save(page, url, changed=False)
    await concurrent_save(page, url, changed=True)

    # A definite failure leaves edits correctable. A stale revision,
    # unknown persistence or durable inactive document fences further POSTs.
    for outcome, message in (("failed", "Storage failure"), ("revision", "Stale revision"),
                             ("uncertain", "Inspect disk"), ("inactive", "Saved but inactive")):
        async def reply(route):
            await route.fulfill(status=503, json={"status": outcome, "error": message})

        await name.fill("Draft")
        await page.route("**/api/config", reply, times=1)
        await save.click()
        await expect(status).to_have_text(message)
        await expect(name).to_have_value("Draft")
        await expect(page.locator("#export")).to_be_enabled()
        if outcome == "failed":
            await expect(save).to_be_enabled()
        else:
            await expect(save).to_be_disabled()
        await page.reload()
        await expect(save).to_be_enabled()

    # Deliver an actual POST then drop its reply. Also expire the real
    # AbortController with a shortened test deadline and no server request.
    posts = []
    async def lose(route):
        if route.request.method == "GET":
            await route.continue_()
            return
        posts.append(route.request.method)
        if len(posts) == 1:
            await route.fetch()
            await route.abort()
        else:
            await asyncio.sleep(.2)
            await route.abort()

    await page.route("**/api/config", lose)
    for i in range(2):
        await name.fill("Lost " + str(i))
        if i:
            await page.evaluate("""() => {
                const timer = window.setTimeout;
                window.setTimeout = (fn, ms) => timer(fn, ms === 45000 ? 25 : ms);
            }""")
        await save.click()
        await expect(status).to_contain_text("uncertain")
        await expect(save).to_be_disabled()
        await expect(page.locator("#export")).to_be_enabled()
        await page.reload()
        await expect(name).to_have_value("Lost 0")
    assert len(posts) == 2
    await page.close()


async def run():
    async with Peer().run() as peer, AsyncExitStack() as stack:
        stack.enter_context(patch.object(admin_web.lg_webos, "WS_PORT", peer.endpoint.port))
        folder = stack.enter_context(tempfile.TemporaryDirectory())
        path = Path(folder) / "private.json"
        path.write_text(LG.read_text().replace("192.0.2.1:3001", f"127.0.0.1:{peer.endpoint.port}"))
        requests = main.Requests(main.CONFIG)
        lan = admin_web.settings("127.0.0.1", "127.0.0.0/8")
        task = asyncio.create_task(main.run(path, requests, lambda: admin_web.Visit(requests, lan)))
        try:
            await until(lambda: requests.admin)
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(executable_path=shutil.which("chromium"))
                print("Chromium", browser.version)
                await exercise(browser, Path(sys.argv[1]) if len(sys.argv) > 1 else None, peer)
                await browser.close()
        finally:
            requests.shutdown()
            assert await task == 0


if __name__ == "__main__":
    asyncio.run(run())
