"""TDD tests: sentiment proportions, dominant aspect, and system certainty (Task 4.2)."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import backend.api.routes as routes
from backend import config
from backend.main import app
from backend.services.sentiment_summary import SENTIMENTS, dominant_aspect, summarize_sentiment

ARGS = {"brand": "Envygreen", "product": "Comedo Mask"}


@pytest.fixture()
def live(monkeypatch):
    for name, value in (("CATALOG_CSV_PATH", config.CATALOG_CSV_PATH), ("SHAP_CACHE_FILE", config.SHAP_CACHE_PATH), ("MODEL_DIR_PATH", config.MODEL_DIR)):
        monkeypatch.setattr(routes, name, value)
    routes.reload_catalog_cache()
    df = pd.read_csv(config.CATALOG_CSV_PATH, keep_default_na=False)
    return TestClient(app), df[(df["merek_umkm"] == ARGS["brand"]) & (df["nama_produk"] == ARGS["product"])]


def test_sentiment_counts_only_analysed_reviews():
    out = summarize_sentiment(pd.DataFrame({"pred_sentiment": ["Positif", "Positif", "Negatif", None]}))
    assert out["sentiment_counts"] == {"Positif": 2, "Netral": 0, "Negatif": 1}
    assert out["sentiment_pct"] == {"Positif": 66.7, "Netral": 0.0, "Negatif": 33.3}
    empty = summarize_sentiment(pd.DataFrame({"label_sentimen": ["Positif"]}))
    assert empty["sentiment_pct"] == dict.fromkeys(SENTIMENTS) and empty["sentiment_analyzed"] == 0


def test_dominant_aspect_is_the_most_discussed_one_or_nothing():
    dims = [{"aspects": [{"name": "Kualitas", "discussed_count": 3}, {"name": "Keamanan", "discussed_count": 5}]}, {"aspects": [{"name": "Kehalalan", "discussed_count": 0}]}]
    out = dominant_aspect(dims, 10)
    assert (out["name"], out["count"], out["pct"]) == ("Keamanan", 5, 50.0)
    assert out["others"] == [{"name": "Kualitas", "count": 3}]
    assert dominant_aspect([{"aspects": [{"name": "Kualitas", "discussed_count": 0}]}], 4) is None


def test_product_api_reports_sentiment_and_confidence_from_the_predictions(live):
    client, rows = live
    body = client.get("/api/v1/product-detail", params=ARGS).json()
    info = body["product_info"]
    assert info["sentiment_counts"] == {s: int((rows["pred_sentiment"] == s).sum()) for s in SENTIMENTS}
    assert info["dominant_aspect"]["count"] == max(a["discussed_count"] for d in info["trust_dimensions"] for a in d["aspects"])
    by_text = rows.set_index("teks_ulasan_mentah")
    for review in body["reviews"]:
        row = by_text.loc[review["raw_text"]]
        assert review["sentiment_label"] == row["pred_sentiment"]
        assert review["sentiment_confidence"] == pytest.approx(float(row["conf_sentiment"]), abs=1e-4)
        assert review["confidence"] == pytest.approx(float(row["conf_trust"]), abs=1e-4)
