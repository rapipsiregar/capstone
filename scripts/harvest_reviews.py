"""
Option 1B Full-Catalog UMKM Cosmetics Review Harvester (Skincare, Makeup, & Body Care).
Harvests 100% of products and all review pages up to pagination.total_page for the 5 focus
Halal & BPOM UMKM brands from Female Daily API, loading FD_CLIENT_KEY strictly via .env (<= 256 LOC).
"""

import argparse, html, json, logging, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import pandas as pd  # noqa: E402
from backend.config import RAW_CSV_PATH, load_env_file  # noqa: E402
from backend.services.preprocessor import READ_MORE_RE, normalize_text_key  # noqa: E402
from scripts.local_brands import is_selected_umkm_brand, normalize_brand_name  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [HARVEST] %(message)s")

FD_API_BASE = "https://api.femaledaily.com/app/v1"
FD_SEARCH_URL = "https://reviews.femaledaily.com/api-new/searchProducts"
NON_COSMETIC_ANCESTORS = {"tools", "accessories", "brushes", "sponges", "cotton", "bags", "appliances"}
COSMETIC_DOMAINS = {"skincare", "skin care", "make up", "makeup", "body", "body care", "fragrance"}
TARGET_BRAND_SLUGS: Tuple[str, ...] = ("roro-mendut", "envygreen", "raiku-beauty", "bio-beauty-lab", "kleveru-organics")
TARGET_SEARCH_QUERIES: Tuple[str, ...] = (
    "Roro Mendut", "Envygreen", "Raiku Beauty", "Raiku", "Bio Beauty Lab", "Kleveru Organics", "Kleveru",
)


def get_fd_headers() -> Dict[str, str]:
    """Builds Female Daily API request headers using FD_CLIENT_KEY from environment / .env."""
    load_env_file()
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json", "Connection": "close", "X-Requested-With": "XMLHttpRequest",
        "version": "1.5", "device": "3", "key": os.environ.get("FD_CLIENT_KEY", "").strip(),
        "Origin": "https://reviews.femaledaily.com", "Referer": "https://reviews.femaledaily.com/",
    }


def normalize_brand(raw_brand: str) -> str:
    """Normalizes whitespace and canonical casing for Indonesian UMKM brand names."""
    return normalize_brand_name(raw_brand)


def extract_cosmetic_category(categories: Any) -> Optional[str]:
    """Extracts readable cosmetic category across Skincare, Makeup, & Body; rejects non-cosmetic tools."""
    if not isinstance(categories, list) or not categories or not isinstance(categories[0], dict):
        return None
    lineage: List[str] = []
    cur: Optional[Dict[str, Any]] = categories[0]
    while isinstance(cur, dict) and len(lineage) < 5:
        nm = str(cur.get("name") or "").strip()
        if nm:
            low = nm.lower()
            if low in NON_COSMETIC_ANCESTORS:
                return None
            lineage.append(nm)
            if low in COSMETIC_DOMAINS:
                break
        cur = cur.get("parent")
    return lineage[0] if lineage else None


def parse_fd_review(
    item: Dict[str, Any], brand: str, category: str, product_name: str, seen_keys: Set[str],
) -> Optional[Dict[str, Any]]:
    """Validates a complete review strictly from the 5 focus UMKM brands with zero truncation."""
    b_clean = normalize_brand(brand)
    p_clean = re.sub(r"\s+", " ", str(product_name or "")).strip()
    c_clean = re.sub(r"\s+", " ", str(category or "Cosmetics")).strip() or "Cosmetics"
    if not isinstance(item, dict) or not b_clean or not p_clean or not is_selected_umkm_brand(b_clean):
        return None

    clean_raw = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(str(item.get("text") or "")))).strip()
    if len(clean_raw) < 20 or READ_MORE_RE.search(clean_raw) or re.search(r"read\s*more", clean_raw, re.I):
        return None
    if (clean_raw.endswith("…") or clean_raw.endswith("...")) and 250 <= len(clean_raw) <= 295:
        return None

    t_key = normalize_text_key(clean_raw)
    if len(t_key) < 18 or t_key in seen_keys:
        return None

    created = str(item.get("created_at") or "").strip()
    epoch_ts = int(time.time())
    if len(created) >= 10:
        try:
            epoch_ts = int(datetime.fromisoformat(created.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp())
        except Exception:
            pass

    user_obj = item.get("user") if isinstance(item.get("user"), dict) else {}
    username = str(user_obj.get("username") or "reviewer").strip() or "reviewer"
    skin_info = str(user_obj.get("info") or "").strip() or "Normal"
    rating = max(1, min(5, int(float(item.get("rating") or 5))))
    is_rec = str(item.get("is_recommended") or "y").strip().lower()
    rec_str = f"{username} does not recommend this product" if is_rec in {"n", "no", "false", "0"} else f"{username} recommends this product!"

    seen_keys.add(t_key)
    return {
        "sumber_api": "Female Daily Cosmetics", "merek_umkm": b_clean, "kategori_produk": c_clean,
        "nama_produk": p_clean, "penulis_ulasan": username, "kondisi_kulit_usia": skin_info,
        "rating_bintang": rating, "status_rekomendasi": rec_str,
        "teks_ulasan_mentah": clean_raw, "waktu_timestamp": epoch_ts,
    }


def _http_json(url: str, headers: Dict[str, str], retries: int = 3) -> Dict[str, Any]:
    """Performs HTTP GET and parses JSON response with exponential retry backoff."""
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=15) as res:
                return json.loads(res.read().decode("utf-8"))
        except Exception:
            if attempt + 1 < retries:
                time.sleep(0.35 * (attempt + 1))
    return {}


