"""
Readable Page Addresses: /{brand}/produk and /{brand}/produk/{product}-review (<= 256 LOC).
Addresses are derived from the catalog names, so a new brand or product gets its own without extra work.
"""

import re
from typing import Dict, Optional

from fastapi import HTTPException
import pandas as pd

PRODUCTS_SEGMENT, REVIEW_SUFFIX = "produk", "-review"


def slugify(text: str) -> str:
    """Turns a name into lowercase words joined by hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")


def brand_path(brand: str) -> str:
    """Returns the address of the product list of one brand."""
    return f"/{slugify(brand)}/{PRODUCTS_SEGMENT}"


def product_path(brand: str, product: str) -> str:
    """Returns the address of the review page of one product."""
    return f"{brand_path(brand)}/{slugify(product)}{REVIEW_SUFFIX}"


def resolve_page(df: pd.DataFrame, path: str) -> Optional[Dict[str, Optional[str]]]:
    """Finds the brand and product behind an address, with its exact spelling; None when there is no such page."""
    parts = [part.lower() for part in path.split("/") if part]
    if not parts:
        return {"path": "/", "brand_name": None, "product_name": None}
    if len(parts) > 3 or (len(parts) > 1 and parts[1] != PRODUCTS_SEGMENT):
        return None
    brand = next((b for b in df["merek_umkm"].dropna().unique() if slugify(b) == parts[0]), None)
    if brand is None:
        return None
    if len(parts) < 3:
        return {"path": brand_path(brand), "brand_name": brand, "product_name": None}
    names = df.loc[df["merek_umkm"] == brand, "nama_produk"].dropna().unique()
    product = next((p for p in names if slugify(p) + REVIEW_SUFFIX == parts[2]), None)
    return {"path": product_path(brand, product), "brand_name": brand, "product_name": product} if product else None


def require_page(df: pd.DataFrame, path: str) -> Dict[str, Optional[str]]:
    """Same as resolve_page, but answers 404 when there is no such page."""
    page = resolve_page(df, path)
    if page is None:
        raise HTTPException(status_code=404, detail="Halaman tidak ditemukan di katalog.")
    return page
