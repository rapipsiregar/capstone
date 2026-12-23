from fastapi.testclient import TestClient
from backend.main import app

client = TestClient(app)


def test_read_root_serves_web_dashboard():
    response = client.get("/")
    assert response.status_code == 200
    assert "Sensereine" in response.text
    assert "Brand UMKM Kosmetik Halal" in response.text
    assert "Daftar Brand Kosmetik Lokal" not in response.text


def test_umkm_ui_has_three_level_flow_and_zero_technical_jargon():
    import pathlib
    import re

    res = client.get("/")
    assert res.status_code == 200
    html = res.text
    for view_id in ("viewHome", "viewBrand", "viewProduct"):
        assert view_id in html, f"Missing 3-level view container: {view_id}"
    for removed_el in ("Cari Brand", "btnResetHome", ">Terapkan<", "btnOpenAddModal", "addProductDialog", "Tambah Produk", "Penanda pada teks ulasan", "legend-bar"):
        assert removed_el not in html, f"Removed UI element still present: {removed_el}"

    fe_dir = pathlib.Path(__file__).resolve().parent.parent / "frontend"
    banned = ("partitionshap", "indobert", "focal loss", "confusion matrix", "macro f1")
    fe_files = [n for n in ("index.html", "app.js", "dimension_chart.js", "detail_xai.js", "product_summary.js", "router.js") if (fe_dir / n).exists()]
    for name in fe_files:
        content = (fe_dir / name).read_text(encoding="utf-8")
        visible = re.sub(r"<!--.*?-->|/\*.*?\*/|//[^\n]*", "", content, flags=re.DOTALL)
        assert "—" not in visible, f"Forbidden em-dash found in {name}"
        for term in banned:
            assert term not in visible.lower(), f"Technical jargon '{term}' leaked into {name}"



def test_health_check():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "timestamp" in data


def test_cors_headers():
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200


def test_frontend_copy_uses_only_five_focus_umkm_brands_and_honest_photo_placeholder() -> None:
    """Verifies frontend HTML/JS contains zero legacy non-focus brand examples and honest photo notice."""
    import pathlib

    fe_dir = pathlib.Path(__file__).resolve().parent.parent / "frontend"
    retired = ("wardah", "emina", "azarine", "viva", "skin game")
    for name in ("index.html", "app.js", "detail_xai.js", "product_summary.js"):
        content = (fe_dir / name).read_text(encoding="utf-8")
        low = content.lower()
        for brand in retired:
            assert brand not in low, f"Legacy brand '{brand}' still referenced in frontend/{name}"
    html = (fe_dir / "index.html").read_text(encoding="utf-8")
    assert 'placeholder="Nama Brand"' in html
    assert 'placeholder="Nama Produk"' in html
    detail_js = (fe_dir / "product_summary.js").read_text(encoding="utf-8")
    assert "Foto kemasan belum tersedia" in detail_js


def test_pages_1_2_3_copy_dropdown_styles_and_rating_removal() -> None:
    """Verifies Pages 1-3 copy adjustments, balanced --fs-2 select font-size, and full rating removal."""
    import pathlib

    fe_dir = pathlib.Path(__file__).resolve().parent.parent / "frontend"
    html = (fe_dir / "index.html").read_text(encoding="utf-8")
    app_js = (fe_dir / "app.js").read_text(encoding="utf-8")
    detail_js = (fe_dir / "detail_xai.js").read_text(encoding="utf-8")
    css = (fe_dir / "style.css").read_text(encoding="utf-8")

    # Pages 1 checks
    assert "Klik kartu brand untuk membuka daftar produknya" not in html
    assert "<h1>Brand UMKM Kosmetik Halal</h1>" in html
    assert "<h1>Brand UMKM Kosmetik Halal</h1>" in (fe_dir / "router.js").read_text(encoding="utf-8")
    assert "brand kosmetik lokal Indonesia yang tercatat di data" not in app_js
    assert "UMKM Kosmetik Halal" in app_js
    assert "${fmt(data.brands.length)} dari ${fmt(data.total_brands)} UMKM Kosmetik Halal" in app_js

    # Pages 2 & 3 dropdowns + rating removal
    assert "selBrandSort" not in html and "Ulasan Terbanyak" not in html
    assert "selBrandSort" not in app_js
    assert "(Percaya Tinggi)" not in html and "(Cukup Percaya)" not in html and "(Keluhan / Ragu)" not in html
    assert ">High Trust<" in html and ">Moderate Trust<" in html and ">Low Trust<" in html
    assert "Rata-rata rating" not in detail_js
    assert "Rating " not in detail_js and "Rating " not in app_js
    assert "maskAuthor" in app_js and "maskAuthor" in detail_js

    # Balanced control typography (--fs-2 instead of oversized --fs-3 on input/select)
    ctrl_block = css.split("input, select, textarea", 1)[1].split("}", 1)[0]
    assert "var(--fs-2)" in ctrl_block and "var(--fs-3)" not in ctrl_block