def discover_cosmetic_products(headers: Dict[str, str]) -> List[Dict[str, Any]]:
    """Discovers all official cosmetic products for the 5 focus UMKM brands via slugs and paginated search."""
    products: Dict[int, Dict[str, Any]] = {}

    def _reg(it: Dict[str, Any]) -> bool:
        """Registers a discovered product if it belongs to the 5 focus UMKM brands and is a cosmetic."""
        pid = it.get("id")
        bname = normalize_brand((it.get("brand") or {}).get("name", ""))
        pname = str((it.get("product") or {}).get("name") or "").strip()
        cat = extract_cosmetic_category(it.get("categories"))
        if pid and bname and pname and cat and is_selected_umkm_brand(bname):
            if int(pid) not in products:
                products[int(pid)] = {
                    "product_id": int(pid), "brand": bname, "product_name": pname,
                    "category": cat, "total_review": int(it.get("total_review") or 0),
                }
            return True
        return False

    for slug in TARGET_BRAND_SLUGS:
        try:
            req = urllib.request.Request(
                f"https://reviews.femaledaily.com/brands/product/{slug}",
                headers={"User-Agent": headers["User-Agent"]},
            )
            with urllib.request.urlopen(req, timeout=12) as res:
                body = res.read().decode("utf-8", errors="ignore")
            m = re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', body, re.DOTALL)
            if m:
                for it in json.loads(m.group(1)).get("props", {}).get("pageProps", {}).get("initialBrandProducts", {}).get("data", []):
                    _reg(it)
        except Exception:
            pass

    for q in TARGET_SEARCH_QUERIES:
        for sort_mode in ("popular", "newest"):
            for pg in range(1, 20):
                params = urllib.parse.urlencode({"keyword": q, "limit": 24, "page": pg, "next_id": "", "type": "product", "sort": sort_mode})
                items = _http_json(f"{FD_SEARCH_URL}?{params}", headers, retries=3).get("data", {}).get("products", []) or []
                if not items:
                    break
                hits = sum(1 for it in items if _reg(it))
                if len(items) < 24 or (pg >= 4 and hits == 0):
                    break

    ordered = sorted(products.values(), key=lambda x: x["total_review"], reverse=True)
    logging.info("Discovered %d unique cosmetic products across %d focus UMKM brands.", len(ordered), len({p["brand"] for p in ordered}))
    return ordered


def _fetch_product_pages(
    prod: Dict[str, Any], headers: Dict[str, str], max_pages: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Fetches all review pages for one product up to pagination.total_page (or max_pages if set)."""
    out: List[Dict[str, Any]] = []
    page = 1
    while max_pages is None or page <= max_pages:
        params = urllib.parse.urlencode({"product_id": prod["product_id"], "limit": 50, "page": page})
        payload = _http_json(f"{FD_API_BASE}/reviews?{params}", headers, retries=3)
        items = payload.get("data", []) or []
        if not items:
            break
        out.extend(items)
        if page >= int((payload.get("pagination") or {}).get("total_page") or 1):
            break
        page += 1
        time.sleep(0.05)
    return out


def run_harvest(
    csv_path: str = RAW_CSV_PATH, max_pages_per_product: Optional[int] = None, workers: int = 8,
) -> Dict[str, Any]:
    """Runs full Option 1B harvest for the 5 focus UMKM brands into csv_path without row truncation."""
    headers = get_fd_headers()
    if not headers.get("key"):
        raise RuntimeError("FD_CLIENT_KEY is missing in environment / .env")

    rows: List[Dict[str, Any]] = []
    seen_keys: Set[str] = set()
    if os.path.exists(csv_path):
        for r in pd.read_csv(csv_path).to_dict("records"):
            b = normalize_brand(str(r.get("merek_umkm") or ""))
            p = str(r.get("nama_produk") or "").strip()
            t = str(r.get("teks_ulasan_mentah") or "").strip()
            tk = normalize_text_key(t)
            if is_selected_umkm_brand(b) and p and p.lower() != "nan" and len(tk) >= 18 and tk not in seen_keys:
                r["merek_umkm"] = b
                seen_keys.add(tk)
                rows.append(r)

    base_count, added_total = len(rows), 0
    products = discover_cosmetic_products(headers)
    for start in range(0, len(products), 30):
        chunk = products[start: start + 30]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(_fetch_product_pages, pr, headers, max_pages_per_product): pr for pr in chunk}
            for fut in as_completed(futs):
                pr = futs[fut]
                for item in fut.result():
                    rec = parse_fd_review(item, pr["brand"], pr["category"], pr["product_name"], seen_keys)
                    if rec:
                        rows.append(rec)
                        added_total += 1
        os.makedirs(os.path.dirname(csv_path) or ".", exist_ok=True)
        tmp = csv_path + ".tmp"
        pd.DataFrame(rows).to_csv(tmp, index=False, encoding="utf-8-sig")
        os.replace(tmp, csv_path)
        logging.info("Harvest %d/%d products | +%d new reviews | Total: %d", min(start + 30, len(products)), len(products), added_total, len(rows))
    return {"base_rows": base_count, "added_rows": added_total, "total_rows": len(rows), "products": len(products)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv-path", type=str, default=RAW_CSV_PATH)
    ap.add_argument("--max-pages", type=int, default=None)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    run_harvest(csv_path=args.csv_path, max_pages_per_product=args.max_pages, workers=args.workers)
