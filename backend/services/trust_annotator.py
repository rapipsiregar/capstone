"""
Multi-Indicator Text-Grounded 3-Class Trust Rubric & 70/10/20 Dataset Splitter.
Assigns 'Low Trust', 'Moderate Trust', or 'High Trust' purely from linguistic evidence
in the review text (zero star-rating shortcut leakage, zero aspect forcing) (<= 256 LOC).
"""

import os
import re
from typing import Any, Dict, Optional, Tuple

import pandas as pd
from sklearn.model_selection import train_test_split

from backend.config import CATALOG_CSV_PATH, RAW_CSV_PATH, SPLITS_DIR
from backend.services.communication_aspects import extract_review_communication_aspects
from backend.services.halal_detector import analyze_halal_and_safety_sentences
from backend.services.preprocessor import preprocess_text_advanced

TRUST_LABELS: Tuple[str, str, str] = ("Low Trust", "Moderate Trust", "High Trust")
TRUST_LABEL_TO_ID: Dict[str, int] = {"Low Trust": 0, "Moderate Trust": 1, "High Trust": 2}
TRUST_ID_TO_LABEL: Dict[int, str] = {0: "Low Trust", 1: "Moderate Trust", 2: "High Trust"}

UNTESTED_OR_COURIER_ONLY_RE = re.compile(
    r"\b(?:belum|blm|baru\s+mau)\s+(?:di\s*)?(?:coba|cobain|pakai|pake|dicoba|dipakai|dipake|tes)\b|\bpreloved\b|\bminat\s+(?:bisa\s+)?dm\b", re.I,
)

SEVERE_DISTRUST_TERMS: Tuple[str, ...] = (
    "kapok", "menyesal", "nyesel", "berhenti pakai", "stop pakai", "kecewa berat", "mengecewakan", "kecewa banget", "kecewa", "disappointed",
    "zonk", "tidak merekomendasikan", "gak rekomen", "ga rekomen", "nggak rekomen", "jangan beli", "rugi beli", "buang aja", "palsu",
    "overclaim", "bohong", "tidak sesuai klaim", "gak sesuai klaim", "ga sesuai klaim", "tidak sesuai ekspektasi", "ga sesuai ekspektasi",
    "ga sesuai ekspetasi", "malah bruntusan", "malah beruntusan", "malah muncul", "jerawat makin", "jerawat nambah", "malah nambah",
    "tidak ada efek sama sekali", "tidak melembapkan sama sekali", "tidak melembabkan sama sekali",
)

ADVERSE_REACTION_TERMS: Tuple[str, ...] = (
    "breakout", "bruntusan", "beruntusan", "iritasi", "alergi", "gatal", "gatel", "perih", "cekit", "nyelekit", "terbakar",
    "mengelupas", "ngelupas", "bengkak", "ruam", "malah jerawatan", "bikin jerawatan", "muncul jerawat", "malah kusam", "bikin kusam",
    "bocor", "pecah", "rusak", "tumpah", "tidak cocok", "gak cocok", "ga cocok", "nggak cocok", "tdk cocok", "tidak ngaruh",
    "gak ngaruh", "ga ngaruh", "nggak ngaruh", "tidak mempan", "patchy parah", "cakey parah", "oksidasi parah",
)

SKIN_HEAT_OR_RED_RE = re.compile(r"\b(?:kulit|wajah|muka|pipi|bibir|mata)\b.{0,22}\b(?:panas|merah|kemerahan)\b|\b(?:bikin|jadi|terasa|rasa)\s+(?:panas|perih|merah|kemerahan)\b", re.I)

MODERATE_HEDGE_TERMS: Tuple[str, ...] = (
    "biasa saja", "biasa aja", "standar aja", "b aja", "so so", "lumayan", "cukup oke", "cukup bagus", "kurang nampol", "kurang maksimal",
    "kurang lembap", "kurang melembapkan", "kurang mencerahkan", "kurang tahan", "cepat hilang", "cepat luntur", "agak lengket",
    "agak berat", "agak kering", "agak lama", "agak perih", "belum kelihatan", "belum terlihat", "belum terlalu", "masih ragu",
    "cocok cocokan", "cocok-cocokan", "sayangnya", "minusnya", "kekurangannya", "kurangnya", "tapi kurang", "tapi agak", "tapi belum",
    "namun kurang", "cuma agak", "cuma kurang", "so far", "baru coba", "semoga cocok",
)

