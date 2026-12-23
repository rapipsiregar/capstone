"""
Text-Only Silver Sentiment Rubric (CD-1 §2.2, CD-3 Tabel 3.4 `pred_sentiment`).
Labels a review 'Positif', 'Netral', or 'Negatif' from its wording alone; star ratings are never read,
because CD-1 §2.2 criticises rating-derived sentiment labels (<= 256 LOC).
Positif/Negatif = the opinions in the text clearly lean one way; Netral = no opinion or balanced opinions.
"""

import re
from typing import Any, Dict, Optional, Tuple

from backend.services.aspect_polarity import OTHER_PRODUCT_RE, WORRY_RE, is_negated
from backend.services.communication_aspects import extract_review_communication_aspects
from backend.services.halal_detector import analyze_halal_and_safety_sentences
from backend.services.trust_annotator import POSITIVE_RE, SEVERE_RE, count_positive_cues

SENTIMENT_LABELS: Tuple[str, str, str] = ("Negatif", "Netral", "Positif")
SENTIMENT_LABEL_TO_ID: Dict[str, int] = {label: i for i, label in enumerate(SENTIMENT_LABELS)}
LEAN_THRESHOLD = 0.25

STRONG_POSITIVE_RE = re.compile(
    r"\b(?:holy\s*grail|repurchase|repurchased|beli\s+lagi|repeat\s+order|cinta|jatuh\s+cinta|love|loveee?|luv+|favorit\w*|favou?rite|"
    r"terbaik|se(?:suka|cinta|bagus|cocok)\s+itu|penyelamat|rekomendasi(?:in|kan)?\s+(?:banget|bgt)|the\s+best|best|suka\s+(?:banget|bgt)|sukak?a*\s+(?:banget|bgt)|bagus\s+(?:banget|bgt)|cocok\s+(?:banget|bgt)|andalan|"
    r"worth\s+(?:it|the\s+hype|to\s+buy)|recommended|rekomen(?:ded)?)\b", re.IGNORECASE,
)
EXTRA_POSITIVE_RE = re.compile(
    r"\b(?:sukak|seneng|senang|cakep|cantik|lucu|cute|helpful|terbantu|ngebantu|ngaruh|keren|oke|okelah|sehat|bgs|baguss?|enakeun|"
    r"praktis|terjangkau|ampuh|manjur|mantap|mantul|kinclong\w*|mantep|rekom|wajib\s+(?:banget\s+)?(?:coba|cobain|cobaa|punya|pake|pakai)|terhempas|hempas|membaik|mendingan|memudar|berkurang|kempes|ilang|hilang|menutrisi|menyegarkan|soft|murah|mursida)\b",
    re.IGNORECASE,
)
STRONG_NEGATIVE_RE = re.compile(
    r"\b(?:(?:tidak|tdk|gak|ga|gk|nggak|ngga|enggak|kurang)\s*(?:cocok|recommended|rekomen(?:ded)?|repurchase)|gacocok|zonk|"
    r"kapok|nyesel|menyesal|kecewa|(?:stop|berhenti|berenti)\s+(?:pake|pakai|make|makai)|parah\s+gini|sedih\s+(?:banget|bgt))\b",
    re.IGNORECASE,
)
NO_EFFECT_RE = re.compile(
    r"\b(?:tidak|tdk|gak|ga|gk|g|nggak|ngga|enggak|belum|blm|gada|gaada)\s+(?:(?:ada|begitu|terlalu|kasih|memberi(?:kan)?)\s+)*"
    r"(?:efek|pengaruh|perubahan|hasil|berefek|ngefek|membantu|ngebantu|works?|"
    r"(?:keliatan|kelihatan|terlihat|berasa)\s+(?:\w+\s+){0,2}(?:hasil|efek|beda|bedanya|perubahan|samsek|apa))\w*\b"
    r"(?!\s+(?:samping|negatif|buruk|aneh|jelek|instan))|\b(?:not|doesn'?t|didn'?t)\s+work\w*\b",
    re.IGNORECASE,
)
DISCOMFORT_RE = re.compile(r"\b(?:sakit|risih|pusing|mual|jelek|buruk|sedih|sad|ribet|susah|mahal|pricey|gaenak|nyengat|menyengat)\b", re.IGNORECASE)
LUKEWARM_RE = re.compile(r"\b(?:biasa\s+(?:aja|saja)|b\s+aja|so\s+so|standar)\b", re.IGNORECASE)
ENGLISH_PRAISE_NEG_RE = re.compile(r"\b(?:not|isn'?t)\s+(?:\w+\s+){0,2}$", re.IGNORECASE)


