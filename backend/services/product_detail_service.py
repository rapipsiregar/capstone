"""
Product Detail Assembly & New Product Review Ingestion Service.
Keeps backend/api/routes.py thin while serving Level 3 product analytics and POST /products (<= 256 LOC).
"""

from datetime import date
import os
import time
from typing import Any, Callable, Dict, List, Optional

from fastapi import HTTPException
import pandas as pd

from backend.services.aspect_summary import build_review_aspect_tags, summarize_product_dimensions
from backend.services.catalog_inference import predict_review_columns
from backend.services.communication_aspects import extract_review_communication_aspects
from backend.services.dataset_builder import unify_product_names
from backend.services.halal_detector import analyze_halal_and_safety_sentences
from backend.services.period_filter import available_years, filter_period
from backend.services.preprocessor import normalize_text_key, preprocess_text_advanced
from backend.services.sentiment_annotator import assign_text_sentiment_label
from backend.services.sentiment_summary import dominant_aspect, stored_confidence, summarize_sentiment
from backend.services.trust_annotator import assign_text_trust_label
from backend.services.trust_summary import TRUST_LEVELS, familiar_words, reason_vocabulary, summarize_trust
from backend.services.umkm_advisor import generate_product_umkm_advice
from backend.services.review_presenter import extract_skin_type_only, mask_reviewer_name, predicted_confidence, predicted_level, present_review_xai
from backend.services.xai_explainer import aggregate_shap_drivers, get_or_compute_shap, text_md5


