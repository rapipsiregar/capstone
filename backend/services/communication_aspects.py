"""
Contextual Clause-Level 7 Communication Aspects & 3 Trust Dimensions Mapper (Tabel 3.1 CD-3).
Keeps single-task IndoBERT intact while disambiguating 7 MSME communication aspects per clause (<= 256 LOC).
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd

from backend.services.aspect_lexicon import (
    ACNE_EFFICACY_RE, ALL_COMMUNICATION_ASPECTS, ALL_DIMENSIONS, ASPECT_TO_DIMENSION,
    CONTRAST_CONJ_RE, DIMENSION_SPECS, HALAL_CERT_RE, INFO_CONCERN_RE, KEAMANAN_ADVERSE_RE,
    KEAMANAN_SAFE_RE, KLAIM_CONCERN_RE, KLAIM_PRODUK_RE, KUALITAS_INHERENT_NEG_RE,
    KUALITAS_NEGATED_POS_RE, KUALITAS_RE, NEGATED_OVERCLAIM_RE,
    PACKING_DELIVERY_RE, PRE_CONTRAST_NEG_RE, TRANSPARANSI_INFO_RE,
)
from backend.services.aspect_polarity import (
    STOPPED_USE_RE, adverse_blames_product, flaw_blames_product, is_negated, weak_praise_blames_product,
)
from backend.services.halal_detector import (
    BPOM_AFFIRMATION_RE, BPOM_DOUBT_RE, HALAL_AFFIRMATION_RE, HALAL_DOUBT_RE,
    HALAL_IDIOM_OR_UNRELATED_RE, HALAL_NON_DOUBT_RE, HYPOTHETICAL_OTHER_PRODUCT_RE,
    analyze_halal_and_safety_sentences, split_review_sentences,
)


def split_contrast_clauses(raw_text: str) -> List[str]:
    """Splits review text by sentence boundaries, semicolons, and unnegated contrast conjunctions."""
    clauses: List[str] = []
    for sentence in split_review_sentences(raw_text):
        for semi_part in re.split(r";\s*", sentence):
            part = semi_part.strip()
            if not part:
                continue
            last_idx = 0
            for match in CONTRAST_CONJ_RE.finditer(part):
                if PRE_CONTRAST_NEG_RE.search(part[max(0, match.start() - 16): match.start()]):
                    continue
                head = part[last_idx: match.start()].strip(" ,.-")
                if head:
                    clauses.append(head)
                last_idx = match.end()
            tail = part[last_idx:].strip(" ,.-")
            if tail:
                clauses.append(tail)
    return clauses


def _analyze_clause(clause: str) -> List[Tuple[str, str]]:
    """Extracts (aspect, polarity) pairs from a single contrast clause with entity & negation disambiguation."""
    c_low = re.sub(r"([a-z])\1{2,}", r"\1", clause.lower())
    hits: Set[Tuple[str, str]] = set()

    m_info = TRANSPARANSI_INFO_RE.search(c_low)
    if m_info:
        win = c_low[max(0, m_info.start() - 24): min(len(c_low), m_info.end() + 32)]
        hits.add(("Transparansi Informasi", "concern" if INFO_CONCERN_RE.search(win) else "high_trust"))

    bpom_scoped = HYPOTHETICAL_OTHER_PRODUCT_RE.sub(" ", c_low)
    if BPOM_DOUBT_RE.search(bpom_scoped):
        hits.add(("BPOM", "concern"))
    elif BPOM_AFFIRMATION_RE.search(bpom_scoped):
        hits.add(("BPOM", "high_trust"))

    halal_scoped = HYPOTHETICAL_OTHER_PRODUCT_RE.sub(" ", HALAL_IDIOM_OR_UNRELATED_RE.sub(" ", c_low))
    h_dbt = bool(HALAL_DOUBT_RE.search(HALAL_NON_DOUBT_RE.sub(" ", halal_scoped)))
    h_aff = bool(HALAL_AFFIRMATION_RE.search(halal_scoped))
    cert_hit = bool(HALAL_CERT_RE.search(halal_scoped))
    h_pol = "concern" if h_dbt else "high_trust"
    if cert_hit and (h_dbt or h_aff or "halal" in halal_scoped):
        hits.add(("Sertifikasi Halal", h_pol))
    if (h_dbt or h_aff) and (not cert_hit or re.search(r"\b(?:wudhu|wudu|sholat|salat|ibadah|bahan\s+halal|kehalalan)\b", halal_scoped)):
        hits.add(("Kehalalan", h_pol))

    if KLAIM_PRODUK_RE.search(c_low):
        claim_clean = NEGATED_OVERCLAIM_RE.sub(" ", c_low)
        unneg_ov = any(not is_negated(claim_clean, m.start()) for m in re.finditer(r"\bover\s*claim\b", claim_clean))
        hits.add(("Klaim Produk", "concern" if (unneg_ov or KLAIM_CONCERN_RE.search(claim_clean)) else "high_trust"))

    safety_scoped = PACKING_DELIVERY_RE.sub(" ", c_low)
    has_acne_eff = bool(ACNE_EFFICACY_RE.search(safety_scoped)) and not STOPPED_USE_RE.search(safety_scoped)
    healed_spans = [m.span() for m in ACNE_EFFICACY_RE.finditer(safety_scoped)] if has_acne_eff else []
    adv_m = [
        m for m in KEAMANAN_ADVERSE_RE.finditer(safety_scoped)
        if not any(start <= m.start() < end for start, end in healed_spans) or is_negated(safety_scoped, m.start())
    ]
    safe_m = list(KEAMANAN_SAFE_RE.finditer(safety_scoped))
    if adv_m or safe_m:
        neg_flags = [is_negated(safety_scoped, m.start()) for m in adv_m]
        neg_adv = any(neg_flags)
        unneg_adv = any(
            not neg and adverse_blames_product(safety_scoped, m.start(), m.end()) for m, neg in zip(adv_m, neg_flags)
        )
        neg_safe = any(re.search(r"\b(?:tidak|tdk|tak|gak|ga|gk|ngga|nggak|kurang|belum|not)\s*$", safety_scoped[max(0, m.start() - 16): m.start()]) for m in safe_m)
        if unneg_adv or (safe_m and neg_safe):
            hits.add(("Keamanan", "concern"))
        if neg_adv or (safe_m and not neg_safe):
            hits.add(("Keamanan", "high_trust"))

    qual_scoped = PACKING_DELIVERY_RE.sub(" ", c_low)
    has_flaw = any(
        flaw_blames_product(qual_scoped, m.start(), m.end()) for m in KUALITAS_INHERENT_NEG_RE.finditer(qual_scoped)
    ) or any(
        weak_praise_blames_product(qual_scoped, m.start(), m.end()) for m in KUALITAS_NEGATED_POS_RE.finditer(qual_scoped)
    )
    if has_flaw or has_acne_eff or KUALITAS_RE.search(qual_scoped):
        hits.add(("Kualitas", "concern" if has_flaw else "high_trust"))

    order_key = {a: i for i, a in enumerate(ALL_COMMUNICATION_ASPECTS)}
    return sorted(hits, key=lambda pair: (order_key[pair[0]], pair[1]))


def extract_review_communication_aspects(raw_text: str, reg: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Extracts deduplicated Tabel 3.1 aspect & dimension polarities per review from contrast clauses."""
    if reg is None:
        reg = analyze_halal_and_safety_sentences(raw_text)
    clauses = split_contrast_clauses(raw_text)
    high_set: Set[str] = set()
    concern_set: Set[str] = set()
    clause_records: List[Dict[str, Any]] = []
    for cl in clauses:
        pairs = _analyze_clause(cl)
        for asp, pol in pairs:
            (high_set if pol == "high_trust" else concern_set).add(asp)
        clause_records.append({"clause": cl, "aspects": [a for a, _ in pairs], "aspect_polarities": pairs})

    if not reg.get("has_halal_sentence"):
        high_set -= {"Kehalalan", "Sertifikasi Halal"}
        concern_set -= {"Kehalalan", "Sertifikasi Halal"}
    else:
        fallback_h = "Sertifikasi Halal" if HALAL_CERT_RE.search(str(raw_text or "")) else "Kehalalan"
        if reg.get("halal_polarity") == "doubt":
            high_set -= {"Kehalalan", "Sertifikasi Halal"}
            if not (concern_set & {"Kehalalan", "Sertifikasi Halal"}):
                concern_set.add(fallback_h)
        elif not (high_set & {"Kehalalan", "Sertifikasi Halal"}):
            high_set.add(fallback_h)

    if not reg.get("has_bpom_sentence"):
        high_set.discard("BPOM")
        concern_set.discard("BPOM")
    elif reg.get("bpom_polarity") == "doubt":
        high_set.discard("BPOM")
        concern_set.add("BPOM")
    else:
        concern_set.discard("BPOM")
        high_set.add("BPOM")

    if reg.get("has_hazard_doubt"):
        concern_set.add("Keamanan")

    aspects_high = [a for a in ALL_COMMUNICATION_ASPECTS if a in high_set]
    aspects_concern = [a for a in ALL_COMMUNICATION_ASPECTS if a in concern_set]
    aspects_detected = [a for a in ALL_COMMUNICATION_ASPECTS if (a in high_set or a in concern_set)]
    dim_high_set = {ASPECT_TO_DIMENSION[a] for a in aspects_high}
    dim_concern_set = {ASPECT_TO_DIMENSION[a] for a in aspects_concern}
    return {
        "clauses": clause_records,
        "aspects_detected": aspects_detected,
        "aspects_high": aspects_high,
        "aspects_concern": aspects_concern,
        "dimensions_high": [d for d in ALL_DIMENSIONS if d in dim_high_set],
        "dimensions_concern": [d for d in ALL_DIMENSIONS if d in dim_concern_set],
        "serialized_high": " | ".join(aspects_high),
        "serialized_concern": " | ".join(aspects_concern),
    }


