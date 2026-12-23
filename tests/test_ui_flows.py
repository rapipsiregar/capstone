"""Real-browser click-through of interactive elements and UI states (antislop R-26, R-27, R-32, R-35)."""

from tests.conftest import data_request


def test_home_search_filter_empty_error_and_keyboard(open_page) -> None:
    page = open_page("/", 1440)
    page.fill("#qBrandSearch", "tidak-ada-brand-ini")
    page.wait_for_selector("#btnEmptyResetHome")
    page.click("#btnEmptyResetHome")
    page.wait_for_function("() => document.querySelectorAll('.brand-card').length === 5")
    page.select_option("#selHomeCategory", index=1)
    page.wait_for_function("() => document.querySelectorAll('.brand-card').length < 5")
    page.select_option("#selHomeCategory", "ALL")
    page.wait_for_function("() => document.querySelectorAll('.brand-card').length === 5")

    page.focus("#selHomeCategory")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className") == "brand-card"
    assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle") == "solid"
    page.keyboard.press("Enter")
    page.wait_for_function("() => location.pathname.endsWith('/produk')")
    assert page.errors == []


def test_home_error_state_can_be_retried(open_page) -> None:
    page = open_page("/", 390, before=lambda pg: pg.route(data_request("brands"), lambda route: route.abort()))
    page.wait_for_selector("#btnRetryHome")
    page.unroute(data_request("brands"))
    page.click("#btnRetryHome")
    page.wait_for_function("() => document.querySelectorAll('.brand-card').length === 5")


def test_brand_search_category_and_open_product_by_keyboard(open_page) -> None:
    page = open_page("/envygreen/produk", 768)
    page.fill("#qBrandProdSearch", "produk-yang-tidak-ada")
    page.wait_for_selector("text=Tidak ada produk pada filter ini")
    page.fill("#qBrandProdSearch", "")
    page.wait_for_selector(".prod-row")
    page.select_option("#selBrandCategory", "Toner")
    page.wait_for_function("() => [...document.querySelectorAll('.prod-meta')].every(e => e.textContent.startsWith('Toner'))")
    page.select_option("#selBrandCategory", "ALL")
    page.wait_for_selector("#brandProductPager button[data-pg='2']")
    page.click("#brandProductPager button[data-pg='2']")
    page.wait_for_selector("text=Halaman 2 dari")
    page.wait_for_selector(".prod-row")
    page.locator(".prod-row").first.focus()
    page.keyboard.press("Enter")
    page.wait_for_function("() => location.pathname.endsWith('-review')")
    assert page.errors == []
