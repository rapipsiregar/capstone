"""
TDD tests for compact REST API routes (backend/api/routes.py).
Verifies strict per-brand filtering (fixing global-count leakage bug), 3-class Trust labels
(High Trust, Moderate Trust, Low Trust), contextual Halal highlights, product-level UMKM advice,
and dynamic POST /api/v1/products to add new products & reviews from the UI.
"""

import json
import pathlib
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from tests.test_indobert_model import _create_tiny_local_bert, use_tiny_models
from backend.main import app
from backend.services.catalog_inference import PREDICTION_COLUMNS
from backend.services.indobert_model import reset_model_cache
from backend.services.xai_explainer import reset_explainer_cache
import backend.api.routes as routes_module


@pytest.fixture()
def isolated_api_env(tmp_path, monkeypatch):
    tiny_model = tmp_path / "tiny_indobert"
    tiny_model.mkdir()
    _create_tiny_local_bert(tiny_model)

    dataset_dir = tmp_path / "processed"
    dataset_dir.mkdir()
    catalog_csv = dataset_dir / "catalog_reviews.csv"
    raw_csv = tmp_path / "cosmetics_reviews_raw.csv"
    shap_json = dataset_dir / "shap_cache.json"
    eval_json = tmp_path / "evaluation_metrics.json"

    rows = [
        {
            "sumber_api": "Female Daily", "merek_umkm": "Wardah", "kategori_produk": "Lipstick",
            "nama_produk": "Exclusive Matte Lip Cream", "penulis_ulasan": "alya",
            "kondisi_kulit_usia": "Normal", "rating_bintang": 5, "status_rekomendasi": "recommends",
            "teks_ulasan_mentah": "Warnanya bagus dan produknya sudah halal MUI jadi tenang dipakai sholat.",
            "teks_ulasan_bersih": "warnanya bagus dan produknya sudah halal mui jadi tenang dipakai sholat",
            "pred_trust_level": "High Trust", "conf_trust": 0.94,
            "ada_kalimat_halal": True, "polaritas_halal": "affirmation",
            "kalimat_halal": "Warnanya bagus dan produknya sudah halal MUI jadi tenang dipakai sholat.",
            "ada_kalimat_bpom": False, "isu_keamanan": False, "waktu_timestamp": 1700000001,
        },
        {
            "sumber_api": "Shopee", "merek_umkm": "Kelly", "kategori_produk": "Day Cream",
            "nama_produk": "Pearl Cream", "penulis_ulasan": "rina",
            "kondisi_kulit_usia": "Oily", "rating_bintang": 2, "status_rekomendasi": "does not recommend",
            "teks_ulasan_mentah": "Bikin kulit panas mengelupas dan ragu apakah benar bebas merkuri.",
            "teks_ulasan_bersih": "bikin kulit panas mengelupas dan ragu apakah benar bebas merkuri",
            "pred_trust_level": "Low Trust", "conf_trust": 0.89,
            "ada_kalimat_halal": False, "polaritas_halal": "",
            "kalimat_halal": "", "ada_kalimat_bpom": False, "isu_keamanan": True, "waktu_timestamp": 1700000002,
        },
    ]
    pd.DataFrame(rows).to_csv(catalog_csv, index=False)
    pd.DataFrame(rows).to_csv(raw_csv, index=False)
    shap_json.write_text("{}", encoding="utf-8")
    eval_json.write_text(json.dumps({
        "model_name": "indobenchmark/indobert-base-p1", "num_test_samples": 100,
        "labels": ["Low Trust", "Moderate Trust", "High Trust"], "accuracy": 0.88, "macro_f1": 0.87,
        "xai_fidelity": {"xai_method": "PartitionSHAP", "coverage_rate": 1.0, "mean_confidence_drop": 0.21},
    }), encoding="utf-8")

    monkeypatch.setattr(routes_module, "CATALOG_CSV_PATH", str(catalog_csv))
    monkeypatch.setattr(routes_module, "RAW_CSV_PATH", str(raw_csv))
    monkeypatch.setattr(routes_module, "SHAP_CACHE_FILE", str(shap_json))
    monkeypatch.setattr(routes_module, "EVAL_METRICS_PATH", str(eval_json))
    monkeypatch.setattr(routes_module, "MODEL_DIR_PATH", str(tiny_model))
    use_tiny_models(tmp_path, monkeypatch)
    reset_model_cache()
    reset_explainer_cache()
    routes_module.reload_catalog_cache()
    yield TestClient(app)
    reset_explainer_cache()
    reset_model_cache()


