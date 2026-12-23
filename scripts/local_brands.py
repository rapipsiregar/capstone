"""
Strict Indonesian Local & UMKM Cosmetic Brand Registry and Dataset Filter.
Ensures datasets and scrapers include ONLY verified Indonesian local/UMKM brands,
excluding global/foreign/multinational brands and generic placeholder names (<= 256 LOC).
"""

import os
import re
from typing import Any, Dict, FrozenSet, List, Tuple

import pandas as pd

from backend.config import CATALOG_CSV_PATH, RAW_CSV_PATH

SELECTED_UMKM_BRANDS: Tuple[str, ...] = (
    "Roro Mendut",
    "Envygreen",
    "Raiku Beauty",
    "Bio Beauty Lab",
    "Kleveru Organics",
)
_SELECTED_UMKM_LOWER: FrozenSet[str] = frozenset(b.lower() for b in SELECTED_UMKM_BRANDS)

BRAND_CANONICAL_MAP: Dict[str, str] = {
    "azarine cosmetic": "Azarine Cosmetics",
    "azarine cosmetics": "Azarine Cosmetics",
    "npure": "N'pure",
    "n'pure": "N'pure",
    "avoskin": "AVOSKIN",
    "bhumi": "BHUMI",
    "labore": "LABORE",
    "erha": "ERHA",
    "purivera botanicals": "PURIVERA BOTANICALS",
    "roro mendut": "Roro Mendut",
    "envygreen": "Envygreen",
    "raiku beauty": "Raiku Beauty",
    "bio beauty lab": "Bio Beauty Lab",
    "kleveru organics": "Kleveru Organics",
}

INDONESIAN_LOCAL_BRANDS: FrozenSet[str] = frozenset({
    # ParagonCorp & national Indonesian cosmetic groups
    "wardah", "emina", "make over", "labore", "kahf", "omg", "instaperfect",
    "tavi", "earth love life", "crystallure", "light+ by wardah",
    "crystallure by wardah", "beyondly",
    # Heritage & national Indonesian cosmetic / pharma-dermo brands
    "viva cosmetics", "purbasari", "mustika ratu", "marina", "marcks",
    "marcks' teens", "marcks venus", "herborist", "sariayu", "ovale",
    "natur-e", "la tulipe", "lt pro", "ristra", "fanbo", "casablanca",
    "kelly", "vienna", "meco", "ayudya", "garden of naeem", "evangeline",
    "biokos", "ratu mas", "victoria", "iria", "caladine", "nellco",
    "paquito", "natur", "saripohatji", "regazza", "kaila", "verile",
    "parasol", "vitacid", "benzolac", "glikoderm", "melanox", "acnol",
    "dermaluz", "shikada", "wonderdrops", "nourish beauty care", "white garden",
    # Local indie, beauty clinic, & Indonesian UMKM cosmetic brands
    "azarine cosmetics", "n'pure", "somethinc", "avoskin", "whitelab",
    "hanasui", "implora", "the originote", "elsheskin", "true to skin",
    "blp beauty", "lacoco", "dear me beauty", "scarlett", "pratista",
    "luxcrime", "madame gie", "bhumi", "erha", "naturally speaking by erha",
    "everwhite", "everpure", "roro mendut", "studio tropik", "envygreen",
    "skin game", "raiku beauty", "the aubree", "rose all day cosmetics",
    "joylab", "facetology", "bio beauty lab", "kleveru organics", "kindy glow",
    "votre peau", "ertos", "harlette", "ms glow", "azzura", "haple",
    "mineral botanica", "ella skincare", "teratu beauty", "zoya cosmetics",
    "mazaya", "mother of pearl", "sensatia botanicals", "purivera botanicals",
    "lulurey", "theraskin", "larissa", "aishaderm", "innertrue", "aulia",
    "indoganic", "mad for makeup", "nama beauty", "the bath box",
    "grace and glow", "hauff", "ml your skin solution", "biotalk.id",
    "serenitree", "iswhite", "runa beauty", "salsa cosmetic", "mireya",
    "real white", "slavina", "skin dewi", "mama's choice",
    "organic supply co.", "ebright skin", "the face", "djamujamu",
    "brunbrun paris", "sophie martin", "dorskin", "tiff",
    "buttonscarves beauty", "rintik skincare", "lumecolors", "glafidsya",
    "for skin's sake (fss)", "omniskin", "animate", "diera skincare",
    "cleya beauty", "noera by reisha", "medglow", "hedtutu", "namo.id",
    "pulchra", "prvl", "bali alus", "pinklab co", "trueve",
    "botanicabeauty.id", "newlab", "rahasia beauty", "esqa", "secondate",
    "just miss cosmetics", "all perfect", "aizen dermalogy",
    "envyme cosmetics", "kymm skin", "s.toi fragrance", "dermagloss",
    "reglow", "beverly's secret", "keev care", "allglows", "utama spice",
    "biyu", "celove", "20mefree", "beauty of angel", "carasun",
    "artisan professionnel", "westcare", "goute", "klarens", "syuga",
    "charlotte kay", "chelvy cosmetics", "kynd beauty", "hello derma",
    "green mommy", "vavl", "kusuma kosmetika", "raecca", "natuna oilvera",
    "xi xiu", "alien objects", "sekar jagat", "syb", "skintegrity", "rtsy",
    "rei skin", "quesella", "the keraton care", "derma express", "lunesse",
    "norm", "ohmyskin!", "trope", "tulus", "zap", "juva by zap", "talkme",
    "skin theory", "calysta skin care", "eiyo skin", "pinkberry",
    "primaderma", "ql", "moko moko", "akar sari", "valenno",
    "hanum beauty care", "halwey skincare", "martharia aesthetic", "extica",
    "geeva men", "esa cosmetic", "mia glansie", "h&h", "farina", "cliskin",
    "elumor", "diri care", "cultusia", "debiuryn", "sada by cathy sharon",
    "snsr perfume", "sr12", "klei & clay", "lysca", "macnae",
    "cahaya naturals", "callista skin treatment", "bali and the spirit",
    "kyria beauty", "lea gloria", "the aesthetics skin", "the skin goods",
})


