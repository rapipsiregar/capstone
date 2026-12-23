"""
Central data & model paths for Sensereine (single source of truth, overridable via .env or environment).

Pipeline: data/used/raw (mentah) -> data/used/processed (bersih + label) -> data/used/splits (train/val/test)
-> models/indobert_{sentiment,aspect,trust} (3 model single-task) -> models/shap_cache*.json (satu cache penjelasan per target)
& models/evaluation_metrics.json (metrik per target).
"""

import os


def load_env_file(env_path: str = ".env") -> None:
    """Loads KEY=VALUE lines from .env into os.environ without overriding variables already set."""
    if not os.path.exists(env_path):
        return
    with open(env_path, encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if s and not s.startswith("#") and "=" in s:
                k, v = s.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env_file()

RAW_CSV_PATH: str = os.environ.get("RAW_DATA_PATH", os.path.join("data", "used", "raw", "cosmetics_reviews_umkm.csv"))
CATALOG_CSV_PATH: str = os.environ.get("PROCESSED_DATA_PATH", os.path.join("data", "used", "processed", "catalog_reviews_umkm.csv"))
SPLITS_DIR: str = os.environ.get("SPLITS_DIR", os.path.join("data", "used", "splits"))
SPLIT_MANIFEST_PATH: str = os.path.join("data", "used", "split_manifest.csv")
ASPECT_EXTRA_TRAIN_PATH: str = os.path.join(SPLITS_DIR, "aspect_extra_train.csv")
ARCHIVE_CATALOG_CSV_PATH: str = os.path.join("data", "archive", "processed", "catalog_reviews_other_240_brands.csv")

MODEL_DIR: str = os.environ.get("INDOBERT_TRUST_MODEL_PATH", os.path.join("models", "indobert_trust"))
SENTIMENT_MODEL_DIR: str = os.environ.get("INDOBERT_SENTIMENT_MODEL_PATH", os.path.join("models", "indobert_sentiment"))
ASPECT_MODEL_DIR: str = os.environ.get("INDOBERT_ASPECT_MODEL_PATH", os.path.join("models", "indobert_aspect"))
SHAP_CACHE_PATH: str = os.environ.get("SHAP_CACHE_PATH", os.path.join("models", "shap_cache.json"))
SENTIMENT_SHAP_CACHE_PATH: str = os.path.join("models", "shap_cache_sentiment.json")
ASPECT_SHAP_CACHE_PATH: str = os.path.join("models", "shap_cache_aspect.json")
EVAL_METRICS_PATH: str = os.environ.get("EVAL_METRICS_PATH", os.path.join("models", "evaluation_metrics.json"))

PUBLIC_MODE: bool = os.environ.get("APP_MODE", "").strip().lower() != "development"  # a missing or misspelled value stays closed
DATA_LINK_MINUTES: int = int(os.environ.get("DATA_LINK_MINUTES") or 30)
DATA_LINK_SECRET: str = os.environ.get("DATA_LINK_SECRET", "")
RATE_LIMIT_PER_MINUTE: int = int(os.environ.get("RATE_LIMIT_PER_MINUTE") or 6000)  # per address: one Wi-Fi can hold many people
ANSWER_CACHE_MB: int = int(os.environ.get("ANSWER_CACHE_MB") or 64)
RUN_MODEL_ON_REQUEST: bool = not PUBLIC_MODE  # online, a missing explanation stays missing instead of blocking visitors
USABILITY_DIR: str = os.path.join("docs", "usabilitas")
