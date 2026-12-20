"""Optional test. Run with python -m pytest tests/browser_smoke.py after installing Playwright."""

import secrets
import shutil
import socket
import threading
import time

import pytest
import uvicorn

from backend.app import create_app
from backend.password import encode


@pytest.fixture
def dashboard(monkeypatch, tmp_path):
    password = secrets.token_urlsafe(24)
    monkeypatch.setenv("XMR_PASSWORD_HASH", encode(password))
    monkeypatch.setenv("XMR_LOCAL_HTTP", "1")
    monkeypatch.setenv("XMR_DEMO", "1")
    monkeypatch.setenv("XMR_DEMO_DATABASE", str(tmp_path / "demo.sqlite"))
    app = create_app()
    server = uvicorn.Server(uvicorn.Config(app, proxy_headers=False, log_level="error"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        thread = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        thread.start()
        try:
            deadline = time.monotonic() + 30
            while not server.started:
                if not thread.is_alive() or time.monotonic() > deadline:
                    pytest.fail("Demo did not start")
                time.sleep(0.05)
            yield f"http://127.0.0.1:{port}", password
        finally:
            server.should_exit = True
            thread.join(timeout=10)


def test_browser(dashboard):
    from playwright.sync_api import sync_playwright

    url, password = dashboard
    with sync_playwright() as engine:
        browser = engine.chromium.launch(
            executable_path=shutil.which("google-chrome") or shutil.which("chromium")
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.set_default_timeout(30000)
        page.goto(url, wait_until="domcontentloaded")
        page.fill("input[name=password]", password)
        page.click("button")
        page.wait_for_selector("#chart path", state="attached")
        assert page.is_visible("#mode") and page.inner_text("#mode") == "Simulated data"
        for width in [320, 375, 430, 720, 960, 1280]:
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.body.scrollWidth") <= width
        page.click('[data-window="30d"]')
        page.click(".workerName")
        page.select_option("#compare", "XMR-PC-002")
        page.wait_for_selector("#otherFill", state="attached")
        page.locator("#plot").hover()
        page.wait_for_function(
            'document.querySelector("#tooltip").textContent.includes(" / ")'
        )
        page.select_option("#metric", "availability")
        page.select_option("#filter", "inactive")
        assert page.locator("#workerRows .active").count() == 0
        assert page.locator("#workerRows .inactive").count() > 0
        page.click('a[href="#earnings"]')
        page.wait_for_selector("#payments td")
        with page.expect_download() as download:
            page.click("#accountCsv")
        assert "simulated" in download.value.suggested_filename
        export = download.value.path().read_text().splitlines()
        assert export[0].endswith(",source")
        assert len(export) > 1 and all(row.endswith(",simulated") for row in export[1:])
        page.click('a[href="#calculator"]')
        page.fill("input[name=cost]", "0")
        page.click("#scenario button.primary")
        page.wait_for_selector("#scenarioTable td")
        assert page.inner_text("#scenarioTable").count("$0.00") == 5
        page.click("#logout")
        page.wait_for_selector("#login")
        assert not errors
        browser.close()