def _parse_aspect_col(val: Any) -> Set[str]:
    """Parses a pipe-separated aspect column string safely, ignoring NaN or unknown values."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return set()
    return {p.strip() for p in str(val).split("|") if p.strip() in ASPECT_TO_DIMENSION}


def summarize_product_dimensions(df_subset: pd.DataFrame) -> List[Dict[str, Any]]:
    """Aggregates 3 Trust Dimensions and 7 Tabel 3.1 Communication Aspects across a product's reviews."""
    asp_hi, asp_lo, asp_disc = ({a: 0 for a in ALL_COMMUNICATION_ASPECTS} for _ in range(3))
    dim_hi, dim_lo, dim_disc = ({d: 0 for d in ALL_DIMENSIONS} for _ in range(3))

    if df_subset is not None and not df_subset.empty:
        has_cols = "aspek_positif" in df_subset.columns and "aspek_keluhan" in df_subset.columns
        for row in df_subset.to_dict("records"):
            if has_cols:
                hi_set, lo_set = _parse_aspect_col(row.get("aspek_positif")), _parse_aspect_col(row.get("aspek_keluhan"))
            else:
                ext = extract_review_communication_aspects(str(row.get("teks_ulasan_mentah") or ""))
                hi_set, lo_set = set(ext["aspects_high"]), set(ext["aspects_concern"])
            for a in hi_set:
                asp_hi[a] += 1
            for a in lo_set:
                asp_lo[a] += 1
            for a in (hi_set | lo_set):
                asp_disc[a] += 1
            d_hi, d_lo = {ASPECT_TO_DIMENSION[a] for a in hi_set}, {ASPECT_TO_DIMENSION[a] for a in lo_set}
            for d in d_hi:
                dim_hi[d] += 1
            for d in d_lo:
                dim_lo[d] += 1
            for d in (d_hi | d_lo):
                dim_disc[d] += 1

    results: List[Dict[str, Any]] = []
    for spec in DIMENSION_SPECS:
        d_name = str(spec["name"])
        disc, hi_c, lo_c = dim_disc[d_name], dim_hi[d_name], dim_lo[d_name]
        results.append({
            "key": str(spec["key"]), "name": d_name, "discussed_count": disc,
            "high_trust_count": hi_c, "concern_count": lo_c,
            "high_trust_pct": round(hi_c / disc * 100, 1) if disc > 0 else 0.0,
            "concern_pct": round(lo_c / disc * 100, 1) if disc > 0 else 0.0,
            "is_empty": disc == 0,
            "aspects": [
                {"name": a, "discussed_count": asp_disc[a], "high_trust_count": asp_hi[a], "concern_count": asp_lo[a]}
                for a in spec["aspects"]
            ],
        })
    return results