def test_overview_filters_strictly_per_brand_without_global_leakage(isolated_api_env):
    res_all = isolated_api_env.get("/api/v1/overview")
    assert res_all.status_code == 200
    assert res_all.json()["total_reviews"] == 2

    res_wardah = isolated_api_env.get("/api/v1/overview?brand=Wardah")
    assert res_wardah.status_code == 200
    data_w = res_wardah.json()
    assert data_w["total_reviews"] == 1
    assert data_w["trust_counts"]["High Trust"] == 1
    assert data_w["trust_counts"]["Low Trust"] == 0
    assert "Neutral" not in data_w["trust_counts"]

    # Add a non-halal review to Wardah Exclusive Matte Lip Cream, then verify halal_only=true keeps true product review_count=2
    isolated_api_env.post("/api/v1/products", json={
        "brand_name": "Wardah", "product_name": "Exclusive Matte Lip Cream",
        "category_name": "Lipstick", "source_platform": "Shopee",
        "reviews": [{"author": "maya", "rating": 5, "text": "Teksturnya lembut di bibir dan warnanya tahan lama seharian."}],
    })
    halal_prods = isolated_api_env.get("/api/v1/products?brand=Wardah&halal_only=true").json()["products"]
    assert len(halal_prods) == 1
    assert halal_prods[0]["review_count"] == 2
    assert halal_prods[0]["halal_sentence_count"] == 1


def test_product_detail_and_add_new_product_via_post(isolated_api_env):
    detail = isolated_api_env.get("/api/v1/product-detail?brand=Wardah&product=Exclusive%20Matte%20Lip%20Cream")
    assert detail.status_code == 200
    d_json = detail.json()
    assert d_json["product_info"]["halal_sentence_count"] == 1
    assert "halal-sentence-highlight" in d_json["reviews"][0]["highlighted_html"]
    assert "halal_branding_advice" in d_json["umkm_advice"]

    # Add a brand new cosmetic product + reviews from Shopee/TikTok Shop via UI endpoint
    payload = {
        "brand_name": "Safi", "product_name": "White Expert Purifying Cleanser",
        "category_name": "Facial Wash", "source_platform": "TikTok Shop",
        "reviews": [
            {"author": "nadia_99", "skin_profile": "Combination", "rating": 5, "text": "Sabun cuci mukanya lembut banget dan sudah ada sertifikat halal resmi jadi tenang dipakai."},
            {"author": "putri_k", "skin_profile": "Dry", "rating": 2, "text": "Sayangnya di kulitku bikin kering ketarik dan agak perih panas."},
        ],
    }
    post_res = isolated_api_env.post("/api/v1/products", json=payload)
    assert post_res.status_code == 200 and post_res.json()["added_reviews"] == 2

    # Verify newly added product immediately appears in catalog, saves aspect columns, & serves brand-reviews tags
    saved_df = pd.read_csv(routes_module.CATALOG_CSV_PATH, keep_default_na=False)
    safi_rows = saved_df[saved_df["merek_umkm"] == "Safi"].reset_index(drop=True)
    assert "aspek_positif" in safi_rows.columns and "aspek_keluhan" in safi_rows.columns
    assert set(PREDICTION_COLUMNS) <= set(safi_rows.columns) and (safi_rows[["pred_sentiment", "conf_aspect", "pred_trust_level"]] != "").all().all()
    assert "Sertifikasi Halal" in safi_rows.loc[0, "aspek_positif"]
    assert "Keamanan" in safi_rows.loc[1, "aspek_keluhan"] or "Kualitas" in safi_rows.loc[1, "aspek_keluhan"]

    safi_br = isolated_api_env.get("/api/v1/brand-reviews?brand=Safi").json()["reviews"]
    assert len(safi_br) >= 1 and all("aspect_tags" in r and isinstance(r["aspect_tags"], list) for r in safi_br)

    safi_detail = isolated_api_env.get("/api/v1/product-detail?brand=Safi&product=White%20Expert%20Purifying%20Cleanser")
    assert safi_detail.status_code == 200
    assert safi_detail.json()["product_info"]["total_reviews"] == 2
    assert safi_detail.json()["product_info"]["halal_sentence_count"] == 1


def test_three_level_brands_products_and_plain_umkm_language(isolated_api_env):
    # Level 1: Homepage general brand directory
    b_res = isolated_api_env.get("/api/v1/brands")
    assert b_res.status_code == 200
    b_data = b_res.json()
    assert b_data["total_brands"] == 2
    names = {b["brand_name"] for b in b_data["brands"]}
    assert names == {"Wardah", "Kelly"}
    w_entry = next(b for b in b_data["brands"] if b["brand_name"] == "Wardah")
    assert w_entry["product_count"] == 1
    assert w_entry["review_count"] == 1
    assert "Lipstick" in w_entry["top_categories"]

    # Level 2: Clicking brand Wardah returns its products with dominant_trust & plain explanation + brand reviews
    p_res = isolated_api_env.get("/api/v1/products?brand=Wardah")
    assert p_res.status_code == 200
    prod = p_res.json()["products"][0]
    assert prod["dominant_trust"] == "High Trust"
    assert len(prod["trust_explanation"]) >= 20
    assert "partitionshap" not in prod["trust_explanation"].lower()
    assert "indobert" not in prod["trust_explanation"].lower()

    br_res = isolated_api_env.get("/api/v1/brand-reviews?brand=Wardah")
    assert br_res.status_code == 200
    br_reviews = br_res.json()["reviews"]
    assert len(br_reviews) == 1
    assert br_reviews[0]["product_name"] == "Exclusive Matte Lip Cream"
    assert br_reviews[0]["trust_label"] in ("High Trust", "Moderate Trust", "Low Trust")

    # Level 3: Product detail conclusion fields & plain-language UMKM advice (no technical jargon)
    det = isolated_api_env.get("/api/v1/product-detail?brand=Wardah&product=Exclusive%20Matte%20Lip%20Cream").json()
    p_info = det["product_info"]
    assert p_info["halal_affirmation_count"] == 1
    assert p_info["halal_doubt_count"] == 0
    assert "avg_rating" in p_info
    for txt in det["umkm_advice"].values():
        assert "partitionshap" not in str(txt).lower()
        assert "indobert" not in str(txt).lower()


