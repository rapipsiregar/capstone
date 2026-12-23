"""
PartitionSHAP Cache Builder of one model for the catalog reviews shown first on the dashboard (<= 256 LOC).
Covers 100% of Halal, BPOM, and hazard reviews plus page-1, Low Trust, and High Trust reviews per product.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
import sys
from typing import Any, Dict, List

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import CATALOG_CSV_PATH, SHAP_CACHE_PATH  # noqa: E402
from backend.services.xai_explainer import (  # noqa: E402
    explain_review_partition_shap, save_shap_cache, text_md5,
)
from backend.services.xai_targets import explain_target, save_target_cache  # noqa: E402

MAX_EVALS = 48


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


def _explain_trust(raw_text: str) -> Dict[str, Any]:
    """Explains one review with the trust model inside a worker process."""
    return explain_review_partition_shap(raw_text, max_evals=MAX_EVALS)


def _explain_sentiment(raw_text: str) -> Dict[str, Any]:
    """Explains one review with the sentiment model inside a worker process."""
    return explain_target(raw_text, "sentiment", max_evals=MAX_EVALS)


def _explain_aspect(raw_text: str) -> Dict[str, Any]:
    """Explains one review with the aspect model inside a worker process."""
    return explain_target(raw_text, "aspect", max_evals=MAX_EVALS)


EXPLAINERS = {"trust": _explain_trust, "sentiment": _explain_sentiment, "aspect": _explain_aspect}


def build_target_cache(target: str = "trust", catalog_csv_path: str = CATALOG_CSV_PATH, workers: int = 2) -> Dict[str, Any]:
    """Explains the priority catalog reviews with one model and writes that model's own cache file."""
    df_cat = pd.read_csv(catalog_csv_path)
    texts = select_priority_umkm_texts(df_cat)
    print(f"[{target}] menjelaskan {len(texts)} ulasan prioritas...", flush=True)
    records: Dict[str, Dict[str, Any]] = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for raw_t, record in zip(texts, pool.map(EXPLAINERS[target], texts, chunksize=8)):
            records[text_md5(raw_t)] = record
            if len(records) % 300 == 0:
                print(f"[{target}] {len(records)}/{len(texts)}", flush=True)
    if target == "trust":
        save_shap_cache(records, cache_path=SHAP_CACHE_PATH)
    else:
        save_target_cache(target, records)
    return {"target": target, "cached_records": len(records), "catalog_rows": len(df_cat)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bangun ulang cache PartitionSHAP satu model.")
    parser.add_argument("--target", choices=tuple(EXPLAINERS), default="trust")
    parser.add_argument("--workers", type=int, default=2, help="jumlah proses; tiap proses memuat model sendiri")
    args = parser.parse_args()
    print(json.dumps(build_target_cache(args.target, workers=args.workers)), flush=True)
