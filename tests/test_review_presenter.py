"""
TDD Tests for Reviewer Privacy Masking, Skin-Type Extraction, and Coherent Per-Review XAI Summaries.
"""

import re
from fastapi.testclient import TestClient

from backend.main import app
import backend.api.routes as routes_module
from backend import config
from backend.services.review_presenter import (
    extract_skin_type_only,
    mask_reviewer_name,
    present_review_xai,
)


def test_mask_reviewer_name_keeps_three_chars_and_masks_remainder() -> None:
    """Verifies reviewer names keep first 3 characters and replace remaining characters with asterisks."""
    assert mask_reviewer_name("pengguna") == "pen*****"
    assert mask_reviewer_name("Nama_samaran") == "Nam*********"
    assert mask_reviewer_name("Biy") == "Biy***"
    assert mask_reviewer_name("ai") == "ai***"
    assert mask_reviewer_name("") == "Pem****"


def test_extract_skin_type_only_strips_age_ranges_and_empty_prefixes() -> None:
    """Verifies age ranges (e.g. '25 - 29', '18 and Under') are stripped, keeping only clean skin type."""
    assert extract_skin_type_only("Dry Skin,25 - 29") == "Dry Skin"
    assert extract_skin_type_only("Combination,18 and Under") == "Combination"
    assert extract_skin_type_only("Oily Skin, 19 - 24") == "Oily Skin"
    assert extract_skin_type_only(",19 - 24") == ""
    assert extract_skin_type_only("18 and Under") == ""
    assert extract_skin_type_only("25 - 29") == ""
    assert extract_skin_type_only("Umum") == ""


