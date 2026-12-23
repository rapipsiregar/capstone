"""
TDD tests for scripts/harvest_reviews.py and Task 1.1 archive/used isolation.
Ensures strict 5-brand UMKM scope, all-cosmetic category support, unbounded pagination
up to pagination.total_page, complete archive preservation, and clean raw dataset (>= 12,000 rows).
"""

import inspect
import os
import pathlib
import re

import pandas as pd

from backend.services.preprocessor import READ_MORE_RE, normalize_text_key
import scripts.harvest_reviews as harvester_module
from scripts.harvest_reviews import (
    extract_cosmetic_category,
    get_fd_headers,
    normalize_brand,
    parse_fd_review,
)
import scripts.local_brands as local_brands_module

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_selected_umkm_brands_registry_has_exact_five_brands() -> None:
    """Verifies SELECTED_UMKM_BRANDS and is_selected_umkm_brand enforce the locked 5 UMKM brands."""
    expected = {"Roro Mendut", "Envygreen", "Raiku Beauty", "Bio Beauty Lab", "Kleveru Organics"}
    assert set(local_brands_module.SELECTED_UMKM_BRANDS) == expected
    for brand in expected:
        assert local_brands_module.is_selected_umkm_brand(brand) is True
        assert local_brands_module.is_selected_umkm_brand(brand.lower()) is True
    for excluded in ("Skin Game", "Wardah", "Emina", "Kelly", "SK-II", "Garnier", ""):
        assert local_brands_module.is_selected_umkm_brand(excluded) is False


def test_extract_cosmetic_category_supports_skincare_makeup_and_body() -> None:
    """Verifies cosmetic categories pass (including FD mis-parented Make Up) while tools are rejected."""
    skincare_cats = [{"name": "Serum & Essence", "parent": {"name": "Treatment", "parent": {"name": "SkinCare"}}}]
    makeup_cats = [{"name": "Lipstick", "parent": {"name": "Lip", "parent": {"name": "Make Up"}}}]
    misparented_lip_oil = [{"name": "Lips", "parent": {"name": "Make Up", "parent": {"name": "Tools"}}}]
    body_cats = [{"name": "Body Lotion", "parent": {"name": "Body", "parent": None}}]
    tool_cats = [{"name": "Eyelash Curler", "parent": {"name": "Tools", "parent": None}}]
    brush_cats = [{"name": "Lip Brush", "parent": {"name": "Brushes", "parent": {"name": "Make Up"}}}]

    assert extract_cosmetic_category(skincare_cats) == "Serum & Essence"
    assert extract_cosmetic_category(makeup_cats) == "Lipstick"
    assert extract_cosmetic_category(misparented_lip_oil) == "Lips"
    assert extract_cosmetic_category(body_cats) == "Body Lotion"
    assert extract_cosmetic_category(tool_cats) is None
    assert extract_cosmetic_category(brush_cats) is None


def test_parse_fd_review_requires_selected_umkm_brand_product_and_complete_text() -> None:
    """Verifies parse_fd_review accepts only the 5 focus UMKM brands with complete non-duplicate text."""
    seen: set[str] = set()
    valid_item = {
        "created_at": "2022-08-14 10:20:00",
        "rating": 2,
        "is_recommended": "n",
        "text": "Awalnya beli karena klaimnya halal MUI dan sudah BPOM, tapi ternyata bikin kulit panas dan mengelupas parah.",
        "user": {"username": "siti_halal", "info": "Combination, 25 - 29"},
    }
    rec = parse_fd_review(valid_item, "roro mendut", "Day Cream", "Temulawak Day Cream", seen)
    assert rec is not None
    assert rec["merek_umkm"] == "Roro Mendut"
    assert rec["nama_produk"] == "Temulawak Day Cream"
    assert rec["kategori_produk"] == "Day Cream"
    assert rec["rating_bintang"] == 2
    assert "does not recommend" in rec["status_rekomendasi"]

    # Duplicate text must be rejected
    assert parse_fd_review(valid_item, "Roro Mendut", "Day Cream", "Temulawak Day Cream", seen) is None

    # Missing brand or missing product name must be rejected
    other_item = dict(valid_item, text="Teksturnya ringan banget dan nyaman dipakai wudhu seharian penuh.")
    assert parse_fd_review(other_item, "", "Lipstick", "Lip Cream", seen) is None
    assert parse_fd_review(other_item, "Raiku Beauty", "Lipstick", "", seen) is None

    # Truncated 'Read more' review must be rejected
    truncated = dict(valid_item, text="Produk ini lumayan bagus di kulit wajah aku tapi sayangnya ... Read more")
    assert parse_fd_review(truncated, "Envygreen", "Toner", "Face Toner", seen) is None

    # Non-selected local brands (incl. Skin Game & Wardah) and global brands must be rejected
    clean_item = dict(valid_item, text="Teksturnya lembut dan enak dipakai setiap hari di kulit kering.")
    for non_focus in ("Skin Game", "Wardah", "Kelly", "SK-II", "Garnier", "Skintific"):
        assert parse_fd_review(clean_item, non_focus, "Serum", "Test Product", seen) is None


