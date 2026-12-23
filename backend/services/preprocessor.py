"""
Text Preprocessing Service for Halal Cosmetics NLP.
Handles lowercasing, regex cleaning (URLs, mentions, unicode & colon-code emojis, numbers),
slang word normalization, and dataset transformation (<= 256 LOC).
"""

import re
from typing import Dict, Tuple

import pandas as pd

# Dictionary for Indonesian slang / informal words normalization
SLANG_DICTIONARY: Dict[str, str] = {
    "tdk": "tidak", "gak": "tidak", "ga": "tidak", "gk": "tidak", "ngga": "tidak", "nggak": "tidak", "g": "tidak",
    "bgt": "banget", "bgtu": "begitu", "ori": "original", "orig": "original",
    "tp": "tapi", "tpi": "tapi", "ttp": "tetap", "dpt": "dapat", "dapet": "dapat",
    "n": "dan", "dn": "dan", "klo": "kalau", "kalo": "kalau", "utk": "untuk",
    "dr": "dari", "sdh": "sudah", "udah": "sudah", "blm": "belum", "belummm": "belum",
    "krn": "karena", "krna": "karena", "bkin": "bikin", "gmn": "bagaimana", "sy": "saya",
    "scr": "secara", "hrg": "harga", "paking": "packaging", "bgs": "bagus",
    "rekomended": "recommended", "rekomen": "recommended", "recomended": "recommended",
    "blanja": "belanja", "seller": "penjual", "olshop": "toko online", "fast": "cepat",
    "fastresp": "respon cepat", "mumer": "murah meriah", "beneran": "benar", "kmrn": "kemarin",
}

# Mapping for unicode emoticons & emojis to sentiment-rich Indonesian words
EMOTICON_SENTIMENT_MAP: Dict[str, str] = {
    "👍": " bagus ", "😍": " suka ", "❤️": " cinta ", "⭐": " bintang ",
    "😊": " senang ", "🥰": " suka ", "🔥": " terbaik ", "💯": " sempurna ",
    "👎": " buruk ", "😡": " kecewa ", "😭": " sedih ", "🤮": " buruk ",
    "💔": " kecewa ", "💩": " buruk ", ":)": " senang ", ":-)": " senang ",
    ":(": " kecewa ", ":-(": " kecewa ",
}

# Mapping for demojized ':emoji_name:' text codes (found in e-commerce datasets)
COLON_EMOJI_SENTIMENT_RULES: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r":thumbs_up[a-z0-9_-]*:", re.IGNORECASE), " bagus "),
    (re.compile(r":thumbs_down[a-z0-9_-]*:", re.IGNORECASE), " buruk "),
    (re.compile(r":(?:smiling_face_with_heart|heart_eyes)[a-z0-9_-]*:", re.IGNORECASE), " suka "),
    (re.compile(r":(?:red_heart|sparkling_heart|growing_heart|two_hearts):", re.IGNORECASE), " cinta "),
    (re.compile(r":(?:enraged|pouting|angry)_face:", re.IGNORECASE), " kecewa "),
    (re.compile(r":(?:loudly_crying|crying|weary|frowning|disappointed|pensive)_face:", re.IGNORECASE), " sedih "),
)
ANY_COLON_EMOJI_RE = re.compile(r":[a-zA-Z0-9_+-]{2,}:")


def convert_emoticons_to_sentiment_words(text: str) -> str:
    """Converts ':emoji_name:' codes FIRST (preventing ':)' inside ':emoji:)' collisions), then unicode emojis."""
    if not isinstance(text, str):
        return ""
    for pattern, word in COLON_EMOJI_SENTIMENT_RULES:
        text = pattern.sub(word, text)
    text = ANY_COLON_EMOJI_RE.sub(" ", text)
    for emo, word in EMOTICON_SENTIMENT_MAP.items():
        if emo in text:
            text = text.replace(emo, word)
    return text


