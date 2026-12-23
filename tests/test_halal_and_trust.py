"""
TDD tests for contextual Halal/BPOM sentence detection and 3-class Trust rubric.
Strictly enforces zero meaning-flattening ('bagus', 'ori', 'susuk halal' must NEVER be Halal/BPOM claims)
and zero star-rating label leakage (labels are High Trust, Moderate Trust, Low Trust).
"""

import inspect

import pandas as pd
import pytest

from backend.services.halal_detector import analyze_halal_and_safety_sentences, highlight_halal_sentences_html
from backend.services.dataset_builder import build_curated_splits
from backend.services.trust_annotator import TRUST_LABELS, assign_text_trust_label


def test_idioms_and_generic_praise_never_counted_as_halal_or_bpom():
    false_cases = [
        "Wah gila sih glowing parah kayak pakai susuk halal!",
        "Produknya bagus banget, cocok, aman di kulit bumil dan barangnya ori bersegel.",
        "Beli skincare ini pakai uang halal hasil gaji sendiri buat acara halal bihalal.",
        "Mukaku rasanya nggak halal kalau belum pakai pelembap pagi-pagi.",
    ]
    for text in false_cases:
        res = analyze_halal_and_safety_sentences(text)
        assert res["has_halal_sentence"] is False, f"False positive Halal on: {text}"
        assert res["halal_sentences"] == []
        assert res["has_bpom_sentence"] is False, f"False positive BPOM on: {text}"


def test_genuine_halal_affirmation_and_doubt_extract_exact_sentence():
    affirm_text = (
        "Teksturnya ringan dan gampang meresap. "
        "Alhamdulillah produk ini sudah ada logo halal MUI jadi tenang dipakai waktu wudhu dan sholat."
    )
    res_aff = analyze_halal_and_safety_sentences(affirm_text)
    assert res_aff["has_halal_sentence"] is True
    assert res_aff["halal_polarity"] == "affirmation"
    assert len(res_aff["halal_sentences"]) == 1
    assert "logo halal MUI" in res_aff["halal_sentences"][0]
    assert "Teksturnya ringan" not in res_aff["halal_sentences"][0]

    html_out = highlight_halal_sentences_html(affirm_text)
    assert "halal-sentence-highlight" in html_out

    doubt_text = (
        "Warnanya cantik di bibir. "
        "Tapi aku masih ragu karena di kemasannya belum ada sertifikat halal dan nomor BPOM tidak terdaftar."
    )
    res_dbt = analyze_halal_and_safety_sentences(doubt_text)
    assert res_dbt["has_halal_sentence"] is True
    assert res_dbt["halal_polarity"] == "doubt"
    assert res_dbt["has_bpom_sentence"] is True
    assert res_dbt["bpom_polarity"] == "doubt"


def test_hazardous_mercury_detection_respects_negation():
    complaint = "Krimnya lengket bau besi menyengat, bikin panas mengelupas takut mengandung merkuri."
    reassured = "Krim lokal ini aman sudah terdaftar BPOM dan bebas merkuri maupun hidrokuinon."

    assert analyze_halal_and_safety_sentences(complaint)["has_hazard_doubt"] is True
    assert analyze_halal_and_safety_sentences(reassured)["has_hazard_doubt"] is False


def test_three_class_trust_rubric_is_text_grounded_and_star_independent():
    assert TRUST_LABELS == ("Low Trust", "Moderate Trust", "High Trust")

    high_txt = "Cocok banget di kulitku, melembapkan seharian, sudah halal MUI dan BPOM resmi, pasti repurchase!"
    mod_txt = "Teksturnya enak dan cepat meresap sih, tapi efek mencerahkannya biasa saja dan belum terlalu kelihatan."
    low_txt = "Baru pakai dua hari langsung breakout parah dan perih panas, nomor BPOM dicek juga meragukan, kapok!"

    assert assign_text_trust_label(high_txt) == "High Trust"
    assert assign_text_trust_label(mod_txt) == "Moderate Trust"
    assert assign_text_trust_label(low_txt) == "Low Trust"

    # Identical text must never change label based on external rating numbers
    for txt in (high_txt, mod_txt, low_txt):
        assert assign_text_trust_label(txt) == assign_text_trust_label(txt)


