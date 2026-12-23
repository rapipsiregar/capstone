"""TDD tests: dashboard numbers come from stored model predictions, never from invented fallbacks (Task 4.1)."""

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import backend.api.routes as routes
from backend import config
from backend.main import app
from backend.services.aspect_summary import summarize_product_dimensions
from backend.services.catalog_queries import build_plain_trust_explanation
from backend.services.communication_aspects import ALL_COMMUNICATION_ASPECTS, ASPECT_TO_DIMENSION
from backend.services.trust_summary import dominant_trust, familiar_words, summarize_trust

LEVELS = ("High Trust", "Moderate Trust", "Low Trust")
PRODUCTS = [("Kleveru Organics", "Sea Buckthorn Cleansing Gel"), ("Raiku Beauty", "Pressed Powder"), ("Envygreen", "Comedo Mask")]


@pytest.fixture()
def live(monkeypatch):
    for name, value in (("CATALOG_CSV_PATH", config.CATALOG_CSV_PATH), ("SHAP_CACHE_FILE", config.SHAP_CACHE_PATH), ("MODEL_DIR_PATH", config.MODEL_DIR)):
        monkeypatch.setattr(routes, name, value)
    routes.reload_catalog_cache()
    return TestClient(app), pd.read_csv(config.CATALOG_CSV_PATH, keep_default_na=False)


def test_proportions_follow_equation_12_and_ignore_the_rubric_label():
    df = pd.DataFrame({"pred_trust_level": ["Low Trust", "Low Trust", "High Trust"], "label_trust": ["High Trust"] * 3})
    out = summarize_trust(df)
    assert out["trust_counts"] == {"High Trust": 1, "Moderate Trust": 0, "Low Trust": 2}
    assert (out["high_trust_pct"], out["low_trust_pct"], out["dominant_trust"]) == (33.3, 66.7, "Low Trust")


@pytest.mark.parametrize("df", [pd.DataFrame({"label_trust": ["High Trust"]}), pd.DataFrame({"pred_trust_level": [None, ""], "label_trust": ["High Trust"] * 2})])
def test_reviews_without_prediction_are_not_counted_as_high_trust(df):
    out = summarize_trust(df)
    assert out["analyzed_reviews"] == 0 and out["dominant_trust"] is None
    assert out["trust_counts"] == dict.fromkeys(LEVELS, 0) and out["high_trust_pct"] is None
    assert dominant_trust(out["trust_counts"]) is None


@pytest.mark.parametrize("brand,product", PRODUCTS)
def test_product_api_numbers_equal_a_direct_count_of_the_prediction_columns(live, brand, product):
    client, df = live
    rows = df[(df["merek_umkm"] == brand) & (df["nama_produk"] == product)]
    info = client.get("/api/v1/product-detail", params={"brand": brand, "product": product}).json()["product_info"]
    counts = {lvl: int((rows["pred_trust_level"] == lvl).sum()) for lvl in LEVELS}
    assert info["trust_counts"] == counts and info["dominant_trust"] == max(LEVELS, key=lambda k: counts[k])
    assert info["low_trust_pct"] == round(counts["Low Trust"] / len(rows) * 100, 1)

    aspects = [set(filter(None, cell.split(" | "))) for cell in rows["pred_aspect"]]
    for dim in info["trust_dimensions"]:
        members = {a for a in ALL_COMMUNICATION_ASPECTS if ASPECT_TO_DIMENSION[a] == dim["name"]}
        assert dim["discussed_count"] == sum(bool(found & members) for found in aspects)
        for asp in dim["aspects"]:
            assert asp["discussed_count"] == sum(asp["name"] in found for found in aspects)
            positive = sum(asp["name"] in found and asp["name"] in cell.split(" | ") for found, cell in zip(aspects, rows["aspek_positif"]))
            assert asp["high_trust_count"] == positive


def test_brand_list_overview_and_filter_use_the_same_predictions(live):
    client, df = live
    rows = df[df["merek_umkm"] == "Envygreen"]
    over = client.get("/api/v1/overview", params={"brand": "Envygreen"}).json()
    assert over["trust_counts"] == {lvl: int((rows["pred_trust_level"] == lvl).sum()) for lvl in LEVELS}
    listed = client.get("/api/v1/products", params={"brand": "Envygreen", "limit": 60}).json()["products"]
    assert sum(p["trust_counts"]["Low Trust"] for p in listed) == over["trust_counts"]["Low Trust"]
    args = {"brand": "Envygreen", "product": "Comedo Mask", "trust_filter": "Low Trust"}
    low = client.get("/api/v1/product-detail", params=args).json()
    assert low["filtered_reviews_count"] == low["product_info"]["trust_counts"]["Low Trust"]
    assert {r["trust_label"] for r in low["reviews"]} == {"Low Trust"}


def test_aspect_model_decides_presence_and_clause_rules_only_give_direction():
    df = pd.DataFrame([
        {"pred_aspect": "Kualitas", "aspek_positif": "Kualitas | BPOM", "aspek_keluhan": ""},
        {"pred_aspect": "Kualitas | Keamanan", "aspek_positif": "", "aspek_keluhan": "Kualitas"},
    ])
    first = summarize_product_dimensions(df)[0]
    aspects = {a["name"]: a for a in first["aspects"]}
    assert first["undirected_count"] == 0
    silent = summarize_product_dimensions(pd.DataFrame([{"pred_aspect": "Keamanan", "aspek_positif": "Kualitas", "aspek_keluhan": ""}]))[0]
    assert (silent["discussed_count"], silent["high_trust_count"], silent["undirected_count"]) == (1, 0, 1)
    assert first["discussed_count"] == 2 and aspects["BPOM"]["discussed_count"] == 0
    assert (aspects["Kualitas"]["high_trust_count"], aspects["Kualitas"]["concern_count"]) == (1, 1)
    assert aspects["Keamanan"] == {"name": "Keamanan", "discussed_count": 1, "high_trust_count": 0, "concern_count": 0}


def test_no_invented_trust_label_or_confidence_in_the_source():
    for name in ("product_detail_service", "catalog_queries"):
        source = open(f"backend/services/{name}.py", encoding="utf-8").read()
        assert 'or "High Trust"' not in source and "0.85" not in source and "label_trust\") or" not in source


def test_explanation_uses_majority_only_above_half_and_indonesian_decimals():
    minority = build_plain_trust_explanation({"High Trust": 409, "Moderate Trust": 400, "Low Trust": 191}, 0, 0, 0, [], [])
    assert "ayoritas" not in minority and "40,9%" in minority and "40.9" not in minority
    assert build_plain_trust_explanation({"High Trust": 822, "Moderate Trust": 100, "Low Trust": 78}, 0, 0, 0, [], []).startswith("Mayoritas")
    assert "belum" in build_plain_trust_explanation(dict.fromkeys(LEVELS, 0), 0, 0, 0, [], []).lower()


def test_keyboard_mash_is_never_a_reason_word(live):
    client, df = live
    known = familiar_words(df)
    assert {"lembut", "cerah", "halal"} <= known and "asdfghjkl" not in known
    listed = client.get("/api/v1/products", params={"brand": "Kleveru Organics", "limit": 60}).json()["products"]
    for item in listed:
        for word in item["reason_words"]:
            assert word == "kurang cocok" or word in known, (item["product_name"], word)
            assert word not in item["product_name"].lower().split(), "a product name is not a reason to trust it"
