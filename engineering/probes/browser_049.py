"""Optional Chromium qualification. Set HISTORICAL_WWW for layout comparison."""

import asyncio
from functools import partial
import os
from pathlib import Path
import shutil
from unittest.mock import patch

from playwright.async_api import async_playwright, expect

from clonker import main
from engineering.probes.qualify_049 import RemoteFixture


class Browser(RemoteFixture):
    async def test_remote(self):
        self.actions["back"]["command"]["path"] = "/block"
        self.room["custom_actions"].append(dict(self.room["custom_actions"][0], id="home"))
        with patch.object(main, "Dispatcher", partial(main.Dispatcher, capacity=1)):
            await self.start()
        physical = self.graph.dispatcher.room
        playwright = await self.enterAsyncContext(async_playwright())
        browser = await playwright.chromium.launch(executable_path=shutil.which("chromium"))
        self.addAsyncCleanup(browser.close)
        print("Chromium", browser.version)
        page = await browser.new_page(viewport={"width": 820, "height": 1180})
        other = await browser.new_page()
        url = self.url + "/remote.html"
        home = page.locator("[data-action=home]")
        room = page.locator("#room")
        status = page.locator("#status")
        buttons = page.locator("[data-action]")
        history = os.environ.get("HISTORICAL_WWW")
        if history:
            await page.route(url, lambda route: route.fulfill(
                path=Path(history) / "remote.html", headers={"Cache-Control": "no-store"}))
            await page.goto(url)
            await expect(home).to_be_enabled()
            boxes = await buttons.evaluate_all("bs => bs.map(b => b.getBoundingClientRect().toJSON())")
            await page.unroute_all()
        await page.goto(url)
        await expect(home).to_be_enabled()
        await expect(page.locator(".note")).to_contain_text("LG control unavailable")
        await expect(buttons).to_have_count(14)
        if history:
            self.assertEqual(boxes, await buttons.evaluate_all(
                "bs => bs.map(b => b.getBoundingClientRect().toJSON())"))
        await other.goto(url)
        await other.locator("#room").select_option("room-2")
        await expect(room).to_have_value("room-1")
        await other.locator("[data-action=nav-up]").click()
        await expect(other.locator("#status")).to_contain_text("Accepted")
        await room.select_option("room-3")
        await expect(page.locator("#run-custom-action")).to_be_disabled()
        await home.click()
        await expect(status).to_contain_text("No operation. Nothing queued for this action.")
        await room.select_option("room-1")
        await page.locator("#custom-action").select_option(label="Movie (unavailable: Fundamental ID)")
        await expect(page.locator("#run-custom-action")).to_be_disabled()
        await page.locator("#custom-action").select_option("custom-action-1")
        await page.locator("#run-custom-action").click()
        await expect(status).to_contain_text("unconfirmed")
        await self.wire(b"MSQUICK1")
        await self.graph.dispatcher.join()
        for _ in range(3):
            await home.click()
            await expect(home).to_be_enabled()
            await expect(status).to_contain_text("Accepted")
            await self.graph.dispatcher.join()
        self.assertEqual(self.paths(), [b"POST /keypress/Up"] + [b"POST /keypress/Home"] * 4)
        self.assertIs(self.graph.dispatcher.room, physical)

        await page.locator("[data-action=back]").click()
        await asyncio.wait_for(self.blocked.wait(), 2)
        await home.click()
        await expect(status).to_contain_text("Queue full")
        self.release.set()
        await self.graph.dispatcher.join()
        self.room["name"] = "New room"
        await self.send()
        await home.click()
        await expect(status).to_contain_text("Configuration changed")
        await expect(home).to_be_disabled()
        await page.reload()
        await expect(home).to_be_enabled()
        await expect(room).to_contain_text("New room")
        await page.locator('a[href="/"]').click()
        await expect(page.locator("#save-config")).to_be_enabled()
        await page.locator('a[href="/remote.html"]').click()

        # Corrupt a real HTTP 200 after admission. Even a plausible message
        # cannot confirm a different request or an unsupported outcome.
        for change in (None, {"ok": "true"}, {"error": "Unexpected"}, {"message": None},
                       {"queue_depth": 0}, {"configured": False},
                       {"status": "done"}, {"room": "room-2"}, {"action": "back"}):
            posts = []

            async def corrupt(route):
                posts.append(route.request.url)
                response = await route.fetch(max_retries=0)
                if change is None:
                    await route.fulfill(response=response, body="{")
                else:
                    result = await response.json()
                    await route.fulfill(response=response, json=result | change)

            before = len(self.requests)
            await page.route("**/api/action?*", corrupt)
            await home.click()
            await expect(status).to_contain_text("Admission unknown")
            await expect(home).to_be_disabled()
            await home.evaluate("b => b.click()")
            await page.reload()
            await expect(home).to_be_enabled()
            await page.unroute_all(behavior="wait")
            self.assertEqual(len(posts), 1, change)
            self.assertEqual(self.paths()[before:], [b"POST /keypress/Home"], change)

        for lost in (True, False):
            posts = []
            held = asyncio.Event()
            release = asyncio.Event()

            async def intercept(route):
                posts.append(route.request.url)
                await route.fetch(max_retries=0)
                held.set()
                await release.wait()
                await route.abort()

            before = len(self.requests)
            await page.route("**/api/action?*", intercept)
            await home.click()
            await asyncio.wait_for(held.wait(), 2)
            await expect(home).to_be_disabled()
            await home.evaluate("b => b.click()")
            if lost:
                release.set()
            await expect(status).to_contain_text("Admission unknown")
            release.set()
            await page.unroute_all(behavior="wait")
            await expect(home).to_be_disabled()
            await page.reload()
            await expect(home).to_be_enabled()
            self.assertEqual(len(posts), 1)
            self.assertEqual(self.paths()[before:], [b"POST /keypress/Home"])

        await self.mode(main.RUN)
        before = len(self.requests)
        await home.click()
        await expect(status).to_contain_text("CONFIG")
        await expect(home).to_be_disabled()
        await self.mode(main.CONFIG)
        await page.reload()
        await expect(home).to_be_enabled()
        self.assertEqual(len(self.requests), before)
