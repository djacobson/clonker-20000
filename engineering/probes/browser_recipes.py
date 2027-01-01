"""Offline recipe catalog, download and editor regression with local Chromium."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from tempfile import TemporaryDirectory
from threading import Thread
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright

from clonker import config_json
from clonker.devices.device_types import DEVICE_TYPES

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "recipes"
URL = "https://djacobson.github.io/clonker-20000/"


def check(browser, local):
    catalog = json.loads((SITE / "index.json").read_text())["recipes"]
    files = {entry["file"] for entry in catalog}
    assert files and all(Path(name).name == name and name.endswith(".json") for name in files)
    assert {p.name for p in SITE.iterdir()} == files | {"index.html", "index.json", "README.md"}
    initial = config_json.from_json((SITE / catalog[-1]["file"]).read_bytes())
    revision = config_json.revision(initial)
    context = browser.new_context()
    unexpected = []

    def serve(route):
        request = route.request
        if request.method == "GET":
            if request.url == "http://editor.test/":
                return route.fulfill(path=ROOT / "clonker/www/index.html")
            if request.url == "http://editor.test/api/config":
                return route.fulfill(json=dict(initial, device_types=DEVICE_TYPES,
                                               revision=revision, filesystem_writable=True))
            if request.url == URL:
                return route.fulfill(status=302, headers={"Location": local})
            if request.url.startswith(local):
                return route.continue_()
        unexpected.append(request.url)
        route.abort()

    context.route("**/*", serve)
    editor = context.new_page()
    editor.goto("http://editor.test/")
    expect(editor.locator("#save-config")).to_be_enabled()
    with context.expect_page() as opened:
        editor.get_by_role("link", name="Browse Recipes").click()
    page = opened.value
    expect(page).to_have_url(local)
    expect(page.locator("h1")).to_have_text("THE CLONKER 20000")
    for i, entry in enumerate(catalog):
        page.select_option("#choice", str(i))
        expect(page.locator("#title")).to_have_text(entry["title"])
        expect(page.locator("#rooms li")).to_have_text(entry["rooms"])
        expect(page.locator("#actions li")).to_have_text(entry["custom_actions"])
        page.click("#preview")
        expect(page.locator("#json")).to_be_visible()
        with page.expect_download() as pending:
            page.click("#download")
        download = pending.value
        assert download.suggested_filename == entry["file"]
        raw = download.path().read_bytes()
        assert raw == (SITE / entry["file"]).read_bytes()
        data = config_json.from_json(raw)
        assert data == json.loads(page.inner_text("#json"))
        assert config_json.from_json(config_json.to_json(data)) == data
        for room in data["rooms"].values():
            assert not set(room["actions"]).intersection(a["id"] for a in room["custom_actions"])
            for device in room["devices"].values():
                assert not device["endpoint"] or device["endpoint"].startswith("192.0.2.")
                if "client_key" in device:
                    assert device["client_key"] == "PASTE_OR_PAIR_CLIENT_KEY_HERE"
        upload = dict(name=entry["file"], mimeType="application/json", buffer=raw)
        before = editor.evaluate("model")
        editor.once("dialog", lambda dialog: dialog.dismiss())
        editor.set_input_files("#recipe-file", upload)
        editor.wait_for_function("!busy")
        assert editor.evaluate("model") == before
        editor.once("dialog", lambda dialog: dialog.accept())
        editor.set_input_files("#recipe-file", upload)
        expect(editor.locator("#recipe-status")).to_contain_text("Loaded " + entry["file"])
        assert editor.evaluate("validate(model)") == data
        assert editor.evaluate("revision") == revision
        print("PASS", entry["file"])
    assert not unexpected, unexpected
    context.close()


if __name__ == "__main__":
    with TemporaryDirectory() as root, sync_playwright() as playwright:
        shutil.copytree(SITE, Path(root) / "clonker-20000")
        handler = partial(SimpleHTTPRequestHandler, directory=root)
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            check(playwright.chromium.launch(executable_path=shutil.which("chromium")),
                  f"http://127.0.0.1:{server.server_port}/clonker-20000/")
