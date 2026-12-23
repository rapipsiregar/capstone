"""Real-browser tests for dropdown arrow spacing and the sharpness of the brand logos."""

import pytest

from tests.conftest import WIDTHS
from tests.test_ui_media import assert_no_overflow_or_errors

SELECTS = """() => [...document.querySelectorAll('select')].filter(e => e.offsetParent).map(e => {
  const s = getComputedStyle(e);
  return {id: e.id, own: s.appearance === 'none' && s.backgroundImage !== 'none',
          left: parseFloat(s.paddingLeft), right: parseFloat(s.paddingRight), arrow: s.backgroundPositionX};
})"""


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("route", ["#/", "#/brand?name=Envygreen", "#/product?brand=Envygreen&product=Comedo%20Mask"])
def test_dropdown_arrow_sits_as_far_from_the_edge_as_the_text(open_page, route, width) -> None:
    page = open_page(route, width)
    selects = page.evaluate(SELECTS)
    assert selects
    for item in selects:
        assert item["own"], item
        assert item["arrow"] == f"calc(100% - {item['left']:g}px)", item
        assert item["right"] >= item["left"] + 12 + 6, item
    assert_no_overflow_or_errors(page)


def test_roro_mendut_logo_stays_sharp_on_dense_screens(open_page) -> None:
    page = open_page("#/", 1440)
    logo = page.locator(".brand-logo[alt='Logo Roro Mendut']").evaluate("e => [e.naturalWidth, e.getBoundingClientRect().width]")
    assert logo[0] >= 2 * logo[1] and logo[1] >= 200