def build_product_detail_response(
    df: pd.DataFrame,
    product: str,
    brand: Optional[str],
    trust_filter: Optional[str],
    halal_only: bool,
    claim_only: bool,
    page: int,
    limit: int,
    model_dir: str,
    shap_cache_file: str,
    resolve_photo_fn: Callable[[str, str], Optional[str]],
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Dict[str, Any]:
    """Assembles Level 3 product trust conclusions, Halal/BPOM summary, UMKM advice, and paginated reviews."""
    sub = df[df["nama_produk"].astype(str).str.strip().str.lower() == product.strip().lower()]
    if brand and brand.strip():
        b_sub = sub[sub["merek_umkm"].astype(str).str.strip().str.lower() == brand.strip().lower()]
        if not b_sub.empty:
            sub = b_sub
    if sub.empty:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan di katalog.")

    b_str, p_str, c_str = str(sub["merek_umkm"].iloc[0]), str(sub["nama_produk"].iloc[0]), str(sub["kategori_produk"].iloc[0])
    product_years = available_years(sub)
    sub = filter_period(sub, start_date, end_date)
    total_all = len(sub)
    drivers = aggregate_shap_drivers(sub["teks_ulasan_mentah"].dropna().astype(str).tolist(), cache_path=shap_cache_file, vocabulary=reason_vocabulary(familiar_words(df), b_str, p_str))
    trust_dimensions = summarize_product_dimensions(sub)
    halal_rows = sub[sub["ada_kalimat_halal"].fillna(False).astype(bool)]
    view_df = sub[sub.get("pred_trust_level", pd.Series("", index=sub.index)) == trust_filter] if trust_filter in TRUST_LEVELS else sub
    if halal_only:
        view_df = view_df[view_df["ada_kalimat_halal"].fillna(False).astype(bool)]
    if claim_only:
        view_df = view_df[view_df["ada_kalimat_halal"].fillna(False).astype(bool) | view_df["ada_kalimat_bpom"].fillna(False).astype(bool)]

    reviews_out: List[Dict[str, Any]] = []
    can_compute = os.path.exists(model_dir)
    for row in view_df.iloc[(page - 1) * limit: page * limit].to_dict("records"):
        raw_t = str(row.get("teks_ulasan_mentah") or "")
        shap_rec = get_or_compute_shap(raw_t, model_dir=model_dir, cache_path=shap_cache_file, compute_if_missing=can_compute)
        t_lbl = predicted_level(row, shap_rec)
        xai_pres = present_review_xai(raw_t, t_lbl, shap_rec)
        skin_clean = extract_skin_type_only(str(row.get("kondisi_kulit_usia") or ""))
        reviews_out.append({
            "review_id": text_md5(raw_t),
            "author": mask_reviewer_name(str(row.get("penulis_ulasan") or "")),
            "skin_type": skin_clean,
            "skin_profile": skin_clean,
            "rating": int(float(row.get("rating_bintang") or 5)),
            "source_platform": str(row.get("sumber_api") or "Female Daily"),
            "trust_label": t_lbl,
            "confidence": predicted_confidence(row, shap_rec),
            "sentiment_label": row.get("pred_sentiment") if isinstance(row.get("pred_sentiment"), str) else None,
            "sentiment_confidence": stored_confidence(row, "conf_sentiment"),
            "has_halal_sentence": bool(row.get("ada_kalimat_halal")),
            "halal_polarity": str(row.get("polaritas_halal") or ""),
            "has_bpom_sentence": bool(row.get("ada_kalimat_bpom")),
            "has_hazard_doubt": bool(row.get("isu_keamanan")),
            "aspect_tags": build_review_aspect_tags(raw_t, row=row),
            "raw_text": raw_t,
            "highlighted_html": xai_pres["highlighted_html"],
            "top_high_words": xai_pres["top_high_words"],
            "top_low_words": xai_pres["top_low_words"],
            "xai_summary": xai_pres["xai_summary"],
        })

    return {
        "status": "success",
        "product_info": {
            "brand_name": b_str, "product_name": p_str, "category_name": c_str, "total_reviews": total_all,
            "avg_rating": round(float(sub["rating_bintang"].mean()), 2) if total_all else None,
            **summarize_trust(sub), **summarize_sentiment(sub),
            "dominant_aspect": dominant_aspect(trust_dimensions, total_all),
            "halal_sentence_count": int(len(halal_rows)),
            "halal_affirmation_count": int((halal_rows["polaritas_halal"] == "affirmation").sum()) if not halal_rows.empty else 0,
            "halal_doubt_count": int((halal_rows["polaritas_halal"] == "doubt").sum()) if not halal_rows.empty else 0,
            "bpom_sentence_count": int(sub["ada_kalimat_bpom"].fillna(False).astype(bool).sum()),
            "hazard_doubt_count": int(sub["isu_keamanan"].fillna(False).astype(bool).sum()),
            "photo": resolve_photo_fn(b_str, p_str),
            "trust_dimensions": trust_dimensions,
        },
        "period": {"start_date": start_date, "end_date": end_date, "available_years": product_years},
        "shap_drivers": drivers,
        "umkm_advice": generate_product_umkm_advice(sub, drivers, dimension_summary=trust_dimensions),
        "filtered_reviews_count": len(view_df),
        "page": page,
        "total_pages": max(1, (len(view_df) + limit - 1) // limit),
        "reviews": reviews_out,
    }


def append_new_product_reviews(
    df: pd.DataFrame,
    payload: Any,
    model_dir: str,
    shap_cache_file: str,
    catalog_csv_path: str,
    raw_csv_path: str,
    reload_cache_fn: Callable[[], pd.DataFrame],
) -> Dict[str, Any]:
    """Appends authentic user-submitted product reviews, runs the three models + PartitionSHAP, and updates CSVs."""
    existing_keys = {normalize_text_key(t) for t in df["teks_ulasan_mentah"].dropna().astype(str)} if not df.empty else set()
    kept = [r for r in payload.reviews if normalize_text_key(r.text) not in existing_keys]
    if not kept:
        raise HTTPException(status_code=400, detail="Seluruh ulasan sudah ada di dalam katalog.")

    preds = predict_review_columns([r.text.strip() for r in kept], trust_model_dir=model_dir).to_dict("records")
    now_ts, new_cat, new_raw = int(time.time()), [], []
    for inp, pr in zip(kept, preds):
        raw_t = inp.text.strip()
        existing_keys.add(normalize_text_key(raw_t))
        reg = analyze_halal_and_safety_sentences(raw_t)
        asp = extract_review_communication_aspects(raw_t, reg=reg)
        get_or_compute_shap(raw_t, model_dir=model_dir, cache_path=shap_cache_file, compute_if_missing=True)
        base = {
            "sumber_api": payload.source_platform.strip(), "merek_umkm": payload.brand_name.strip(),
            "kategori_produk": payload.category_name.strip(), "nama_produk": payload.product_name.strip(),
            "penulis_ulasan": inp.author.strip() or "Pembeli", "kondisi_kulit_usia": inp.skin_profile.strip() or "Umum",
            "rating_bintang": inp.rating, "teks_ulasan_mentah": raw_t, "waktu_timestamp": now_ts,
            "status_rekomendasi": f"{inp.author} does not recommend this product" if inp.rating <= 2 else f"{inp.author} recommends this product!",
        }
        new_raw.append(base)
        new_cat.append({
            **base, "teks_ulasan_bersih": preprocess_text_advanced(raw_t), "label_trust": assign_text_trust_label(raw_t, reg=reg),
            "label_sentimen": assign_text_sentiment_label(raw_t, asp=asp), **pr,
            "ada_kalimat_halal": reg["has_halal_sentence"], "polaritas_halal": reg["halal_polarity"] or "",
            "kalimat_halal": " | ".join(reg["halal_sentences"]), "ada_kalimat_bpom": reg["has_bpom_sentence"],
            "isu_keamanan": reg["has_hazard_doubt"],
            "aspek_positif": asp["serialized_high"], "aspek_keluhan": asp["serialized_concern"],
        })

    os.makedirs(os.path.dirname(catalog_csv_path) or ".", exist_ok=True)
    unify_product_names(pd.concat([df, pd.DataFrame(new_cat)], ignore_index=True)).to_csv(catalog_csv_path, index=False, encoding="utf-8-sig")
    if os.path.exists(raw_csv_path):
        pd.concat([pd.read_csv(raw_csv_path), pd.DataFrame(new_raw)], ignore_index=True).to_csv(raw_csv_path, index=False, encoding="utf-8-sig")
    reload_cache_fn()
    return {"status": "success", "brand_name": payload.brand_name.strip(), "product_name": payload.product_name.strip(), "added_reviews": len(new_cat)}
