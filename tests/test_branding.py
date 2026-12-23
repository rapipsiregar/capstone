"""The Sensereine name and logo on every page; the trust colors stay as they were."""

from pathlib import Path
import re

import pytest

from tests.conftest import WIDTHS

ROOT = Path(__file__).resolve().parent.parent
NAVY = "rgb(34, 48, 74)"
PAGES = {
    "": "Sensereine | Brand UMKM Kosmetik Halal",
    "raiku-beauty/produk": "Raiku Beauty | Sensereine",
    "raiku-beauty/produk/pressed-powder-review": "Pressed Powder (Raiku Beauty) | Sensereine",
    "alamat-yang-tidak-ada": "Halaman tidak ditemukan | Sensereine",
}


def test_old_name_is_gone_from_the_whole_program():
    """Code, tests, scripts, and living documents use the new name; docs/log keeps the history as it was."""
    old = re.compile("cha" + r"rm(?!ing|s\b)", re.IGNORECASE)
    files = [f for folder in ("frontend", "backend", "scripts", "tests") for f in (ROOT / folder).rglob("*") if f.suffix in {".html", ".css", ".js", ".svg", ".py"}]
    files += [*ROOT.glob("*.md"), ROOT / ".env.example", *(ROOT / "docs").glob("*.md"), *(ROOT / "docs" / "usabilitas").glob("*.html"), ROOT / "models" / "efficiency_benchmark.json"]
    assert [str(f.relative_to(ROOT)) for f in files if old.search(f.read_text(encoding="utf-8"))] == []
    assert [f.name for f in (ROOT / "docs").rglob("*") if "log" not in f.parts and old.search(f.name)] == []


def test_trust_colors_did_not_follow_the_brand_color():
    """Green, ochre, and red carry meaning, so the brand must not touch them."""
    css = (ROOT / "frontend" / "style.css").read_text(encoding="utf-8")
    for token in ("--high: #2B6A4E", "--mod: #825B14", "--low: #993B3B", "--high-bar: #3A7D5E", "--mod-bar: #AD7E24", "--low-bar: #B24C4C"):
        assert token in css


@pytest.mark.parametrize("width", WIDTHS)
def test_name_and_logo_show_on_every_page(browser, live_url, width):
    """The header fits, the logo file loads, and the browser tab carries the new name."""
    page = browser.new_page(viewport={"width": width, "height": WIDTHS[width]})
    try:
        for path, title in PAGES.items():
            page.goto(live_url + path)
            page.wait_for_load_state("networkidle")
            assert page.title() == title
            name = page.locator(".brand-title")
            assert name.inner_text() == "Sensereine"
            assert "Gilda Display" in name.evaluate("e => getComputedStyle(e).fontFamily")
            assert name.evaluate("e => getComputedStyle(e).color") == NAVY
            logo = page.locator(".brand-ident img")
            assert logo.evaluate("e => e.complete && e.naturalWidth > 0") and logo.bounding_box()["width"] == 36
            assert page.locator(".brand-ident").bounding_box()["height"] >= 44
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        page.close()
