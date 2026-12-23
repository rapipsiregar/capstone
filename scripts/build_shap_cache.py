"""
PartitionSHAP Cache Builder of one model for every catalog review (<= 256 LOC).
Halal, BPOM, and hazard reviews plus the first reviews of each product come first, then all the others.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
import sys
import time
from typing import Any, Dict, List

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import CATALOG_CSV_PATH, SHAP_CACHE_PATH  # noqa: E402
from backend.services.xai_explainer import (  # noqa: E402
    explain_review_partition_shap, load_shap_cache, save_shap_cache, text_md5,
)
from backend.services.xai_targets import explain_target, load_target_cache, save_target_cache  # noqa: E402

MAX_EVALS = 48
SAVE_EVERY = 1000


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


def _read_cache(target: str) -> Dict[str, Dict[str, Any]]:
    """Reads the finished explanations of one model."""
    return load_shap_cache(SHAP_CACHE_PATH) if target == "trust" else load_target_cache(target)


def _write_cache(target: str, records: Dict[str, Dict[str, Any]]) -> None:
    """Writes the explanations of one model to that model's own cache file."""
    if target == "trust":
        save_shap_cache(records, cache_path=SHAP_CACHE_PATH)
    else:
        save_target_cache(target, records)


def build_target_cache(target: str = "trust", catalog_csv_path: str = CATALOG_CSV_PATH, workers: int = 2, rebuild: bool = False) -> Dict[str, Any]:
    """Explains the catalog reviews that have no explanation yet (or all with rebuild) and saves the work in between."""
    df_cat = pd.read_csv(catalog_csv_path)
    everything = df_cat["teks_ulasan_mentah"].dropna().astype(str).str.strip().tolist()
    texts = {text_md5(t): t for t in select_priority_umkm_texts(df_cat) + everything if t}
    records = {} if rebuild else dict(_read_cache(target))
    todo = [t for key, t in texts.items() if key not in records]
    print(f"[{target}] {len(todo)} dari {len(texts)} ulasan belum punya penjelasan", flush=True)
    start = time.time()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for done, (raw_t, record) in enumerate(zip(todo, pool.map(EXPLAINERS[target], todo, chunksize=8)), start=1):
            records[text_md5(raw_t)] = record
            if done % SAVE_EVERY == 0:
                _write_cache(target, records)
                print(f"[{target}] {done}/{len(todo)}, {(time.time() - start) / done:.3f} detik per ulasan", flush=True)
    _write_cache(target, records)
    return {"target": target, "cached_records": len(records), "catalog_texts": len(texts), "catalog_rows": len(df_cat)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Lengkapi cache PartitionSHAP satu model; bisa dihentikan lalu dilanjutkan.")
    parser.add_argument("--target", choices=tuple(EXPLAINERS), default="trust")
    parser.add_argument("--workers", type=int, default=2, help="jumlah proses; tiap proses memuat model sendiri")
    parser.add_argument("--rebuild", action="store_true", help="hitung semua dari awal; wajib setelah model dilatih ulang")
    args = parser.parse_args()
    print(json.dumps(build_target_cache(args.target, workers=args.workers, rebuild=args.rebuild)), flush=True)
