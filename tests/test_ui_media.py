"""Real-browser layout tests for brand logos and product photos (Task 6.1 to 6.3, finding F3)."""

import pytest

from tests.conftest import WIDTHS

BOXES = """sel => [...document.querySelectorAll(sel)].filter(e => e.offsetParent).map(e => {
  const r = e.getBoundingClientRect();
  return {x: r.left, y: r.top, w: r.width, h: r.height, r: r.right, b: r.bottom, nw: e.naturalWidth, nh: e.naturalHeight};
})"""


def assert_no_overflow_or_errors(page) -> None:
    """Every checked screen must be free of horizontal overflow and console errors."""
    assert page.evaluate("document.documentElement.scrollWidth - innerWidth") <= 0
    assert page.errors == []


def assert_whole_and_not_upscaled(img) -> None:
    """An image keeps its own proportions and is never drawn larger than its file."""
    assert img["nw"] > 0, "image failed to load"
    assert img["w"] <= img["nw"] + 0.5 and img["h"] <= img["nh"] + 0.5
    assert abs(img["w"] / img["h"] - img["nw"] / img["nh"]) < 0.03


@pytest.mark.parametrize("width", WIDTHS)
def test_home_brand_logos_fill_a_card_wide_area(open_page, width) -> None:
    page = open_page("#/", width)
    areas, logos = page.evaluate(BOXES, ".brand-logo-area"), page.evaluate(BOXES, ".brand-logo")
    cards = page.evaluate(BOXES, ".brand-card")
    assert len(areas) == len(logos) == len(cards) == 5
    for area, logo, card in zip(areas, logos, cards):
        assert 120 <= area["h"] <= 140 and area["w"] >= card["w"] - 3
        assert_whole_and_not_upscaled(logo)
        assert logo["x"] >= area["x"] and logo["r"] <= area["r"] and logo["y"] >= area["y"] and logo["b"] <= area["b"]
        assert max(logo["w"], logo["h"]) >= 90
    for selector in (".brand-card h2", ".brand-card-stats"):
        tops = [round(box["y"]) for box in page.evaluate(BOXES, selector)]
        rows: dict = {}
        for card, top in zip(cards, tops):
            rows.setdefault(round(card["y"]), set()).add(top)
        assert all(len(values) == 1 for values in rows.values()), f"{selector} not aligned: {rows}"
    if width == 1440:
        assert max(card["b"] for card in cards) <= 900
    assert_no_overflow_or_errors(page)
