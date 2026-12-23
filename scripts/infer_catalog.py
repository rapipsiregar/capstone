"""
CLI to Store the Predictions of the Three Models for Every Catalog Review (CD-3 Table 3.4) (<= 256 LOC).
Run it again after build_dataset.py or after a model changes, because rebuilding the catalog drops these columns.

  python scripts/infer_catalog.py
"""

import argparse
import json
import os
import sys
from typing import Any, Dict

import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import CATALOG_CSV_PATH  # noqa: E402
from backend.services.catalog_inference import PREDICTION_COLUMNS, predict_review_columns  # noqa: E402


def store_catalog_predictions(catalog_csv_path: str = CATALOG_CSV_PATH) -> Dict[str, Any]:
    """Adds the prediction columns to the catalog and leaves every other column untouched."""
    df = pd.read_csv(catalog_csv_path, keep_default_na=False, dtype=str)
    preds = predict_review_columns(df["teks_ulasan_mentah"].tolist())
    out = pd.concat([df.drop(columns=[c for c in PREDICTION_COLUMNS if c in df.columns]), preds], axis=1)
    out.to_csv(catalog_csv_path + ".tmp", index=False, encoding="utf-8-sig")
    os.replace(catalog_csv_path + ".tmp", catalog_csv_path)
    return {
        "rows": len(out), "rows_predicted": int((preds["pred_sentiment"].notna() & preds["pred_trust_level"].notna()).sum()),
        "pred_sentiment": preds["pred_sentiment"].value_counts().to_dict(),
        "pred_trust_level": preds["pred_trust_level"].value_counts().to_dict(),
        "pred_aspect": preds["pred_aspect"].str.split(" | ", regex=False).explode().value_counts().to_dict(),
    }


if __name__ == "__main__":
    argparse.ArgumentParser(description="Simpan prediksi ketiga model ke katalog.").parse_args()
    print(json.dumps(store_catalog_predictions(), indent=2, ensure_ascii=False), flush=True)
