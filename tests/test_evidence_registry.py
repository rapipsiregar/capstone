"""TDD tests: the Halal, BPOM, and business-scale registry names its sources and claims nothing extra (Task 5.1)."""

import pathlib
import re

import pandas as pd
import pytest

from backend import config

ROOT = pathlib.Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "docs" / "registri-halal-umkm.md"
CLAIM = re.compile(r"(?:ber)?sertifikat Halal & BPOM", re.I)


def _section(number: int) -> str:
    """Returns one numbered section of the registry."""
    return re.split(r"^## \d\. ", REGISTRY.read_text(encoding="utf-8"), flags=re.M)[number]


def test_every_catalog_brand_has_evidence_or_an_honest_gap_in_each_section():
    brands = pd.read_csv(config.CATALOG_CSV_PATH, usecols=["merek_umkm"])["merek_umkm"].unique()
    for number in (1, 2, 3):
        rows = [line for line in _section(number).splitlines() if line.startswith("|")]
        for brand in brands:
            own = [row for row in rows if row.startswith(f"| {brand} |")]
            assert own, (number, brand)
            assert all(re.search(r"\bID\d{17}\b|\bNA\d{11}\b|belum ditemukan", row) for row in own), (number, brand)


def test_sources_are_official_and_dated():
    text = REGISTRY.read_text(encoding="utf-8")
    assert "23 Desember 2026" in text
    assert len(re.findall(r"https://bpjph\.halal\.go\.id/cari/sertifikat\?produk=", text)) == 5
    assert "https://cekbpom.pom.go.id/produk-kosmetika" in _section(2) and "productlist.id" not in text


@pytest.mark.parametrize("name", ["README.md", "AGENTS.md", "docs/feature-list.md", "docs/DESIGN.md", ".agents/skills/halal-cosmetics-capstone/SKILL.md", "frontend/index.html", "frontend/app.js"])
def test_no_document_claims_that_all_brands_are_certified(name):
    assert not CLAIM.search((ROOT / name).read_text(encoding="utf-8")), name


def test_every_catalog_product_has_one_evidence_row():
    """The per-product list covers the whole catalog, and a status never appears without its number."""
    columns = ["merek_umkm", "nama_produk"]
    catalog = pd.read_csv(config.CATALOG_CSV_PATH, usecols=columns).drop_duplicates()
    rows = pd.read_csv(ROOT / "docs" / "registri-produk.csv", dtype=str, keep_default_na=False)
    assert not rows.duplicated(columns).any()
    assert set(map(tuple, catalog[columns].values)) <= set(map(tuple, rows[columns].values))
    for status, number, pattern in (("status_halal", "nomor_halal", r"ID\d{17}"), ("status_bpom", "nomor_bpom", r"NA\d{11}")):
        assert set(rows[status]) <= {"nama sama", "nama mirip, perlu dicek", "belum ditemukan"}
        missing = rows[status] == "belum ditemukan"
        assert (rows.loc[missing, number] == "").all() and rows.loc[~missing, number].str.fullmatch(pattern).all()


def test_registry_counts_match_the_product_list():
    rows = pd.read_csv(ROOT / "docs" / "registri-produk.csv", dtype=str, keep_default_na=False)
    for brand, own in rows.groupby("merek_umkm"):
        counts = [int((own[c] == s).sum()) for c in ("status_halal", "status_bpom") for s in ("nama sama", "nama mirip, perlu dicek", "belum ditemukan")]
        assert f"| {brand} | {len(own)} | " + " | ".join(map(str, counts)) + " |" in _section(4)
