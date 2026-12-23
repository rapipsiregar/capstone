"""
Scoped Brand, Product, and Plain-Language Explanation Queries for Sensereine 3-Level UMKM Flow.
Keeps API handlers thin and strictly enforces zero cross-brand leakage and <= 256 LOC per module.
"""

import os
from typing import Any, Callable, Dict, List, Optional, Set
import pandas as pd
from backend.services.aspect_summary import build_review_aspect_tags
from backend.services.review_presenter import extract_skin_type_only, mask_reviewer_name, predicted_level, present_review_xai
from backend.services.trust_summary import TRUST_LEVELS, dominant_trust, format_pct, reason_vocabulary, summarize_trust
from backend.services.xai_explainer import aggregate_shap_drivers, get_or_compute_shap, load_shap_cache, text_md5

def build_plain_trust_explanation(
    counts: Dict[str, int], halal_cnt: int, bpom_cnt: int, hazard_cnt: int, hi_words: List[str], lo_words: List[str],
) -> str:
    """Explains the dominant predicted trust level of one product in plain Indonesian."""
    dom, total = dominant_trust(counts), sum(counts.values())
    if dom is None:
        return "Ulasan produk ini belum dianalisis sistem."
    hi_pct, mod_pct, lo_pct = (format_pct(counts[level] / total * 100) for level in TRUST_LEVELS)
    claims = ([f"{halal_cnt} ulasan membahas kehalalan"] if halal_cnt > 0 else []) + ([f"{bpom_cnt} ulasan menyebut BPOM"] if bpom_cnt > 0 else [])
    claim_note = f" ({', '.join(claims)})" if claims else ""

    if dom == "High Trust":
        subject = "Mayoritas pembeli" if counts[dom] * 2 > total else "Kelompok pembeli terbesar"
        reason = f"karena memuji {', '.join(hi_words)}" if hi_words else "dari pengalaman pemakaian yang positif"
        caveat = f" Catatan keluhan ({lo_pct}): {', '.join(lo_words[:3])}." if (counts["Low Trust"] * 20 >= total and lo_words) else ""
        return f"{subject} menaruh kepercayaan tinggi ({hi_pct}) {reason}{claim_note}.{caveat}"
    if dom == "Moderate Trust":
        pos = f", menyukai {', '.join(hi_words[:3])}" if hi_words else ""
        neg = f", namun sebagian mengeluhkan {', '.join(lo_words[:3])} ({lo_pct} Low Trust)" if lo_words else f", dengan {lo_pct} ulasan bernada keluhan"
        return f"Penilaian terbagi pada Moderate Trust ({mod_pct}) dan High Trust ({hi_pct}){pos}{neg}{claim_note}."
    neg = f"terkait {', '.join(lo_words[:3])}" if lo_words else "terkait ketidakcocokan efek pemakaian"
    haz = f", termasuk {hazard_cnt} ulasan menanyakan keamanan bahan" if hazard_cnt > 0 else ""
    return f"Perlu perhatian pelaku usaha: {lo_pct} ulasan bernada keluhan atau ragu {neg}{haz}{claim_note}."


