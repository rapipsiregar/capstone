"""Real-browser tests: model numbers use decimal commas and missing analysis is said openly (Task 4.1, finding F4)."""

import re

import pytest

from tests.conftest import WIDTHS
from tests.test_ui_media import assert_no_overflow_or_errors

PRODUCT = "#/product?brand=Raiku%20Beauty&product=Pressed%20Powder"
BRAND = "#/brand?name=Kleveru%20Organics"
NO_TRUST = {"trust_counts": {"High Trust": 0, "Moderate Trust": 0, "Low Trust": 0}, "dominant_trust": None,
            "analyzed_reviews": 0, "high_trust_pct": None, "moderate_trust_pct": None, "low_trust_pct": None}


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("route,ready", [(PRODUCT, ".product-verdict"), (BRAND, ".prod-row")])
def test_percentages_use_a_decimal_comma(open_page, route, ready, width) -> None:
    page = open_page(route, width)
    page.wait_for_selector(ready)
    shown = page.evaluate("[...document.querySelectorAll('.stat-val, .trust-nums, .prod-explain p, .product-notes, .dim-panel')].map(e => e.innerText).join(' ')")
    assert re.search(r"\d,\d%", shown) and not re.search(r"\d\.\d%", shown)
    assert_no_overflow_or_errors(page)


def test_product_without_predictions_is_not_shown_as_high_trust(open_page) -> None:
    def drop_predictions(page) -> None:
        """Answers as the API does when no review has been analysed yet."""
        def handler(route) -> None:
            body = route.fetch().json()
            body["product_info"].update(NO_TRUST)
            for review in body["reviews"]:
                review.update(trust_label=None, xai_summary="", top_high_words=[], top_low_words=[])
            route.fulfill(json=body)
        page.route("**/api/v1/product-detail?*", handler)

    page = open_page(PRODUCT, 390, before=drop_predictions)
    page.wait_for_selector(".review-card")
    assert "Belum dianalisis" in page.inner_text(".product-verdict-head")
    assert "null" not in page.inner_text("#viewProduct")
    assert page.locator(".review-card .tag-hi, .review-card .tag-md, .review-card .tag-lo").count() == 0
    assert "belum dianalisis" in page.locator(".review-reason").first.inner_text()
    assert_no_overflow_or_errors(page)


def test_dimension_chart_tells_how_many_reviews_have_no_clear_direction(open_page) -> None:
    def add_undirected(page) -> None:
        """Marks part of the first dimension as mentioned without a direction."""
        def handler(route) -> None:
            body = route.fetch().json()
            body["product_info"]["trust_dimensions"][0]["undirected_count"] = 4
            route.fulfill(json=body)
        page.route("**/api/v1/product-detail?*", handler)

    page = open_page(PRODUCT, 390, before=add_undirected)
    page.wait_for_selector(".dim-col")
    assert "4 tanpa arah jelas" in page.locator(".dim-meta").first.inner_text()
