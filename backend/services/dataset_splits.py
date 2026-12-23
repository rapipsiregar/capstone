"""
Joint 70/10/20 Splits for the three single-task models (sentiment, 7 aspects, trust) (<= 256 LOC).
Exclusion depends on the review text only. Archive reviews of other brands are written to a separate
file that only the aspect model may train on. A manifest of text hashes keeps every review in the same
split when labels are rebuilt.
"""

import hashlib
import os
from typing import Any, Dict, List, Optional, Sequence

import pandas as pd
from sklearn.model_selection import train_test_split

from backend.config import (
    ASPECT_EXTRA_TRAIN_PATH, CATALOG_CSV_PATH, RAW_CSV_PATH, SPLITS_DIR,
)
from backend.services.communication_aspects import ALL_COMMUNICATION_ASPECTS
from backend.services.dataset_builder import annotate_catalog_dataframe, load_unique_reviews
from backend.services.preprocessor import normalize_text_key
from backend.services.trust_annotator import UNTESTED_OR_COURIER_ONLY_RE

RARE_ASPECTS = ("Kehalalan", "Sertifikasi Halal", "BPOM")
SPLIT_NAMES = ("train", "val", "test")
MIN_STRATUM = 10
SPLIT_COLUMNS = [
    "key", "merek_umkm", "nama_produk", "kategori_produk", "teks_ulasan_mentah", "teks_ulasan_bersih",
    "label_trust", "label_sentimen", "label_aspek", "ada_kalimat_halal", "ada_kalimat_bpom", "isu_keamanan",
]


def text_key(clean_text: str) -> str:
    """Returns a stable hash of the normalised text, used to detect duplicates without storing the text."""
    return hashlib.md5(normalize_text_key(clean_text).encode("utf-8")).hexdigest()


def join_aspects(positive: str, concern: str) -> str:
    """Merges the praise and complaint columns into one canonical ' | ' list of discussed aspects."""
    found = {a.strip() for cell in (positive, concern) for a in str(cell or "").split("|")}
    return " | ".join(a for a in ALL_COMMUNICATION_ASPECTS if a in found)


def exclusion_reason(raw_text: str, clean_text: str, aspects: str) -> str:
    """Returns why a review cannot be used for modelling, or '' if it can. Reads the text only."""
    if len(clean_text.split()) < 5:
        return "teks bersih kurang dari 5 kata"
    if not aspects and UNTESTED_OR_COURIER_ONLY_RE.search(raw_text):
        return "produk belum dicoba atau hanya membahas pengiriman, tanpa aspek apa pun"
    return ""


def _strata(rows: pd.DataFrame) -> pd.Series:
    """Combines the three targets into strata; strata too small to divide fall back to a larger group."""
    rare = rows["label_aspek"].map(lambda cell: "langka" if any(a in cell.split(" | ") for a in RARE_ASPECTS) else "umum")
    key = rare + "/" + rows["label_trust"].astype(str) + "/" + rows["label_sentimen"].astype(str)
    for fallback in (rare + "/" + rows["label_trust"].astype(str), rows["label_trust"].astype(str)):
        small = key.map(key.value_counts()) < MIN_STRATUM
        key = key.where(~small, fallback)
    small = key.map(key.value_counts()) < MIN_STRATUM
    return key.where(~small, key.value_counts().idxmax())


def assign_splits(rows: pd.DataFrame, known: Dict[str, str], seed: int = 42) -> List[str]:
    """Assigns train/val/test: known keys keep their split, new rows are divided 70/10/20 by strata."""
    result = rows["key"].map(known).astype(object)
    fresh = rows[result.isna()]
    if len(fresh) >= MIN_STRATUM:
        strata = _strata(fresh)
        train_idx, rest = train_test_split(fresh.index, test_size=0.30, random_state=seed, stratify=strata)
        val_idx, test_idx = train_test_split(rest, test_size=2.0 / 3.0, random_state=seed, stratify=strata.loc[rest])
        for name, idx in zip(SPLIT_NAMES, (train_idx, val_idx, test_idx)):
            result.loc[idx] = name
    return result.fillna("train").tolist()


def _load_manifest(path: Optional[str]) -> Dict[str, str]:
    """Loads the text-hash to split mapping, or an empty mapping for a first build."""
    if not path or not os.path.exists(path):
        return {}
    saved = pd.read_csv(path, dtype=str)
    return dict(zip(saved["key"], saved["split"]))


