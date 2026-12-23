"""
Catalog Annotation for the 5 focus UMKM brands (<= 256 LOC).
Applies the text rubrics (trust, sentiment, 7 aspects) to raw reviews; every label is a silver label.
"""

import pandas as pd

from backend.services.communication_aspects import extract_review_communication_aspects
from backend.services.halal_detector import analyze_halal_and_safety_sentences
from backend.services.preprocessor import preprocess_text_advanced
from backend.services.sentiment_annotator import assign_text_sentiment_label
from backend.services.trust_annotator import assign_text_trust_label

CATALOG_COLUMNS = [
    "sumber_api", "merek_umkm", "kategori_produk", "nama_produk", "penulis_ulasan", "kondisi_kulit_usia",
    "rating_bintang", "status_rekomendasi", "teks_ulasan_mentah", "waktu_timestamp", "teks_ulasan_bersih",
    "label_trust", "label_sentimen", "ada_kalimat_halal", "polaritas_halal", "kalimat_halal", "ada_kalimat_bpom",
    "isu_keamanan", "aspek_positif", "aspek_keluhan", "pred_sentiment", "conf_sentiment", "pred_aspect", "conf_aspect",
    "pred_trust_level", "conf_trust", "trust_dimension",
]

# Typing mistakes in the source catalog that split one product in two
NAME_TYPOS = {"treament": "treatment"}


def _name_key(name: str) -> str:
    """Returns the name in lowercase with single spaces and the known typing mistakes corrected."""
    return " ".join(NAME_TYPOS.get(word, word) for word in str(name).lower().split())


def unify_product_names(df: pd.DataFrame) -> pd.DataFrame:
    """Gives one spelling to names of one brand that differ only in letter case, spacing, or a known typo.

    The most used correct spelling that is not all capitals wins; every other name stays as it is.
    """
    out = df.copy()
    keys = out["nama_produk"].map(_name_key)
    for (_, key), names in out.groupby(["merek_umkm", keys])["nama_produk"]:
        if names.nunique() > 1:
            best = max(names.value_counts().items(), key=lambda item: (" ".join(item[0].lower().split()) == key, not item[0].isupper(), item[1]))[0]
            out.loc[names.index, "nama_produk"] = " ".join(best.split())
    return out


def load_unique_reviews(raw_csv_path: str) -> pd.DataFrame:
    """Loads raw reviews that have a brand, a product, and text, keeping one row per identical text."""
    df = pd.read_csv(raw_csv_path).dropna(subset=["merek_umkm", "nama_produk", "teks_ulasan_mentah"]).copy()
    df["teks_ulasan_mentah"] = df["teks_ulasan_mentah"].astype(str).str.strip()
    df = df[df["teks_ulasan_mentah"] != ""].drop_duplicates(subset=["teks_ulasan_mentah"]).reset_index(drop=True)
    return unify_product_names(df)


def annotate_catalog_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Enriches raw review DataFrame with clean text, silver trust and sentiment labels, Halal/BPOM flags, and 7-aspect columns."""
    clean_l, trust_l, sent_l, h_flag, h_pol, h_sents, b_flag, haz_flag, asp_hi, asp_lo = ([] for _ in range(10))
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
    out = df.copy()
    out["teks_ulasan_bersih"], out["label_trust"], out["label_sentimen"] = clean_l, trust_l, sent_l
    out["ada_kalimat_halal"], out["polaritas_halal"], out["kalimat_halal"] = h_flag, h_pol, h_sents
    out["ada_kalimat_bpom"], out["isu_keamanan"] = b_flag, haz_flag
    out["aspek_positif"], out["aspek_keluhan"] = asp_hi, asp_lo
    return out
