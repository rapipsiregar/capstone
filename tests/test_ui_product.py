"""Real-browser layout tests for the product page top panel (Task 6.3, finding F3)."""

import pytest

from tests.conftest import WIDTHS, data_request
from tests.test_ui_media import BOXES, assert_no_overflow_or_errors, assert_whole_and_not_upscaled

DETAIL_PHOTO = {1440: (240, 300), 768: (200, 250), 390: (160, 200)}
SMALLEST = "/envygreen/produk/bounce-glow-overnight-mask-review"
LARGE = "/raiku-beauty/produk/pressed-powder-review"


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("route", (SMALLEST, LARGE), ids=("smallest", "large"))
def test_product_page_photo_sits_beside_name_and_verdict(open_page, route, width) -> None:
    page = open_page(route, width)
    page.wait_for_selector(".product-photo img")
    frame, photo = page.evaluate(BOXES, ".product-photo")[0], page.evaluate(BOXES, ".product-thumb")[0]
    assert (round(frame["w"]), round(frame["h"])) == DETAIL_PHOTO[width]
    assert_whole_and_not_upscaled(photo)
    title = page.evaluate(BOXES, "#productHeader h1")[0]
    assert title["x"] >= frame["r"] and frame["y"] <= title["y"] < frame["b"]
    verdict = page.evaluate(BOXES, ".product-verdict .stat-val")
    assert len(verdict) == 3
    if width != 390:
        assert all(value["b"] <= WIDTHS[width] and value["x"] >= frame["r"] for value in verdict)
        assert verdict[0]["y"] < frame["b"], "verdict must sit beside the photo, not below it"
    assert_no_overflow_or_errors(page)


@pytest.mark.parametrize("width", WIDTHS)
def test_product_without_photo_uses_the_full_panel_width(open_page, width) -> None:
    def drop_photo(page) -> None:
        def handler(route) -> None:
            body = route.fetch().json()
            body["product_info"]["photo"] = None
            route.fulfill(json=body)
        page.route(data_request("product-detail"), handler)

    page = open_page(LARGE, width, before=drop_photo)
    page.wait_for_selector(".product-verdict")
    assert page.locator(".product-photo").count() == 0
    panel, verdict = page.evaluate(BOXES, "#productHeader")[0], page.evaluate(BOXES, ".product-verdict")[0]
    assert verdict["w"] >= panel["w"] - 50
    assert "Foto kemasan belum tersedia" in page.inner_text("#productHeader")
    assert_no_overflow_or_errors(page)


def test_product_filters_pager_and_breadcrumb_work(open_page) -> None:
    page = open_page(LARGE, 768)
    page.select_option("#selDetailTrust", "Low Trust")
    page.wait_for_function("() => [...document.querySelectorAll('#reviewList .review-card')].length > 0 && document.querySelector('#reviewPager').hidden")
    page.select_option("#selDetailTrust", "")
    page.wait_for_selector("#reviewPager button[data-pg='2']")
    page.click("#reviewPager button[data-pg='2']")
    page.wait_for_selector("text=Halaman 2 dari")
    page.check("#chkDetailClaim")
    page.wait_for_function("() => document.querySelector('#productReviewsHeading').textContent.includes('(8 Ulasan)') || document.querySelectorAll('#reviewList .review-card').length <= 8")
    page.click("#crumbProdBrandLink")
    page.wait_for_function("() => location.pathname === '/raiku-beauty/produk'")
    assert page.errors == []


def test_product_error_state_shows_no_stale_conclusion_and_can_retry(open_page) -> None:
    page = open_page(SMALLEST, 390)
    page.wait_for_selector(".product-verdict")
    page.route(data_request("product-detail"), lambda route: route.abort())
    page.evaluate("Sensereine.navigate('/raiku-beauty/produk/pressed-powder-review')")
    page.wait_for_selector("#btnRetryProd")
    assert page.locator(".product-verdict").count() == 0
    page.unroute(data_request("product-detail"))
    page.click("#btnRetryProd")
    page.wait_for_selector(".product-verdict")
