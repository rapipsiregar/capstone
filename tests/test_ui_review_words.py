"""Real-browser tests for the deciding words inside a review card (Task 3.2)."""

import pytest

from tests.conftest import WIDTHS, data_request
from tests.test_ui_media import assert_no_overflow_or_errors

ROUTE = "/raiku-beauty/produk/pressed-powder-review"
ANSWER = {"status": "success", "review_id": "x", "explanations": [
    {"target": "sentiment", "label": "Positif", "confidence": 0.98, "strengthens": ["cerah", "lembut"], "weakens": ["lengket"]},
    {"target": "aspect", "label": "Kualitas", "confidence": 0.9, "strengthens": ["halus"], "weakens": []},
]}


@pytest.mark.parametrize("width", WIDTHS)
def test_words_load_only_when_the_reader_opens_them(open_page, width) -> None:
    asked = []

    def answer(route) -> None:
        asked.append(route.request.url)
        route.fulfill(json=ANSWER)

    page = open_page(ROUTE, width, before=lambda p: p.route(data_request("review-words"), answer))
    page.wait_for_selector(".review-card details.word-details")
    assert asked == []
    first = page.locator(".review-card details.word-details").first
    first.locator("summary").click()
    first.locator("table").wait_for()
    text = first.inner_text()
    assert "Sentimen Positif" in text and "Aspek Kualitas" in text
    assert "cerah" in text and "lengket" in text
    assert first.locator("summary").bounding_box()["height"] >= 44
    first.locator("summary").click(); first.locator("summary").click()
    assert len(asked) == 1, "an opened card must not ask twice"
    assert_no_overflow_or_errors(page)


def test_words_error_can_be_retried(open_page) -> None:
    page = open_page(ROUTE, 390, before=lambda p: p.route(data_request("review-words"), lambda r: r.abort()))
    first = page.locator(".review-card details.word-details").first
    first.locator("summary").click()
    first.locator("button").wait_for()
    page.unroute(data_request("review-words"))
    page.route(data_request("review-words"), lambda r: r.fulfill(json=ANSWER))
    first.locator("button").click()
    first.locator("table").wait_for()


def test_review_without_detected_aspect_says_so(open_page) -> None:
    only = {**ANSWER, "explanations": ANSWER["explanations"][:1]}
    page = open_page(ROUTE, 390, before=lambda p: p.route(data_request("review-words"), lambda r: r.fulfill(json=only)))
    first = page.locator(".review-card details.word-details").first
    first.locator("summary").click()
    first.locator("table").wait_for()
    assert "Tidak ada aspek yang terdeteksi" in first.inner_text()


@pytest.mark.parametrize("missing,shown,hidden", [
    (["sentiment", "aspect"], "Kata penentu sentimen dan aspek belum tersedia untuk ulasan ini.", "table"),
    (["aspect"], "Kata penentu aspek belum tersedia untuk ulasan ini.", "button"),
])
def test_words_that_are_not_stored_are_named_as_missing(open_page, missing, shown, hidden) -> None:
    kept = [e for e in ANSWER["explanations"] if e["target"] not in missing]
    answer = {**ANSWER, "explanations": kept, "missing": missing}
    page = open_page(ROUTE, 390, before=lambda p: p.route(data_request("review-words"), lambda r: r.fulfill(json=answer)))
    first = page.locator(".review-card details.word-details").first
    first.locator("summary").click()
    first.locator(".word-body p", has_text=shown).wait_for()
    assert first.locator(hidden).count() == 0
    assert "Tidak ada aspek yang terdeteksi" not in first.inner_text()
    assert_no_overflow_or_errors(page)
