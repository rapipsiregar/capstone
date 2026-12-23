"""
CLI Pipeline Step 2: Build the Processed Catalog & Joint 70/10/20 Splits (sentiment, 7 aspects, trust).
Keeps the natural class distribution, reuses data/used/split_manifest.csv so no review changes split,
and writes archive Halal/BPOM reviews to a separate file for aspect training only (<= 256 LOC).
"""

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import (  # noqa: E402
    ARCHIVE_CATALOG_CSV_PATH, CATALOG_CSV_PATH, RAW_CSV_PATH, SPLIT_MANIFEST_PATH, SPLITS_DIR,
)
from backend.services.dataset_builder import annotate_catalog_dataframe, load_unique_reviews  # noqa: E402
from backend.services.dataset_splits import build_curated_splits  # noqa: E402


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    """Parses CLI arguments for dataset building and stratified 70/10/20 splitting."""
    parser = argparse.ArgumentParser(
        description="Bangun catalog_reviews.csv dan split 70/10/20 dari 100% data trainable lokal Indonesia.",
    )
    parser.add_argument("--raw-csv", default=RAW_CSV_PATH, help="Path CSV mentah ulasan lokal.")
    parser.add_argument("--catalog-csv", default=CATALOG_CSV_PATH, help="Path output catalog_reviews.csv.")
    parser.add_argument("--output-dir", default=SPLITS_DIR, help="Direktori output train/val/test.csv.")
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
    df = annotate_catalog_dataframe(load_unique_reviews(raw_csv_path))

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
    seed: int = 42,
) -> Dict[str, Any]:
    """Builds the joint splits; the manifest and archive file are used only for the project's own splits folder."""
    is_active = os.path.normpath(output_dir) == os.path.normpath(SPLITS_DIR)
    return build_curated_splits(
        raw_csv_path=raw_csv_path,
        output_dir=output_dir,
        seed=seed,
        catalog_csv_path=catalog_csv_path,
        manifest_path=SPLIT_MANIFEST_PATH if is_active else None,
        archive_csv_path=ARCHIVE_CATALOG_CSV_PATH if is_active else None,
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
            seed=args.seed,
        )
    print(json.dumps(stats, indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
