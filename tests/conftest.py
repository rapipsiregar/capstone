"""Shared live-server and real-browser fixtures for UI layout tests (AGENTS.md §8)."""

import socket
import threading
import time

import pytest

WIDTHS = {1440: 900, 768: 1024, 390: 844}


@pytest.fixture(scope="session")
def live_url():
    """Serves the real app and data/used/ catalog on a free local port."""
    import uvicorn
    from backend.main import app

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}/"
    server.should_exit = True
    thread.join(timeout=5)


@pytest.fixture(scope="session")
def browser():
    """Launches one headless Chromium for the whole test session."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        instance = pw.chromium.launch()
        yield instance
        instance.close()


@pytest.fixture()
def open_page(browser, live_url):
    """Returns open(route, width) giving a settled page that records console and layout-shift data."""
    pages = []

    def record_own_error(page, msg) -> None:
        """Keeps console errors from this app; a flaky external font download says nothing about it."""
        source = str((msg.location or {}).get("url") or "")
        if msg.type == "error" and (not source.startswith("http") or source.startswith(live_url)):
            page.errors.append(msg.text)

    def _open(route: str, width: int, before=None):
        page = browser.new_page(viewport={"width": width, "height": WIDTHS[width]})
        page.set_default_timeout(10_000)
        page.errors = []
        page.on("pageerror", lambda exc: page.errors.append(str(exc)))
        page.on("console", lambda msg: record_own_error(page, msg))
        if before:
            before(page)
        page.goto(live_url + route)
        page.wait_for_load_state("networkidle")
        pages.append(page)
        return page

    yield _open
    for page in pages:
        page.close()
