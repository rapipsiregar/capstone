"""
Definitions of the three single-task IndoBERT targets (CD-3 §1.3, no Multi-Task Learning) (<= 256 LOC).
Each target owns its labels, its label column, and its own model folder.
"""

from dataclasses import dataclass
import json
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from backend.config import ASPECT_MODEL_DIR, MODEL_DIR, SENTIMENT_MODEL_DIR
from backend.services.communication_aspects import ALL_COMMUNICATION_ASPECTS
from backend.services.sentiment_annotator import SENTIMENT_LABELS
from backend.services.trust_annotator import TRUST_LABELS

DEFAULT_MAX_LENGTH = 128


@dataclass(frozen=True)
class TargetSpec:
    """One prediction target served by exactly one model."""

    name: str
    labels: Tuple[str, ...]
    label_column: str
    model_dir: str
    multi_label: bool = False


TARGETS: Dict[str, TargetSpec] = {
    "sentiment": TargetSpec("sentiment", SENTIMENT_LABELS, "label_sentimen", SENTIMENT_MODEL_DIR),
    "aspect": TargetSpec("aspect", ALL_COMMUNICATION_ASPECTS, "label_aspek", ASPECT_MODEL_DIR, multi_label=True),
    "trust": TargetSpec("trust", TRUST_LABELS, "label_trust", MODEL_DIR),
}


def encode_labels(df: pd.DataFrame, spec: TargetSpec) -> np.ndarray:
    """Encodes the label column as class ids (N,) or, for aspects, as a 0/1 matrix (N, 7)."""
    cells = df[spec.label_column].fillna("").astype(str)
    if spec.multi_label:
        return np.array([[float(a in cell.split(" | ")) for a in spec.labels] for cell in cells], dtype=np.float32)
    ids = {label: i for i, label in enumerate(spec.labels)}
    return np.array([ids[cell] for cell in cells], dtype=np.int64)


def load_training_history(model_dir: str) -> Dict[str, Any]:
    """Reads training_history.json of a model folder, or an empty dict if the model has none."""
    path = os.path.join(model_dir, "training_history.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_thresholds(spec: TargetSpec, model_dir: str) -> Optional[List[float]]:
    """Returns the validation-based threshold of every aspect, or None for a single-label model."""
    if not spec.multi_label:
        return None
    stored = load_training_history(model_dir).get("thresholds", {})
    return [float(stored.get(label, 0.5)) for label in spec.labels]


def explained_outputs(probs: np.ndarray, thresholds: Optional[Sequence[float]] = None) -> List[int]:
    """Lists the predicted outputs of one review: the best class, or every aspect at or above its threshold."""
    if thresholds is None:
        return [int(np.argmax(probs))]
    return [i for i, cut in enumerate(thresholds) if probs[i] >= cut]
