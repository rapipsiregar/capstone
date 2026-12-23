"""
Aggregation of the 7 Communication Aspects into 3 Trust Dimensions and Review Tags (<= 256 LOC).
"""

from typing import Any, Dict, List, Optional, Set

import pandas as pd

from backend.services.aspect_lexicon import (
    ALL_COMMUNICATION_ASPECTS, ALL_DIMENSIONS, ASPECT_TO_DIMENSION, DIMENSION_SPECS, HALAL_CERT_RE,
)
from backend.services.communication_aspects import extract_review_communication_aspects
from backend.services.halal_detector import analyze_halal_and_safety_sentences


def _parse_aspect_col(val: Any) -> Set[str]:
    """Parses a pipe-separated aspect column string safely, ignoring NaN or unknown values."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return set()
    return {p.strip() for p in str(val).split("|") if p.strip() in ASPECT_TO_DIMENSION}


def summarize_product_dimensions(df_subset: pd.DataFrame) -> List[Dict[str, Any]]:
    """Aggregates 3 trust dimensions and 7 aspects: the aspect model says what is discussed, the clause rules say how."""
    asp_hi, asp_lo, asp_disc = ({a: 0 for a in ALL_COMMUNICATION_ASPECTS} for _ in range(3))
    dim_hi, dim_lo, dim_disc, dim_open = ({d: 0 for d in ALL_DIMENSIONS} for _ in range(4))

    if df_subset is not None and not df_subset.empty:
        has_cols = "aspek_positif" in df_subset.columns and "aspek_keluhan" in df_subset.columns
        has_model = "pred_aspect" in df_subset.columns
        for row in df_subset.to_dict("records"):
            if has_cols:
                hi_set, lo_set = _parse_aspect_col(row.get("aspek_positif")), _parse_aspect_col(row.get("aspek_keluhan"))
            else:
                ext = extract_review_communication_aspects(str(row.get("teks_ulasan_mentah") or ""))
                hi_set, lo_set = set(ext["aspects_high"]), set(ext["aspects_concern"])
            detected = _parse_aspect_col(row.get("pred_aspect")) if has_model else hi_set | lo_set
            hi_set, lo_set = hi_set & detected, lo_set & detected
            for a in hi_set:
                asp_hi[a] += 1
            for a in lo_set:
                asp_lo[a] += 1
            for a in detected:
                asp_disc[a] += 1
            d_hi, d_lo = {ASPECT_TO_DIMENSION[a] for a in hi_set}, {ASPECT_TO_DIMENSION[a] for a in lo_set}
            for d in d_hi:
                dim_hi[d] += 1
            for d in d_lo:
                dim_lo[d] += 1
            for d in {ASPECT_TO_DIMENSION[a] for a in detected}:
                dim_disc[d] += 1
                dim_open[d] += d not in d_hi | d_lo

    results: List[Dict[str, Any]] = []
    for spec in DIMENSION_SPECS:
        d_name = str(spec["name"])
        disc, hi_c, lo_c = dim_disc[d_name], dim_hi[d_name], dim_lo[d_name]
        results.append({
            "key": str(spec["key"]), "name": d_name, "discussed_count": disc,
            "high_trust_count": hi_c, "concern_count": lo_c, "undirected_count": dim_open[d_name],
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
        ruled = _parse_aspect_col(row.get("aspek_positif")) | _parse_aspect_col(row.get("aspek_keluhan"))
        detected = _parse_aspect_col(row.get("pred_aspect")) if "pred_aspect" in row else ruled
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
