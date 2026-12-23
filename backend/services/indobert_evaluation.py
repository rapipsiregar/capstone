"""
Final Test-Set Evaluation of the Three Single-Task Models (CD-3 §3.4.5) (<= 256 LOC).
Aspect accuracy is 1 - Hamming Loss, and the 85% target counts only if Macro F1 also reaches it.
Every score is agreement with silver labels from the text rubrics, not with human labels.
"""

import json
import os
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, precision_recall_fscore_support

from backend.config import EVAL_METRICS_PATH, SPLITS_DIR
from backend.services.indobert_model import predict_proba_matrix
from backend.services.indobert_utils import select_thresholds
from backend.services.model_targets import TARGETS, encode_labels, load_training_history

TARGET_SCORE = 0.85
MIN_STABLE_SUPPORT = 30
LABEL_SOURCE = "silver label dari rubrik teks, bukan label manusia"

__all__ = ["evaluate_target_model", "score_predictions", "select_thresholds", "update_metrics_file"]


def score_predictions(target: str, probs: np.ndarray, y_true: np.ndarray, thresholds: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    """Turns probabilities and silver labels into the CD-3 metrics of one target."""
    spec = TARGETS[target]
    labels = list(spec.labels)
    if spec.multi_label:
        cut = np.array([(thresholds or {}).get(label, 0.5) for label in labels])
        preds = (probs >= cut).astype(int)
        precision, recall, f1, support = precision_recall_fscore_support(y_true.astype(int), preds, average=None, zero_division=0)
        hamming = float((preds != y_true).mean())
        scores: Dict[str, Any] = {
            "accuracy": round(1.0 - hamming, 4), "accuracy_definition": "1 - Hamming Loss", "hamming_loss": round(hamming, 4),
            "exact_match_ratio": round(float((preds == y_true).all(axis=1).mean()), 4),
        }
    else:
        preds = probs.argmax(axis=1)
        ids = list(range(len(labels)))
        precision, recall, f1, support = precision_recall_fscore_support(y_true, preds, labels=ids, average=None, zero_division=0)
        scores = {
            "accuracy": round(float(accuracy_score(y_true, preds)), 4),
            "confusion_matrix": confusion_matrix(y_true, preds, labels=ids).tolist(),
        }
    per_class = {}
    for j, label in enumerate(labels):
        per_class[label] = {
            "precision": round(float(precision[j]), 4), "recall": round(float(recall[j]), 4),
            "f1": round(float(f1[j]), 4), "support": int(support[j]),
        }
        if spec.multi_label:
            per_class[label].update(threshold=round(float(cut[j]), 4), stable=bool(support[j] >= MIN_STABLE_SUPPORT))
    macro_f1 = round(float(np.mean(f1)), 4)
    return {
        "labels": labels, **scores, "macro_precision": round(float(np.mean(precision)), 4),
        "macro_recall": round(float(np.mean(recall)), 4), "macro_f1": macro_f1, "per_class": per_class,
        "target_85_met": bool(scores["accuracy"] >= TARGET_SCORE and macro_f1 >= TARGET_SCORE),
    }


def update_metrics_file(target: str, values: Dict[str, Any], path: str = EVAL_METRICS_PATH) -> None:
    """Merges the values of one target into the shared metrics file without touching the other targets."""
    data: Dict[str, Any] = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    data[target] = {**data.get(target, {}), **values}
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)


def evaluate_target_model(
    target: str, model_dir: Optional[str] = None, data_dir: str = SPLITS_DIR,
    output_json_path: Optional[str] = EVAL_METRICS_PATH, split: str = "test",
) -> Dict[str, Any]:
    """Scores one trained model on a split and, for test.csv, stores the result in the metrics file."""
    spec = TARGETS[target]
    model_dir = model_dir or spec.model_dir
    history = load_training_history(model_dir)
    df = pd.read_csv(os.path.join(data_dir, f"{split}.csv"), keep_default_na=False)
    probs = predict_proba_matrix(df["teks_ulasan_bersih"].tolist(), model_dir=model_dir)
    result = {
        "model_name": "indobenchmark/indobert-base-p1 (fine-tuned, single-task)", "model_dir": model_dir.replace("\\", "/"),
        "loss_function": history.get("loss_function", ""), "label_source": LABEL_SOURCE,
        "splits_dir": str(data_dir).replace("\\", "/"), "num_test_samples": len(df),
        **score_predictions(target, probs, encode_labels(df, spec), history.get("thresholds")),
    }
    if output_json_path:
        update_metrics_file(target, result, output_json_path)
    return result
