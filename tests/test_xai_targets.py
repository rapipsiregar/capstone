"""TDD tests for sentiment and aspect explanations with one separate cache per target (Task 3.2)."""

import json
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from backend.services import xai_targets
from backend.services.indobert_model import predict_proba_matrix, reset_model_cache
from backend.services.model_targets import TARGETS
from backend.services.xai_explainer import compute_word_attributions, reset_explainer_cache
from tests.test_indobert_model import use_tiny_models

TEXT = "Produk halal bagus cocok saja"


@pytest.fixture()
def tiny_models(tmp_path, monkeypatch):
    """Two tiny models with different heads: 3 sentiment classes and 7 aspects."""
    use_tiny_models(tmp_path, monkeypatch)
    dirs = {t: TARGETS[t].model_dir for t in ("sentiment", "aspect")}
    (tmp_path / "tiny_aspect" / "training_history.json").write_text(
        json.dumps({"max_length": 128, "thresholds": {a: 0.0 for a in TARGETS["aspect"].labels}}), encoding="utf-8")
    reset_model_cache(); reset_explainer_cache(); xai_targets.reset_target_caches()
    yield dirs
    reset_model_cache(); reset_explainer_cache(); xai_targets.reset_target_caches()


@pytest.mark.parametrize("target", ["sentiment", "aspect"])
def test_attributions_add_up_to_the_probability_of_the_right_model(tiny_models, target):
    """Eq. 8: base value plus all word values equals the output of the model that was explained."""
    rec = xai_targets.explain_target(TEXT, target, model_dir=tiny_models[target], max_evals=64)
    assert rec["target"] == target and rec["explanations"]
    assert set(rec["explanations"]) <= set(TARGETS[target].labels)
    probs = predict_proba_matrix(["produk halal bagus cocok saja"], model_dir=tiny_models[target])[0]
    for label, exp in rec["explanations"].items():
        expected = float(probs[TARGETS[target].labels.index(label)])
        assert abs(exp["base_value"] + sum(v for _, v in exp["weights"]) - expected) < 2e-3
        assert abs(exp["confidence"] - expected) < 1e-3


def test_aspect_explains_every_detected_aspect_and_sentiment_only_the_predicted_class(tiny_models):
    assert len(xai_targets.explain_target(TEXT, "aspect", tiny_models["aspect"])["explanations"]) == 7
    assert len(xai_targets.explain_target(TEXT, "sentiment", tiny_models["sentiment"])["explanations"]) == 1


def test_each_target_uses_its_own_model_folder(monkeypatch):
    seen = []

    def fake(raw_text, model_dir, max_evals):
        seen.append(model_dir)
        n = 7 if model_dir == TARGETS["aspect"].model_dir else 3
        return np.full(n, 0.99), ["halal"], np.zeros((1, n)), np.zeros(n)

    monkeypatch.setattr(xai_targets, "compute_word_attributions", fake)
    xai_targets.explain_target(TEXT, "sentiment")
    xai_targets.explain_target(TEXT, "aspect")
    assert seen == [TARGETS["sentiment"].model_dir, TARGETS["aspect"].model_dir]
    assert len({spec.model_dir for spec in TARGETS.values()}) == 3


def test_caches_are_separate_files_and_never_mixed(tiny_models, tmp_path):
    paths = {t: str(tmp_path / f"cache_{t}.json") for t in ("sentiment", "aspect")}
    for t in paths:
        xai_targets.get_target_explanation(TEXT, t, tiny_models[t], paths[t], compute_if_missing=True)
    xai_targets.reset_target_caches()
    for t in paths:
        assert xai_targets.get_target_explanation(TEXT, t, cache_path=paths[t])["target"] == t
    xai_targets.reset_target_caches()
    with pytest.raises(ValueError, match="bukan milik target"):
        xai_targets.load_target_cache("sentiment", paths["aspect"])
    assert len(set(xai_targets.TARGET_CACHE_PATHS.values())) == 2


def test_missing_explanation_is_empty_not_borrowed(tmp_path):
    xai_targets.reset_target_caches()
    assert xai_targets.get_target_explanation("ulasan lain", "aspect", cache_path=str(tmp_path / "none.json")) is None


def test_words_split_into_strengthening_and_weakening(monkeypatch):
    values = np.zeros((3, 3)); values[0, 2], values[1, 2] = 0.4, -0.2
    monkeypatch.setattr(xai_targets, "compute_word_attributions", lambda *_: (np.array([0.1, 0.1, 0.8]), ["cerah", "lengket", "dan"], values, np.zeros(3)))
    rec = xai_targets.explain_target("cerah lengket dan", "sentiment")["explanations"]["Positif"]
    assert rec["strengthens"] == ["cerah"] and rec["weakens"] == ["lengket"]


def test_partition_values_have_one_column_per_label(tiny_models):
    _, words, values, base = compute_word_attributions(TEXT, tiny_models["aspect"], 32)
    assert values.shape == (len(words), 7) and base.shape == (7,)


def test_simultaneous_requests_get_the_same_explanations_as_one_by_one(tiny_models):
    """Two pages opened at once share one explainer; their reviews must not disturb each other."""
    folder = tiny_models["sentiment"]
    texts = [" ".join(["bagus", "banget", "kulit", "jadi", "lembut", "tapi", "agak", "lengket"][: 2 + i % 7] * (1 + i % 3)) for i in range(16)]
    alone = [compute_word_attributions(t, folder)[1:3] for t in texts]
    with ThreadPoolExecutor(max_workers=8) as pool:
        together = list(pool.map(lambda t: compute_word_attributions(t, folder)[1:3], texts))
    for (words, values), (words_together, values_together) in zip(alone, together):
        assert words == words_together
        np.testing.assert_allclose(values, values_together, atol=1e-4)
