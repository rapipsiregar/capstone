"""Real-browser layout tests for brand logos and product photos (Task 6.1 to 6.3, finding F3)."""

import pytest

from backend.services.page_urls import brand_path
from tests.conftest import WIDTHS, data_request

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
    page = open_page("/", width)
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


BRANDS = ("Raiku Beauty", "Roro Mendut", "Envygreen", "Kleveru Organics", "Bio Beauty Lab")
LIST_PHOTO = {1440: (120, 150), 768: (120, 150), 390: (96, 120)}


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("brand", BRANDS)
def test_product_list_photos_are_large_portraits(open_page, brand, width) -> None:
    page = open_page(brand_path(brand), width)
    rows, photos = page.evaluate(BOXES, ".prod-row"), page.evaluate(BOXES, ".prod-row-thumb")
    assert rows and photos
    for photo in photos:
        assert (round(photo["w"]), round(photo["h"])) == LIST_PHOTO[width]
    assert page.evaluate("getComputedStyle(document.querySelector('.prod-row-thumb')).objectFit") == "contain"
    for selector in (".prod-main-body", ".prod-explain"):
        assert all(box["w"] >= 200 for box in page.evaluate(BOXES, selector)), f"{selector} squeezed"
    if width == 1440:
        assert len([row for row in rows if row["b"] <= 900]) >= 3
    assert_no_overflow_or_errors(page)


@pytest.mark.parametrize("width", WIDTHS)
def test_missing_product_photo_keeps_the_same_frame(open_page, width) -> None:
    def drop_first_photo(page) -> None:
        def handler(route) -> None:
            body = route.fetch().json()
            body["products"][0]["photo"] = None
            route.fulfill(json=body)
        page.route(data_request("products"), handler)

    page = open_page("/envygreen/produk", width, before=drop_first_photo)
    empty = page.evaluate(BOXES, ".prod-thumb-empty")
    assert len(empty) == 1 and (round(empty[0]["w"]), round(empty[0]["h"])) == LIST_PHOTO[width]
    assert page.inner_text(".prod-thumb-empty") == "Foto belum tersedia"
    assert_no_overflow_or_errors(page)


def test_product_list_does_not_shift_while_photos_load(open_page) -> None:
    held = []
    page = open_page("/", 1440, before=lambda pg: pg.route("**/images/products/*", lambda route: held.append(route)))
    page.evaluate("Sensereine.navigate('/raiku-beauty/produk')")
    page.wait_for_selector(".prod-row-thumb")
    page.wait_for_timeout(300)
    assert held, "photos were not held back"
    before = page.evaluate(BOXES, ".prod-row")
    for route in held:
        route.continue_()
    page.unroute("**/images/products/*")
    page.wait_for_function("() => [...document.querySelectorAll('.prod-row-thumb')].slice(0, 3).every(i => i.naturalWidth > 0)")
    assert page.evaluate(BOXES, ".prod-row") == before
