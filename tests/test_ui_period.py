"""Real-browser tests for the review period filter on the product page (Task 4.3)."""

import json
from urllib.parse import quote
from urllib.request import urlopen

import pandas as pd
import pytest

from backend import config
from backend.services.page_urls import product_path
from tests.conftest import WIDTHS, data_request, data_url
from tests.test_ui_media import assert_no_overflow_or_errors

QUERY = f"brand={quote('Envygreen')}&product={quote('Comedo Mask')}"
ROUTE = product_path("Envygreen", "Comedo Mask")


@pytest.mark.parametrize("width", WIDTHS)
def test_summary_chart_and_list_change_together(open_page, live_url, width) -> None:
    with urlopen(f"{data_url(live_url, 'product-detail')}?{QUERY}&start_date=2020-01-01&end_date=2020-12-31") as res:
        wanted = json.load(res)
    total = wanted["product_info"]["total_reviews"]
    page = open_page(ROUTE, width)
    assert page.locator("#selPeriod option").all_inner_texts()[1:] == [f"Tahun {y}" for y in wanted["period"]["available_years"]]
    assert page.locator("#selPeriod").bounding_box()["height"] >= 44
    page.select_option("#selPeriod", "2020")
    page.wait_for_function("n => document.querySelector('.product-title .muted').textContent.includes(n)", arg=f"{total} ulasan")
    page.wait_for_function("n => document.querySelector('#productReviewsHeading').textContent.includes(n)", arg=f"({total} Ulasan)")
    assert f"pada {total} ulasan" in page.inner_text("#productDimensionsPanel .panel-head")
    first_dimension = wanted["product_info"]["trust_dimensions"][0]["discussed_count"]
    assert f"Dibahas pada {first_dimension} ulasan" in page.locator(".dim-meta").first.inner_text()
    assert page.input_value("#selPeriod") == "2020"
    assert_no_overflow_or_errors(page)


@pytest.mark.parametrize("width", WIDTHS)
def test_period_without_reviews_is_honest_and_reversible(open_page, width) -> None:
    page = open_page(ROUTE, width)
    page.evaluate("document.getElementById('selPeriod').add(new Option('Tahun 2017', '2017'))")  # a list that went stale
    page.select_option("#selPeriod", "2017")
    page.wait_for_selector("#emptyPeriod")
    assert "Belum ada ulasan Comedo Mask pada tahun 2017" in page.inner_text("#emptyPeriod")
    assert not page.locator("#productDimensionsPanel").is_visible() and page.locator("#productConclusions .panel").count() == 0
    assert "Belum ada ulasan pada periode ini" in page.inner_text("#reviewList")
    assert "null" not in page.inner_text("#viewProduct") and "NaN" not in page.inner_text("#viewProduct")
    assert_no_overflow_or_errors(page)
    page.click("#btnAllPeriods")
    page.wait_for_selector(".product-verdict")
    assert page.input_value("#selPeriod") == "" and page.locator("#productDimensionsPanel").is_visible()


@pytest.mark.parametrize("brand, product", [("Raiku Beauty", "Pressed Powder"), ("Envygreen", "Comedo Mask"), ("Bio Beauty Lab", "Capsibright Elixir Radiance Serum")])
def test_every_offered_year_shows_reviews(open_page, brand, product) -> None:
    rows = pd.read_csv(config.CATALOG_CSV_PATH, usecols=["merek_umkm", "nama_produk", "waktu_timestamp"])
    rows = rows[(rows["merek_umkm"] == brand) & (rows["nama_produk"] == product)]
    counts = pd.to_datetime(rows["waktu_timestamp"], unit="s", utc=True).dt.tz_convert("Asia/Jakarta").dt.year.value_counts()
    page = open_page(product_path(brand, product), 1440)
    page.set_default_timeout(30_000)
    assert page.locator("#selPeriod option").all_inner_texts() == ["Semua periode"] + [f"Tahun {y}" for y in sorted(counts.index, reverse=True)]
    for year, total in counts.items():
        page.select_option("#selPeriod", str(year))
        page.wait_for_function("n => document.querySelector('#productReviewsHeading').textContent.includes(n)", arg=f"({total} Ulasan)")
        page.wait_for_selector("#reviewList .review-card")
        assert page.locator("#emptyPeriod").count() == 0
    assert_no_overflow_or_errors(page)


def test_years_of_the_previous_product_are_gone_while_the_next_one_loads(open_page) -> None:
    page = open_page(ROUTE, 1440)
    page.route(data_request("product-detail"), lambda route: None)
    page.evaluate("Sensereine.navigate('/raiku-beauty/produk/pressed-powder-review')")
    page.wait_for_function("() => document.querySelector('#selPeriod').options.length === 1")
    page.unroute(data_request("product-detail"))


def test_period_resets_when_another_product_is_opened(open_page) -> None:
    page = open_page(ROUTE, 1440)
    page.select_option("#selPeriod", "2020")
    page.wait_for_function("() => document.querySelector('.product-title .muted').textContent.includes('33 ulasan')")
    page.evaluate("Sensereine.navigate('/raiku-beauty/produk/pressed-powder-review')")
    page.wait_for_function("() => document.querySelector('#productHeader h1').textContent === 'Pressed Powder' && document.querySelector('.product-verdict')")
    assert page.input_value("#selPeriod") == "" and "591 ulasan" in page.inner_text(".product-title .muted")
