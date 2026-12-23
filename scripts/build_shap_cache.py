"""
PartitionSHAP Cache Builder for the catalog reviews shown first on the dashboard (<= 256 LOC).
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
    explain_review_partition_shap, reset_explainer_cache, save_shap_cache, text_md5,
)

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


def _explain(raw_text: str) -> Dict[str, Any]:
    """Explains one review inside a worker process."""
    return explain_review_partition_shap(raw_text, max_evals=MAX_EVALS)


def build_clean_umkm_shap_cache(
    catalog_csv_path: str = CATALOG_CSV_PATH, cache_path: str = SHAP_CACHE_PATH, workers: int = 2,
) -> Dict[str, int]:
    """Computes PartitionSHAP attributions of the current trust model for the priority catalog reviews."""
    reset_explainer_cache()
    df_cat = pd.read_csv(catalog_csv_path)
    targets = select_priority_umkm_texts(df_cat)
    print(f"Building clean PartitionSHAP cache for {len(targets)} priority UMKM reviews...", flush=True)
    cache: Dict[str, Dict[str, Any]] = {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for raw_t, record in zip(targets, pool.map(_explain, targets, chunksize=8)):
            cache[text_md5(raw_t)] = record
            if len(cache) % 150 == 0:
                print(f"  Explained {len(cache)}/{len(targets)} reviews...", flush=True)
    save_shap_cache(cache, cache_path=cache_path)
    return {"cached_records": len(cache), "catalog_rows": len(df_cat)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bangun ulang cache PartitionSHAP model trust.")
    parser.add_argument("--workers", type=int, default=2, help="jumlah proses; tiap proses memuat model sendiri")
    print(json.dumps(build_clean_umkm_shap_cache(workers=parser.parse_args().workers)), flush=True)
