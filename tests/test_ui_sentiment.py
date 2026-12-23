"""Real-browser tests for the sentiment panel and the system certainty on review cards (Task 4.2)."""

import json
import re
from urllib.parse import quote
from urllib.request import urlopen

import pytest

from backend.services.page_urls import product_path

from tests.conftest import WIDTHS, data_request, data_url
from tests.test_ui_media import BOXES, assert_no_overflow_or_errors

BRAND, PRODUCT = "Raiku Beauty", "Pressed Powder"
ROUTE = product_path(BRAND, PRODUCT)


def _comma(value: float) -> str:
    """Formats a number the way the page must show it."""
    return f"{value:.1f}".replace(".", ",") + "%"


@pytest.mark.parametrize("width", WIDTHS)
def test_panel_shows_exactly_what_the_api_reports(open_page, live_url, width) -> None:
    with urlopen(f"{data_url(live_url, 'product-detail')}?brand={quote(BRAND)}&product={quote(PRODUCT)}") as res:
        body = json.load(res)
    info = body["product_info"]
    page = open_page(ROUTE, width)
    page.wait_for_selector("#sentimentPanel")
    assert page.locator("#sentimentPanel .stat-val").all_inner_texts() == [_comma(v) for v in info["sentiment_pct"].values()]
    text = page.inner_text("#sentimentPanel")
    assert info["dominant_aspect"]["name"] in text and _comma(info["dominant_aspect"]["pct"]) in text
    first = page.locator(".review-certainty").first.inner_text()
    assert _comma(body["reviews"][0]["confidence"] * 100) in first and body["reviews"][0]["sentiment_label"] in first
    assert "bukan tingkat kepercayaan publik" in page.inner_text(".certainty-note")
    halal, mood = page.evaluate(BOXES, "#productConclusions > .panel")
    assert (abs(halal["y"] - mood["y"]) < 2) == (width == 1440), "side by side only on wide screens"
    if width == 1440:
        first_line = page.evaluate(BOXES, "#productConclusions .summary-stack")
        assert abs(first_line[0]["y"] - first_line[1]["y"]) < 2, "the text of both panels starts at the same height"
    assert_no_overflow_or_errors(page)


def test_missing_sentiment_is_said_openly(open_page) -> None:
    def drop(page) -> None:
        """Answers as the API does when the sentiment model has not read the reviews."""
        def handler(route) -> None:
            body = route.fetch().json()
            body["product_info"].update(sentiment_counts={"Positif": 0, "Netral": 0, "Negatif": 0}, sentiment_analyzed=0,
                                        sentiment_pct={"Positif": None, "Netral": None, "Negatif": None}, dominant_aspect=None)
            for review in body["reviews"]:
                review.update(confidence=None, sentiment_label=None, sentiment_confidence=None)
            route.fulfill(json=body)
        page.route(data_request("product-detail"), handler)

    page = open_page(ROUTE, 390, before=drop)
    page.wait_for_selector("#sentimentPanel")
    text = page.inner_text("#sentimentPanel")
    assert "belum dianalisis" in text and "Belum ada aspek" in text and not re.search(r"\d%|null|NaN", text)
    assert page.locator(".review-certainty").count() == 0