def test_harvester_targets_only_five_selected_umkm_brands_and_unbounded_pages() -> None:
    """Verifies harvester slugs/queries target the 5 UMKM brands and pagination is not capped at 35."""
    assert set(harvester_module.TARGET_BRAND_SLUGS) == {
        "roro-mendut", "envygreen", "raiku-beauty", "bio-beauty-lab", "kleveru-organics",
    }
    sig_pages = inspect.signature(harvester_module._fetch_product_pages)
    assert sig_pages.parameters["max_pages"].default is None
    sig_run = inspect.signature(harvester_module.run_harvest)
    assert sig_run.parameters["max_pages_per_product"].default is None


def test_no_hardcoded_client_secret_in_harvester_source() -> None:
    """Verifies FD_CLIENT_KEY is read dynamically from environment/.env without hardcoded secrets."""
    src = inspect.getsource(harvester_module)
    assert "client03-" not in src
    prev = os.environ.get("FD_CLIENT_KEY")
    try:
        os.environ["FD_CLIENT_KEY"] = "test-env-key-123"
        headers = get_fd_headers()
        assert headers["key"] == "test-env-key-123"
    finally:
        if prev is None:
            os.environ.pop("FD_CLIENT_KEY", None)
        else:
            os.environ["FD_CLIENT_KEY"] = prev


def test_archive_isolation_and_full_umkm_raw_dataset() -> None:
    """Verifies data/archive/ row counts, removal of old data/{raw,processed,splits}, and Option 1B raw CSV."""
    for legacy in ("raw", "processed", "splits"):
        assert not (ROOT / "data" / legacy).exists(), f"Legacy folder data/{legacy} must be removed"

    archive_checks = {
        "data/archive/raw/cosmetics_reviews_all_245_brands.csv": 340993,
        "data/archive/raw/cosmetics_reviews_other_240_brands.csv": 336482,
        "data/archive/processed/catalog_reviews_all_245_brands.csv": 340993,
        "data/archive/processed/catalog_reviews_other_240_brands.csv": 336482,
    }
    for rel, expected_rows in archive_checks.items():
        path = ROOT / rel
        assert path.exists(), f"Missing archive file: {rel}"
        df_arch = pd.read_csv(path, usecols=["merek_umkm"])
        assert len(df_arch) == expected_rows, f"{rel}: expected {expected_rows}, got {len(df_arch)}"

    split_total = 0
    for split_name in ("train.csv", "val.csv", "test.csv"):
        sp = ROOT / "data" / "archive" / "splits_all_245_brands" / split_name
        assert sp.exists(), f"Missing archived split: {sp}"
        split_total += len(pd.read_csv(sp, usecols=["label_trust"]))
    assert split_total == 324864

    used_raw = ROOT / "data" / "used" / "raw" / "cosmetics_reviews_umkm.csv"
    assert used_raw.exists(), "Missing Option 1B raw file data/used/raw/cosmetics_reviews_umkm.csv"
    df_umkm = pd.read_csv(used_raw)
    assert len(df_umkm) >= 12000, f"Expected >= 12,000 Option 1B reviews, got {len(df_umkm)}"
    assert set(df_umkm["merek_umkm"].unique()) == set(local_brands_module.SELECTED_UMKM_BRANDS)

    texts = df_umkm["teks_ulasan_mentah"].fillna("").astype(str).tolist()
    assert not any(READ_MORE_RE.search(t) or re.search(r"read\s*more", t, re.I) for t in texts)
    keys = [normalize_text_key(t) for t in texts]
    assert len(keys) == len(set(keys)), "Duplicate review text keys found in cosmetics_reviews_umkm.csv"
