"""
PartitionSHAP Fidelity Tests of CD-2 Table 3 for any of the Three Models (<= 256 LOC).
Comprehensiveness: probability lost when the top-k words are removed. Sufficiency: probability lost
when only those words are kept. Random baseline: probability lost when as many random words are removed.
Coverage counts reviews on which the dashboard can really mark at least one word.
"""

from typing import Any, Callable, Dict, List, Optional, Sequence

import numpy as np

from backend.services.indobert_model import predict_proba_matrix
from backend.services.model_targets import TARGETS, explained_outputs, load_thresholds
from backend.services.review_presenter import present_review_xai
from backend.services.xai_explainer import EMPTY_TEXT, build_trust_record, compute_word_attributions, top_words

TOP_K = 5
RANDOM_REPEATS = 5
MIN_COVERAGE = 0.95


def rank_supporting_words(values: np.ndarray, top_k: int = TOP_K) -> List[int]:
    """Returns the positions of the top-k words that raise the explained output (CD-3 Eq. 13)."""
    order = np.argsort(-values, kind="stable")[:top_k]
    return [int(i) for i in order if values[i] > 0]


def _without(words: Sequence[str], dropped: Sequence[int]) -> str:
    """Rebuilds the review text without the dropped word positions."""
    gone = set(dropped)
    return " ".join(w for i, w in enumerate(words) if i not in gone) or EMPTY_TEXT


def score_word_removal(
    words: Sequence[str], values: np.ndarray, output_idx: int, base_prob: float,
    predict: Callable[[List[str]], np.ndarray], rng: np.random.Generator, top_k: int = TOP_K, repeats: int = RANDOM_REPEATS,
) -> Optional[Dict[str, float]]:
    """Measures the three probability drops of one explained output, or None if the review is too short to test."""
    top = rank_supporting_words(values, top_k)
    if not top or len(words) <= len(top):
        return None
    others = [i for i in range(len(words)) if i not in set(top)]
    draws = [rng.choice(len(words), size=len(top), replace=False).tolist() for _ in range(repeats)]
    probs = predict([_without(words, top), _without(words, others)] + [_without(words, d) for d in draws])[:, output_idx]
    return {
        "comprehensiveness": base_prob - float(probs[0]), "sufficiency": base_prob - float(probs[1]),
        "random": base_prob - float(probs[2:].mean()),
    }


def _has_highlight(target: str, raw_text: str, probs: np.ndarray, words: List[str], values: np.ndarray, outputs: List[int]) -> bool:
    """Tells whether the dashboard marks at least one word for this review."""
    if target == "trust":
        record = build_trust_record(raw_text, probs, words, values)
        return 'class="xai-' in present_review_xai(raw_text, record["predicted_trust"], record)["highlighted_html"]
    return any(top_words(words, values[:, o], sign) for o in outputs for sign in (1, -1))


def summarize_drops(rows: List[Dict[str, float]]) -> Dict[str, Any]:
    """Averages the probability drops and compares important words with random words."""
    if not rows:
        return {"num_scored": 0, "comprehensiveness": None, "sufficiency": None, "random_removal_drop": None, "beats_random": False, "beats_random_rate": None}
    comp, suff, rand = (float(np.mean([r[k] for r in rows])) for k in ("comprehensiveness", "sufficiency", "random"))
    return {
        "num_scored": len(rows), "comprehensiveness": round(comp, 4), "sufficiency": round(suff, 4),
        "random_removal_drop": round(rand, 4), "beats_random": comp > rand,
        "beats_random_rate": round(float(np.mean([r["comprehensiveness"] > r["random"] for r in rows])), 4),
    }


def evaluate_xai_fidelity(
    texts: List[str], target: str = "trust", model_dir: Optional[str] = None, max_evals: int = 48,
    top_k: int = TOP_K, seed: int = 42,
) -> Dict[str, Any]:
    """Runs the fidelity and coverage tests of one model on sampled test reviews."""
    spec = TARGETS[target]
    model_dir = model_dir or spec.model_dir
    thresholds = load_thresholds(spec, model_dir)
    rng = np.random.default_rng(seed)

    def predict(batch: List[str]) -> np.ndarray:
        """Predicts the probabilities of the explained model."""
        return predict_proba_matrix(batch, model_dir=model_dir)

    rows: Dict[str, List[Dict[str, float]]] = {label: [] for label in spec.labels}
    explained = covered = 0
    for raw in texts:
        probs, words, values, _ = compute_word_attributions(raw, model_dir, max_evals)
        outputs = explained_outputs(probs, thresholds)
        if not outputs:
            continue
        explained += 1
        covered += int(_has_highlight(target, raw, probs, words, values, outputs))
        for out in outputs:
            row = score_word_removal(words, values[:, out], out, float(probs[out]), predict, rng, top_k)
            if row:
                rows[spec.labels[out]].append(row)

    result: Dict[str, Any] = {
        "xai_method": "PartitionSHAP", "num_sampled": len(texts), "num_explained": explained, "top_k": top_k,
        "max_evals": max_evals, "random_repeats": RANDOM_REPEATS, "seed": seed,
        **summarize_drops([r for group in rows.values() for r in group]),
        "coverage_rate": round(covered / explained, 4) if explained else 0.0,
        "coverage_definition": "ulasan dengan sedikitnya satu kata yang disorot di dashboard",
        "per_label": {label: summarize_drops(group) for label, group in rows.items()},
    }
    result["coverage_target_met"] = result["coverage_rate"] >= MIN_COVERAGE
    return result
