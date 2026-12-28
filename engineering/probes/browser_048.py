"""Optional headless Chromium qualification. Pass historical www path for comparison."""

import asyncio
import json
from pathlib import Path
import shutil
import sys
import tempfile

from playwright.async_api import async_playwright, expect

from clonker import admin_web, main
from engineering.probes.qualify_033 import LG, MIXED
from engineering.probes.qualify_046 import until


async def exercise(browser, history):
    page = await browser.new_page(viewport={"width": 820, "height": 1180})
    page.set_default_timeout(5000)
    page.on("dialog", lambda dialog: dialog.accept())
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
    await page.get_by_role("button", name="Pair", exact=True).first.click()
    await expect(page.locator("#pair-status")).to_contain_text("unavailable")
    await page.locator("#pair-cancel").click()
    await save.click()
    await expect(status).to_contain_text("No changes")
    await name.fill("Test α")
    await page.get_by_label("Client key").first.fill("synthetic-key")
    async with page.expect_download() as download:
        await page.locator("#export").click()
    exported = json.loads((await (await download.value).path()).read_bytes())
    assert set(exported) == {"version", "rooms"}
    assert exported["rooms"]["room-1"]["name"] == "Test α"
    await save.click()
    await expect(status).to_contain_text("saved and activated")
    await expect(name).to_have_value("Test α")
    await page.locator("#recipe-file").set_input_files(MIXED)
    await expect(page.locator(".room")).to_have_count(3)
    await save.click()
    await expect(status).to_contain_text("saved and activated")
    await page.locator('a[href="/remote.html"]').click()
    await page.locator("[data-action=home]").click()
    await expect(page.locator("#status")).to_contain_text("unavailable")
    await page.locator('a[href="/"]').click()
    await expect(save).to_be_enabled()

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
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "private.json"
        shutil.copyfile(LG, path)
        requests = main.Requests(main.CONFIG)
        lan = admin_web.settings("127.0.0.1", "127.0.0.0/8")
        task = asyncio.create_task(main.run(path, requests, lambda: admin_web.Visit(requests, lan)))
        try:
            await until(lambda: requests.admin)
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(executable_path=shutil.which("chromium"))
                print("Chromium", browser.version)
                await exercise(browser, Path(sys.argv[1]) if len(sys.argv) > 1 else None)
                await browser.close()
        finally:
            requests.shutdown()
            assert await task == 0


if __name__ == "__main__":
    asyncio.run(run())