def test_live_data_used_endpoints_serve_strictly_five_selected_umkm_brands() -> None:
    """Verifies all /api/v1 endpoints serve strictly the 5 focus UMKM brands from data/used/."""
    from backend import config
    from scripts.local_brands import SELECTED_UMKM_BRANDS

    routes_module.CATALOG_CSV_PATH = config.CATALOG_CSV_PATH
    routes_module.RAW_CSV_PATH = config.RAW_CSV_PATH
    routes_module.SHAP_CACHE_FILE = config.SHAP_CACHE_PATH
    routes_module.EVAL_METRICS_PATH = config.EVAL_METRICS_PATH
    routes_module.MODEL_DIR_PATH = config.MODEL_DIR
    routes_module.reload_catalog_cache()
    live_client = TestClient(app)

    b_res = live_client.get("/api/v1/brands").json()
    assert b_res["total_brands"] == 5
    assert {b["brand_name"] for b in b_res["brands"]} == set(SELECTED_UMKM_BRANDS)
    assert set(b_res["all_brands"]) == set(SELECTED_UMKM_BRANDS)

    ov = live_client.get("/api/v1/overview").json()
    assert ov["total_brands"] == 5 and ov["total_reviews"] == 19485
    assert set(ov["all_brands"]) == set(SELECTED_UMKM_BRANDS)

    pr = live_client.get("/api/v1/products", params={"brand": "Raiku Beauty"}).json()
    assert pr["brand_total_products"] == 35 and pr["brand_total_reviews"] == 6955

    br = live_client.get("/api/v1/brand-reviews", params={"brand": "Roro Mendut"}).json()
    assert br["brand_name"] == "Roro Mendut" and len(br["reviews"]) >= 1

    det = live_client.get("/api/v1/product-detail", params={"brand": "Envygreen", "product": "Dead Skin Cell Remover"})
    assert det.status_code == 200 and det.json()["product_info"]["brand_name"] == "Envygreen"

    ev = live_client.get("/api/v1/evaluation").json()
    stored = json.loads(pathlib.Path("models/evaluation_metrics.json").read_text(encoding="utf-8"))
    assert ev == stored and ev["trust"]["num_test_samples"] == 3896


def test_product_detail_service_keeps_routes_module_thin() -> None:
    """Verifies product detail & POST review logic lives in product_detail_service.py with thin routes.py."""
    from backend.services.product_detail_service import append_new_product_reviews, build_product_detail_response

    assert callable(build_product_detail_response) and callable(append_new_product_reviews)
    root = pathlib.Path(__file__).resolve().parent.parent
    routes_loc = len((root / "backend/api/routes.py").read_text(encoding="utf-8").splitlines())
    svc_loc = len((root / "backend/services/product_detail_service.py").read_text(encoding="utf-8").splitlines())
    assert routes_loc <= 185 and svc_loc <= 256


def test_product_detail_raiku_pressed_powder_dimensions_and_aspect_tags() -> None:
    """Verifies product_info.trust_dimensions (3 dims, 7 aspects) & aspect_tags on Raiku Pressed Powder (<1.5s)."""
    import time
    from backend import config
    from backend.services.indobert_model import load_classifier

    routes_module.CATALOG_CSV_PATH, routes_module.RAW_CSV_PATH = config.CATALOG_CSV_PATH, config.RAW_CSV_PATH
    routes_module.SHAP_CACHE_FILE, routes_module.MODEL_DIR_PATH = config.SHAP_CACHE_PATH, config.MODEL_DIR
    reset_explainer_cache()
    routes_module.reload_catalog_cache()
    load_classifier(config.MODEL_DIR)
    live_client = TestClient(app)

    t0 = time.perf_counter()
    res = live_client.get("/api/v1/product-detail", params={"brand": "Raiku Beauty", "product": "Pressed Powder"})
    elapsed = time.perf_counter() - t0
    assert res.status_code == 200 and elapsed < 1.5, f"Latency {elapsed:.3f}s >= 1.5s"
    body = res.json()
    dims = body["product_info"]["trust_dimensions"]
    assert len(dims) == 3 and sum(len(d["aspects"]) for d in dims) == 7
    for dim in dims:
        assert {"key", "name", "discussed_count", "high_trust_count", "concern_count", "high_trust_pct", "concern_pct", "aspects"} <= set(dim.keys())
    assert len(body["reviews"]) >= 1
    for rev in body["reviews"]:
        assert isinstance(rev["aspect_tags"], list)
        assert len(rev["aspect_tags"]) == len(set(rev["aspect_tags"]))