def _count_unnegated(pattern: re.Pattern, text: str) -> int:
    """Counts distinct matches that no nearby formal or informal negation cancels."""
    return len({
        m.group(0).lower() for m in pattern.finditer(text)
        if not is_negated(text, m.start()) and not ENGLISH_PRAISE_NEG_RE.search(text[max(0, m.start() - 24): m.start()])
        and not re.search(r"\b(?:kurang|belum|blm)\s+(?:\w+\s+)?$", text[max(0, m.start() - 20): m.start()])
    })


def _score_clause(clause: str, aspect_polarities: list) -> Tuple[float, float]:
    """Returns (positive, negative) evidence of one contrast clause, capped so long praise lists do not dominate."""
    text = re.sub(r"\b(gak|ngga|nggak|engga|enggak)k+\b", r"\1", re.sub(r"([a-z])\1{2,}", r"\1", clause.lower()))
    concerns = sum(1 for _, polarity in aspect_polarities if polarity == "concern")
    favourable = {a for a, polarity in aspect_polarities if polarity == "high_trust"}
    negative = float(concerns) + _count_unnegated(DISCOMFORT_RE, text) * 0.5 + (1.0 if NO_EFFECT_RE.search(text) else 0.0)
    about_product = [
        m for pattern in (STRONG_NEGATIVE_RE, SEVERE_RE) for m in pattern.finditer(text)
        if not is_negated(text, m.start()) and not WORRY_RE.search(text[:m.start()]) and not OTHER_PRODUCT_RE.search(text[:m.start()])
    ]
    if about_product:
        negative += 1.0
    praise = count_positive_cues(text) + _count_unnegated(EXTRA_POSITIVE_RE, text)
    positive = min(2.0, 0.5 + 0.5 * praise) if praise else 0.0
    positive += 1.0 if _count_unnegated(STRONG_POSITIVE_RE, text) else 0.0
    if favourable & {"Keamanan", "Kehalalan", "Sertifikasi Halal", "BPOM", "Klaim Produk"}:
        positive += 0.5
    if not positive and "Kualitas" in favourable and re.search(r"\b(?:lengket|greasy|ketarik|cakey|kusam|jerawat|bruntusan)", text):
        positive += 0.5
    if concerns and not POSITIVE_RE.search(text):
        positive = min(positive, 0.5)
    if LUKEWARM_RE.search(text) and negative <= 1.0:
        return max(positive, 0.5), 0.5
    return positive, min(3.0, negative)


def assign_text_sentiment_label(raw_text: str, asp: Optional[Dict[str, Any]] = None) -> str:
    """Assigns 'Positif', 'Netral', or 'Negatif' from the balance of praise and complaint in the text."""
    if asp is None:
        asp = extract_review_communication_aspects(raw_text, reg=analyze_halal_and_safety_sentences(raw_text))
    positive = negative = 0.0
    for record in asp["clauses"]:
        clause_positive, clause_negative = _score_clause(record["clause"], record["aspect_polarities"])
        positive += clause_positive
        negative += clause_negative
    total = positive + negative
    if total == 0:
        return "Netral"
    lean = (positive - negative) / total
    if lean >= LEAN_THRESHOLD:
        return "Positif"
    return "Negatif" if lean <= -LEAN_THRESHOLD else "Netral"
