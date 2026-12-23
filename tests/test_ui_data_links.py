"""Real-browser tests: pages keep working when their data links run out, and never show them in the address bar."""

from tests.conftest import data_request

PRODUCT = "/raiku-beauty/produk/pressed-powder-review"


def test_page_only_asks_through_random_links(open_page, live_url) -> None:
    asked = []
    page = open_page(PRODUCT, 1440, before=lambda p: p.on("request", lambda r: asked.append(r.url)))
    page.wait_for_selector(".product-verdict")
    own = [u for u in asked if u.startswith(live_url)]
    assert any(data_request("product-detail")(u) for u in own) and not any("/api/" in u for u in own)
    assert page.evaluate("location.pathname") == PRODUCT and page.errors == []


def test_open_page_renews_links_before_they_expire(open_page) -> None:
    page = open_page("/", 1440)
    page.evaluate("() => { const t = Date.now() + 31 * 60000; Date.now = () => t; }")
    page.click(".brand-card:has-text('Raiku Beauty')")
    page.wait_for_selector("#viewBrand .prod-row")
    assert page.errors == []


def test_page_recovers_when_the_server_no_longer_knows_its_links(open_page, monkeypatch) -> None:
    from backend.api import data_links

    page = open_page("/", 1440)
    monkeypatch.setattr(data_links, "_SECRET", b"rahasia sesudah server dinyalakan ulang")
    page.click(".brand-card:has-text('Raiku Beauty')")
    page.wait_for_selector("#viewBrand .prod-row")
    assert page.locator("#viewMissing").is_hidden()


def test_too_many_requests_is_explained(open_page) -> None:
    page = open_page("/", 390, before=lambda p: p.route(data_request("brands"), lambda r: r.fulfill(status=429, json={})))
    page.wait_for_selector("#btnRetryHome")
    assert "terlalu banyak permintaan, tunggu sebentar" in page.inner_text("#viewHome")