POSITIVE_TRUST_TERMS: Tuple[str, ...] = (
    "cocok", "cocokk", "bagus", "baguss", "suka", "sukaa", "cinta", "love", "favorit", "holy grail", "andalan", "ampuh", "efektif",
    "melembapkan", "melembabkan", "lembap", "lembab", "lembabnya", "lembapnya", "ngelembabin", "ngelembapin", "mencerahkan", "cerah", "cerahan",
    "glowing", "halus", "lembut", "lembutt", "ringan", "meresap", "menyerap", "nyerep", "nyerap", "nyaman", "tahan lama", "awet", "pigmented",
    "flawless", "aman", "tenang", "repurchase", "beli lagi", "repeat order", "worth it", "recommended", "rekomen", "puas", "adem", "segar", "seger",
    "fresh", "menenangkan", "calming", "soothing", "bersih", "kenyal", "plumpy", "kempes", "mereda", "sembuh", "membaik", "terhidrasi", "hydrate",
    "menyegarkan", "manjur", "works", "membantu", "alhamdulillah", "mantul", "mantap", "enak", "juara", "gentle",
)

NEGATION_CUES: Tuple[str, ...] = (
    "tidak ", "tdk ", "tak ", "gak ", "ga ", "gk ", "ngga ", "nggak ", "enggak ", "engga ",
    "bukan ", "tanpa ", "bebas ", "anti ", "no ", "non ", "free ", "minim ",
    "meredakan ", "mengurangi ", "hilang", "mengatasi ", "sembuh", "reda ", "kalem",
    "dulu ", "produk lain", "krim lain", "brand lain", "merk lain", "sebelumnya",
)
CAUSAL_OR_HEALING_RE = re.compile(
    r"\b(?:(?:tidak|tdk|tak|gak|ga|gk|ngga|nggak|tanpa|bebas|anti)\s+(?:bikin|membuat|menyebabkan)"
    r"|bantu|membantu|sembuhin|menyembuhkan|obatin|mengobati|meredakan|mengurangi|mengatasi"
    r"|kalau\s+lagi|kalo\s+lagi|saat\s+muncul)\b",
    re.IGNORECASE,
)
HEALING_SUFFIX_CUES: Tuple[str, ...] = (
    "hilang", "ilang", "ilg", "kempes", "mereda", "reda", "sembuh", "membaik", "berkurang", "mendingan",
)


def _compile_terms_re(terms: Tuple[str, ...]) -> re.Pattern:
    """Compiles a whole-word regex matching longer phrases first."""
    ordered = sorted(terms, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(t) for t in ordered) + r")\b")


SEVERE_RE = _compile_terms_re(SEVERE_DISTRUST_TERMS)
ADVERSE_RE = _compile_terms_re(ADVERSE_REACTION_TERMS)
POSITIVE_RE = _compile_terms_re(POSITIVE_TRUST_TERMS)
HEDGE_RE = re.compile("|".join(re.escape(t) for t in sorted(MODERATE_HEDGE_TERMS, key=len, reverse=True)))
POS_NEG_ONLY = (
    "tidak ", "tdk ", "tak ", "gak ", "ga ", "gk ", "ngga ", "nggak ", "kurang ", "belum ", "blm ",
    "berharap ", "ekspektasi ", "kirain ", "reviewnya ", "riview nya ",
)


def _count_unnegated_re(text_lower: str, pat: re.Pattern, window: int = 22) -> int:
    """Counts unique regex matches not directly negated, healed, or inside a 'ga bikin ...' clause."""
    seen = set()
    for m in pat.finditer(text_lower):
        tok = m.group(0)
        if tok in seen:
            continue
        near_pre = re.split(r"[,.;!?]", text_lower[max(0, m.start() - window): m.start()])[-1]
        wide_pre = re.split(r"[.!?;]", text_lower[max(0, m.start() - 50): m.start()])[-1]
        clause_suf = re.split(r"[.!?;]", text_lower[m.end(): m.end() + 32])[0]
        if (
            not any(neg in near_pre for neg in NEGATION_CUES)
            and not CAUSAL_OR_HEALING_RE.search(wide_pre)
            and not any(h in clause_suf for h in HEALING_SUFFIX_CUES)
        ):
            seen.add(tok)
    return len(seen)


