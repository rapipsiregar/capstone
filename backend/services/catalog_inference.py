"""
Stored Predictions of the Three Single-Task Models in the CD-3 Table 3.4 Columns (<= 256 LOC).
Prediction columns never replace the rubric columns (label_trust, label_sentimen, aspek_*).
"""

import json
from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from backend.services.communication_aspects import ALL_DIMENSIONS, ASPECT_TO_DIMENSION
from backend.services.indobert_model import predict_proba_matrix
from backend.services.model_targets import TARGETS, explained_outputs, load_thresholds
from backend.services.preprocessor import preprocess_text_advanced

PREDICTION_COLUMNS = ("pred_sentiment", "conf_sentiment", "pred_aspect", "conf_aspect", "pred_trust_level", "conf_trust", "trust_dimension")


def dimensions_of(aspects: Sequence[str]) -> List[str]:
    """Maps detected aspects to their trust dimensions; every aspect belongs to exactly one dimension."""
    found = {ASPECT_TO_DIMENSION[a] for a in aspects}
    return [d for d in ALL_DIMENSIONS if d in found]


def predict_review_columns(raw_texts: Sequence[str], trust_model_dir: Optional[str] = None) -> pd.DataFrame:
    """Runs the three models on raw reviews and returns the seven prediction columns, one row per review."""
    clean = [preprocess_text_advanced(str(t)).strip() or str(t).strip() for t in raw_texts]
    folders = {name: spec.model_dir for name, spec in TARGETS.items()} | ({"trust": trust_model_dir} if trust_model_dir else {})
    probs: Dict[str, np.ndarray] = {name: predict_proba_matrix(clean, model_dir=folder) for name, folder in folders.items()}
    aspect_labels, cuts = TARGETS["aspect"].labels, load_thresholds(TARGETS["aspect"], folders["aspect"])
    rows = []
    for i in range(len(clean)):
        aspects = [aspect_labels[j] for j in explained_outputs(probs["aspect"][i], cuts)]
        rows.append({
            "pred_sentiment": TARGETS["sentiment"].labels[int(probs["sentiment"][i].argmax())],
            "conf_sentiment": round(float(probs["sentiment"][i].max()), 4),
            "pred_aspect": " | ".join(aspects),
            "conf_aspect": json.dumps({a: round(float(p), 4) for a, p in zip(aspect_labels, probs["aspect"][i])}, ensure_ascii=False),
            "pred_trust_level": TARGETS["trust"].labels[int(probs["trust"][i].argmax())],
            "conf_trust": round(float(probs["trust"][i].max()), 4),
            "trust_dimension": " | ".join(dimensions_of(aspects)),
        })
    return pd.DataFrame(rows, columns=list(PREDICTION_COLUMNS))