DOMAIN_TYPO_PATTERNS: Tuple[Tuple[re.Pattern, str], ...] = (
    (re.compile(r"\bbpon\b"), "bpom"), (re.compile(r"\bbpommm+\b"), "bpom"),
    (re.compile(r"\bhalalll*\b"), "halal"), (re.compile(r"\bbaguusss*\b"), "bagus"),
    (re.compile(r"\bmurahhh*\b"), "murah"), (re.compile(r"\bterdaftarrr*\b"), "terdaftar"),
    (re.compile(r"\borii*\b"), "original"), (re.compile(r"\brekomendedd*\b"), "recommended"),
)
ELONG_RE = re.compile(r"([a-zA-Z])\1{2,}")
URL_MENTION_RE = re.compile(r"https?://\S+|www\.\S+|@\w+")
HASHTAG_RE = re.compile(r"#(\w+)")
NON_ALPHA_RE = re.compile(r"[^a-zA-Z\s]")
WS_RE = re.compile(r"\s+")


def correct_indonesian_typos(text: str) -> str:
    """Corrects common Indonesian typos, character elongation, and cosmetic/BPOM domain typos."""
    if not isinstance(text, str):
        return ""
    text = text.lower()
    for pat, repl in DOMAIN_TYPO_PATTERNS:
        text = pat.sub(repl, text)
    return ELONG_RE.sub(r"\1", text)


def clean_indonesian_text(text: str) -> str:
    """Cleans raw Indonesian review text by removing URLs, mentions, colon-emojis, digits, and symbols."""
    if not isinstance(text, str):
        return ""
    text = ANY_COLON_EMOJI_RE.sub(" ", text).lower()
    text = URL_MENTION_RE.sub(" ", text)
    text = HASHTAG_RE.sub(r" \1 ", text)
    text = NON_ALPHA_RE.sub(" ", text)
    return WS_RE.sub(" ", text).strip()


def normalize_slang_words(text: str) -> str:
    """Normalizes informal Indonesian words to formal standard Indonesian text."""
    words = text.split()
    return " ".join(SLANG_DICTIONARY.get(w, w) for w in words)


def preprocess_text(text: str) -> str:
    """Full text preprocessing pipeline for a single string (emoticons + cleaning + slang)."""
    with_emo = convert_emoticons_to_sentiment_words(text)
    return normalize_slang_words(clean_indonesian_text(with_emo))


def preprocess_text_advanced(text: str) -> str:
    """Advanced preprocessing pipeline with emoticon conversion, typo correction, cleaning, and slang."""
    text_with_emo = convert_emoticons_to_sentiment_words(text)
    typo_corrected = correct_indonesian_typos(text_with_emo)
    cleaned = clean_indonesian_text(typo_corrected)
    return normalize_slang_words(cleaned)


def preprocess_review_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Preprocesses a DataFrame containing raw review texts and adds a 'teks_bersih' column."""
    df = df.copy()
    if "teks_ulasan" in df.columns:
        df["teks_bersih"] = df["teks_ulasan"].apply(lambda t: preprocess_text_advanced(str(t)))
    return df


# Shared text helpers used at runtime (moved from the data-collection modules, 2026-12-19)
READ_MORE_RE = re.compile(r"\s*(?:\.{2,}|…)?\s*read\s*more\s*$", re.IGNORECASE)
INLINE_READ_MORE_RE = re.compile(r"\s*(?:\.{2,}|…)\s*read\s*more\b", re.IGNORECASE)


def clean_truncation_artifact(text: str) -> str:
    """Replaces '... Read more' truncation artifacts with a clean single ellipsis '…' (Sub-opsi 2A)."""
    if not isinstance(text, str) or not text:
        return ""
    cleaned = READ_MORE_RE.sub("…", text.strip())
    cleaned = INLINE_READ_MORE_RE.sub("…", cleaned)
    cleaned = re.sub(r"\b(?:read\s*more)\b", "", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_text_key(text: str) -> str:
    """Canonical lowercase alphanumeric fingerprint for strict deduplication."""
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())