def test_present_review_xai_preserves_negation_and_filters_inverted_polarity() -> None:
    """Verifies XAI phrases preserve negation ('gak bikin wajah keabuan') and never mark praise as complaints."""
    raw_hi = "salah satu bedak pressed translucent terfavorit! teksturnya ringan gak bikin wajah keabuan.. gak dempul banget"
    shap_hi = {
        "predicted_trust": "High Trust",
        "confidence": 0.96,
        "attributions": [
            {"token": "terfavorit", "score": 0.051, "impact": "High Trust"},
            {"token": "ringan", "score": 0.026, "impact": "High Trust"},
            {"token": "tidak", "score": 0.014, "impact": "Moderate Trust"},
            {"token": "bikin", "score": 0.014, "impact": "Moderate Trust"},
            {"token": "wajah", "score": 0.014, "impact": "Moderate Trust"},
            {"token": "keabuan", "score": 0.039, "impact": "High Trust"},
            {"token": "dempul", "score": 0.016, "impact": "High Trust"},
        ],
        "top_high_words": ["terfavorit", "keabuan", "teksturnya"],
        "top_low_words": [],
    }
    res_hi = present_review_xai(raw_hi, "High Trust", shap_hi)
    assert "keabuan" not in res_hi["top_high_words"]
    assert any("keabuan" in p and ("gak" in p or "tidak" in p) for p in res_hi["top_high_words"])
    assert "gak bikin wajah keabuan" in res_hi["xai_summary"].lower()

    raw_mod = "beli pas diskon dapet harga murah, powder nya sendiri lumayan halus, tapi sayang flashback nya parah banget"
    shap_mod = {
        "predicted_trust": "Moderate Trust",
        "confidence": 0.81,
        "attributions": [
            {"token": "murah", "score": 0.010, "impact": "Moderate Trust"},
            {"token": "sendiri", "score": -0.055, "impact": "Low Trust"},
            {"token": "halus", "score": -0.018, "impact": "Low Trust"},
            {"token": "sayang", "score": -0.018, "impact": "Low Trust"},
            {"token": "flashback", "score": -0.005, "impact": "Moderate Trust"},
        ],
        "top_high_words": [],
        "top_low_words": ["sendiri", "halus", "sayang"],
    }
    res_mod = present_review_xai(raw_mod, "Moderate Trust", shap_mod)
    assert "halus" not in res_mod["top_low_words"]
    assert "sendiri" not in res_mod["top_low_words"]
    assert '<span class="xai-low">halus</span>' not in res_mod["highlighted_html"].lower()
    assert any("flashback" in w for w in res_mod["top_low_words"])
    assert "flashback" in res_mod["xai_summary"].lower()

    raw_komedo = "Lumayan dapet harga 20 ribuan. pas sampe aku Cobain langsung komedoan pake itu terus puff nya kurang nyaman"
    shap_komedo = {
        "predicted_trust": "Moderate Trust",
        "confidence": 0.78,
        "attributions": [{"token": "dapat", "score": -0.022, "impact": "Low Trust"}, {"token": "komedoan", "score": -0.003, "impact": "Moderate Trust"}],
        "top_high_words": [],
        "top_low_words": ["dapat"],
    }
    res_kom = present_review_xai(raw_komedo, "Moderate Trust", shap_komedo)
    assert "dapat" not in res_kom["top_low_words"]
    assert "dapat" not in res_kom["xai_summary"].lower()
    assert "komedoan" in res_kom["xai_summary"].lower()

    raw_kilap = "pas di apply agak terlihat keputihan tapi ketahanannya lumayan awet hampir seharian pakai bebas kilap, kalo di foto ga malah cerah"
    shap_kilap = {"predicted_trust": "Moderate Trust", "confidence": 0.77, "attributions": [], "top_high_words": ["cerah"], "top_low_words": ["awet", "hampir", "seharian", "kilap", "bebas"]}
    res_kilap = present_review_xai(raw_kilap, "Moderate Trust", shap_kilap)
    assert "bebas" not in res_kilap["top_low_words"] and "kilap" not in res_kilap["top_low_words"]
    assert "cerah" not in res_kilap["top_high_words"] and "ga malah cerah" in res_kilap["top_low_words"]

    raw_baur = "Mudah dibaurkan dan mudah diratakan, cepat meresap tidak lengket tapi agak oksidasi"
    shap_baur = {"predicted_trust": "Moderate Trust", "confidence": 0.79, "attributions": [], "top_high_words": [], "top_low_words": ["dibaurkan", "diratakan", "oksidasi"]}
    res_baur = present_review_xai(raw_baur, "Moderate Trust", shap_baur)
    assert "dibaurkan" not in res_baur["top_low_words"] and "diratakan" not in res_baur["top_low_words"]
    assert "mudah dibaurkan" in res_baur["top_high_words"] and any("oksidasi" in w for w in res_baur["top_low_words"])


def test_live_api_masks_authors_strips_age_and_serves_coherent_xai_summary() -> None:
    """Verifies /product-detail and /brand-reviews serve masked authors, clean skin_type, and coherent xai_summary."""
    routes_module.CATALOG_CSV_PATH, routes_module.RAW_CSV_PATH = config.CATALOG_CSV_PATH, config.RAW_CSV_PATH
    routes_module.SHAP_CACHE_FILE, routes_module.MODEL_DIR_PATH = config.SHAP_CACHE_PATH, config.MODEL_DIR
    routes_module.reload_catalog_cache()
    live_client = TestClient(app)

    det = live_client.get("/api/v1/product-detail", params={"brand": "Raiku Beauty", "product": "Pressed Powder"}).json()
    assert len(det["reviews"]) >= 5
    for rev in det["reviews"]:
        assert "*" in rev["author"], f"Unmasked author leaked: {rev['author']}"
        assert not re.search(r"\d", rev["skin_type"]), f"Age digits leaked into skin_type: {rev['skin_type']}"
        assert len(rev["xai_summary"]) >= 15
        assert "—" not in rev["xai_summary"]
        assert "catatan dapat" not in rev["xai_summary"].lower()
        assert "catatan awet" not in rev["xai_summary"].lower()

    br = live_client.get("/api/v1/brand-reviews", params={"brand": "Raiku Beauty"}).json()
    for rev in br["reviews"]:
        assert "*" in rev["author"], f"Unmasked brand review author leaked: {rev['author']}"
        assert not re.search(r"\d", rev.get("skin_type", ""))
