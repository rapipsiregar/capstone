"""Real-browser click-through of interactive elements and UI states (antislop R-26, R-27, R-32, R-35)."""


def test_home_search_filter_empty_error_and_keyboard(open_page) -> None:
    page = open_page("#/", 1440)
    page.fill("#qBrandSearch", "tidak-ada-brand-ini")
    page.wait_for_selector("#btnEmptyResetHome")
    page.click("#btnEmptyResetHome")
    page.wait_for_function("document.querySelectorAll('.brand-card').length === 5")
    page.select_option("#selHomeCategory", index=1)
    page.wait_for_function("document.querySelectorAll('.brand-card').length < 5")
    page.select_option("#selHomeCategory", "ALL")
    page.wait_for_function("document.querySelectorAll('.brand-card').length === 5")

    page.focus("#selHomeCategory")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.className") == "brand-card"
    assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle") == "solid"
    page.keyboard.press("Enter")
    page.wait_for_function("location.hash.startsWith('#/brand?name=')")
    assert page.errors == []


def test_home_error_state_can_be_retried(open_page) -> None:
    page = open_page("#/", 390, before=lambda pg: pg.route("**/api/v1/brands*", lambda route: route.abort()))
    page.wait_for_selector("#btnRetryHome")
    page.unroute("**/api/v1/brands*")
    page.click("#btnRetryHome")
    page.wait_for_function("document.querySelectorAll('.brand-card').length === 5")
