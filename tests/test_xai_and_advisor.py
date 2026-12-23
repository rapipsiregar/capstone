"""
TDD tests for PartitionSHAP Explainer, XAI Fidelity Test, and Product-Level UMKM Advisor.
Ensures single XAI method (PartitionSHAP, algorithm='partition'), stopword-clean triggers,
quantitative deletion fidelity + coverage metrics, and actionable product-level UMKM branding advice.
"""

import pytest
import pandas as pd

from tests.test_indobert_model import _create_tiny_local_bert
from backend.services.indobert_model import reset_model_cache
from backend.services.xai_explainer import (
    evaluate_xai_fidelity,
    explain_review_partition_shap,
    reset_explainer_cache,
)
from backend.services.umkm_advisor import generate_product_umkm_advice


def test_partition_shap_explainer_and_quantitative_fidelity(tmp_path):
    tiny_dir = tmp_path / "tiny_bert"
    tiny_dir.mkdir()
    _create_tiny_local_bert(tiny_dir)

    reset_model_cache()
    reset_explainer_cache()

    rec = explain_review_partition_shap(
        "Produk halal bagus cocok!",
        model_dir=str(tiny_dir),
        max_evals=16,
    )
    assert rec["xai_method"] == "PartitionSHAP"
    assert rec["predicted_trust"] in ("Low Trust", "Moderate Trust", "High Trust")
    assert isinstance(rec["attributions"], list)
    assert len(rec["attributions"]) >= 1

    fidelity = evaluate_xai_fidelity(
        texts=["Produk halal bagus cocok!", "Panas iritasi kapok!"],
        model_dir=str(tiny_dir),
        max_evals=16,
    )
    assert fidelity["xai_method"] == "PartitionSHAP"
    assert fidelity["coverage_rate"] == 1.0
    assert "mean_confidence_drop" in fidelity

    reset_explainer_cache()
    reset_model_cache()


def test_product_level_umkm_advisor_highlights_low_trust_causes_and_halal_branding():
    df_prod = pd.DataFrame([
        {
            "merek_umkm": "Wardah",
            "nama_produk": "Exclusive Matte Lip Cream",
            "kategori_produk": "Lipstick",
            "label_trust": "High Trust",
            "ada_kalimat_halal": True,
            "polaritas_halal": "affirmation",
            "ada_kalimat_bpom": True,
            "isu_keamanan": False,
            "teks_ulasan_mentah": "Warnanya cantik dan produknya sudah ada logo halal MUI jadi nyaman dipakai sholat.",
        },
        {
            "merek_umkm": "Wardah",
            "nama_produk": "Exclusive Matte Lip Cream",
            "kategori_produk": "Lipstick",
            "label_trust": "Low Trust",
            "ada_kalimat_halal": True,
            "polaritas_halal": "doubt",
            "ada_kalimat_bpom": False,
            "isu_keamanan": False,
            "teks_ulasan_mentah": "Bikin bibir kering mengelupas dan di kemasan baru belum ada logo halal resminya.",
        },
    ])
    shap_drivers = {
        "high_drivers": [{"word": "halal", "score": 0.24, "count": 1}, {"word": "cantik", "score": 0.18, "count": 1}],
        "low_triggers": [{"word": "mengelupas", "score": -0.31, "count": 1}, {"word": "kering", "score": -0.22, "count": 1}],
    }
    advice = generate_product_umkm_advice(df_prod, shap_drivers)
    assert "summary" in advice
    assert "halal_branding_advice" in advice
    assert "low_trust_mitigation" in advice
    assert "high_trust_branding" in advice
    assert "mengelupas" in advice["low_trust_mitigation"].lower()
    assert "halal" in advice["halal_branding_advice"].lower()


def test_p17_umkm_advisor_scope_labels_for_multi_brand_category_brand_and_product():
    row_a = {
        "merek_umkm": "Wardah", "nama_produk": "Serum A", "kategori_produk": "Serum",
        "label_trust": "High Trust", "ada_kalimat_halal": True, "polaritas_halal": "affirmation",
        "ada_kalimat_bpom": True, "isu_keamanan": False,
    }
    row_b = {
        "merek_umkm": "Emina", "nama_produk": "Toner B", "kategori_produk": "Toner",
        "label_trust": "Moderate Trust", "ada_kalimat_halal": False, "polaritas_halal": "",
        "ada_kalimat_bpom": False, "isu_keamanan": False,
    }
    empty_drivers = {"high_drivers": [], "low_triggers": []}

    # 1. Multi-brand, multi-category (Seluruh Katalog)
    adv_all = generate_product_umkm_advice(pd.DataFrame([row_a, row_b]), empty_drivers)
    for field in ("summary", "halal_branding_advice", "low_trust_mitigation", "high_trust_branding"):
        assert "wardah" not in adv_all[field].lower(), f"Leaked first brand into {field}: {adv_all[field]}"
    assert "seluruh katalog kosmetik lokal (2 brand)" in adv_all["summary"].lower()

    # 2. Multi-brand, single category
    row_b_serum = {**row_b, "nama_produk": "Serum B", "kategori_produk": "Serum"}
    adv_cat = generate_product_umkm_advice(pd.DataFrame([row_a, row_b_serum]), empty_drivers)
    assert "seluruh katalog kategori serum (2 brand lokal)" in adv_cat["summary"].lower()
    assert "wardah" not in adv_cat["summary"].lower()

    # 3. Single brand, multi-product
    row_a2 = {**row_a, "nama_produk": "Toner A", "kategori_produk": "Toner"}
    adv_brand = generate_product_umkm_advice(pd.DataFrame([row_a, row_a2]), empty_drivers)
    assert "katalog wardah" in adv_brand["summary"].lower()

    # 4. Single brand, single product
    adv_prod = generate_product_umkm_advice(pd.DataFrame([row_a]), empty_drivers)
    assert "pada serum a" in adv_prod["summary"].lower()
    assert "wardah" in adv_prod["halal_branding_advice"].lower()


def test_umkm_advisor_references_dominant_tabel_3_1_aspects_in_plain_indonesian() -> None:
    """Verifies UMKM advice dynamically cites dominant appreciated & complaint Tabel 3.1 aspects without ML jargon."""
    import pathlib

    cat_path = pathlib.Path(__file__).resolve().parent.parent / "data/used/processed/catalog_reviews_umkm.csv"
    df_cat = pd.read_csv(cat_path, keep_default_na=False)
    raiku_pp = df_cat[(df_cat["merek_umkm"] == "Raiku Beauty") & (df_cat["nama_produk"] == "Pressed Powder")]
    drivers = {
        "high_drivers": [{"word": "ringan", "score": 0.3, "count": 20}, {"word": "halus", "score": 0.25, "count": 15}],
        "low_triggers": [{"word": "oksidasi", "score": -0.22, "count": 3}],
    }
    adv = generate_product_umkm_advice(raiku_pp, drivers)
    assert "Kualitas" in adv["high_trust_branding"]
    assert ("Kualitas" in adv["low_trust_mitigation"] or "Keamanan" in adv["low_trust_mitigation"])
    assert "," in adv["summary"]  # Indonesian decimal separator (e.g., 82,2%)
    banned = ("partitionshap", "shap", "indobert", "focal loss", "confusion matrix", "macro f1", "token", "atribusi")
    for text in adv.values():
        assert "—" not in text
        for term in banned:
            assert term not in text.lower()
