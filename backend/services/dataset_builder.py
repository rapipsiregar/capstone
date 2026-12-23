"""
Catalog Annotation & 70/10/20 Dataset Splitter for the 5 focus UMKM brands (<= 256 LOC).
Applies the text rubrics (trust, sentiment, 7 aspects) to raw reviews; every label is a silver label.
"""

import os
from typing import Any, Dict, Optional, Tuple

import pandas as pd
from sklearn.model_selection import train_test_split

from backend.config import CATALOG_CSV_PATH, RAW_CSV_PATH, SPLITS_DIR
from backend.services.communication_aspects import extract_review_communication_aspects
from backend.services.halal_detector import analyze_halal_and_safety_sentences
from backend.services.preprocessor import preprocess_text_advanced
from backend.services.sentiment_annotator import assign_text_sentiment_label
from backend.services.trust_annotator import assign_text_trust_label, is_informative_training_row


def annotate_catalog_dataframe(df: pd.DataFrame, check_trainable: bool = False) -> Tuple[pd.DataFrame, list]:
    """Enriches raw review DataFrame with clean text, silver trust and sentiment labels, Halal/BPOM flags, and 7-aspect columns."""
    clean_l, trust_l, sent_l, h_flag, h_pol, h_sents, b_flag, haz_flag, asp_hi, asp_lo, mask = ([] for _ in range(11))
    for row in df.to_dict("records"):
        raw_t = str(row["teks_ulasan_mentah"])
        cln_t = preprocess_text_advanced(raw_t)
        reg = analyze_halal_and_safety_sentences(raw_t)
        lbl = assign_text_trust_label(raw_t, reg=reg)
        asp = extract_review_communication_aspects(raw_t, reg=reg)
        clean_l.append(cln_t)
        trust_l.append(lbl)
        sent_l.append(assign_text_sentiment_label(raw_t, asp=asp))
        h_flag.append(reg["has_halal_sentence"])
        h_pol.append(reg["halal_polarity"] or "")
        h_sents.append(" | ".join(reg["halal_sentences"]))
        b_flag.append(reg["has_bpom_sentence"])
        haz_flag.append(reg["has_hazard_doubt"])
        asp_hi.append(asp["serialized_high"])
        asp_lo.append(asp["serialized_concern"])
        if check_trainable:
            rat = int(float(row.get("rating_bintang") or 5))
            mask.append(is_informative_training_row(raw_t, cln_t, lbl, rat, str(row.get("status_rekomendasi") or "")))
    out = df.copy()
    out["teks_ulasan_bersih"], out["label_trust"], out["label_sentimen"] = clean_l, trust_l, sent_l
    out["ada_kalimat_halal"], out["polaritas_halal"], out["kalimat_halal"] = h_flag, h_pol, h_sents
    out["ada_kalimat_bpom"], out["isu_keamanan"] = b_flag, haz_flag
    out["aspek_positif"], out["aspek_keluhan"] = asp_hi, asp_lo
    return out, mask


def build_curated_splits(
    raw_csv_path: str = RAW_CSV_PATH,
    output_dir: str = SPLITS_DIR,
    max_per_class: Optional[int] = None,
    seed: int = 42,
    catalog_csv_path: str = CATALOG_CSV_PATH,
) -> Dict[str, Any]:
    """Builds full catalog_reviews.csv (100% rows, data/processed) + stratified 70/10/20 ML splits (100% trainable by default)."""
    df = pd.read_csv(raw_csv_path).dropna(subset=["merek_umkm", "nama_produk", "teks_ulasan_mentah"]).copy()
    df["teks_ulasan_mentah"] = df["teks_ulasan_mentah"].astype(str).str.strip()
    df = df[df["teks_ulasan_mentah"] != ""].drop_duplicates(subset=["teks_ulasan_mentah"]).reset_index(drop=True)
    df, trainable_mask = annotate_catalog_dataframe(df, check_trainable=True)

    os.makedirs(os.path.dirname(catalog_csv_path) or ".", exist_ok=True)
    df.to_csv(catalog_csv_path, index=False, encoding="utf-8-sig")

    ml_df = df[pd.Series(trainable_mask)][[
        "merek_umkm", "nama_produk", "kategori_produk", "teks_ulasan_mentah",
        "teks_ulasan_bersih", "label_trust", "ada_kalimat_halal", "ada_kalimat_bpom", "isu_keamanan",
    ]].copy().drop_duplicates(subset=["teks_ulasan_bersih"]).reset_index(drop=True)

    if max_per_class is not None:
        sampled_parts = []
        for _, grp in ml_df.groupby("label_trust"):
            if len(grp) <= max_per_class:
                sampled_parts.append(grp)
            else:
                priority = grp[grp["ada_kalimat_halal"] | grp["ada_kalimat_bpom"] | grp["isu_keamanan"]]
                rest = grp.drop(priority.index)
                sampled_parts.append(pd.concat([priority.iloc[:max_per_class], rest.sample(n=max(0, max_per_class - len(priority)), random_state=seed)]))
        ml_df = pd.concat(sampled_parts, ignore_index=True)
    ml_df = ml_df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    train_df, temp_df = train_test_split(ml_df, test_size=0.30, random_state=seed, stratify=ml_df["label_trust"])
    val_df, test_df = train_test_split(temp_df, test_size=(2.0 / 3.0), random_state=seed, stratify=temp_df["label_trust"])

    os.makedirs(output_dir, exist_ok=True)
    train_df.to_csv(os.path.join(output_dir, "train.csv"), index=False, encoding="utf-8-sig")
    val_df.to_csv(os.path.join(output_dir, "val.csv"), index=False, encoding="utf-8-sig")
    test_df.to_csv(os.path.join(output_dir, "test.csv"), index=False, encoding="utf-8-sig")

    return {
        "catalog_rows": len(df),
        "halal_sentence_rows": int(df["ada_kalimat_halal"].sum()),
        "bpom_sentence_rows": int(df["ada_kalimat_bpom"].sum()),
        "hazard_doubt_rows": int(df["isu_keamanan"].sum()),
        "trainable_rows": len(ml_df),
        "train_rows": len(train_df),
        "val_rows": len(val_df),
        "test_rows": len(test_df),
        "trust_distribution": df["label_trust"].value_counts().to_dict(),
        "ml_trust_distribution": ml_df["label_trust"].value_counts().to_dict(),
    }
