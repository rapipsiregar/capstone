"""
Product & Brand-Level UMKM Communication & Halal Branding Advisor.
Synthesizes actionable branding and risk-mitigation advice for Halal Cosmetic MSMEs
from 3-class Trust distributions, dominant Tabel 3.1 aspects, and genuine Halal sentences (<= 256 LOC).
"""

from typing import Any, Dict, List, Optional
import pandas as pd

from backend.services.aspect_summary import summarize_product_dimensions
from backend.services.trust_summary import summarize_trust


def _fmt_int(n: int) -> str:
    """Formats integers using Indonesian thousands dot separator (e.g. 19.485)."""
    return f"{int(n):,}".replace(",", ".")


def _fmt_pct(val: float) -> str:
    """Formats percentages using Indonesian decimal comma (e.g. 82,2)."""
    return f"{float(val):.1f}".replace(".", ",")


def _format_top_aspects(dims: List[Dict[str, Any]], count_key: str, top_k: int = 2) -> str:
    """Formats the top appreciated or complaint Tabel 3.1 communication aspects with counts."""
    flat = [a for d in dims for a in d.get("aspects", []) if int(a.get(count_key, 0)) > 0]
    flat.sort(key=lambda a: -int(a[count_key]))
    picked = [f"{a['name']} ({_fmt_int(int(a[count_key]))} ulasan)" for a in flat[:top_k]]
    if not picked:
        return ""
    return picked[0] if len(picked) == 1 else f"{picked[0]} dan {picked[1]}"