def normalize_brand_name(raw_brand: str) -> str:
    """Normalizes whitespace and canonical capitalization for Indonesian brand names."""
    cleaned = re.sub(r"\s+", " ", str(raw_brand or "")).strip()
    return BRAND_CANONICAL_MAP.get(cleaned.lower(), cleaned)


def is_indonesian_local_brand(raw_brand: str) -> bool:
    """Returns True strictly when the brand belongs to the verified Indonesian local/UMKM allowlist."""
    canonical = normalize_brand_name(raw_brand)
    return canonical.lower() in INDONESIAN_LOCAL_BRANDS


def is_selected_umkm_brand(raw_brand: str) -> bool:
    """Returns True strictly when the brand is one of the 5 Halal & BPOM focus UMKM brands."""
    canonical = normalize_brand_name(raw_brand)
    return canonical.lower() in _SELECTED_UMKM_LOWER


def filter_csv_to_local_brands(csv_path: str) -> Dict[str, Any]:
    """Filters a review CSV in-place to keep strictly verified Indonesian local/UMKM brands."""
    df = pd.read_csv(csv_path)
    before_rows = len(df)
    before_brands = int(df["merek_umkm"].nunique())

    df["merek_umkm"] = df["merek_umkm"].astype(str).map(normalize_brand_name)
    keep_mask = df["merek_umkm"].map(is_indonesian_local_brand)
    removed_brands: List[str] = sorted(df.loc[~keep_mask, "merek_umkm"].dropna().unique().tolist())

    filtered = df[keep_mask].reset_index(drop=True)
    tmp_path = csv_path + ".tmp"
    filtered.to_csv(tmp_path, index=False, encoding="utf-8-sig")
    os.replace(tmp_path, csv_path)

    return {
        "path": csv_path,
        "before_rows": before_rows,
        "after_rows": len(filtered),
        "removed_rows": before_rows - len(filtered),
        "before_brands": before_brands,
        "after_brands": int(filtered["merek_umkm"].nunique()),
        "removed_brands_count": len(removed_brands),
    }


if __name__ == "__main__":
    for target in (RAW_CSV_PATH, CATALOG_CSV_PATH):
        if os.path.exists(target):
            print(filter_csv_to_local_brands(target))
