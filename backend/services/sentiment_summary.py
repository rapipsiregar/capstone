"""
Sentiment Proportions and the Most Discussed Aspect from the Stored Predictions (<= 256 LOC).
Reviews without a prediction are left out of the count and never replaced with an assumed sentiment.
"""

from typing import Any, Dict, List, Optional

import pandas as pd

SENTIMENTS = ("Positif", "Netral", "Negatif")
MAX_OTHER_ASPECTS = 2


def summarize_sentiment(df: pd.DataFrame) -> Dict[str, Any]:
    """Counts the predicted sentiments and turns them into percentages of the analysed reviews."""
    found = df["pred_sentiment"].value_counts().to_dict() if "pred_sentiment" in df.columns else {}
    counts = {name: int(found.get(name, 0)) for name in SENTIMENTS}
    total = sum(counts.values())
    pct = {name: round(n / total * 100, 1) if total else None for name, n in counts.items()}
    return {"sentiment_counts": counts, "sentiment_pct": pct, "sentiment_analyzed": total}


def dominant_aspect(dimensions: List[Dict[str, Any]], total_reviews: int) -> Optional[Dict[str, Any]]:
    """Returns the aspect discussed in most reviews plus the next ones, or None when no aspect is discussed."""
    ranked = sorted((a for d in dimensions for a in d["aspects"] if a["discussed_count"] > 0), key=lambda a: -a["discussed_count"])
    if not ranked or not total_reviews:
        return None
    top = ranked[0]
    return {
        "name": top["name"], "count": top["discussed_count"], "pct": round(top["discussed_count"] / total_reviews * 100, 1),
        "others": [{"name": a["name"], "count": a["discussed_count"]} for a in ranked[1:1 + MAX_OTHER_ASPECTS]],
    }


def stored_confidence(row: Dict[str, Any], column: str) -> Optional[float]:
    """Returns how sure the model is of a stored prediction, or None when there is no prediction."""
    value = pd.to_numeric(row.get(column), errors="coerce")
    return round(float(value), 4) if pd.notna(value) else None