def generate_product_umkm_advice(
    df_subset: pd.DataFrame,
    shap_drivers: Dict[str, List[Dict[str, Any]]],
    dimension_summary: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Produces data-driven UMKM communication recommendations in plain Indonesian business language."""
    total = len(df_subset)
    if total == 0:
        return {
            "summary": "Belum ada ulasan konsumen yang dianalisis untuk produk ini.",
            "halal_branding_advice": "Tambahkan ulasan konsumen untuk memetakan persepsi kehalalan produk.",
            "low_trust_mitigation": "Belum ada data keluhan pembeli pada produk ini.",
            "high_trust_branding": "Belum ada data kekuatan utama pada produk ini.",
        }

    n_brands = int(df_subset["merek_umkm"].nunique()) if "merek_umkm" in df_subset.columns else 0
    n_prods = int(df_subset["nama_produk"].nunique()) if "nama_produk" in df_subset.columns else 0
    n_cats = int(df_subset["kategori_produk"].nunique()) if "kategori_produk" in df_subset.columns else 0
    if n_brands == 1:
        brand = str(df_subset["merek_umkm"].iloc[0])
        prod = str(df_subset["nama_produk"].iloc[0]) if n_prods == 1 else f"katalog {brand}"
    elif n_brands > 1:
        brand = "UMKM kosmetik lokal"
        if n_cats == 1:
            cat_name = str(df_subset["kategori_produk"].iloc[0])
            prod = f"seluruh katalog kategori {cat_name} ({_fmt_int(n_brands)} brand lokal)"
        else:
            prod = f"seluruh katalog kosmetik lokal ({_fmt_int(n_brands)} brand)"
    else:
        brand, prod = "UMKM kosmetik lokal", "seluruh katalog kosmetik lokal"

    trust = summarize_trust(df_subset)
    hi_cnt, mod_cnt, lo_cnt = (trust["trust_counts"][k] for k in ("High Trust", "Moderate Trust", "Low Trust"))
    hi_pct, mod_pct, lo_pct = (trust[k] or 0.0 for k in ("high_trust_pct", "moderate_trust_pct", "low_trust_pct"))

    halal_rows = df_subset[df_subset["ada_kalimat_halal"].fillna(False).astype(bool)] if "ada_kalimat_halal" in df_subset.columns else pd.DataFrame()
    halal_aff = int((halal_rows["polaritas_halal"] == "affirmation").sum()) if not halal_rows.empty and "polaritas_halal" in halal_rows.columns else 0
    halal_dbt = int((halal_rows["polaritas_halal"] == "doubt").sum()) if not halal_rows.empty and "polaritas_halal" in halal_rows.columns else 0
    bpom_cnt = int(df_subset["ada_kalimat_bpom"].fillna(False).astype(bool).sum()) if "ada_kalimat_bpom" in df_subset.columns else 0
    hazard_cnt = int(df_subset["isu_keamanan"].fillna(False).astype(bool).sum()) if "isu_keamanan" in df_subset.columns else 0

    dims = dimension_summary if dimension_summary is not None else summarize_product_dimensions(df_subset)
    top_hi_aspects = _format_top_aspects(dims, "high_trust_count")
    top_lo_aspects = _format_top_aspects(dims, "concern_count")

    hi_words = [d["word"] for d in (shap_drivers.get("high_drivers") or [])[:4]]
    lo_words = [d["word"] for d in (shap_drivers.get("low_triggers") or [])[:4]]

    summary = (
        f"Dari {_fmt_int(total)} ulasan konsumen pada {prod}, tingkat kepercayaan publik terdiri atas "
        f"{_fmt_pct(hi_pct)}% High Trust ({_fmt_int(hi_cnt)}), {_fmt_pct(mod_pct)}% Moderate Trust ({_fmt_int(mod_cnt)}), "
        f"dan {_fmt_pct(lo_pct)}% Low Trust ({_fmt_int(lo_cnt)})."
    )

    if halal_dbt > 0:
        halal_advice = (
            f"Terdeteksi {_fmt_int(halal_dbt)} ulasan yang mempertanyakan kejelasan status Halal pada {prod} "
            f"(di samping {_fmt_int(halal_aff)} ulasan positif Halal). Prioritaskan pencantuman logo resmi Halal BPJPH/MUI "
            f"beserta nomor sertifikat secara jelas pada foto kemasan toko dan deskripsi produk."
        )
    elif halal_aff > 0:
        halal_advice = (
            f"Terdapat {_fmt_int(halal_aff)} ulasan konsumen yang mengapresiasi kehalalan atau kenyamanan ibadah "
            f"pada {prod} (serta {_fmt_int(bpom_cnt)} ulasan menyebut BPOM). Angkat kutipan testimoni kehalalan dan keamanan ini "
            f"sebagai bukti nyata dalam materi komunikasi publik {brand}."
        )
    else:
        halal_advice = (
            f"Konsumen pada {prod} belum banyak menuliskan aspek kehalalan secara langsung di kolom ulasan "
            f"(baru {_fmt_int(bpom_cnt)} ulasan menyebut BPOM). Perkuat informasi status Halal BPJPH/MUI, keamanan komposisi, "
            f"dan kenyamanan ibadah pada kemasan serta deskripsi toko agar nilai kosmetik halal lebih dikenal pembeli."
        )

    if not trust["analyzed_reviews"]:
        summary = low_advice = high_advice = f"Tingkat kepercayaan dari {_fmt_int(total)} ulasan pada {prod} belum dianalisis sistem."
        return {"summary": summary, "halal_branding_advice": halal_advice, "low_trust_mitigation": low_advice, "high_trust_branding": high_advice}

    if lo_cnt > 0:
        asp_note = f", dengan catatan keluhan lintas ulasan terbanyak pada aspek {top_lo_aspects}" if top_lo_aspects else ""
        trigger_txt = f" serta keluhan terkait '{', '.join(lo_words)}'" if lo_words else " terkait ketidakcocokan pemakaian"
        hazard_note = (
            f" Perhatian khusus: terdapat {_fmt_int(hazard_cnt)} ulasan yang menyinggung kekhawatiran keamanan bahan atau keaslian; "
            f"cantumkan nomor notifikasi BPOM aktif dan panduan cek keaslian produk."
            if hazard_cnt > 0 else ""
        )
        low_advice = (
            f"Sebanyak {_fmt_int(lo_cnt)} ulasan ({_fmt_pct(lo_pct)}%) masuk kategori Low Trust{asp_note}{trigger_txt}. "
            f"Perjelas panduan kecocokan jenis kulit, anjuran tes tempel (patch test), "
            f"serta pastikan klaim produk selaras dengan hasil nyata.{hazard_note}"
        )
    elif top_lo_aspects:
        low_advice = (
            f"Tidak ditemukan ulasan Low Trust pada {prod}, namun terdapat catatan perbaikan ringan pembeli pada aspek {top_lo_aspects}. "
            f"Pertahankan mutu formula, kualitas kemasan, dan kejelasan informasi komposisi untuk menjaga kepuasan pembeli."
        )
    else:
        low_advice = (
            f"Tidak ditemukan ulasan Low Trust pada {prod}. Pertahankan konsistensi mutu formula, kualitas kemasan, "
            f"dan kejelasan informasi komposisi untuk menjaga reputasi bebas keluhan kritis."
        )

    if hi_cnt > 0:
        asp_hi_note = f", dengan apresiasi lintas ulasan tertinggi pada aspek {top_hi_aspects}" if top_hi_aspects else ""
        driver_txt = f" melalui keunggulan seperti '{', '.join(hi_words)}'" if hi_words else " melalui pengalaman pemakaian positif"
        high_advice = (
            f"Sebanyak {_fmt_int(hi_cnt)} ulasan ({_fmt_pct(hi_pct)}%) menunjukkan High Trust{asp_hi_note}{driver_txt}. "
            f"Gunakan keunggulan yang paling dirasakan konsumen ini sebagai pesan utama komunikasi produk {brand}."
        )
    else:
        high_advice = "Bangun kepercayaan awal dengan mengumpulkan testimoni pemakaian nyata dan kejelasan informasi komposisi produk."

    return {
        "summary": summary,
        "halal_branding_advice": halal_advice,
        "low_trust_mitigation": low_advice,
        "high_trust_branding": high_advice,
    }