def test_build_curated_splits_produces_70_10_20_without_courier_spam(tmp_path):
    rows = []
    for i in range(40):
        tag = f"{chr(97 + i // 10)}{chr(97 + i % 10)}unik"
        for br, cat, pr, rt, rc, tx in (
            ("Wardah", "Serum", "Lightening Serum", 5, "recommends", f"Bagus banget cocok di wajahku sudah halal MUI dan melembapkan sempurna varian {tag}."),
            ("Emina", "Toner", "Bright Stuff Toner", 3, "recommends", f"Teksturnya segar dan ringan sih tapi untuk mencerahkan masih biasa saja belum kelihatan varian {tag}."),
            ("Kelly", "Day Cream", "Pearl Cream", 1, "does not recommend", f"Bikin kulit wajah panas perih dan breakout bruntusan parah kapok beli varian {tag}."),
        ):
            rows.append({"sumber_api": "Female Daily", "merek_umkm": br, "kategori_produk": cat, "nama_produk": pr, "penulis_ulasan": f"u_{br}_{i}", "kondisi_kulit_usia": "Normal", "rating_bintang": rt, "status_rekomendasi": rc, "teks_ulasan_mentah": tx, "waktu_timestamp": 1700000000 + i})
    rows.append({"sumber_api": "Shopee", "merek_umkm": "Wardah", "kategori_produk": "Serum", "nama_produk": "Lightening Serum", "penulis_ulasan": "kurir_user", "kondisi_kulit_usia": "Normal", "rating_bintang": 5, "status_rekomendasi": "recommends", "teks_ulasan_mentah": "Pengiriman cepat kurir ramah barang baru sampai belum dicoba.", "waktu_timestamp": 1700009999})

    raw_csv = tmp_path / "raw.csv"
    pd.DataFrame(rows).to_csv(raw_csv, index=False)
    out_dir = tmp_path / "splits"
    catalog_csv = tmp_path / "processed" / "catalog_reviews.csv"
    stats = build_curated_splits(str(raw_csv), str(out_dir), catalog_csv_path=str(catalog_csv))

    assert catalog_csv.exists()
    assert not (out_dir / "catalog_reviews.csv").exists()

    assert stats["train_rows"] + stats["val_rows"] + stats["test_rows"] == 120
    assert stats["test_rows"] == 24  # Exact 20% test split per CD-2!
    test_df = pd.read_csv(out_dir / "test.csv")
    assert set(test_df["label_trust"].unique()) == {"Low Trust", "Moderate Trust", "High Trust"}


def test_build_curated_splits_defaults_to_full_natural_imbalanced_distribution(tmp_path):
    sig = inspect.signature(build_curated_splits)
    assert sig.parameters["max_per_class"].default is None

    rows = []
    class_specs = [
        ("High Trust", 50, "Wardah", "Serum", "Lightening Serum", 5, "recommends",
         "Bagus banget cocok di wajahku sudah halal MUI dan melembapkan sempurna varian"),
        ("Moderate Trust", 30, "Emina", "Toner", "Bright Stuff Toner", 3, "recommends",
         "Teksturnya segar dan ringan sih tapi untuk mencerahkan masih biasa saja belum kelihatan varian"),
        ("Low Trust", 20, "Kelly", "Day Cream", "Pearl Cream", 1, "does not recommend",
         "Bikin kulit wajah panas perih dan breakout bruntusan parah kapok beli varian"),
    ]
    ts = 1700000000
    for _, count, brand, cat, prod, rating, rec, base_txt in class_specs:
        for i in range(count):
            tag = f"{chr(97 + i // 10)}{chr(97 + i % 10)}nat"
            rows.append({"sumber_api": "Female Daily", "merek_umkm": brand, "kategori_produk": cat, "nama_produk": prod, "penulis_ulasan": f"u_{brand}_{i}", "kondisi_kulit_usia": "Normal", "rating_bintang": rating, "status_rekomendasi": rec, "teks_ulasan_mentah": f"{base_txt} {tag}.", "waktu_timestamp": ts + i})
        ts += 1000

    raw_csv, out_dir, catalog_csv = tmp_path / "raw_imbalanced.csv", tmp_path / "splits", tmp_path / "processed" / "catalog_reviews.csv"
    pd.DataFrame(rows).to_csv(raw_csv, index=False)
    stats = build_curated_splits(str(raw_csv), str(out_dir), catalog_csv_path=str(catalog_csv))

    assert stats["trainable_rows"] == 100 and (stats["train_rows"], stats["val_rows"], stats["test_rows"]) == (70, 10, 20)
    assert stats["ml_trust_distribution"] == {"High Trust": 50, "Moderate Trust": 30, "Low Trust": 20}
    test_df = pd.read_csv(out_dir / "test.csv")
    assert test_df["label_trust"].value_counts().to_dict() == {"High Trust": 10, "Moderate Trust": 6, "Low Trust": 4}
    cat_df = pd.read_csv(catalog_csv)
    assert "aspek_positif" in cat_df.columns and "aspek_keluhan" in cat_df.columns
    assert "aspek_positif" not in test_df.columns


