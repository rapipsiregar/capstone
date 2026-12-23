"""
Compact REST API Routes for Sensereine Halal Cosmetics Trust & UMKM Dashboard.
Thin FastAPI handlers delegating business logic to backend/services/ (<= 256 LOC).
"""

from datetime import date
import json
import os
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
import pandas as pd
from pydantic import BaseModel, Field

from backend import config
from backend.services.catalog_queries import query_brand_sample_reviews, query_brands_directory, query_products_list
from backend.services.indobert_model import DEFAULT_MODEL_DIR
from backend.services.page_urls import require_page, slugify
from backend.services.product_detail_service import append_new_product_reviews, build_product_detail_response
from backend.services.trust_summary import familiar_words, summarize_trust
from backend.services.dataset_builder import CATALOG_COLUMNS
from backend.services.umkm_advisor import generate_product_umkm_advice
from backend.services.xai_explainer import SHAP_CACHE_PATH, aggregate_shap_drivers
from backend.services.xai_targets import explain_catalog_review

page_data_router, router = APIRouter(tags=["Data halaman"]), APIRouter(tags=["Khusus pengembangan"])  # the public server leaves out the second
CATALOG_CSV_PATH, RAW_CSV_PATH = config.CATALOG_CSV_PATH, config.RAW_CSV_PATH
SHAP_CACHE_FILE, EVAL_METRICS_PATH = SHAP_CACHE_PATH, config.EVAL_METRICS_PATH
_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODEL_DIR_PATH, PHOTO_DIR, BRAND_LOGO_DIR = DEFAULT_MODEL_DIR, os.path.join(_ROOT_DIR, "frontend", "images", "products"), os.path.join(_ROOT_DIR, "frontend", "images", "brands")
_CATALOG_DF: Optional[pd.DataFrame] = None


class NewReviewInput(BaseModel):
    author: str = "Pembeli"
    skin_profile: str = "Umum"
    rating: int = Field(default=5, ge=1, le=5)
    text: str = Field(..., min_length=10)


class AddProductPayload(BaseModel):
    brand_name: str = Field(..., min_length=1)
    product_name: str = Field(..., min_length=1)
    category_name: str = Field(default="Cosmetics", min_length=1)
    source_platform: str = Field(default="Input UMKM / Marketplace")
    reviews: List[NewReviewInput] = Field(..., min_length=1)


@router.get("/health")
def health_check() -> Dict[str, Any]:
    """Returns basic server health status."""
    return {"status": "healthy", "version": "2.2.0", "timestamp": int(time.time())}


def get_catalog_df() -> pd.DataFrame:
    """Returns cached catalog DataFrame or loads it from disk."""
    return _CATALOG_DF if _CATALOG_DF is not None else reload_catalog_cache()


def reload_catalog_cache() -> pd.DataFrame:
    """Reloads processed catalog reviews CSV into memory."""
    global _CATALOG_DF
    _CATALOG_DF = pd.read_csv(CATALOG_CSV_PATH) if os.path.exists(CATALOG_CSV_PATH) else pd.DataFrame(columns=CATALOG_COLUMNS)
    return _CATALOG_DF


def resolve_photo(brand: str, product: str) -> Optional[str]:
    """Returns relative URL for verified packshot photo (.jpg/.png/.webp) if available on disk."""
    slug = slugify(f"{brand}-{product}")
    return next((f"./images/products/{slug}{e}" for e in (".jpg", ".png", ".webp") if os.path.exists(os.path.join(PHOTO_DIR, f"{slug}{e}"))), None)


def resolve_brand_logo(brand: str) -> Optional[str]:
    """Returns relative URL for verified official brand logo/wordmark if available on disk."""
    slug = slugify(brand)
    return next((f"./images/brands/{slug}{e}" for e in (".svg", ".png", ".jpg", ".webp") if os.path.exists(os.path.join(BRAND_LOGO_DIR, f"{slug}{e}"))), None)


def _apply_scope(df: pd.DataFrame, brand: Optional[str], category: Optional[str], halal_only: bool) -> pd.DataFrame:
    """Filters catalog rows by brand, category, and optional Halal sentence presence."""
    sub = df
    if brand and brand.strip() and brand.strip().upper() != "ALL":
        sub = sub[sub["merek_umkm"].astype(str).str.strip().str.lower() == brand.strip().lower()]
    if category and category.strip() and category.strip().upper() != "ALL":
        sub = sub[sub["kategori_produk"].astype(str).str.strip().str.lower() == category.strip().lower()]
    return sub[sub["ada_kalimat_halal"].fillna(False).astype(bool)] if (halal_only and "ada_kalimat_halal" in sub.columns) else sub


@page_data_router.get("/page")
def get_page(path: str = Query(..., min_length=1, max_length=300)) -> Dict[str, Any]:
    """Names the brand and product behind a page address such as /raiku-beauty/produk/pressed-powder-review."""
    return require_page(get_catalog_df(), path)


@page_data_router.get("/brands")
def list_brands(search: str = Query(""), category: Optional[str] = Query(None), page: int = Query(1, ge=1), limit: int = Query(15, ge=1, le=100)) -> Dict[str, Any]:
    """Level 1 Homepage endpoint: general list of local brands in the dataset."""
    return query_brands_directory(get_catalog_df(), search=search, category=category, page=page, limit=limit, resolve_brand_logo_fn=resolve_brand_logo)


@page_data_router.get("/brand-reviews")
def list_brand_reviews(brand: str = Query(..., min_length=1), limit: int = Query(4, ge=1, le=20)) -> Dict[str, Any]:
    """Level 2 Brand page endpoint: sample highlighted consumer reviews across a brand's products."""
    return query_brand_sample_reviews(get_catalog_df(), brand=brand, model_dir=MODEL_DIR_PATH, shap_cache_file=SHAP_CACHE_FILE, limit=limit)