def test_brand_logos_on_page_1_and_product_photos_on_pages_2_and_3(tmp_path) -> None:
    """Verifies /brands serves official brand logos, resolve_photo supports png/jpg/webp, and Pages 1-3 render media."""
    import pathlib
    import backend.api.routes as routes_module

    # Test resolve_photo & resolve_brand_logo across jpg/png/webp
    orig_prod_dir = routes_module.PHOTO_DIR
    orig_brand_dir = getattr(routes_module, "BRAND_LOGO_DIR", "")
    try:
        p_dir = tmp_path / "products"
        b_dir = tmp_path / "brands"
        p_dir.mkdir()
        b_dir.mkdir()
        (p_dir / "raiku-beauty-pressed-powder.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
        (b_dir / "raiku-beauty.jpg").write_bytes(b"\xff\xd8\xfffake")
        routes_module.PHOTO_DIR = str(p_dir)
        routes_module.BRAND_LOGO_DIR = str(b_dir)

        assert routes_module.resolve_photo("Raiku Beauty", "Pressed Powder") == "./images/products/raiku-beauty-pressed-powder.png"
        assert routes_module.resolve_brand_logo("Raiku Beauty") == "./images/brands/raiku-beauty.jpg"
        assert routes_module.resolve_brand_logo("Unknown Brand") is None

        b_res = client.get("/api/v1/brands").json()
        raiku = next(b for b in b_res["brands"] if b["brand_name"] == "Raiku Beauty")
        assert raiku.get("logo") == "./images/brands/raiku-beauty.jpg"
    finally:
        routes_module.PHOTO_DIR = orig_prod_dir
        if orig_brand_dir:
            routes_module.BRAND_LOGO_DIR = orig_brand_dir

    fe_dir = pathlib.Path(__file__).resolve().parent.parent / "frontend"
    app_js = (fe_dir / "app.js").read_text(encoding="utf-8")
    detail_js = (fe_dir / "product_summary.js").read_text(encoding="utf-8")
    css = (fe_dir / "style.css").read_text(encoding="utf-8")

    assert "brand-logo" in app_js and "b.logo" in app_js
    assert "prod-row-thumb" in app_js and "p.photo" in app_js
    assert "Foto belum tersedia" in app_js
    assert "product-thumb" in detail_js and "info.photo" in detail_js
    assert ".brand-logo" in css and ".prod-row-thumb" in css and "object-fit: contain" in css


def test_product_dimensions_panel_slot_and_token_based_bar_styles() -> None:
    """Verifies #productDimensionsPanel sits between #productConclusions and .review-toolbar with token CSS."""
    import pathlib

    fe_dir = pathlib.Path(__file__).resolve().parent.parent / "frontend"
    html = (fe_dir / "index.html").read_text(encoding="utf-8")
    i_conc = html.index('id="productConclusions"')
    i_dims = html.index('id="productDimensionsPanel"')
    i_tool = html.index('class="review-toolbar"')
    assert i_conc < i_dims < i_tool

    css = (fe_dir / "style.css").read_text(encoding="utf-8")
    assert "var(--high-bar)" in css
    assert "var(--low-bar)" in css
    assert "dashed" not in css
    assert "margin-top: auto" not in css
    assert "grid-template-rows: subgrid" in css
    after_root = css.split("}", 1)[1]
    assert "#" not in after_root, "Raw hex color found outside :root tokens in style.css"


def test_dimension_chart_js_is_dynamic_emdash_free_and_wired() -> None:
    """Verifies dimension_chart.js renders 100% dynamically without hardcoded aspect names or em-dashes."""
    import pathlib

    fe_dir = pathlib.Path(__file__).resolve().parent.parent / "frontend"
    chart_path = fe_dir / "dimension_chart.js"
    assert chart_path.exists(), "Missing frontend/dimension_chart.js"
    chart_js = chart_path.read_text(encoding="utf-8")
    assert "Belum dibahas (0 ulasan)" in chart_js
    assert "Kepercayaan tinggi" in chart_js and "Ragu atau keluhan" in chart_js
    assert "—" not in chart_js
    for hardcoded_aspect in ("Sertifikasi Halal", "Transparansi Informasi", "Klaim Produk"):
        assert hardcoded_aspect not in chart_js, f"Hardcoded aspect '{hardcoded_aspect}' in dimension_chart.js"

    html = (fe_dir / "index.html").read_text(encoding="utf-8")
    assert html.index("./dimension_chart.js") < html.index("./detail_xai.js")
    detail_js = (fe_dir / "detail_xai.js").read_text(encoding="utf-8")
    assert "renderProductDimensions" in detail_js


def test_review_cards_render_dynamic_aspect_tags_with_halal_doubt_emphasis() -> None:
    """Verifies detail_xai.js and app.js render deduplicated aspect_tags and .tag-lo for Meragukan Halal."""
    import pathlib

    fe_dir = pathlib.Path(__file__).resolve().parent.parent / "frontend"
    app_js = (fe_dir / "app.js").read_text(encoding="utf-8")
    detail_js = (fe_dir / "detail_xai.js").read_text(encoding="utf-8")
    assert "renderAspectTags" in app_js and "aspect_tags" in app_js
    assert "renderAspectTags" in detail_js and "aspect_tags" in detail_js
    assert "Meragukan Halal" in app_js and "tag-lo" in app_js
    assert "Membahas Halal & BPOM" not in app_js
    assert "Membahas BPOM" not in detail_js