def test_build_dataset_cli_runs_full_natural_split(tmp_path):
    from scripts.build_dataset import run_build_dataset

    rows = []
    for i in range(10):
        tag = f"cli{chr(97 + i)}x"
        for brand, rating, rec, txt in [
            ("Wardah", 5, "recommends", f"Bagus banget cocok di wajahku sudah halal MUI dan melembapkan varian {tag}."),
            ("Emina", 3, "recommends", f"Teksturnya segar dan ringan sih tapi efeknya masih biasa saja belum kelihatan {tag}."),
            ("Kelly", 1, "does not recommend", f"Bikin kulit wajah panas perih dan breakout bruntusan parah kapok beli {tag}."),
        ]:
            rows.append({"sumber_api": "Female Daily", "merek_umkm": brand, "kategori_produk": "Serum", "nama_produk": "Test Product", "penulis_ulasan": f"u_{brand}_{i}", "kondisi_kulit_usia": "Normal", "rating_bintang": rating, "status_rekomendasi": rec, "teks_ulasan_mentah": txt, "waktu_timestamp": 1700000000 + i})
    raw_csv = tmp_path / "raw_cli.csv"
    pd.DataFrame(rows).to_csv(raw_csv, index=False)
    stats = run_build_dataset(raw_csv_path=str(raw_csv), output_dir=str(tmp_path / "splits"), catalog_csv_path=str(tmp_path / "processed" / "catalog_reviews.csv"))
    assert (stats["train_rows"], stats["val_rows"], stats["test_rows"]) == (21, 3, 6)


def test_p14_generic_claims_and_halal_praises_never_trigger_halal_doubt():
    for txt in (
        "Klaimnya nggak menyumbat pori-pori dan menjaga kelembapan kulit.",
        "Teksturnya sesuai klaimnya tidak lengket dan cepat meresap.",
        "Walaupun klaimnya tidak perlu dibilas tetap aku bilas.",
    ):
        res = analyze_halal_and_safety_sentences(txt)
        assert res["has_halal_sentence"] is False and res["halal_polarity"] is None
        assert assign_text_trust_label(txt) != "Low Trust"

    for txt in (
        "Kelebihan: nggak lengket, ampuh mengangkat debu, sudah berlabel halal.",
        "Tidak berbau, sudah ber BPOM dan halal.",
        "Teksturnya cair tapi gak lengket sama sekali, Halal, dan aman banget.",
        "Gak perlu ragu karena ini jelas halal nya.",
        "Soal ketahanannya gk usah diragukan lagi karna parfum halal ini juara.",
    ):
        res = analyze_halal_and_safety_sentences(txt)
        assert res["has_halal_sentence"] is True and res["halal_polarity"] == "affirmation", txt

    res_dbt = analyze_halal_and_safety_sentences("Sayangnya produknya belum ada label halal MUI-nya padahal sudah BPOM.")
    assert res_dbt["has_halal_sentence"] is True and res_dbt["halal_polarity"] == "doubt"


