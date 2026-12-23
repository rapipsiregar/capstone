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


@pytest.mark.parametrize("target", ["sentiment"])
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