def build_aspect_extra_train(archive_csv_path: str, output_path: str, forbidden_keys: Sequence[str]) -> Dict[str, int]:
    """Writes archive reviews that discuss Halal or BPOM for aspect training only, without catalog duplicates."""
    base = ["merek_umkm", "nama_produk", "kategori_produk", "teks_ulasan_mentah"]
    flags = ["ada_kalimat_halal", "ada_kalimat_bpom"]
    source = pd.read_csv(archive_csv_path, usecols=base + flags)
    picked = source[source[flags].fillna(False).astype(bool).any(axis=1)][base]
    rows = annotate_catalog_dataframe(picked.dropna(subset=["teks_ulasan_mentah"]).reset_index(drop=True))
    rows["key"] = rows["teks_ulasan_bersih"].map(text_key)
    rows["label_aspek"] = [join_aspects(p, c) for p, c in zip(rows["aspek_positif"], rows["aspek_keluhan"])]
    rare = rows["label_aspek"].map(lambda cell: any(a in cell.split(" | ") for a in RARE_ASPECTS))
    in_catalog = rows["key"].isin(set(forbidden_keys))
    duplicated = rows.duplicated("key")
    kept = rows[rare & ~in_catalog & ~duplicated]
    kept[["key", *base, "teks_ulasan_bersih", "label_aspek"]].to_csv(output_path, index=False, encoding="utf-8-sig")
    return {
        "archive_candidates": len(rows), "archive_without_rare_aspect": int((~rare).sum()),
        "archive_same_as_catalog": int((rare & in_catalog).sum()),
        "archive_duplicates": int((rare & ~in_catalog & duplicated).sum()), "archive_kept": len(kept),
    }


def build_curated_splits(
    raw_csv_path: str = RAW_CSV_PATH,
    output_dir: str = SPLITS_DIR,
    seed: int = 42,
    catalog_csv_path: str = CATALOG_CSV_PATH,
    manifest_path: Optional[str] = None,
    archive_csv_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Rebuilds the catalog, the joint train/val/test files, the exclusion list, and the archive aspect file."""
    df = annotate_catalog_dataframe(load_unique_reviews(raw_csv_path))
    os.makedirs(os.path.dirname(catalog_csv_path) or ".", exist_ok=True)
    df.to_csv(catalog_csv_path, index=False, encoding="utf-8-sig")

    df["key"] = df["teks_ulasan_bersih"].map(text_key)
    df["label_aspek"] = [join_aspects(p, c) for p, c in zip(df["aspek_positif"], df["aspek_keluhan"])]
    reasons = pd.Series(
        [exclusion_reason(r, c, a) for r, c, a in zip(df["teks_ulasan_mentah"], df["teks_ulasan_bersih"], df["label_aspek"])],
        index=df.index,
    )
    repeated = df[reasons == ""].duplicated("key")
    reasons.loc[repeated[repeated].index] = "teks bersih sama dengan ulasan lain"

    os.makedirs(output_dir, exist_ok=True)
    excluded = df.loc[reasons != "", ["key", "merek_umkm", "nama_produk"]].assign(alasan=reasons[reasons != ""])
    excluded.to_csv(os.path.join(output_dir, "excluded_rows.csv"), index=False, encoding="utf-8-sig")

    usable = df.loc[reasons == "", SPLIT_COLUMNS].reset_index(drop=True)
    usable["split"] = assign_splits(usable, _load_manifest(manifest_path), seed=seed)
    usable = usable.sample(frac=1.0, random_state=seed)
    for name in SPLIT_NAMES:
        part = usable[usable["split"] == name].drop(columns="split")
        part.to_csv(os.path.join(output_dir, f"{name}.csv"), index=False, encoding="utf-8-sig")
    if manifest_path:
        usable[["key", "split"]].sort_values("key").to_csv(manifest_path, index=False)

    stats: Dict[str, Any] = {
        "catalog_rows": len(df), "trainable_rows": len(usable),
        **{f"{name}_rows": int((usable["split"] == name).sum()) for name in SPLIT_NAMES},
        "excluded": excluded["alasan"].value_counts().to_dict(),
        "ml_trust_distribution": usable["label_trust"].value_counts().to_dict(),
        "per_split": {
            name: {
                "trust": part["label_trust"].value_counts().to_dict(),
                "sentimen": part["label_sentimen"].value_counts().to_dict(),
                "aspek": {a: int(part["label_aspek"].map(lambda cell, a=a: a in cell.split(" | ")).sum()) for a in ALL_COMMUNICATION_ASPECTS},
            }
            for name, part in usable.groupby("split")
        },
    }
    if archive_csv_path:
        extra_path = ASPECT_EXTRA_TRAIN_PATH if output_dir == SPLITS_DIR else os.path.join(output_dir, "aspect_extra_train.csv")
        stats["archive"] = build_aspect_extra_train(archive_csv_path, extra_path, df["key"].tolist())
    return stats
