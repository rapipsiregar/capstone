"""TDD for the joint 70/10/20 split of sentiment, 7 aspects, and trust (Task 1.3)."""

import inspect
import pathlib

import pandas as pd
import pytest

from backend.services import dataset_splits
from backend.services.communication_aspects import ALL_COMMUNICATION_ASPECTS
from backend.services.dataset_splits import exclusion_reason, text_key
from backend.services.sentiment_annotator import SENTIMENT_LABELS
from backend.services.trust_annotator import TRUST_LABELS
from scripts.local_brands import SELECTED_UMKM_BRANDS

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPLITS = ROOT / "data" / "used" / "splits"


@pytest.fixture(scope="module")
def frames() -> dict:
    """Loads the active splits, the archive-only aspect training file, and the catalog."""
    names = ("train", "val", "test", "aspect_extra_train")
    out = {n: pd.read_csv(SPLITS / f"{n}.csv", keep_default_na=False) for n in names}
    out["catalog"] = pd.read_csv(ROOT / "data/used/processed/catalog_reviews_umkm.csv", keep_default_na=False)
    return out


def test_every_split_carries_the_three_targets(frames) -> None:
    """Each split stores sentiment, trust, and the 7-aspect labels, and never the star rating."""
    for name in ("train", "val", "test"):
        df = frames[name]
        assert set(df["label_sentimen"]) == set(SENTIMENT_LABELS) and set(df["label_trust"]) == set(TRUST_LABELS)
        found = {a for cell in df["label_aspek"] for a in cell.split(" | ") if a}
        assert found == set(ALL_COMMUNICATION_ASPECTS), f"{name} lacks {set(ALL_COMMUNICATION_ASPECTS) - found}"
        assert "rating_bintang" not in df.columns


def test_no_text_is_shared_between_splits_or_with_the_archive(frames) -> None:
    """Normalised text keys are unique overall, so nothing in training can leak into val or test."""
    keys = {n: [text_key(t) for t in frames[n]["teks_ulasan_bersih"]] for n in ("train", "val", "test", "aspect_extra_train")}
    merged = [k for group in keys.values() for k in group]
    assert len(merged) == len(set(merged))
    catalog_keys = {text_key(t) for t in frames["catalog"]["teks_ulasan_bersih"]}
    assert not catalog_keys & set(keys["aspect_extra_train"])


def test_only_the_five_brands_reach_val_test_and_catalog(frames) -> None:
    """Archive brands exist solely in the separate extra training file for the aspect model."""
    for name in ("train", "val", "test", "catalog"):
        assert set(frames[name]["merek_umkm"]) == set(SELECTED_UMKM_BRANDS), name
    extra = frames["aspect_extra_train"]
    assert not set(extra["merek_umkm"]) & set(SELECTED_UMKM_BRANDS)
    assert extra["label_aspek"].str.contains("Kehalalan|Sertifikasi Halal|BPOM").all()
    assert "label_trust" not in extra.columns and "label_sentimen" not in extra.columns


def test_star_rating_does_not_filter_the_test_set(frames) -> None:
    """Exclusion reads text only, and test.csv keeps reviews whose stars contradict their text."""
    assert "rating" not in "".join(inspect.signature(exclusion_reason).parameters)
    assert "rating_bintang" not in inspect.getsource(dataset_splits)
    rating = dict(zip(frames["catalog"]["teks_ulasan_mentah"], frames["catalog"]["rating_bintang"].astype(int)))
    test_rating = frames["test"]["teks_ulasan_mentah"].map(rating)
    label = frames["test"]["label_trust"]
    assert ((label == "Low Trust") & (test_rating == 5)).sum() > 0
    assert ((label == "High Trust") & (test_rating <= 2)).sum() > 0
    share = frames["catalog"]["rating_bintang"].astype(int).value_counts(normalize=True)
    test_share = test_rating.value_counts(normalize=True)
    assert all(abs(share[r] - test_share.get(r, 0)) < 0.02 for r in range(1, 6))


def test_every_catalog_row_is_split_or_has_a_recorded_reason(frames) -> None:
    """Row counts reconcile exactly: catalog = train + val + test + excluded rows with a reason."""
    excluded = pd.read_csv(SPLITS / "excluded_rows.csv", keep_default_na=False)
    assert (excluded["alasan"] != "").all()
    assert len(frames["catalog"]) == sum(len(frames[n]) for n in ("train", "val", "test")) + len(excluded)


def test_exclusion_reason_is_text_based() -> None:
    """Courier-only or untried notes go out; a real opinion that merely says 'belum pernah coba' stays."""
    assert exclusion_reason("Pengiriman cepat kurir ramah barang baru sampai belum dicoba.", "pengiriman cepat kurir ramah barang baru sampai belum dicoba", "")
    assert not exclusion_reason("Belum coba yang lain, tapi ini cocok banget di kulitku", "belum coba yang lain tapi ini cocok banget di kulitku", "Kualitas")
    assert exclusion_reason("ok", "ok", "")


def test_rebuilding_keeps_each_review_in_its_split() -> None:
    """A known assignment is reused, so refreshed labels never move a review from test to train."""
    rows = pd.DataFrame({
        "key": [f"k{i}" for i in range(100)], "label_trust": ["High Trust"] * 100,
        "label_sentimen": ["Positif"] * 100, "label_aspek": ["Kualitas"] * 100,
    })
    first = dataset_splits.assign_splits(rows, {}, seed=1)
    again = dataset_splits.assign_splits(rows.assign(label_trust="Low Trust"), dict(zip(rows["key"], first)), seed=99)
    assert list(first) == list(again)
    assert pd.Series(first).value_counts().to_dict() == {"train": 70, "test": 20, "val": 10}
