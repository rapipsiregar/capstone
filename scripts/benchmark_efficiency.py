"""
Task 5.2: Manual Monitoring vs Sensereine (IndoBERT + PartitionSHAP) Time-Efficiency Benchmark.
Measures real inference latency on the most popular active UMKM product in data/used/
against the manual UMKM review-reading baseline and writes empirical JSON proof (<= 256 LOC).
"""

import argparse
import json
import os
import sys
import time
from typing import Any, Dict, List, Optional

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import CATALOG_CSV_PATH, MODEL_DIR  # noqa: E402
from backend.services.halal_detector import analyze_halal_and_safety_sentences  # noqa: E402
from backend.services.indobert_model import load_classifier, predict_trust_batch  # noqa: E402
from backend.services.indobert_utils import get_device  # noqa: E402
from backend.services.xai_explainer import explain_review_partition_shap, get_partition_shap_explainer  # noqa: E402

DEFAULT_BENCHMARK_JSON = os.path.join("models", "efficiency_benchmark.json")


def run_efficiency_benchmark(
    catalog_csv_path: str = CATALOG_CSV_PATH,
    model_dir: str = MODEL_DIR,
    brand: Optional[str] = None,
    product: Optional[str] = None,
    shap_sample_size: int = 25,
    shap_max_evals: int = 48,
    manual_sec_per_review: float = 45.0,
    output_json_path: str = DEFAULT_BENCHMARK_JSON,
) -> Dict[str, Any]:
    """Benchmarks real IndoBERT + PartitionSHAP per-review latency on an active UMKM product."""
    df = pd.read_csv(catalog_csv_path)
    if brand and product:
        sub = df[
            (df["merek_umkm"].astype(str).str.lower() == brand.strip().lower())
            & (df["nama_produk"].astype(str).str.lower() == product.strip().lower())
        ]
    else:
        top_pair = (
            df.groupby(["merek_umkm", "nama_produk"]).size()
            .reset_index(name="cnt").sort_values("cnt", ascending=False).iloc[0]
        )
        sub = df[(df["merek_umkm"] == top_pair["merek_umkm"]) & (df["nama_produk"] == top_pair["nama_produk"])]

    if sub.empty:
        raise ValueError("Produk UMKM tidak ditemukan pada katalog aktif.")

    b_name = str(sub["merek_umkm"].iloc[0])
    p_name = str(sub["nama_produk"].iloc[0])
    texts = sub["teks_ulasan_mentah"].dropna().astype(str).tolist()
    n_total = len(texts)

    # 1. Cold load / warm-up pass (measured separately from steady-state per-review throughput)
    t_warm0 = time.perf_counter()
    load_classifier(model_dir)
    get_partition_shap_explainer(model_dir)
    predict_trust_batch([texts[0]], model_dir=model_dir)
    explain_review_partition_shap(texts[0], model_dir=model_dir, max_evals=shap_max_evals)
    warmup_sec = time.perf_counter() - t_warm0

    # 2. Full-product IndoBERT 3-class Trust + Contextual Halal/BPOM sentence analysis
    t_cls0 = time.perf_counter()
    predict_trust_batch(texts, model_dir=model_dir)
    for raw_t in texts:
        analyze_halal_and_safety_sentences(raw_t)
    cls_total_sec = time.perf_counter() - t_cls0
    cls_per_rev = cls_total_sec / max(1, n_total)

    # 3. Live uncached PartitionSHAP explanation timing across shap_sample_size reviews
    n_shap = min(max(1, shap_sample_size), n_total)
    shap_targets = texts[:n_shap]
    t_shap0 = time.perf_counter()
    for raw_t in shap_targets:
        explain_review_partition_shap(raw_t, model_dir=model_dir, max_evals=shap_max_evals)
    shap_total_sec = time.perf_counter() - t_shap0
    shap_per_rev = shap_total_sec / n_shap

    combined_per_rev = cls_per_rev + shap_per_rev
    manual_total_sec = n_total * manual_sec_per_review
    sensereine_full_xai_total_sec = n_total * combined_per_rev

    report: Dict[str, Any] = {
        "device": str(get_device()),
        "brand_name": b_name,
        "product_name": p_name,
        "product_total_reviews": n_total,
        "shap_evaluated_reviews": n_shap,
        "shap_max_evals": shap_max_evals,
        "warmup_load_sec": round(warmup_sec, 4),
        "indobert_plus_halal_total_sec": round(cls_total_sec, 4),
        "indobert_plus_halal_per_review_sec": round(cls_per_rev, 4),
        "live_partition_shap_sample_total_sec": round(shap_total_sec, 4),
        "live_partition_shap_per_review_sec": round(shap_per_rev, 4),
        "combined_pipeline_per_review_sec": round(combined_per_rev, 4),
        "manual_baseline_sec_per_review": manual_sec_per_review,
        "estimated_manual_total_minutes": round(manual_total_sec / 60.0, 2),
        "estimated_sensereine_full_xai_total_minutes": round(sensereine_full_xai_total_sec / 60.0, 2),
        "speedup_factor_vs_manual": round(manual_sec_per_review / max(1e-6, combined_per_rev), 2),
    }
    if os.path.exists(output_json_path):
        with open(output_json_path, encoding="utf-8") as fh:
            stored = json.load(fh)
        if "tanpa_gpu" in stored:
            report["tanpa_gpu"] = stored["tanpa_gpu"]
    os.makedirs(os.path.dirname(output_json_path) or ".", exist_ok=True)
    with open(output_json_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, ensure_ascii=False)
    return report


def main(argv: Optional[List[str]] = None) -> None:
    """CLI entrypoint for executing the Sensereine vs manual UMKM monitoring benchmark."""
    ap = argparse.ArgumentParser(description="Benchmark efisiensi waktu Sensereine vs pembacaan manual UMKM.")
    ap.add_argument("--brand", default=None)
    ap.add_argument("--product", default=None)
    ap.add_argument("--shap-samples", type=int, default=25)
    ap.add_argument("--manual-sec", type=float, default=45.0)
    ap.add_argument("--output-json", default=DEFAULT_BENCHMARK_JSON)
    args = ap.parse_args(argv)
    res = run_efficiency_benchmark(
        brand=args.brand, product=args.product, shap_sample_size=args.shap_samples,
        manual_sec_per_review=args.manual_sec, output_json_path=args.output_json,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