def query_brands_directory(
    df: pd.DataFrame, search: str = "", category: Optional[str] = None, page: int = 1, limit: int = 15,
    resolve_brand_logo_fn: Optional[Callable[[str], Optional[str]]] = None,
) -> Dict[str, Any]:
    """Returns paginated general brand directory for Level 1 Homepage without global trust merging."""
    all_brands = sorted([str(b) for b in df["merek_umkm"].dropna().unique()], key=str.lower) if not df.empty else []
    all_cats = sorted([str(c) for c in df["kategori_produk"].dropna().unique()], key=str.lower) if not df.empty else []
    sub = df
    if category and category.strip() and category.strip().upper() != "ALL":
        sub = sub[sub["kategori_produk"].astype(str).str.strip().str.lower() == category.strip().lower()]
    if search and search.strip():
        sub = sub[sub["merek_umkm"].astype(str).str.lower().str.contains(search.strip().lower(), na=False, regex=False)]
    if sub.empty:
        return {"status": "success", "total_brands": 0, "page": page, "total_pages": 0, "all_brands": all_brands, "all_categories": all_cats, "brands": []}

    cat_df = sub.groupby(["merek_umkm", "kategori_produk"]).size().reset_index(name="cnt").sort_values(["merek_umkm", "cnt"], ascending=[True, False])
    top_cats_map: Dict[str, List[str]] = {}
    for row in cat_df.to_dict("records"):
        bucket = top_cats_map.setdefault(str(row["merek_umkm"]), [])
        if len(bucket) < 3:
            bucket.append(str(row["kategori_produk"]))

    agg = sub.groupby("merek_umkm", as_index=False).agg(
        product_count=("nama_produk", "nunique"), review_count=("nama_produk", "count"),
    ).sort_values(["review_count", "merek_umkm"], ascending=[False, True]).reset_index(drop=True)
    total_b = len(agg)
    items = [
        {
            "brand_name": str(r["merek_umkm"]), "product_count": int(r["product_count"]), "review_count": int(r["review_count"]),
            "top_categories": top_cats_map.get(str(r["merek_umkm"]), []),
            "logo": resolve_brand_logo_fn(str(r["merek_umkm"])) if resolve_brand_logo_fn else None,
        }
        for r in agg.iloc[(page - 1) * limit: page * limit].to_dict("records")
    ]
    return {"status": "success", "total_brands": total_b, "page": page, "total_pages": max(1, (total_b + limit - 1) // limit), "all_brands": all_brands, "all_categories": all_cats, "brands": items}


def query_products_list(
    sub: pd.DataFrame, brand_all_df: pd.DataFrame, shap_cache_file: str,
    resolve_photo_fn: Callable[[str, str], Optional[str]],
    halal_only: bool = False, low_trust_only: bool = False, sort: str = "reviews", page: int = 1, limit: int = 12,
    vocabulary: Optional[Set[str]] = None,
) -> Dict[str, Any]:
    """Aggregates per-product trust distributions and plain-language explanations for Level 2 Brand view."""
    brand_cats = sorted([str(c) for c in brand_all_df["kategori_produk"].dropna().unique()], key=str.lower) if not brand_all_df.empty else []
    b_rev_total, b_prod_total = int(len(brand_all_df)), (int(brand_all_df["nama_produk"].nunique()) if not brand_all_df.empty else 0)
    if sub.empty:
        return {"status": "success", "total_products": 0, "page": page, "total_pages": 0, "brand_total_products": b_prod_total, "brand_total_reviews": b_rev_total, "brand_categories": brand_cats, "products": []}

    sub = sub if "pred_trust_level" in sub.columns else sub.assign(pred_trust_level=None)
    tmp = sub[["merek_umkm", "nama_produk", "kategori_produk", "rating_bintang", "pred_trust_level", "ada_kalimat_halal", "ada_kalimat_bpom", "isu_keamanan"]].copy()
    tmp["is_hi"] = (tmp["pred_trust_level"] == "High Trust").astype(int)
    tmp["is_mod"] = (tmp["pred_trust_level"] == "Moderate Trust").astype(int)
    tmp["is_lo"] = (tmp["pred_trust_level"] == "Low Trust").astype(int)
    tmp["is_halal"] = tmp["ada_kalimat_halal"].fillna(False).astype(int)
    tmp["is_bpom"] = tmp["ada_kalimat_bpom"].fillna(False).astype(int)
    tmp["is_haz"] = tmp["isu_keamanan"].fillna(False).astype(int)

    agg = tmp.groupby(["merek_umkm", "nama_produk"], as_index=False).agg(
        category_name=("kategori_produk", "first"), review_count=("is_hi", "count"), avg_rating=("rating_bintang", "mean"),
        hi=("is_hi", "sum"), mod=("is_mod", "sum"), lo=("is_lo", "sum"), halal_cnt=("is_halal", "sum"), bpom_cnt=("is_bpom", "sum"), haz_cnt=("is_haz", "sum"),
    )
    if halal_only:
        agg = agg[agg["halal_cnt"] > 0]
    if low_trust_only:
        agg = agg[agg["lo"] > 0]
    agg["hi_pct"], agg["lo_pct"] = agg["hi"] / agg["review_count"] * 100.0, agg["lo"] / agg["review_count"] * 100.0
    sort_col = "hi_pct" if sort == "high_trust" else ("lo_pct" if sort == "low_trust" else "review_count")
    agg = agg.sort_values([sort_col, "review_count"], ascending=[False, False]).reset_index(drop=True)

    total_p = len(agg)
    items: List[Dict[str, Any]] = []
    for r in agg.iloc[(page - 1) * limit: page * limit].to_dict("records"):
        b_name, p_name = str(r["merek_umkm"]), str(r["nama_produk"])
        rows = sub[(sub["merek_umkm"] == b_name) & (sub["nama_produk"] == p_name)]
        trust = summarize_trust(rows)
        words = aggregate_shap_drivers(rows["teks_ulasan_mentah"].dropna().astype(str).tolist(), cache_path=shap_cache_file, top_k=4, vocabulary=reason_vocabulary(vocabulary, b_name, p_name))
        hi_w, lo_w = [w["word"] for w in words["high_drivers"]], [w["word"] for w in words["low_triggers"]]
        items.append({
            "brand_name": b_name, "product_name": p_name, "category_name": str(r["category_name"]),
            "review_count": int(r["review_count"]), "avg_rating": round(float(r["avg_rating"] or 5.0), 2), **trust,
            "trust_explanation": build_plain_trust_explanation(trust["trust_counts"], int(r["halal_cnt"]), int(r["bpom_cnt"]), int(r["haz_cnt"]), hi_w, lo_w),
            "reason_words": hi_w + lo_w,
            "halal_sentence_count": int(r["halal_cnt"]), "bpom_sentence_count": int(r["bpom_cnt"]),
            "photo": resolve_photo_fn(b_name, p_name),
        })
    return {"status": "success", "total_products": total_p, "page": page, "total_pages": max(1, (total_p + limit - 1) // limit), "brand_total_products": b_prod_total, "brand_total_reviews": b_rev_total, "brand_categories": brand_cats, "products": items}


def query_brand_sample_reviews(df: pd.DataFrame, brand: str, model_dir: str, shap_cache_file: str, limit: int = 4) -> Dict[str, Any]:
    """Selects authentic consumer reviews across a brand's products for the Level 2 Brand view."""
    sub = df[df["merek_umkm"].astype(str).str.strip().str.lower() == brand.strip().lower()]
    if sub.empty:
        return {"status": "success", "brand_name": brand, "reviews": []}
    cache, work = load_shap_cache(shap_cache_file), sub.copy()
    work["_cached"] = work["teks_ulasan_mentah"].dropna().astype(str).map(lambda t: int(text_md5(t) in cache))
    work["_claim"] = work["ada_kalimat_halal"].fillna(False).astype(int) + work["ada_kalimat_bpom"].fillna(False).astype(int)
    work = work.sort_values(["_cached", "_claim"], ascending=[False, False])

    picked_rows, seen_prods, n_unique = [], set(), len(work["nama_produk"].unique())
    for row in work.to_dict("records"):
        p_nm = str(row.get("nama_produk") or "")
        if p_nm not in seen_prods or n_unique <= len(picked_rows):
            picked_rows.append(row)
            seen_prods.add(p_nm)
        if len(picked_rows) >= limit:
            break

    out: List[Dict[str, Any]] = []
    for idx, row in enumerate(picked_rows):
        raw_t = str(row.get("teks_ulasan_mentah") or "")
        shap_rec = cache.get(text_md5(raw_t))
        if shap_rec is None and idx == 0 and os.path.exists(model_dir):
            shap_rec = get_or_compute_shap(raw_t, model_dir=model_dir, cache_path=shap_cache_file, compute_if_missing=True)
        t_lbl = predicted_level(row, shap_rec)
        xai_pres = present_review_xai(raw_t, t_lbl, shap_rec)
        skin_clean = extract_skin_type_only(str(row.get("kondisi_kulit_usia") or ""))
        out.append({
            "product_name": str(row.get("nama_produk") or ""), "category_name": str(row.get("kategori_produk") or ""),
            "author": mask_reviewer_name(str(row.get("penulis_ulasan") or "")),
            "skin_type": skin_clean, "skin_profile": skin_clean,
            "rating": int(float(row.get("rating_bintang") or 5)),
            "trust_label": t_lbl,
            "has_halal_sentence": bool(row.get("ada_kalimat_halal")), "halal_polarity": str(row.get("polaritas_halal") or ""),
            "has_bpom_sentence": bool(row.get("ada_kalimat_bpom")),
            "aspect_tags": build_review_aspect_tags(raw_t, row=row),
            "highlighted_html": xai_pres["highlighted_html"],
        })
    return {"status": "success", "brand_name": str(sub["merek_umkm"].iloc[0]), "reviews": out}
