"""TDD tests: readable page addresses such as /raiku-beauty/produk/pressed-powder-review."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from backend import config
from backend.main import app
from backend.services.page_urls import brand_path, product_path, resolve_page

client = TestClient(app)
PAIRS = pd.read_csv(config.CATALOG_CSV_PATH, usecols=["merek_umkm", "nama_produk"]).drop_duplicates()


def test_requested_address_format():
    assert brand_path("Raiku Beauty") == "/raiku-beauty/produk"
    assert product_path("Raiku Beauty", "Pressed Powder") == "/raiku-beauty/produk/pressed-powder-review"


def test_every_brand_and_product_has_its_own_address_that_leads_back_to_it():
    paths = [product_path(b, p) for b, p in PAIRS.values]
    assert len(set(paths)) == len(PAIRS)
    for (brand, product), path in zip(PAIRS.values, paths):
        assert resolve_page(PAIRS, path) == {"path": path, "brand_name": brand, "product_name": product}
    for brand in PAIRS["merek_umkm"].unique():
        assert resolve_page(PAIRS, brand_path(brand)) == {"path": brand_path(brand), "brand_name": brand, "product_name": None}


@pytest.mark.parametrize("path", ["/", "/raiku-beauty/produk", "/raiku-beauty/produk/pressed-powder-review"])
def test_pages_open_directly_and_after_refresh(path):
    res = client.get(path, follow_redirects=False)
    assert res.status_code == 200 and 'id="viewProduct"' in res.text and '<base href="/">' in res.text


@pytest.mark.parametrize("path, target", [
    ("/raiku-beauty", "/raiku-beauty/produk"), ("/Raiku-Beauty/produk/", "/raiku-beauty/produk"),
    ("/raiku-beauty/produk/Pressed-Powder-Review", "/raiku-beauty/produk/pressed-powder-review"),
])
def test_near_miss_addresses_go_to_the_right_page(path, target):
    res = client.get(path, follow_redirects=False)
    assert res.status_code == 307 and res.headers["location"] == target


@pytest.mark.parametrize("path", ["/merek-lain/produk", "/raiku-beauty/produk/tidak-ada-review", "/envygreen/produk/pressed-powder-review", "/raiku-beauty/produk/pressed-powder"])
def test_unknown_pages_answer_404_with_the_dashboard_shell(path):
    res = client.get(path)
    assert res.status_code == 404 and 'id="viewMissing"' in res.text
    assert client.get("/api/v1/page", params={"path": path}).status_code == 404


def test_assets_api_and_docs_are_not_captured():
    assert client.get("/style.css").headers["content-type"].startswith("text/css")
    assert client.get("/docs").status_code == 200
    for missing in ("/tidak-ada.js", "/images/products/tidak-ada.png", "/api/v1/tidak-ada"):
        res = client.get(missing)
        assert res.status_code == 404 and res.headers["content-type"] == "application/json"
    detail = client.get("/api/v1/product-detail", params={"product": "tidak ada"})
    assert detail.status_code == 404 and detail.json()["detail"] == "Produk tidak ditemukan di katalog."
