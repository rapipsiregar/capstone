"""
TDD test suite for Contextual Clause-Level 7 Communication Aspects & 3 Trust Dimensions
(Tabel 3.1 CD-3) without multi-task IndoBERT retraining (<= 256 LOC).
"""

import pathlib
import pandas as pd
import pytest

from backend.services.communication_aspects import (
    ALL_COMMUNICATION_ASPECTS,
    ASPECT_TO_DIMENSION,
    extract_review_communication_aspects,
    split_contrast_clauses,
)
from backend.services.aspect_lexicon import DIMENSION_SPECS
from backend.services.aspect_summary import build_review_aspect_tags, summarize_product_dimensions
from backend.services.halal_detector import analyze_halal_and_safety_sentences


def test_tabel_3_1_canonical_mapping_covers_three_dimensions_and_seven_aspects() -> None:
    """Verifies official Tabel 3.1 CD-3 mapping of 7 communication aspects into 3 trust dimensions."""
    assert len(DIMENSION_SPECS) == 3
    dim_map = {d["name"]: tuple(d["aspects"]) for d in DIMENSION_SPECS}
    assert dim_map == {
        "Kualitas dan keamanan produk": ("Kualitas", "Keamanan", "BPOM"),
        "Integritas klaim kehalalan": ("Kehalalan", "Sertifikasi Halal", "Klaim Produk"),
        "Transparansi dan responsivitas": ("Transparansi Informasi",),
    }
    assert ALL_COMMUNICATION_ASPECTS == (
        "Kualitas",
        "Keamanan",
        "BPOM",
        "Kehalalan",
        "Sertifikasi Halal",
        "Klaim Produk",
        "Transparansi Informasi",
    )
    assert "Pelayanan" not in ASPECT_TO_DIMENSION
    assert ASPECT_TO_DIMENSION["Kualitas"] == "Kualitas dan keamanan produk"
    assert ASPECT_TO_DIMENSION["Sertifikasi Halal"] == "Integritas klaim kehalalan"
    assert ASPECT_TO_DIMENSION["Transparansi Informasi"] == "Transparansi dan responsivitas"


def test_split_contrast_clauses_separates_sentences_and_contrast_conjunctions() -> None:
    """Verifies sentences and Indonesian contrast conjunctions split cleanly into separate clauses."""
    raw = (
        "Teksturnya halus dan cepat meresap, tapi kurang tahan lama di wajah berminyak. "
        "Packagingnya cantik namun sayangnya aplikator agak keras; walaupun begitu warnanya pigmented."
    )
    clauses = split_contrast_clauses(raw)
    assert len(clauses) == 5
    assert "teksturnya halus" in clauses[0].lower()
    assert "kurang tahan lama" in clauses[1].lower()
    assert "packagingnya cantik" in clauses[2].lower()
    assert "aplikator agak keras" in clauses[3].lower()
    assert "warnanya pigmented" in clauses[4].lower()


def test_entity_disambiguation_prevents_meaning_flattening_across_aspects() -> None:
    """Verifies 'packing aman', 'mengempeskan jerawat', idioms, and generic 'ori' never leak."""
    res_pack = extract_review_communication_aspects(
        "Pengiriman super cepat dan packing aman banget pakai bubble wrap tebal sampai rumah."
    )
    assert res_pack["aspects_detected"] == []  # layanan/pengiriman di luar 7 aspek Tabel 3.1

    res_acne = extract_review_communication_aspects(
        "Totol jerawat ini ampuh banget mengempeskan jerawat dalam dua malam dan memudarkan bekasnya."
    )
    assert "Kualitas" in res_acne["aspects_detected"]
    assert "Keamanan" not in res_acne["aspects_detected"]

    res_idiom = extract_review_communication_aspects(
        "Glowing parah kayak pakai susuk halal, harganya juga masih harga halal pakai uang halal."
    )
    assert "Kualitas" in res_idiom["aspects_detected"]
    assert "Kehalalan" not in res_idiom["aspects_detected"]
    assert "Sertifikasi Halal" not in res_idiom["aspects_detected"]

    res_ori = extract_review_communication_aspects(
        "Beli di official store barangnya ori bersegel dan kualitas bedaknya bagus."
    )
    assert "BPOM" not in res_ori["aspects_detected"]
    assert "Kualitas" in res_ori["aspects_detected"]