def build_review_aspect_tags(
    raw_text: str,
    reg: Optional[Dict[str, Any]] = None,
    row: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """Builds deduplicated review card aspect tags aligned 100% with Halal & BPOM sentence detector."""
    if row is not None and "aspek_positif" in row and "aspek_keluhan" in row:
        detected = _parse_aspect_col(row.get("aspek_positif")) | _parse_aspect_col(row.get("aspek_keluhan"))
        has_halal = bool(row.get("ada_kalimat_halal"))
        h_pol = str(row.get("polaritas_halal") or "")
        has_bpom = bool(row.get("ada_kalimat_bpom"))
    else:
        reg_obj = reg if reg is not None else analyze_halal_and_safety_sentences(raw_text)
        ext = extract_review_communication_aspects(raw_text, reg=reg_obj)
        detected = set(ext["aspects_detected"])
        has_halal = bool(reg_obj.get("has_halal_sentence"))
        h_pol = str(reg_obj.get("halal_polarity") or "")
        has_bpom = bool(reg_obj.get("has_bpom_sentence"))

    if not has_halal:
        detected -= {"Kehalalan", "Sertifikasi Halal"}
    elif h_pol != "doubt" and not (detected & {"Kehalalan", "Sertifikasi Halal"}):
        detected.add("Sertifikasi Halal" if HALAL_CERT_RE.search(str(raw_text or "")) else "Kehalalan")

    if has_bpom:
        detected.add("BPOM")
    else:
        detected.discard("BPOM")

    tags: List[str] = ["Meragukan Halal"] if (has_halal and h_pol == "doubt") else []
    for aspect in ALL_COMMUNICATION_ASPECTS:
        if aspect in detected and not (has_halal and h_pol == "doubt" and aspect in {"Kehalalan", "Sertifikasi Halal"}):
            tags.append(aspect)
    return tags
