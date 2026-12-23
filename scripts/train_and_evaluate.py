"""
Reproducible End-to-End Training, Evaluation, & SHAP Cache Builder for CHARM (data/used/).
Fine-tunes the single IndoBERT 3-class Trust model with Class-Weighted Focal Loss (gamma=2.0),
evaluates honestly on 20% test.csv, runs PartitionSHAP fidelity tests, and builds a clean
models/shap_cache.json covering 100% of Halal, BPOM, hazard, and per-product UMKM reviews (<= 256 LOC).
"""

import json
import os
import sys
from typing import Dict, List

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import CATALOG_CSV_PATH, EVAL_METRICS_PATH, SHAP_CACHE_PATH, SPLITS_DIR  # noqa: E402
from backend.services.indobert_model import evaluate_trust_model, reset_model_cache, train_trust_model  # noqa: E402
from backend.services.xai_explainer import (  # noqa: E402
    evaluate_xai_fidelity,
    explain_review_partition_shap,
    reset_explainer_cache,
    save_shap_cache,
    text_md5,
)


def select_priority_umkm_texts(df_cat: pd.DataFrame) -> List[str]:
    """Selects 100% of Halal/BPOM/hazard reviews plus page-1, Low Trust, & High Trust representatives per product."""
    ordered: List[str] = []
    seen: set[str] = set()

    def _add(series: pd.Series) -> None:
        """Appends unique raw review texts while preserving deterministic order."""
        for raw_t in series.dropna().astype(str):
            s = raw_t.strip()
            if s:
                h = text_md5(s)
                if h not in seen:
                    seen.add(h)
                    ordered.append(s)

    claim_mask = (
        df_cat["ada_kalimat_halal"].fillna(False).astype(bool)
        | df_cat["ada_kalimat_bpom"].fillna(False).astype(bool)
        | df_cat["isu_keamanan"].fillna(False).astype(bool)
    )
    _add(df_cat.loc[claim_mask, "teks_ulasan_mentah"])

    for _, grp in df_cat.groupby(["merek_umkm", "nama_produk"], sort=False):
        _add(grp["teks_ulasan_mentah"].head(8))
        _add(grp.loc[grp["label_trust"] == "Low Trust", "teks_ulasan_mentah"].head(4))
        _add(grp.loc[grp["label_trust"] == "High Trust", "teks_ulasan_mentah"].head(3))
    return ordered


def build_clean_umkm_shap_cache(
    catalog_csv_path: str = CATALOG_CSV_PATH,
    cache_path: str = SHAP_CACHE_PATH,
    max_evals: int = 48,
) -> Dict[str, int]:
    """Deletes any stale SHAP cache and computes fresh PartitionSHAP attributions strictly for data/used/."""
    if os.path.exists(cache_path):
        os.remove(cache_path)
    reset_explainer_cache()
    df_cat = pd.read_csv(catalog_csv_path)
    targets = select_priority_umkm_texts(df_cat)
    print(f"Building clean PartitionSHAP cache for {len(targets)} priority UMKM reviews...", flush=True)
    cache = {}
    for idx, raw_t in enumerate(targets, start=1):
        cache[text_md5(raw_t)] = explain_review_partition_shap(raw_t, max_evals=max_evals)
        if idx % 150 == 0 or idx == len(targets):
            save_shap_cache(cache, cache_path=cache_path)
            print(f"  Cached {idx}/{len(targets)} PartitionSHAP records...", flush=True)
    return {"cached_records": len(cache), "catalog_rows": len(df_cat)}


def main() -> None:
    """Runs the 4-stage reproducible UMKM training, evaluation, XAI fidelity, and SHAP caching pipeline."""
    print("=== [1/4] FINE-TUNING SINGLE INDOBERT MODEL ON DATA/USED/SPLITS (FOCAL LOSS GAMMA=2.0) ===", flush=True)
    tr = train_trust_model(epochs=4, batch_size=16, lr=3e-5, max_length=256, gamma=2.0, seed=42)
    print("Training summary:", tr, flush=True)

    print("=== [2/4] HONEST EVALUATION ON 20% HELD-OUT DATA/USED/SPLITS/TEST.CSV ===", flush=True)
    reset_model_cache()
    ev = evaluate_trust_model(batch_size=32, max_length=256)
    print(f"Test Accuracy: {ev['accuracy']:.4f} | Test Macro F1: {ev['macro_f1']:.4f}", flush=True)
    if ev["accuracy"] < 0.85 or ev["macro_f1"] < 0.85:
        raise RuntimeError(f"Evaluation below 85% threshold: Acc={ev['accuracy']:.4f}, MacroF1={ev['macro_f1']:.4f}")

    print("=== [3/4] QUANTITATIVE PARTITIONSHAP FIDELITY & COVERAGE EVALUATION ===", flush=True)
    df_test = pd.read_csv(os.path.join(SPLITS_DIR, "test.csv"))
    sample_texts = (
        pd.concat([grp.head(40) for _, grp in df_test.groupby("label_trust")])["teks_ulasan_mentah"]
        .dropna().astype(str).tolist()
    )
    fid = evaluate_xai_fidelity(sample_texts, max_evals=64)
    print("PartitionSHAP Fidelity:", fid, flush=True)
    ev["xai_fidelity"] = fid
    with open(EVAL_METRICS_PATH, "w", encoding="utf-8") as fh:
        json.dump(ev, fh, indent=2)

    print("=== [4/4] REBUILDING CLEAN MODELS/SHAP_CACHE.JSON FOR 5 UMKM BRANDS ===", flush=True)
    cache_stats = build_clean_umkm_shap_cache(max_evals=48)
    print("Done! SHAP cache summary:", cache_stats, flush=True)


if __name__ == "__main__":
    main()
