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
