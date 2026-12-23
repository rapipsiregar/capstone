"""TDD tests: one product stays one product when its name is only typed in a different letter case."""

import pandas as pd

from backend import config
from backend.services.dataset_builder import load_unique_reviews, unify_product_names

NAMES = ["merek_umkm", "nama_produk"]


def test_names_that_differ_only_in_case_or_spacing_become_one():
    df = pd.DataFrame({"merek_umkm": ["A", "A", "A", "B", "A"],
                       "nama_produk": ["GREEN JELLY", "GREEN JELLY", "Green  Jelly ", "GREEN JELLY", "Red Jelly"]})
    out = unify_product_names(df)
    assert out["nama_produk"].tolist() == ["Green Jelly"] * 3 + ["GREEN JELLY", "Red Jelly"]
    assert df["nama_produk"][0] == "GREEN JELLY", "the given rows must stay as they are"


def test_a_known_typo_joins_the_correct_name():
    df = pd.DataFrame({"merek_umkm": ["A"] * 4, "nama_produk": ["Red Treament", "Red Treament", "RED TREAMENT", "Red Treatment"]})
    assert set(unify_product_names(df)["nama_produk"]) == {"Red Treatment"}


def test_catalog_has_no_twin_names_and_keeps_every_review():
    raw = pd.read_csv(config.RAW_CSV_PATH, usecols=NAMES + ["teks_ulasan_mentah"])
    catalog = pd.read_csv(config.CATALOG_CSV_PATH, usecols=NAMES + ["teks_ulasan_mentah"])
    pairs = catalog[NAMES].drop_duplicates()
    assert not pairs.assign(nama_produk=pairs["nama_produk"].str.lower()).duplicated().any()
    for name, spellings in (("Glowing Green Jelly Treatment", ["glowing green jelly treatment"]),
                            ("Glowing Red Jelly Treatment", ["glowing red jelly treatment", "glowing red jelly treament"])):
        assert (catalog["nama_produk"] == name).sum() == raw["nama_produk"].str.lower().isin(spellings).sum() > 0
        assert set(catalog.loc[catalog["nama_produk"].str.lower().isin(spellings), "nama_produk"]) == {name}
    assert len(catalog) == len(raw)


def test_a_rebuild_gives_the_same_names_as_the_catalog():
    rebuilt = load_unique_reviews(config.RAW_CSV_PATH)[NAMES].drop_duplicates()
    catalog = pd.read_csv(config.CATALOG_CSV_PATH, usecols=NAMES).drop_duplicates()
    assert set(map(tuple, rebuilt.values)) == set(map(tuple, catalog.values))