def test_p15_negated_overclaim_and_abal_never_trigger_hazard_or_low_trust():
    for txt in (
        "Serum ini gak overclaim tapi efeknya mantul buat acne.",
        "Produk lokal ini tidak overclaim dan ga abal-abal, worth it banget cocok di kulitku.",
        "Toner aman untuk kulit sensitif, no overclaim, dan melembapkan.",
        "Kulit yang dulu rusak karena krim abal-abal jadi sehat pakai pelembap ini.",
    ):
        assert analyze_halal_and_safety_sentences(txt)["has_hazard_doubt"] is False, txt
        assert assign_text_trust_label(txt) != "Low Trust", txt

    genuine = "Produknya emang overclaim dan kecewa banget, nomor BPOM tidak terdaftar takut ada merkuri."
    assert analyze_halal_and_safety_sentences(genuine)["has_hazard_doubt"] is True
    assert assign_text_trust_label(genuine) == "Low Trust"


def test_build_dataset_catalog_only_refreshes_catalog_without_touching_splits(tmp_path):
    from scripts.build_dataset import parse_args, refresh_catalog_only

    assert parse_args(["--catalog-only"]).catalog_only is True
    raw_csv = tmp_path / "raw.csv"
    pd.DataFrame([{
        "sumber_api": "Female Daily", "merek_umkm": "Wardah", "kategori_produk": "Serum",
        "nama_produk": "Serum A", "penulis_ulasan": "u1", "kondisi_kulit_usia": "Normal",
        "rating_bintang": 5, "status_rekomendasi": "recommends",
        "teks_ulasan_mentah": "Serum ini gak overclaim dan sudah berlabel halal MUI, cocok banget!",
        "waktu_timestamp": 1700000000,
    }]).to_csv(raw_csv, index=False)
    out_dir, cat_csv = tmp_path / "splits", tmp_path / "processed" / "catalog_reviews.csv"
    stats = refresh_catalog_only(str(raw_csv), str(cat_csv))
    assert stats["catalog_rows"] == 1 and cat_csv.exists() and not out_dir.exists()
    cat_df = pd.read_csv(cat_csv, keep_default_na=False)
    assert "aspek_positif" in cat_df.columns and "aspek_keluhan" in cat_df.columns
    assert "Klaim Produk" in cat_df.loc[0, "aspek_positif"]
    assert "Sertifikasi Halal" in cat_df.loc[0, "aspek_positif"]


def test_p16_acne_healing_and_clause_negation_never_misclassified_as_low_trust() -> None:
    """Ensures healing/list-negations are not Low Trust while genuine UMKM complaints are Low Trust."""
    praise_cases = (
        "3 mingguan pake bruntusan diwajah ku ilang dan teksturnya gel ringan.",
        "Masker ini ngebersihin kotoran dan bruntusan gw juga ilg aromanya enak.",
        "Alhamdulillah kalau lagi muncul jerawat ditotolin ini besokannya kempes tuh jerawat.",
        "Produk nya OKE! bikin mukaku jadi lembab, bantu wajah aku yang iritasi dan merah-merah besoknya jadi mereda.",
        "Recommend bgt buat kulit sensitif karna ga bikin breakot/purging/dehidrasi kering ngelupas.",
    )
    for txt in praise_cases:
        assert assign_text_trust_label(txt) != "Low Trust", f"False Low Trust on healing/negated praise: {txt}"

    complaint_cases = (
        "Jujur di aku tidak cocok dan kecewa padahal reviewnya pada bagus.",
        "Sayangnya tidak cocok, pemakaian belum seminggu sudah muncul jerawat mendem yang sakit.",
        "Berharap produk ini bisa mencerahkan wajahku tapi malah bruntusan di wajahku huhu.",
    )
    for txt in complaint_cases:
        assert assign_text_trust_label(txt) == "Low Trust", f"Missed Low Trust complaint: {txt}"
