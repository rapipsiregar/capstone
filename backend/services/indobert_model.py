"""
IndoBERT Inference Service for the three single-task models (sentiment, 7 aspects, trust) (<= 256 LOC).
Keeps each model folder loaded once; training and evaluation live in indobert_training.py and
indobert_evaluation.py. PyTorch and Transformers load on first use, so a server without model work stays light.
"""

from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from backend.config import MODEL_DIR
from backend.services.model_targets import DEFAULT_MAX_LENGTH, load_training_history
from backend.services.preprocessor import preprocess_text_advanced
from backend.services.trust_annotator import TRUST_ID_TO_LABEL

DEFAULT_MODEL_DIR = MODEL_DIR

_LOADED: Dict[str, Tuple[Any, Any, int]] = {}


def reset_model_cache() -> None:
    """Clears every loaded model and tokenizer from memory."""
    _LOADED.clear()


def _load(model_dir: str) -> Tuple[Any, Any, int]:
    """Loads one model folder once, with the token limit it was trained with."""
    if model_dir not in _LOADED:
        from transformers import AutoModelForSequenceClassification, AutoTokenizer
        from backend.services.indobert_utils import get_device

        model = AutoModelForSequenceClassification.from_pretrained(model_dir).to(get_device()).eval()
        max_length = int(load_training_history(model_dir).get("max_length", DEFAULT_MAX_LENGTH))
        _LOADED[model_dir] = (model, AutoTokenizer.from_pretrained(model_dir), max_length)
    return _LOADED[model_dir]


def load_classifier(model_dir: str = DEFAULT_MODEL_DIR) -> Tuple[Any, Any]:
    """Returns the cached model and tokenizer of one model folder."""
    model, tokenizer, _ = _load(model_dir)
    return model, tokenizer


def predict_proba_matrix(
    cleaned_texts: List[str], model_dir: str = DEFAULT_MODEL_DIR, max_length: Optional[int] = None,
) -> np.ndarray:
    """Computes (N, labels) probabilities: softmax for sentiment and trust, sigmoid for aspects."""
    from backend.services.indobert_utils import collect_probabilities

    model, tokenizer, trained_length = _load(model_dir)
    multi_label = model.config.problem_type == "multi_label_classification"
    return collect_probabilities(model, tokenizer, cleaned_texts, max_length or trained_length, multi_label)


def predict_trust_batch(raw_texts: List[str], model_dir: str = DEFAULT_MODEL_DIR) -> List[Dict[str, Any]]:
    """Preprocesses raw consumer review strings and predicts 3-class Trust labels with probabilities."""
    cleaned = [preprocess_text_advanced(str(t)) or str(t) for t in raw_texts]
    probs = predict_proba_matrix(cleaned, model_dir=model_dir)
    return [
        {
            "raw_text": raw_t, "clean_text": cln_t, "label": TRUST_ID_TO_LABEL[int(np.argmax(p))],
            "confidence": round(float(p[int(np.argmax(p))]), 4),
            "probabilities": {TRUST_ID_TO_LABEL[i]: round(float(p[i]), 4) for i in range(3)},
        }
        for raw_t, cln_t, p in zip(raw_texts, cleaned, probs)
    ]