def test_each_of_the_seven_aspects_is_accurately_recognized_from_authentic_cues() -> None:
    """Verifies every one of the 7 Tabel 3.1 aspects is detected on its genuine domain cues."""
    samples = [
        ("Teksturnya lembut, ringan, dan melembapkan kulit wajah seharian.", "Kualitas"),
        ("Formulanya aman untuk kulit sensitif serta bebas merkuri dan paraben.", "Keamanan"),
        ("Produk ini sudah terdaftar resmi di BPOM dengan nomor POM NA.", "BPOM"),
        ("Kosmetik ini halal dan wudhu friendly sehingga nyaman dipakai sholat.", "Kehalalan"),
        ("Di kemasannya sudah tercantum logo halal MUI dan sertifikat halal BPJPH.", "Sertifikasi Halal"),
        ("Efek mencerahkannya benar-benar terbukti sesuai klaim produk.", "Klaim Produk"),
        ("Daftar komposisi ingredients dan tanggal expired tertulis jelas di kemasan.", "Transparansi Informasi"),
    ]
    for text, expected_aspect in samples:
        res = extract_review_communication_aspects(text)
        assert expected_aspect in res["aspects_detected"], f"Expected {expected_aspect} in {res} for: {text}"


def test_clause_polarity_handles_negations_for_safety_claims_and_quality() -> None:
    """Verifies negation-aware polarity ('high_trust' vs 'concern') per aspect."""
    r1 = extract_review_communication_aspects("Formulanya gentle dan nggak bikin bruntusan di wajahku.")
    assert "Keamanan" in r1["aspects_high"]
    assert "Keamanan" not in r1["aspects_concern"]

    r2 = extract_review_communication_aspects("Serum lokal ini jujur tidak overclaim dan hasilnya sesuai klaim.")
    assert "Klaim Produk" in r2["aspects_high"]
    assert "Klaim Produk" not in r2["aspects_concern"]

    r3 = extract_review_communication_aspects("Baru dipakai dua hari langsung komedoan dan perih di pipi.")
    assert "Keamanan" in r3["aspects_concern"]
    assert "Keamanan" not in r3["aspects_high"]

    r4 = extract_review_communication_aspects("Sayangnya bedak ini kurang tahan lama dan cepat luntur.")
    assert "Kualitas" in r4["aspects_concern"]
    assert "Kualitas" not in r4["aspects_high"]

    r5 = extract_review_communication_aspects("Nomor BPOM tidak terdaftar dan di kemasan belum ada logo halal MUI.")
    assert "BPOM" in r5["aspects_concern"] and "BPOM" not in r5["aspects_high"]
    assert "Sertifikasi Halal" in r5["aspects_concern"] and "Sertifikasi Halal" not in r5["aspects_high"]

    r6 = extract_review_communication_aspects("Tanggal expired tidak jelas di kemasan dan admin slow respon.")
    assert "Transparansi Informasi" in r6["aspects_concern"] and "Transparansi Informasi" not in r6["aspects_high"]
    assert "Pelayanan" not in r6["aspects_detected"]


def test_mixed_review_and_multi_sentence_praise_deduplicate_per_review() -> None:
    """Verifies mixed reviews record 1 high + 1 concern, while 3 praise sentences still count as 1."""
    mixed = extract_review_communication_aspects("Teksturnya halus tapi kurang tahan lama.")
    assert mixed["aspects_high"] == ["Kualitas"]
    assert mixed["aspects_concern"] == ["Kualitas"]
    assert mixed["dimensions_high"] == ["Kualitas dan keamanan produk"]
    assert mixed["dimensions_concern"] == ["Kualitas dan keamanan produk"]

    multi_praise = extract_review_communication_aspects(
        "Teksturnya ringan banget. Cepat meresap di kulit wajah. "
        "Hasilnya cerah lembap seharian dan nggak bikin iritasi."
    )
    assert multi_praise["aspects_high"].count("Kualitas") == 1
    assert multi_praise["aspects_high"].count("Keamanan") == 1
    assert multi_praise["dimensions_high"] == ["Kualitas dan keamanan produk"]
    assert multi_praise["aspects_concern"] == []
    assert multi_praise["dimensions_concern"] == []


