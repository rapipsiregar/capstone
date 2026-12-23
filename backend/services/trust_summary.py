"""
Trust Proportions from the Stored Predictions (CD-3 Eq. 12) and the Vocabulary for Reason Words (<= 256 LOC).
Reviews without a prediction are left out of the count and never replaced with an assumed level.
"""

from collections import Counter
import re
from typing import Any, Dict, Optional, Set, Tuple

import pandas as pd

TRUST_LEVELS = ("High Trust", "Moderate Trust", "Low Trust")
MIN_WORD_REVIEWS = 5
MIN_VOCABULARY_REVIEWS = 1000
_VOCABULARY: Optional[Tuple[pd.DataFrame, Set[str]]] = None


def dominant_trust(counts: Dict[str, int]) -> Optional[str]:
    """Returns the level with the largest proportion, or None when nothing has been analysed."""
    return max(TRUST_LEVELS, key=lambda level: counts[level]) if any(counts.values()) else None


def summarize_trust(df: pd.DataFrame) -> Dict[str, Any]:
    """Counts the predicted trust levels and turns them into percentages of the analysed reviews."""
    found = df["pred_trust_level"].value_counts().to_dict() if "pred_trust_level" in df.columns else {}
    counts = {level: int(found.get(level, 0)) for level in TRUST_LEVELS}
    total = sum(counts.values())
    pct = {level: round(n / total * 100, 1) if total else None for level, n in counts.items()}
    return {
        "trust_counts": counts, "analyzed_reviews": total, "dominant_trust": dominant_trust(counts),
        "high_trust_pct": pct["High Trust"], "moderate_trust_pct": pct["Moderate Trust"], "low_trust_pct": pct["Low Trust"],
    }


def format_pct(value: float) -> str:
    """Formats a percentage the Indonesian way, with a decimal comma."""
    return f"{float(value):.1f}".replace(".", ",") + "%"


def familiar_words(df: pd.DataFrame) -> Optional[Set[str]]:
    """Returns words used in at least five catalog reviews, so random typing never becomes a reason word.

    A catalog below 1.000 reviews is too small to tell a rare word from random typing, so it returns None.
    """
    global _VOCABULARY
    if "teks_ulasan_bersih" not in df.columns or len(df) < MIN_VOCABULARY_REVIEWS:
        return None
    if _VOCABULARY is None or _VOCABULARY[0] is not df:
        seen: Counter = Counter()
        for text in df["teks_ulasan_bersih"].dropna().astype(str):
            seen.update(set(text.split()))
        _VOCABULARY = (df, {w for w, n in seen.items() if n >= MIN_WORD_REVIEWS})
    return _VOCABULARY[1]


def reason_vocabulary(vocabulary: Optional[Set[str]], *names: str) -> Optional[Set[str]]:
    """Leaves out words of the brand and product name, because repeating a name is not a reason to trust it."""
    return None if vocabulary is None else vocabulary - set(re.findall(r"[a-z]+", " ".join(names).lower()))
