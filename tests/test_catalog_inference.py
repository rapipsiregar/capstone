"""TDD tests for the stored predictions of the three models in the CD-3 Table 3.4 columns (Task 3.3)."""

import dataclasses
import json
import pathlib

import numpy as np
import pandas as pd
import pytest

from backend.services import catalog_inference
from backend.services.catalog_inference import PREDICTION_COLUMNS, dimensions_of, predict_review_columns
from backend.services.communication_aspects import ALL_COMMUNICATION_ASPECTS, ALL_DIMENSIONS, ASPECT_TO_DIMENSION
from backend.services.model_targets import TARGETS

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOG = ROOT / "data" / "used" / "processed" / "catalog_reviews_umkm.csv"


@pytest.fixture()
def fake_models(tmp_path, monkeypatch):
    """Three model folders whose probabilities are known in advance."""
    outputs = {"sentiment": [0.1, 0.2, 0.7], "aspect": [0.9, 0.2, 0.6, 0.0, 0.0, 0.0, 0.4], "trust": [0.8, 0.15, 0.05]}
    for name, spec in list(TARGETS.items()):
        folder = tmp_path / name
        folder.mkdir()
        monkeypatch.setitem(TARGETS, name, dataclasses.replace(spec, model_dir=str(folder)))
    cuts = dict.fromkeys(ALL_COMMUNICATION_ASPECTS, 0.5) | {"Transparansi Informasi": 0.3}
    (tmp_path / "aspect" / "training_history.json").write_text(json.dumps({"thresholds": cuts}), encoding="utf-8")
    monkeypatch.setattr(catalog_inference, "predict_proba_matrix", lambda texts, model_dir: np.array([outputs[pathlib.Path(model_dir).name]] * len(texts)))


def test_rows_hold_the_label_and_confidence_of_all_three_models(fake_models):
    row = predict_review_columns(["Bagus dan BPOM"]).iloc[0]
    assert (row["pred_sentiment"], row["conf_sentiment"]) == ("Positif", 0.7)
    assert (row["pred_trust_level"], row["conf_trust"]) == ("Low Trust", 0.8)
    assert row["pred_aspect"] == "Kualitas | BPOM | Transparansi Informasi"
    assert json.loads(row["conf_aspect"])["Kualitas"] == 0.9 and len(json.loads(row["conf_aspect"])) == 7
    assert row["trust_dimension"] == "Kualitas dan keamanan produk | Transparansi dan responsivitas"


def test_every_aspect_belongs_to_exactly_one_dimension():
    assert set(ASPECT_TO_DIMENSION) == set(ALL_COMMUNICATION_ASPECTS) and len(ALL_COMMUNICATION_ASPECTS) == 7
    for aspect in ALL_COMMUNICATION_ASPECTS:
        assert len(dimensions_of([aspect])) == 1
    assert dimensions_of([]) == [] and dimensions_of(ALL_COMMUNICATION_ASPECTS) == list(ALL_DIMENSIONS)


def test_catalog_has_predictions_for_every_review_next_to_the_rubric_labels():
    df = pd.read_csv(CATALOG, keep_default_na=False)
    assert set(PREDICTION_COLUMNS) | {"label_trust", "label_sentimen", "aspek_positif", "aspek_keluhan"} <= set(df.columns)
    assert len(df) == 19485
    assert set(df["pred_sentiment"]) <= set(TARGETS["sentiment"].labels)
    assert set(df["pred_trust_level"]) <= set(TARGETS["trust"].labels)
    for col in ("conf_sentiment", "conf_trust"):
        assert pd.to_numeric(df[col]).between(1 / 3 - 1e-3, 1).all()
    assert (df["conf_aspect"].map(lambda c: len(json.loads(c))) == 7).all()
    expected = df["pred_aspect"].map(lambda cell: " | ".join(dimensions_of([a for a in cell.split(" | ") if a])))
    assert (expected == df["trust_dimension"]).all()


def test_stored_predictions_equal_a_fresh_run_of_the_models():
    sample = pd.read_csv(CATALOG, keep_default_na=False).sample(40, random_state=1)
    fresh = predict_review_columns(sample["teks_ulasan_mentah"].tolist())
    for col in ("pred_sentiment", "pred_aspect", "pred_trust_level", "trust_dimension"):
        assert fresh[col].tolist() == sample[col].tolist()
