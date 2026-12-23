"""TDD tests: the review period filter (Task 4.3)."""

from datetime import date

import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import backend.api.routes as routes
from backend import config
from backend.main import app
from backend.services.period_filter import available_years, filter_period

ARGS = {"brand": "Envygreen", "product": "Comedo Mask"}
WIB_NEW_YEAR = 1577811600  # 2020-01-01 00:00 WIB, still 2019-12-31 in UTC


@pytest.fixture()
def live(monkeypatch):
    for name, value in (("CATALOG_CSV_PATH", config.CATALOG_CSV_PATH), ("SHAP_CACHE_FILE", config.SHAP_CACHE_PATH), ("MODEL_DIR_PATH", config.MODEL_DIR)):
        monkeypatch.setattr(routes, name, value)
    routes.reload_catalog_cache()
    df = pd.read_csv(config.CATALOG_CSV_PATH, keep_default_na=False)
    return TestClient(app), df[(df["merek_umkm"] == ARGS["brand"]) & (df["nama_produk"] == ARGS["product"])]


def test_period_uses_western_indonesia_time_and_includes_both_ends():
    df = pd.DataFrame({"waktu_timestamp": [WIB_NEW_YEAR - 1, WIB_NEW_YEAR, WIB_NEW_YEAR + 86399, WIB_NEW_YEAR + 86400]})
    assert filter_period(df, date(2020, 1, 1), date(2020, 1, 1)).index.tolist() == [1, 2]
    assert filter_period(df, None, date(2019, 12, 31)).index.tolist() == [0]
    assert filter_period(df, None, None) is df
    assert available_years(df) == [2020, 2019]
    with pytest.raises(HTTPException) as err:
        filter_period(df, date(2021, 1, 1), date(2020, 1, 1))
    assert err.value.status_code == 400


def test_summary_chart_and_reviews_follow_the_same_period(live):
    client, rows = live
    years = pd.to_datetime(rows["waktu_timestamp"].astype("int64"), unit="s", utc=True).dt.tz_convert("Asia/Jakarta").dt.year
    whole = client.get("/api/v1/product-detail", params=ARGS).json()
    assert whole["period"]["available_years"][0] >= whole["period"]["available_years"][-1]
    seen = 0
    for year in whole["period"]["available_years"]:
        body = client.get("/api/v1/product-detail", params={**ARGS, "start_date": f"{year}-01-01", "end_date": f"{year}-12-31"}).json()
        info, part = body["product_info"], rows[years == year]
        seen += info["total_reviews"]
        assert info["total_reviews"] == body["filtered_reviews_count"] == len(part)
        assert info["trust_counts"]["Low Trust"] == int((part["pred_trust_level"] == "Low Trust").sum())
        assert info["trust_dimensions"][0]["aspects"][0]["discussed_count"] == int(part["pred_aspect"].str.split(" | ", regex=False).map(lambda a: "Kualitas" in a).sum())
        assert {r["raw_text"] for r in body["reviews"]} <= set(part["teks_ulasan_mentah"])
    assert seen == whole["product_info"]["total_reviews"] == len(rows)


def test_every_product_offers_only_the_years_it_has_reviews_in(live):
    """All catalog products: gaps stay gaps, and choosing a year does not shorten the list."""
    df = pd.read_csv(config.CATALOG_CSV_PATH, usecols=["merek_umkm", "nama_produk", "waktu_timestamp"])
    client, _ = live
    df["year"] = pd.to_datetime(df["waktu_timestamp"], unit="s", utc=True).dt.tz_convert("Asia/Jakarta").dt.year
    for (brand, product), rows in df.groupby(["merek_umkm", df["nama_produk"].str.strip().str.lower()]):  # the page ignores letter case
        wanted = sorted({int(y) for y in rows["year"]}, reverse=True)
        body = client.get("/api/v1/product-detail", params={"brand": brand, "product": product, "start_date": "1990-01-01", "end_date": "1990-12-31"}).json()
        assert body["period"]["available_years"] == wanted, (brand, product)


def test_period_without_reviews_is_empty_not_an_error(live):
    client, _ = live
    res = client.get("/api/v1/product-detail", params={**ARGS, "start_date": "2017-01-01", "end_date": "2017-12-31"})
    assert res.status_code == 200
    info = res.json()["product_info"]
    assert info["product_name"] == ARGS["product"] and info["total_reviews"] == 0 and res.json()["reviews"] == []
    assert info["avg_rating"] is None and info["dominant_trust"] is None and info["dominant_aspect"] is None
    assert client.get("/api/v1/product-detail", params={**ARGS, "start_date": "bukan-tanggal"}).status_code == 422
