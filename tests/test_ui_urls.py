"""Real-browser tests for readable addresses, history, old links, and the missing page."""

import pandas as pd
import pytest

from backend import config
from backend.services.page_urls import product_path
from tests.conftest import WIDTHS
from tests.test_ui_media import assert_no_overflow_or_errors

PRODUCT = "/raiku-beauty/produk/pressed-powder-review"


def at(page, path: str) -> None:
    """Waits until the address bar shows exactly this path, without a hash."""
    page.wait_for_function("p => location.pathname + location.hash === p", arg=path)


def test_clicking_through_and_back_and_forward(open_page) -> None:
    page = open_page("/", 1440)
    page.click(".brand-card:has-text('Raiku Beauty')")
    at(page, "/raiku-beauty/produk")
    page.click(".prod-row:has-text('Pressed Powder')")
    at(page, PRODUCT)
    page.wait_for_selector(".product-verdict")
    page.go_back(); at(page, "/raiku-beauty/produk")
    page.wait_for_selector("#viewBrand .prod-row")
    page.go_back(); at(page, "/")
    page.wait_for_selector("#viewHome .brand-card")
    page.go_forward(); page.go_forward(); at(page, PRODUCT)
    page.wait_for_selector("#viewProduct .product-verdict")
    page.reload(); page.wait_for_selector(".product-verdict")
    assert page.inner_text("#productHeader h1") == "Pressed Powder"
    page.click(".topbar .brand-ident"); at(page, "/")
    assert page.errors == []


@pytest.mark.parametrize("old, new", [
    ("#/", "/"), ("#/brand?name=Raiku%20Beauty", "/raiku-beauty/produk"),
    ("#/product?brand=Raiku%20Beauty&product=Pressed%20Powder", PRODUCT),
])
def test_old_links_still_work(open_page, old, new) -> None:
    page = open_page(old, 1440)
    at(page, new)
    assert page.errors == []


@pytest.mark.parametrize("width", WIDTHS)
def test_missing_page_is_honest_and_leads_home(open_page, width) -> None:
    page = open_page("/raiku-beauty/produk/tidak-ada-review", width)
    page.wait_for_selector("#viewMissing:visible")
    assert "Halaman tidak ditemukan" in page.inner_text("#viewMissing")
    assert not page.locator("#viewHome").is_visible() and not page.locator("#viewProduct").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
    page.click("#viewMissing a"); at(page, "/")
    page.wait_for_selector(".brand-card")


def test_browser_builds_the_same_address_as_the_server(open_page) -> None:
    pairs = pd.read_csv(config.CATALOG_CSV_PATH, usecols=["merek_umkm", "nama_produk"]).drop_duplicates().values.tolist()
    page = open_page("/", 1440)
    assert page.evaluate("rows => rows.map(([b, p]) => Sensereine.productHref(b, p))", pairs) == [product_path(b, p) for b, p in pairs]


def test_ctrl_click_opens_a_new_tab(open_page) -> None:
    page = open_page("/", 1440)
    with page.context.expect_page() as other:
        page.click(".brand-card:has-text('Envygreen')", modifiers=["Control"])
    assert other.value.url.endswith("/envygreen/produk") and page.evaluate("location.pathname") == "/"
    other.value.close()
    assert_no_overflow_or_errors(page)