@router.get("/overview")
def get_overview(brand: Optional[str] = Query(None), category: Optional[str] = Query(None), halal_only: bool = Query(False)) -> Dict[str, Any]:
    """Returns scoped summary analytics for a given brand/category filter."""
    full_df = get_catalog_df()
    sub = _apply_scope(full_df, brand, category, halal_only)
    total = int(len(sub))
    drivers = aggregate_shap_drivers(sub["teks_ulasan_mentah"].dropna().astype(str).tolist()[:2000] if total else [], cache_path=SHAP_CACHE_FILE, vocabulary=familiar_words(full_df))
    halal_sub = sub[sub["ada_kalimat_halal"].fillna(False).astype(bool)] if total and "ada_kalimat_halal" in sub.columns else pd.DataFrame()
    return {
        "status": "success", "total_reviews": total,
        "total_brands": int(sub["merek_umkm"].nunique()) if total else 0,
        "total_products": int(sub["nama_produk"].nunique()) if total else 0,
        "total_categories": int(sub["kategori_produk"].nunique()) if total else 0,
        **summarize_trust(sub),
        "halal_stats": {
            "halal_review_count": int(len(halal_sub)),
            "halal_affirmation_count": int((halal_sub["polaritas_halal"] == "affirmation").sum()) if not halal_sub.empty else 0,
            "halal_doubt_count": int((halal_sub["polaritas_halal"] == "doubt").sum()) if not halal_sub.empty else 0,
            "bpom_review_count": int(sub["ada_kalimat_bpom"].fillna(False).astype(bool).sum()) if total and "ada_kalimat_bpom" in sub.columns else 0,
            "hazard_doubt_count": int(sub["isu_keamanan"].fillna(False).astype(bool).sum()) if total and "isu_keamanan" in sub.columns else 0,
        },
        "shap_drivers": drivers, "umkm_advice": generate_product_umkm_advice(sub, drivers),
        "all_brands": sorted([str(b) for b in full_df["merek_umkm"].dropna().unique()], key=str.lower) if not full_df.empty else [],
        "all_categories": sorted([str(c) for c in full_df["kategori_produk"].dropna().unique()], key=str.lower) if not full_df.empty else [],
    }


@page_data_router.get("/products")
def list_products(
    brand: Optional[str] = Query(None), category: Optional[str] = Query(None), search: str = Query(""),
    halal_only: bool = Query(False), low_trust_only: bool = Query(False), sort: str = Query("reviews"),
    page: int = Query(1, ge=1), limit: int = Query(12, ge=1, le=60),
) -> Dict[str, Any]:
    """Level 2 Brand products endpoint: returns products with per-product trust stats & plain explanations."""
    full_df = get_catalog_df()
    brand_df, sub = _apply_scope(full_df, brand, None, False), _apply_scope(full_df, brand, category, False)
    if search and search.strip():
        q = search.strip().lower()
        sub = sub[sub["nama_produk"].astype(str).str.lower().str.contains(q, na=False, regex=False) | sub["merek_umkm"].astype(str).str.lower().str.contains(q, na=False, regex=False) | sub["kategori_produk"].astype(str).str.lower().str.contains(q, na=False, regex=False)]
    return query_products_list(sub, brand_df, SHAP_CACHE_FILE, resolve_photo, halal_only=halal_only, low_trust_only=low_trust_only, sort=sort, page=page, limit=limit, vocabulary=familiar_words(full_df))


@page_data_router.get("/product-detail")
def get_product_detail(
    product: str = Query(..., min_length=1), brand: Optional[str] = Query(None), trust_filter: Optional[str] = Query(None),
    halal_only: bool = Query(False), claim_only: bool = Query(False), page: int = Query(1, ge=1), limit: int = Query(8, ge=1, le=50),
    start_date: Optional[date] = Query(None), end_date: Optional[date] = Query(None),
) -> Dict[str, Any]:
    """Level 3 Product endpoint: returns product trust & Halal/BPOM conclusions plus individual reviews."""
    return build_product_detail_response(
        get_catalog_df(), product=product, brand=brand, trust_filter=trust_filter, halal_only=halal_only,
        claim_only=claim_only, page=page, limit=limit, model_dir=MODEL_DIR_PATH, shap_cache_file=SHAP_CACHE_FILE,
        resolve_photo_fn=resolve_photo, start_date=start_date, end_date=end_date,
    )


@page_data_router.get("/review-words")
def get_review_words(review_id: str = Query(..., min_length=32, max_length=32)) -> Dict[str, Any]:
    """Level 3 review card endpoint: deciding words of the predicted sentiment and of each detected aspect."""
    return explain_catalog_review(get_catalog_df(), review_id)


@router.post("/products")
def add_product_and_reviews(payload: AddProductPayload) -> Dict[str, Any]:
    """Appends authentic user-submitted product reviews, runs model inference, and caches attributions."""
    return append_new_product_reviews(
        get_catalog_df(), payload=payload, model_dir=MODEL_DIR_PATH, shap_cache_file=SHAP_CACHE_FILE,
        catalog_csv_path=CATALOG_CSV_PATH, raw_csv_path=RAW_CSV_PATH, reload_cache_fn=reload_catalog_cache,
    )


@router.get("/evaluation")
def get_evaluation_metrics() -> Dict[str, Any]:
    """Returns quantitative evaluation metrics computed on 20% test.csv."""
    if not os.path.exists(EVAL_METRICS_PATH):
        raise HTTPException(status_code=404, detail="Hasil evaluasi model belum tersedia.")
    with open(EVAL_METRICS_PATH, encoding="utf-8") as fh:
        return json.load(fh)
