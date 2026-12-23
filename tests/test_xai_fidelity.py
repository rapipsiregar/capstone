"""TDD tests for the PartitionSHAP fidelity tests against random word removal (Task 3.1)."""

import json
import pathlib

import numpy as np

from backend.services import xai_fidelity
from backend.services.indobert_model import reset_model_cache
from backend.services.model_targets import explained_outputs
from backend.services.xai_explainer import reset_explainer_cache
from backend.services.xai_fidelity import evaluate_xai_fidelity, rank_supporting_words, score_word_removal
from tests.test_indobert_model import _create_tiny_local_bert

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORDS = ["a", "b", "KEY", "c", "d", "e", "f", "g"]


def _model(texts):
    """A model whose only evidence is the word KEY."""
    return np.array([[0.9 if "KEY" in t.split() else 0.1] for t in texts])


def test_top_words_are_positive_only_and_at_most_k():
    assert rank_supporting_words(np.array([0.1, -0.9, 0.5, 0.0]), top_k=5) == [2, 0]
    assert rank_supporting_words(np.array([0.1, 0.2, 0.3]), top_k=2) == [2, 1]


def test_removing_the_right_word_beats_random_and_keeping_it_is_sufficient():
    values = np.zeros(len(WORDS)); values[2] = 0.8
    row = score_word_removal(WORDS, values, 0, 0.9, _model, np.random.default_rng(0), top_k=1, repeats=40)
    assert abs(row["comprehensiveness"] - 0.8) < 1e-9
    assert abs(row["sufficiency"]) < 1e-9
    assert row["random"] < row["comprehensiveness"]


def test_a_wrong_explanation_does_not_beat_random():
    values = np.zeros(len(WORDS)); values[0] = 0.8
    row = score_word_removal(WORDS, values, 0, 0.9, _model, np.random.default_rng(0), top_k=1, repeats=40)
    assert row["comprehensiveness"] <= row["random"]
    assert row["sufficiency"] > 0.5


def test_unexplainable_reviews_are_skipped_not_scored_as_zero():
    assert score_word_removal(["a", "b"], np.array([-0.1, 0.0]), 0, 0.9, _model, np.random.default_rng(0)) is None
    assert score_word_removal(["KEY"], np.array([0.5]), 0, 0.9, _model, np.random.default_rng(0)) is None


def test_explained_outputs_follow_the_predicted_class_or_aspect_thresholds():
    assert explained_outputs(np.array([0.2, 0.7, 0.1])) == [1]
    assert explained_outputs(np.array([0.6, 0.4, 0.9]), [0.5, 0.5, 0.95]) == [0]


def test_evaluator_reports_sample_size_and_the_three_scores(tmp_path, monkeypatch):
    """A random model may give no supporting word at all, so only the attribution values are fixed here."""
    real = xai_fidelity.compute_word_attributions

    def first_word_supports(*args):
        """Keeps the real model and words but marks the first word as evidence for every output."""
        probs, words, values, base = real(*args)
        fixed = np.zeros_like(values)
        fixed[0, :] = 0.5
        return probs, words, fixed, base

    monkeypatch.setattr(xai_fidelity, "compute_word_attributions", first_word_supports)
    _create_tiny_local_bert(tmp_path)
    reset_model_cache(); reset_explainer_cache()
    out = evaluate_xai_fidelity(["Produk halal bagus cocok sekali", "Panas iritasi kapok sekali"], model_dir=str(tmp_path), max_evals=16)
    reset_model_cache(); reset_explainer_cache()
    assert out["num_sampled"] == out["num_explained"] == out["num_scored"] == 2
    assert {"comprehensiveness", "sufficiency", "random_removal_drop", "beats_random", "coverage_rate", "coverage_definition"} <= set(out)


def test_stored_trust_fidelity_meets_the_cd2_criteria():
    fid = json.loads((ROOT / "models" / "evaluation_metrics.json").read_text(encoding="utf-8"))["trust"]["xai_fidelity"]
    assert fid["num_sampled"] >= 300
    assert fid["comprehensiveness"] > fid["random_removal_drop"] and fid["beats_random"]
    assert fid["sufficiency"] is not None
    assert fid["coverage_rate"] >= 0.95 and fid["coverage_target_met"]
