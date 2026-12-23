"""TDD tests: the cache script explains every catalog review, keeps finished work, and can be continued."""

import json

import pandas as pd
import pytest

from backend.services import xai_targets
from backend.services.xai_explainer import reset_explainer_cache, text_md5
from scripts import build_shap_cache as builder

TEXTS = [f"ulasan nomor {i}" for i in range(6)]


class SameProcessPool:
    """Stands in for the worker processes, so that the tests see every call."""

    def __init__(self, max_workers: int) -> None:
        self.max_workers = max_workers

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def map(self, fn, items, chunksize=1):
        return map(fn, items)


@pytest.fixture()
def setup(tmp_path, monkeypatch):
    catalog, cache, asked = tmp_path / "katalog.csv", tmp_path / "cache.json", []
    pd.DataFrame({
        "merek_umkm": "A", "nama_produk": "B", "label_trust": "High Trust", "teks_ulasan_mentah": TEXTS + [TEXTS[0]],
        "ada_kalimat_halal": False, "ada_kalimat_bpom": [False] * 5 + [True, False], "isu_keamanan": False,
    }).to_csv(catalog, index=False)

    def explain(text):
        asked.append(text)
        return {"target": "sentiment", "text_hash": text_md5(text), "baru": True}

    monkeypatch.setitem(builder.EXPLAINERS, "sentiment", explain)
    monkeypatch.setitem(xai_targets.TARGET_CACHE_PATHS, "sentiment", str(cache))
    monkeypatch.setattr(builder, "ProcessPoolExecutor", SameProcessPool)
    xai_targets.reset_target_caches(); reset_explainer_cache()
    yield catalog, cache, asked
    xai_targets.reset_target_caches(); reset_explainer_cache()


def test_only_missing_reviews_are_explained_and_old_records_stay(setup):
    catalog, cache, asked = setup
    old = {"target": "sentiment", "lama": True}
    cache.write_text(json.dumps({text_md5(TEXTS[1]): old}), encoding="utf-8")
    result = builder.build_target_cache("sentiment", str(catalog), workers=1)
    saved = json.loads(cache.read_text(encoding="utf-8"))
    assert set(saved) == {text_md5(t) for t in TEXTS} and saved[text_md5(TEXTS[1])] == old
    assert asked[0] == TEXTS[5] and sorted(asked) == sorted(t for t in TEXTS if t != TEXTS[1])  # claim reviews go first
    assert result["cached_records"] == 6 and result["catalog_texts"] == 6


def test_finished_work_survives_an_interruption(setup, monkeypatch):
    catalog, cache, asked = setup
    monkeypatch.setattr(builder, "SAVE_EVERY", 2)
    working = builder.EXPLAINERS["sentiment"]

    def stops_at_the_fifth(text):
        if len(asked) == 4:
            raise KeyboardInterrupt
        return working(text)

    monkeypatch.setitem(builder.EXPLAINERS, "sentiment", stops_at_the_fifth)
    with pytest.raises(KeyboardInterrupt):
        builder.build_target_cache("sentiment", str(catalog), workers=1)
    assert len(json.loads(cache.read_text(encoding="utf-8"))) == 4


def test_rebuild_starts_from_nothing(setup):
    catalog, cache, asked = setup
    cache.write_text(json.dumps({text_md5(t): {"target": "sentiment", "lama": True} for t in TEXTS}), encoding="utf-8")
    builder.build_target_cache("sentiment", str(catalog), workers=1, rebuild=True)
    assert len(asked) == 6 and all("lama" not in r for r in json.loads(cache.read_text(encoding="utf-8")).values())
