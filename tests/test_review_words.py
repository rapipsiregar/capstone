"""TDD tests for the deciding words of sentiment and aspects on the product page (Task 3.2)."""

import pandas as pd
from fastapi.testclient import TestClient

import backend.api.routes as routes
from backend.main import app
from backend.services import xai_targets
from backend.services.xai_explainer import text_md5

TEXT = "Bikin kulit cerah dan sudah halal"


def _patch(monkeypatch):
    calls = []

    def fake(raw_text, target, model_dir=None, cache_path=None, compute_if_missing=False):
        calls.append((raw_text, target))
        label = {"sentiment": "Positif", "aspect": "Kualitas"}[target]
        return {"target": target, "explanations": {label: {"confidence": 0.9, "strengthens": ["cerah"], "weakens": [], "weights": [["cerah", 0.2]]}}}

    monkeypatch.setattr(routes, "_CATALOG_DF", pd.DataFrame([{"teks_ulasan_mentah": TEXT}]))
    monkeypatch.setattr(xai_targets, "get_target_explanation", fake)
    return calls


def test_endpoint_returns_words_of_the_requested_catalog_review(monkeypatch):
    calls = _patch(monkeypatch)
    res = TestClient(app).get("/api/v1/review-words", params={"review_id": text_md5(TEXT)})
    assert res.status_code == 200
    body = res.json()
    assert [(e["target"], e["label"]) for e in body["explanations"]] == [("sentiment", "Positif"), ("aspect", "Kualitas")]
    assert body["explanations"][0]["strengthens"] == ["cerah"] and "weights" not in body["explanations"][0]
    assert calls == [(TEXT, "sentiment"), (TEXT, "aspect")]


def test_unknown_review_is_a_404_not_an_invented_answer(monkeypatch):
    calls = _patch(monkeypatch)
    assert TestClient(app).get("/api/v1/review-words", params={"review_id": "x" * 32}).status_code == 404
    assert calls == []
