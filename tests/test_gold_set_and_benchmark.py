"""
TDD tests for Task 5.1 (Stratified Blind Gold Set & Cohen's Kappa Evaluator)
and Task 5.2 (Manual vs Sensereine IndoBERT + PartitionSHAP Time-Efficiency Benchmark).
"""

import pathlib
import pandas as pd
import pytest

from scripts.local_brands import SELECTED_UMKM_BRANDS
from tests.test_indobert_model import _create_tiny_local_bert

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_gold_set_blind_export_uses_authentic_five_brand_test_reviews(tmp_path) -> None:
    """Verifies stratified blind Gold Set export from data/used/splits/test.csv has zero label leakage."""
    from scripts.gold_set_kappa import export_blind_gold_set

    blind_csv = tmp_path / "gold_set_blind_sheet.csv"
    key_csv = tmp_path / "gold_set_reference_key.csv"
    stats = export_blind_gold_set(
        test_csv_path=str(ROOT / "data" / "used" / "splits" / "test.csv"),
        blind_output_path=str(blind_csv),
        key_output_path=str(key_csv),
        per_class=30,
        seed=42,
    )
    assert blind_csv.exists() and key_csv.exists()
    df_blind = pd.read_csv(blind_csv, keep_default_na=False)
    df_key = pd.read_csv(key_csv)

    assert len(df_blind) == stats["total_samples"] == 90
    assert len(df_key) == 90
    assert "label_trust" not in df_blind.columns
    assert "silver_label_rubric" not in df_blind.columns
    assert set(df_blind["merek_umkm"].unique()).issubset(set(SELECTED_UMKM_BRANDS))
    assert len(df_blind["merek_umkm"].unique()) == 5
    # Must not pre-fill dummy human labels
    assert all(v == "" for v in df_blind["anotator_1_trust"])
    assert all(v == "" for v in df_blind["anotator_2_trust"])
    # Reference key must stay balanced across the 3 stratified classes
    assert df_key["silver_label_rubric"].value_counts().to_dict() == {
        "High Trust": 30, "Moderate Trust": 30, "Low Trust": 30,
    }


def test_gold_set_cohen_kappa_and_model_agreement_evaluator(tmp_path) -> None:
    """Verifies Cohen's kappa inter-annotator agreement and model-vs-human evaluation metrics."""
    from backend.services.indobert_model import reset_model_cache
    from scripts.gold_set_kappa import evaluate_gold_set_agreement

    tiny_model = tmp_path / "tiny_bert"
    tiny_model.mkdir()
    _create_tiny_local_bert(tiny_model)

    annotated_csv = tmp_path / "annotated.csv"
    key_csv = tmp_path / "key.csv"
    rows_ann = [
        {"sample_id": "GS-001", "teks_ulasan_mentah": "Produk halal bagus cocok!", "anotator_1_trust": "High Trust", "anotator_2_trust": "High Trust"},
        {"sample_id": "GS-002", "teks_ulasan_mentah": "Produk biasa saja", "anotator_1_trust": "Moderate Trust", "anotator_2_trust": "Moderate Trust"},
        {"sample_id": "GS-003", "teks_ulasan_mentah": "Panas iritasi kapok!", "anotator_1_trust": "Low Trust", "anotator_2_trust": "Low Trust"},
        {"sample_id": "GS-004", "teks_ulasan_mentah": "Produk cukup bagus saja", "anotator_1_trust": "Moderate Trust", "anotator_2_trust": "High Trust"},
    ]
    rows_key = [
        {"sample_id": "GS-001", "teks_ulasan_mentah": "Produk halal bagus cocok!", "silver_label_rubric": "High Trust"},
        {"sample_id": "GS-002", "teks_ulasan_mentah": "Produk biasa saja", "silver_label_rubric": "Moderate Trust"},
        {"sample_id": "GS-003", "teks_ulasan_mentah": "Panas iritasi kapok!", "silver_label_rubric": "Low Trust"},
        {"sample_id": "GS-004", "teks_ulasan_mentah": "Produk cukup bagus saja", "silver_label_rubric": "Moderate Trust"},
    ]
    pd.DataFrame(rows_ann).to_csv(annotated_csv, index=False)
    pd.DataFrame(rows_key).to_csv(key_csv, index=False)

    reset_model_cache()
    report = evaluate_gold_set_agreement(
        annotated_csv_path=str(annotated_csv),
        key_csv_path=str(key_csv),
        model_dir=str(tiny_model),
    )
    reset_model_cache()

    assert report["annotated_pairs"] == 4
    assert report["consensus_samples"] == 3
    assert 0.5 < report["inter_annotator_cohen_kappa"] <= 1.0
    assert 0.0 <= report["model_vs_human_consensus"]["accuracy"] <= 1.0
    assert "cohen_kappa" in report["model_vs_human_consensus"]
    assert report["rubric_vs_human_consensus"]["accuracy"] == 1.0


def test_efficiency_benchmark_records_real_sub_1_5s_per_review_latency(tmp_path) -> None:
    """Verifies live benchmark on active UMKM model & catalog measures < 1.5s mean latency per review."""
    from scripts.benchmark_efficiency import run_efficiency_benchmark

    out_json = tmp_path / "efficiency_benchmark.json"
    res = run_efficiency_benchmark(
        catalog_csv_path=str(ROOT / "data" / "used" / "processed" / "catalog_reviews_umkm.csv"),
        shap_sample_size=12,
        manual_sec_per_review=45.0,
        output_json_path=str(out_json),
    )
    assert out_json.exists()
    assert res["brand_name"] in set(SELECTED_UMKM_BRANDS)
    assert res["product_total_reviews"] >= 100
    assert res["shap_evaluated_reviews"] == 12
    assert 0.0 < res["indobert_plus_halal_per_review_sec"] < 1.5
    assert 0.0 < res["live_partition_shap_per_review_sec"] < 1.5
    assert 0.0 < res["combined_pipeline_per_review_sec"] < 1.5
    assert res["speedup_factor_vs_manual"] > 10.0
