"""
CLI Pipeline Step 2: Build Processed Catalog & Stratified 70/10/20 Local ML Splits.
Uses 100% of trainable Indonesian local/UMKM reviews by default (max_per_class=None),
preserving the natural class distribution for Class-Weighted Focal Loss training (<= 256 LOC).
"""

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import CATALOG_CSV_PATH, RAW_CSV_PATH, SPLITS_DIR  # noqa: E402
from backend.services.trust_annotator import annotate_catalog_dataframe, build_curated_splits  # noqa: E402


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Parses CLI arguments for dataset building and stratified 70/10/20 splitting."""
    parser = argparse.ArgumentParser(
        description="Bangun catalog_reviews.csv dan split 70/10/20 dari 100% data trainable lokal Indonesia.",
    )
    parser.add_argument("--raw-csv", default=RAW_CSV_PATH, help="Path CSV mentah ulasan lokal.")
    parser.add_argument("--catalog-csv", default=CATALOG_CSV_PATH, help="Path output catalog_reviews.csv.")
    parser.add_argument("--output-dir", default=SPLITS_DIR, help="Direktori output train/val/test.csv.")
    parser.add_argument(
        "--max-per-class",
        type=int,
        default=None,
        help="Batas opsional per kelas (default: None = 100%% data trainable tanpa undersampling).",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed untuk stratifikasi.")
    parser.add_argument(
        "--catalog-only",
        action="store_true",
        help="Hanya perbarui catalog_reviews.csv tanpa menyentuh data/splits/{train,val,test}.csv.",
    )
    return parser.parse_args(argv)


def refresh_catalog_only(
    raw_csv_path: str = RAW_CSV_PATH,
    catalog_csv_path: str = CATALOG_CSV_PATH,
) -> Dict[str, Any]:
    """Re-annotates raw_csv_path into catalog_csv_path without modifying train/val/test splits."""
    df = pd.read_csv(raw_csv_path).dropna(subset=["merek_umkm", "nama_produk", "teks_ulasan_mentah"]).copy()
    df["teks_ulasan_mentah"] = df["teks_ulasan_mentah"].astype(str).str.strip()
    df = df[df["teks_ulasan_mentah"] != ""].drop_duplicates(subset=["teks_ulasan_mentah"]).reset_index(drop=True)
    df, _ = annotate_catalog_dataframe(df, check_trainable=False)

    os.makedirs(os.path.dirname(catalog_csv_path) or ".", exist_ok=True)
    tmp_path = catalog_csv_path + ".tmp"
    df.to_csv(tmp_path, index=False, encoding="utf-8-sig")
    os.replace(tmp_path, catalog_csv_path)

    return {
        "mode": "catalog_only",
        "catalog_rows": len(df),
        "halal_sentence_rows": int(df["ada_kalimat_halal"].sum()),
        "halal_affirmation_rows": int((df["polaritas_halal"] == "affirmation").sum()),
        "halal_doubt_rows": int((df["polaritas_halal"] == "doubt").sum()),
        "bpom_sentence_rows": int(df["ada_kalimat_bpom"].sum()),
        "hazard_doubt_rows": int(df["isu_keamanan"].sum()),
        "aspect_positive_rows": int((df["aspek_positif"].astype(str).str.strip() != "").sum()),
        "aspect_concern_rows": int((df["aspek_keluhan"].astype(str).str.strip() != "").sum()),
        "trust_distribution": df["label_trust"].value_counts().to_dict(),
    }


def run_build_dataset(
    raw_csv_path: str = RAW_CSV_PATH,
    output_dir: str = SPLITS_DIR,
    catalog_csv_path: str = CATALOG_CSV_PATH,
    max_per_class: Optional[int] = None,
    seed: int = 42,
) -> Dict[str, Any]:
    """Executes build_curated_splits with natural full-data default (max_per_class=None)."""
    return build_curated_splits(
        raw_csv_path=raw_csv_path,
        output_dir=output_dir,
        max_per_class=max_per_class,
        seed=seed,
        catalog_csv_path=catalog_csv_path,
    )


def main(argv: Optional[List[str]] = None) -> None:
    """CLI entrypoint that rebuilds catalog_reviews.csv (and splits unless --catalog-only)."""
    args = parse_args(argv)
    if args.catalog_only:
        stats = refresh_catalog_only(
            raw_csv_path=args.raw_csv,
            catalog_csv_path=args.catalog_csv,
        )
    else:
        stats = run_build_dataset(
            raw_csv_path=args.raw_csv,
            output_dir=args.output_dir,
            catalog_csv_path=args.catalog_csv,
            max_per_class=args.max_per_class,
            seed=args.seed,
        )
    print(json.dumps(stats, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