def test_summarize_product_dimensions_on_real_umkm_product_and_zero_dimension_case() -> None:
    """Verifies 3-dimension & 7-aspect aggregation on real UMKM catalog rows and 0-review dimensions."""
    empty_dims = summarize_product_dimensions(pd.DataFrame())
    assert len(empty_dims) == 3
    for dim in empty_dims:
        assert dim["discussed_count"] == 0 and dim["is_empty"] is True
        assert dim["high_trust_count"] == 0 and dim["concern_count"] == 0
        assert dim["high_trust_pct"] == 0.0 and dim["concern_pct"] == 0.0

    partial_df = pd.DataFrame([
        {"teks_ulasan_mentah": "Teksturnya lembut dan aman nggak bikin iritasi di kulit sensitif."},
        {"teks_ulasan_mentah": "Warnanya cantik tapi sayangnya kurang tahan lama."},
    ])
    p_dims = summarize_product_dimensions(partial_df)
    d1, d2, d3 = p_dims[0], p_dims[1], p_dims[2]
    assert d1["name"] == "Kualitas dan keamanan produk"
    assert d1["discussed_count"] == 2
    assert d1["high_trust_count"] == 2 and d1["concern_count"] == 1
    assert d1["high_trust_pct"] == 100.0 and d1["concern_pct"] == 50.0
    assert d2["discussed_count"] == 0 and d2["is_empty"] is True and d2["high_trust_pct"] == 0.0
    assert d3["discussed_count"] == 0 and d3["is_empty"] is True and d3["concern_pct"] == 0.0

    cat_path = pathlib.Path(__file__).resolve().parent.parent / "data/used/processed/catalog_reviews_umkm.csv"
    df_cat = pd.read_csv(cat_path, keep_default_na=False)
    raiku_pp = df_cat[(df_cat["merek_umkm"] == "Raiku Beauty") & (df_cat["nama_produk"] == "Pressed Powder")]
    total_rev = len(raiku_pp)
    assert total_rev > 100
    real_dims = summarize_product_dimensions(raiku_pp)
    assert [d["name"] for d in real_dims] == [
        "Kualitas dan keamanan produk",
        "Integritas klaim kehalalan",
        "Transparansi dan responsivitas",
    ]
    assert [a["name"] for d in real_dims for a in d["aspects"]] == list(ALL_COMMUNICATION_ASPECTS)
    for dim in real_dims:
        assert 0 <= dim["discussed_count"] <= total_rev
        assert 0 <= dim["high_trust_count"] <= dim["discussed_count"] <= total_rev
        assert 0 <= dim["concern_count"] <= dim["discussed_count"] <= total_rev
        assert 0.0 <= dim["high_trust_pct"] <= 100.0 and 0.0 <= dim["concern_pct"] <= 100.0
        for asp in dim["aspects"]:
            assert 0 <= asp["high_trust_count"] <= asp["discussed_count"] <= total_rev
            assert 0 <= asp["concern_count"] <= asp["discussed_count"] <= total_rev


def test_build_review_aspect_tags_aligns_with_halal_bpom_detector_without_duplicates() -> None:
    """Verifies 100% consistency between Halal/BPOM detector and deduplicated review card aspect tags."""
    doubt_txt = "Warnanya cantik tapi aku ragu karena di kemasan belum ada sertifikat halal dan nomor BPOM tidak terdaftar."
    reg_dbt = analyze_halal_and_safety_sentences(doubt_txt)
    tags_dbt = build_review_aspect_tags(doubt_txt, reg=reg_dbt)
    assert len(tags_dbt) == len(set(tags_dbt))
    assert "Meragukan Halal" in tags_dbt
    assert "Kehalalan" not in tags_dbt and "Sertifikasi Halal" not in tags_dbt
    assert "BPOM" in tags_dbt and "Kualitas" in tags_dbt

    aff_txt = "Teksturnya halus tapi kurang tahan lama, untungnya sudah ada logo halal MUI dan terdaftar BPOM."
    reg_aff = analyze_halal_and_safety_sentences(aff_txt)
    tags_aff = build_review_aspect_tags(aff_txt, reg=reg_aff)
    assert len(tags_aff) == len(set(tags_aff))
    assert tags_aff.count("Kualitas") == 1
    assert "Sertifikasi Halal" in tags_aff and "Meragukan Halal" not in tags_aff
    assert "BPOM" in tags_aff

    idiom_txt = "Glowing banget kayak pakai susuk halal dan barangnya ori dari official store."
    reg_idiom = analyze_halal_and_safety_sentences(idiom_txt)
    tags_idiom = build_review_aspect_tags(idiom_txt, reg=reg_idiom)
    assert not (set(tags_idiom) & {"Meragukan Halal", "Kehalalan", "Sertifikasi Halal", "BPOM"})
    assert tags_idiom == ["Kualitas"]

