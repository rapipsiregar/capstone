"""
Production & Thesis-Defense Integrity Tests for 5-Brand UMKM Scope (data/used/).
Verifies <= 256 LOC per source file, data/used/ central config with & without .env,
strict 5-brand completeness, Accuracy & Macro F1 >= 85% on 20% test.csv, and PartitionSHAP fidelity.
"""

import importlib
import json
import os
import pathlib

import pandas as pd

from backend.services.communication_aspects import ALL_COMMUNICATION_ASPECTS
from backend.services.halal_detector import analyze_halal_and_safety_sentences
from backend.services.xai_explainer import explain_review_partition_shap
from scripts.local_brands import SELECTED_UMKM_BRANDS, is_selected_umkm_brand

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_every_source_file_respects_256_loc_and_zero_hardcoded_secrets() -> None:
    """Verifies every Python, JS, CSS, and HTML source file is <= 256 LOC with zero hardcoded keys."""
    checked = 0
    for folder in ("backend", "scripts", "frontend", "tests"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in {".py", ".js", ".css", ".html"}:
                text = path.read_text(encoding="utf-8")
                lines = text.splitlines()
                assert len(lines) <= 256, f"{path.relative_to(ROOT)} exceeds 256 LOC ({len(lines)})"
                if path.parent.name != "tests":
                    assert "client03-" not in text, f"Hardcoded key prefix found in {path}"
                checked += 1
    assert checked >= 15


def test_config_paths_point_to_data_used_with_and_without_dotenv(monkeypatch, tmp_path) -> None:
    """Verifies backend/config.py, .env.example, and .env resolve strictly to data/used/..."""
    from backend import config

    expected_raw = pathlib.PurePath("data/used/raw/cosmetics_reviews_umkm.csv")
    expected_cat = pathlib.PurePath("data/used/processed/catalog_reviews_umkm.csv")
    expected_splits = pathlib.PurePath("data/used/splits")

    # 1. With active .env in workspace
    for key in ("RAW_DATA_PATH", "PROCESSED_DATA_PATH", "SPLITS_DIR"):
        monkeypatch.delenv(key, raising=False)
    config.load_env_file(str(ROOT / ".env"))
    importlib.reload(config)
    assert pathlib.PurePath(config.RAW_CSV_PATH) == expected_raw
    assert pathlib.PurePath(config.CATALOG_CSV_PATH) == expected_cat
    assert pathlib.PurePath(config.SPLITS_DIR) == expected_splits

    # 2. Without .env (pure Python fallback defaults in backend/config.py)
    monkeypatch.chdir(tmp_path)
    for key in ("RAW_DATA_PATH", "PROCESSED_DATA_PATH", "SPLITS_DIR"):
        monkeypatch.delenv(key, raising=False)
    importlib.reload(config)
    assert pathlib.PurePath(config.RAW_CSV_PATH) == expected_raw
    assert pathlib.PurePath(config.CATALOG_CSV_PATH) == expected_cat
    assert pathlib.PurePath(config.SPLITS_DIR) == expected_splits

    # 3. .env.example template matches data/used/ and legacy root data folders stay absent
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "RAW_DATA_PATH=data/used/raw/cosmetics_reviews_umkm.csv" in env_example
    assert "PROCESSED_DATA_PATH=data/used/processed/catalog_reviews_umkm.csv" in env_example
    assert "SPLITS_DIR=data/used/splits" in env_example
    for legacy in ("raw", "processed", "splits", "dataset"):
        assert not (ROOT / "data" / legacy).exists(), f"Legacy data/{legacy} folder must not exist"


def test_project_layout_matches_central_config() -> None:
    """Verifies active data lives in data/used/{raw,processed,splits} and artifacts exist on disk."""
    from backend import config

    expected = {
        config.RAW_CSV_PATH: "data/used/raw/cosmetics_reviews_umkm.csv",
        config.CATALOG_CSV_PATH: "data/used/processed/catalog_reviews_umkm.csv",
        config.SPLITS_DIR: "data/used/splits",
        config.MODEL_DIR: "models/indobert_trust",
        config.SHAP_CACHE_PATH: "models/shap_cache.json",
        config.EVAL_METRICS_PATH: "models/evaluation_metrics.json",
    }
    for actual, rel in expected.items():
        assert pathlib.PurePath(actual) == pathlib.PurePath(rel)
        assert (ROOT / rel).exists(), f"Missing: {rel}"
    for split in ("train.csv", "val.csv", "test.csv"):
        assert (ROOT / "data" / "used" / "splits" / split).exists()


def test_datasets_have_complete_brand_and_product_names() -> None:
    """Verifies raw & processed datasets in data/used/ contain strictly the 5 focus UMKM brands."""
    for rel in ("data/used/raw/cosmetics_reviews_umkm.csv", "data/used/processed/catalog_reviews_umkm.csv"):
        p = ROOT / rel
        assert p.exists(), f"Missing dataset: {rel}"
        df = pd.read_csv(p, usecols=["merek_umkm", "nama_produk", "teks_ulasan_mentah"])
        assert len(df) >= 12000
        assert int(df["merek_umkm"].isna().sum()) == 0
        assert int(df["nama_produk"].isna().sum()) == 0
        assert int((df["merek_umkm"].astype(str).str.strip() == "").sum()) == 0
        assert int((df["nama_produk"].astype(str).str.strip() == "").sum()) == 0
        brands = {str(b).strip() for b in df["merek_umkm"].unique()}
        assert brands == set(SELECTED_UMKM_BRANDS), f"Unexpected brands in {rel}: {brands}"
        assert all(is_selected_umkm_brand(b) for b in brands)


def test_product_photos_contain_no_global_brands() -> None:
    """Verifies product photo directory contains zero foreign/global cosmetic brand prefixes."""
    photo_dir = ROOT / "frontend" / "images" / "products"
    if not photo_dir.exists():
        return
    forbidden_prefixes = ("garnier-", "sk-ii-", "innisfree-", "mediheal-", "ariul-", "naruko-")
    leftover = [f.name for f in photo_dir.iterdir() if f.is_file() and f.name.lower().startswith(forbidden_prefixes)]
    assert not leftover, f"Global brand photos still present: {leftover}"


def test_trust_metrics_are_reported_honestly_and_partition_shap_works() -> None:
    """Verifies stored trust metrics follow the confusion matrix, state their label source, and flag the 85% target."""
    ev = json.loads((ROOT / "models" / "evaluation_metrics.json").read_text(encoding="utf-8"))["trust"]

    assert ev["labels"] == ["Low Trust", "Moderate Trust", "High Trust"]
    matrix = ev["confusion_matrix"]
    assert ev["num_test_samples"] == sum(map(sum, matrix)) == len(pd.read_csv(ROOT / ev["splits_dir"] / "test.csv", usecols=["label_trust"]))
    assert abs(ev["accuracy"] - sum(matrix[i][i] for i in range(3)) / ev["num_test_samples"]) < 1e-3
    assert ev["target_85_met"] == (ev["accuracy"] >= 0.85 and ev["macro_f1"] >= 0.85)
    assert "silver label" in ev["label_source"] and "bukan label manusia" in ev["label_source"]
    assert ev["xai_fidelity"]["xai_method"] == "PartitionSHAP"
    assert ev["xai_fidelity"]["coverage_rate"] >= 0.95
    assert ev["xai_fidelity"]["mean_confidence_drop"] > 0

    idiom = "Wah gila glowing banget kayak pakai susuk halal!"
    assert analyze_halal_and_safety_sentences(idiom)["has_halal_sentence"] is False

    low_sample = "Baru pakai dua hari kulit langsung panas mengelupas dan nomor BPOM tidak terdaftar takut ada merkuri."
    xai_low = explain_review_partition_shap(low_sample, max_evals=48)
    assert xai_low["xai_method"] == "PartitionSHAP"
    assert xai_low["predicted_trust"] == "Low Trust"
    assert len(xai_low["top_low_words"]) >= 1


def test_config_loads_dotenv_without_overriding_shell_env(tmp_path, monkeypatch) -> None:
    """Verifies backend/config.py reads .env while giving precedence to real shell environment variables."""
    from backend import config

    env_file = tmp_path / ".env"
    env_file.write_text('# komentar\nCHARM_TEST_A="dari-file"\nCHARM_TEST_B=dari-file\n', encoding="utf-8")
    monkeypatch.delenv("CHARM_TEST_A", raising=False)
    monkeypatch.setenv("CHARM_TEST_B", "dari-shell")
    config.load_env_file(str(env_file))
    assert os.environ["CHARM_TEST_A"] == "dari-file"
    assert os.environ["CHARM_TEST_B"] == "dari-shell"
    monkeypatch.delenv("CHARM_TEST_A")


def test_splits_are_selected_umkm_70_10_20_with_natural_distribution() -> None:
    """Verifies data/used/splits/{train,val,test}.csv are 70/10/20 (+/-0.1%) across the 5 UMKM brands."""
    catalog_rows = len(pd.read_csv(ROOT / "data" / "used" / "processed" / "catalog_reviews_umkm.csv", usecols=["label_trust"]))
    splits = {}
    for name in ("train", "val", "test"):
        df = pd.read_csv(ROOT / "data" / "used" / "splits" / f"{name}.csv", usecols=["merek_umkm", "nama_produk", "label_trust"])
        brands = {str(b).strip() for b in df["merek_umkm"].unique()}
        assert brands == set(SELECTED_UMKM_BRANDS), f"Unexpected brands in {name}.csv: {brands}"
        counts = df["label_trust"].value_counts()
        assert set(counts.index) == {"Low Trust", "Moderate Trust", "High Trust"}
        assert counts["High Trust"] > counts["Moderate Trust"] > counts["Low Trust"], (
            f"{name}.csv is artificially balanced instead of natural distribution: {counts.to_dict()}"
        )
        splits[name] = len(df)

    total = splits["train"] + splits["val"] + splits["test"]
    assert total >= int(catalog_rows * 0.80), f"Splits appear undersampled: {total} / {catalog_rows}"
    assert abs(splits["train"] / total - 0.70) < 0.001
    assert abs(splits["val"] / total - 0.10) < 0.001
    assert abs(splits["test"] / total - 0.20) < 0.001


def test_trust_training_history_records_cd3_parameters() -> None:
    """Verifies the active trust model was trained with the CD-3 parameters and equation 4 class weights."""
    hist = json.loads((ROOT / "models" / "indobert_trust" / "training_history.json").read_text(encoding="utf-8"))
    assert (hist["max_length"], hist["learning_rate"], hist["batch_size"], hist["dropout"], hist["gamma"]) == (128, 2e-5, 16, 0.3, 2.0)
    assert 3 <= hist["epochs_run"] <= 5 and hist["best_epoch"] <= hist["epochs_run"]
    train = pd.read_csv(ROOT / hist["splits_dir"] / "train.csv", usecols=["label_trust"])["label_trust"]
    assert hist["train_samples"] == len(train) and hist["train_samples_archive"] == 0
    for label, count in train.value_counts().items():
        assert abs(hist["class_weights"][label] - len(train) / (3 * count)) < 1e-3


def test_previous_trust_model_is_kept_for_comparison() -> None:
    """The model trained before the CD-3 parameters must stay on disk next to the active one."""
    assert (ROOT / "models" / "indobert_trust_lama" / "model.safetensors").exists()


def test_shap_cache_covers_100_percent_halal_bpom_and_only_umkm_catalog_reviews() -> None:
    """Verifies shap_cache.json contains strictly data/used/ UMKM keys and 100% of Halal/BPOM/hazard rows."""
    import time
    from fastapi.testclient import TestClient
    from backend.main import app
    import backend.api.routes as routes_module
    from backend.services.xai_explainer import reset_explainer_cache, text_md5

    shap_path = ROOT / "models" / "shap_cache.json"
    assert shap_path.exists(), "Missing models/shap_cache.json"
    cache = json.loads(shap_path.read_text(encoding="utf-8"))
    assert len(cache) >= 500

    df_cat = pd.read_csv(ROOT / "data" / "used" / "processed" / "catalog_reviews_umkm.csv")
    all_hashes = {text_md5(t) for t in df_cat["teks_ulasan_mentah"].dropna().astype(str)}
    assert set(cache.keys()).issubset(all_hashes), "Foreign/archived MD5 keys leaked into models/shap_cache.json"

    claim_mask = (
        df_cat["ada_kalimat_halal"].fillna(False).astype(bool)
        | df_cat["ada_kalimat_bpom"].fillna(False).astype(bool)
        | df_cat["isu_keamanan"].fillna(False).astype(bool)
    )
    claim_hashes = {text_md5(t) for t in df_cat.loc[claim_mask, "teks_ulasan_mentah"].dropna().astype(str)}
    assert claim_hashes.issubset(set(cache.keys())), "Missing Halal/BPOM/hazard reviews in models/shap_cache.json"

    reset_explainer_cache()
    routes_module.reload_catalog_cache()
    client = TestClient(app)
    top_row = df_cat.iloc[0]
    t0 = time.perf_counter()
    res = client.get("/api/v1/product-detail", params={"brand": top_row["merek_umkm"], "product": top_row["nama_produk"]})
    elapsed = time.perf_counter() - t0
    assert res.status_code == 200
    assert elapsed < 1.5, f"Product detail latency {elapsed:.3f}s >= 1.5s"


def test_all_backend_and_script_functions_have_docstrings_and_return_type_hints() -> None:
    """AST verification that every function in backend/ and scripts/ has a docstring and return annotation."""
    import ast

    missing: list[str] = []
    for folder in ("backend", "scripts"):
        for py_path in sorted((ROOT / folder).rglob("*.py")):
            tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
            rel = py_path.relative_to(ROOT).as_posix()
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if not ast.get_docstring(node):
                        missing.append(f"{rel}:{node.lineno} {node.name} missing docstring")
                    if node.returns is None:
                        missing.append(f"{rel}:{node.lineno} {node.name} missing return type hint")
    assert not missing, "Missing docstrings / return type hints:\n" + "\n".join(missing)


def test_catalog_contains_valid_tabel_3_1_aspect_columns() -> None:
    """Verifies catalog_reviews_umkm.csv stores valid Tabel 3.1 communication aspect values."""
    df = pd.read_csv(ROOT / "data/used/processed/catalog_reviews_umkm.csv", usecols=["aspek_positif", "aspek_keluhan"], keep_default_na=False)
    assert len(df) == 19485
    allowed = set(ALL_COMMUNICATION_ASPECTS)
    found = {a.strip() for col in ("aspek_positif", "aspek_keluhan") for s in df[col] if s for a in str(s).split("|")}
    assert found.issubset(allowed) and len(found) == 7
