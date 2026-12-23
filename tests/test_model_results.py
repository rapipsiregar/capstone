"""Checks the stored results of the trained single-task models against test.csv (Tasks 2.2 and 2.3)."""

import json
import pathlib

import pandas as pd
import pytest

from backend.services.indobert_model import predict_proba_matrix
from backend.services.model_targets import TARGETS, load_training_history

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEST = ROOT / "data" / "used" / "splits" / "test.csv"


def _stored(target: str) -> dict:
    return json.loads((ROOT / "models" / "evaluation_metrics.json").read_text(encoding="utf-8"))[target]


@pytest.mark.parametrize("target", ["sentiment", "aspect"])
def test_model_reloads_and_its_stored_result_names_the_label_source(target):
    spec, stored, history = TARGETS[target], _stored(target), load_training_history(TARGETS[target].model_dir)
    assert history["target"] == target and history["max_length"] == 128 and history["gamma"] == 2.0
    probs = predict_proba_matrix(["teksturnya ringan dan bikin cerah"], model_dir=spec.model_dir)
    assert probs.shape == (1, len(spec.labels))
    assert stored["num_test_samples"] == len(pd.read_csv(TEST, usecols=["key"])) == 3896
    assert "silver label" in stored["label_source"]
    assert stored["target_85_met"] == (stored["accuracy"] >= 0.85 and stored["macro_f1"] >= 0.85)
    assert {"accuracy", "macro_precision", "macro_recall", "macro_f1", "per_class"} <= set(stored)


def test_sentiment_metrics_follow_the_confusion_matrix():
    stored = _stored("sentiment")
    matrix, labels = stored["confusion_matrix"], stored["labels"]
    assert labels == ["Negatif", "Netral", "Positif"] and sum(map(sum, matrix)) == 3896
    assert abs(stored["accuracy"] - sum(matrix[i][i] for i in range(3)) / 3896) < 1e-4
    truth = pd.read_csv(TEST, usecols=["label_sentimen"])["label_sentimen"].value_counts()
    for i, label in enumerate(labels):
        assert sum(matrix[i]) == truth[label] == stored["per_class"][label]["support"]
        assert abs(stored["per_class"][label]["recall"] - matrix[i][i] / sum(matrix[i])) < 1e-4


def test_aspect_result_reports_every_aspect_and_flags_the_rare_ones():
    stored, history = _stored("aspect"), load_training_history(TARGETS["aspect"].model_dir)
    truth = pd.read_csv(TEST, usecols=["label_aspek"], keep_default_na=False)["label_aspek"].str.split(" | ", regex=False)
    assert len(stored["per_class"]) == len(history["thresholds"]) == 7
    for name, row in stored["per_class"].items():
        assert row["support"] == int(truth.map(lambda found, name=name: name in found).sum())
        assert row["stable"] == (row["support"] >= 30)
        assert row["threshold"] == history["thresholds"][name]
    f1 = [row["f1"] for row in stored["per_class"].values()]
    assert abs(stored["macro_f1"] - sum(f1) / 7) < 1e-3
    assert abs(stored["accuracy"] - (1 - stored["hamming_loss"])) < 1e-4 and 0 < stored["exact_match_ratio"] < 1
    assert (history["train_samples_5_brands"], history["train_samples_archive"]) == (13633, 1554)
