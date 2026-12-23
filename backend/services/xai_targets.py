"""
PartitionSHAP for the Sentiment and Aspect Models, with One Separate Cache per Target (<= 256 LOC).
Every record names its target, so a record of one model is never served as the explanation of another.
Trust keeps its own record in xai_explainer.py because its words also lean to High or Low Trust.
"""

import json
import os
from typing import Any, Dict, List, Optional, Set

from fastapi import HTTPException
import pandas as pd

from backend import config
from backend.config import ASPECT_SHAP_CACHE_PATH, SENTIMENT_SHAP_CACHE_PATH
from backend.services.model_targets import TARGETS, explained_outputs, load_thresholds
from backend.services.xai_explainer import SHAP_LOCK, compute_word_attributions, text_md5, top_words

TARGET_CACHE_PATHS: Dict[str, str] = {"sentiment": SENTIMENT_SHAP_CACHE_PATH, "aspect": ASPECT_SHAP_CACHE_PATH}
_CACHES: Dict[str, Dict[str, Dict[str, Any]]] = {}
_WITHOUT_WEIGHTS: Set[str] = set()  # shortened copies that must never be written back


def reset_target_caches() -> None:
    """Clears the in-memory copies of the per-target caches."""
    _CACHES.clear(); _WITHOUT_WEIGHTS.clear()


def explain_target(raw_text: str, target: str, model_dir: Optional[str] = None, max_evals: int = 48) -> Dict[str, Any]:
    """Explains the predicted sentiment, or every detected aspect, with the model of that target only."""
    spec = TARGETS[target]
    model_dir = model_dir or spec.model_dir
    probs, words, values, base = compute_word_attributions(raw_text, model_dir, max_evals)
    explanations = {
        spec.labels[i]: {
            "confidence": round(float(probs[i]), 4), "base_value": round(float(base[i]), 4),
            "strengthens": top_words(words, values[:, i], 1), "weakens": top_words(words, values[:, i], -1),
            "weights": [[w, round(float(v), 4)] for w, v in zip(words, values[:, i])],
        }
        for i in explained_outputs(probs, load_thresholds(spec, model_dir))
    }
    return {"text_hash": text_md5(raw_text), "target": target, "xai_method": "PartitionSHAP", "explanations": explanations}


def _drop_weights(record: Dict[str, Any]) -> Dict[str, Any]:
    """Removes the raw word weights, which no page shows, while the file is being read."""
    record.pop("weights", None)
    return record


def load_target_cache(target: str, cache_path: Optional[str] = None, with_weights: bool = True) -> Dict[str, Dict[str, Any]]:
    """Loads the cache of one target and refuses a file of another target; without weights it needs less memory."""
    path = cache_path or TARGET_CACHE_PATHS[target]
    if path not in _CACHES:
        records: Dict[str, Dict[str, Any]] = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                records = json.load(fh, object_hook=None if with_weights else _drop_weights)
        foreign = sum(1 for rec in records.values() if rec.get("target") != target)
        if foreign:
            raise ValueError(f"{path} berisi {foreign} penjelasan yang bukan milik target '{target}'.")
        _CACHES[path] = records
        if not with_weights:
            _WITHOUT_WEIGHTS.add(path)
    return _CACHES[path]


def save_target_cache(target: str, records: Dict[str, Dict[str, Any]], cache_path: Optional[str] = None) -> None:
    """Atomically writes the cache of one target to its own file."""
    path = cache_path or TARGET_CACHE_PATHS[target]
    if path in _WITHOUT_WEIGHTS:
        raise ValueError(f"{path} dimuat tanpa bobot, jadi tidak boleh ditulis ulang.")
    _CACHES[path] = records
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(records, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(path + ".tmp", path)


def get_target_explanation(
    raw_text: str, target: str, model_dir: Optional[str] = None, cache_path: Optional[str] = None, compute_if_missing: bool = False,
) -> Optional[Dict[str, Any]]:
    """Returns the stored explanation of one review, computing and storing it on request."""
    cache = load_target_cache(target, cache_path)
    key = text_md5(raw_text)
    if key not in cache and compute_if_missing and config.RUN_MODEL_ON_REQUEST:
        with SHAP_LOCK:
            if key not in cache:
                cache[key] = explain_target(raw_text, target, model_dir)
                save_target_cache(target, cache, cache_path)
    return cache.get(key)


def explain_catalog_review(df: pd.DataFrame, review_id: str) -> Dict[str, Any]:
    """Returns the deciding words of the sentiment and of each aspect for one catalog review."""
    match = next((t for t in df["teks_ulasan_mentah"].dropna().astype(str) if text_md5(t) == review_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Ulasan tidak ditemukan di katalog.")
    rows: List[Dict[str, Any]] = []
    missing: List[str] = []
    for target in TARGET_CACHE_PATHS:
        record = get_target_explanation(match, target, compute_if_missing=True)
        if record is None:
            missing.append(target)
            continue
        for label, exp in record["explanations"].items():
            rows.append({"target": target, "label": label, **{k: exp[k] for k in ("confidence", "strengthens", "weakens")}})
    return {"status": "success", "review_id": review_id, "explanations": rows, "missing": missing}