def _count_positive(text_lower: str) -> int:
    """Counts unique positive trust cues not directly negated or hypothetical within 28 characters."""
    seen = set()
    for m in POSITIVE_RE.finditer(text_lower):
        tok = m.group(0)
        if tok in seen:
            continue
        prefix = text_lower[max(0, m.start() - 28): m.start()]
        if not any(neg in prefix for neg in POS_NEG_ONLY):
            seen.add(tok)
    return len(seen)


def assign_text_trust_label(raw_text: str, reg: Optional[Dict[str, Any]] = None) -> str:
    """Determines 'Low Trust', 'Moderate Trust', or 'High Trust' purely from review text cues."""
    text_str = str(raw_text or "").strip()
    t_low = re.sub(r"([a-z])\1{2,}", r"\1", text_str.lower())
    if reg is None:
        reg = analyze_halal_and_safety_sentences(text_str)

    if reg["halal_polarity"] == "doubt" or reg["bpom_polarity"] == "doubt" or reg["has_hazard_doubt"]:
        return "Low Trust"
    if _count_unnegated_re(t_low, SEVERE_RE) >= 1:
        return "Low Trust"

    adverse_hits = _count_unnegated_re(t_low, ADVERSE_RE)
    if SKIN_HEAT_OR_RED_RE.search(t_low):
        if not any(n in t_low for n in ("meredakan", "mengurangi", "mereda", "bantu", "sembuh", "tidak panas", "gak panas", "nggak panas")):
            adverse_hits += 1

    pos_hits = _count_positive(t_low) + (1 if (reg["halal_polarity"] == "affirmation" or reg["bpom_polarity"] == "affirmation") else 0)
    hedge_hits = len(set(HEDGE_RE.findall(t_low)))

    if adverse_hits >= 2 or (adverse_hits == 1 and pos_hits == 0):
        return "Low Trust"
    if hedge_hits >= 1 or (adverse_hits == 1 and pos_hits >= 1):
        return "Moderate Trust"
    if pos_hits >= 1 and adverse_hits == 0 and hedge_hits == 0:
        return "High Trust"
    return "Moderate Trust"


def is_informative_training_row(raw_text: str, clean_text: str, label: str, rating: int, recommend: str) -> bool:
    """Excludes untested courier/preloved rows and blatant star-vs-text contradictions from ML splits."""
    if UNTESTED_OR_COURIER_ONLY_RE.search(raw_text) or len(clean_text.split()) < 5:
        return False
    not_rec = "does not recommend" in str(recommend or "").lower()
    if label == "High Trust" and (rating <= 2 or not_rec):
        return False
    if label == "Low Trust" and rating >= 4 and not not_rec:
        return False
    if label == "Moderate Trust" and (rating == 5 or rating <= 2 or not_rec):
        tl = re.sub(r"([a-z])\1{2,}", r"\1", str(raw_text or "").lower())
        if not HEDGE_RE.search(tl) and _count_unnegated_re(tl, ADVERSE_RE) == 0:
            return False
    return True


def annotate_catalog_dataframe(df: pd.DataFrame, check_trainable: bool = False) -> Tuple[pd.DataFrame, list]:
    """Enriches raw review DataFrame with clean text, silver trust label, Halal/BPOM flags, and 7-aspect columns."""
    clean_l, trust_l, h_flag, h_pol, h_sents, b_flag, haz_flag, asp_hi, asp_lo, mask = ([] for _ in range(10))
    for row in df.to_dict("records"):
        raw_t = str(row["teks_ulasan_mentah"])
        cln_t = preprocess_text_advanced(raw_t)
        reg = analyze_halal_and_safety_sentences(raw_t)
        lbl = assign_text_trust_label(raw_t, reg=reg)
        asp = extract_review_communication_aspects(raw_t, reg=reg)
        clean_l.append(cln_t)
        trust_l.append(lbl)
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
    out["teks_ulasan_bersih"], out["label_trust"] = clean_l, trust_l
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
