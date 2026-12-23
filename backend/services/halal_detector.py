"""
Contextual Sentence-Level Halal, BPOM, and Hazardous Ingredient Detector.
Strictly prevents meaning-flattening: generic praise ('bagus', 'ori', 'segel', 'aman')
and idioms ('susuk halal', 'uang halal', 'halal bihalal') NEVER trigger Halal or BPOM claims (<= 256 LOC).
"""

import html
import re
from typing import Any, Dict, List, Optional

SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")

# Disqualifying figurative, idiomatic, or unrelated uses of the word 'halal'
HALAL_IDIOM_OR_UNRELATED_RE = re.compile(
    r"\bsusuk\s+halal\b"
    r"|\bhalal\s*bi\s*halal\b"
    r"|\b(?:uang|duit|gaji|rezeki|rejeki|nafkah|penghasilan|harga|racun)\b.{0,20}\bhalal(?:nya)?\b"
    r"|\bhalal(?:nya)?\b.{0,20}\b(?:uang|duit|gaji|rezeki|rejeki|nafkah|penghasilan)\b"
    r"|\b(?:muka|mukaku|wajah|wajahku|kulit|kulitku)\b.{0,18}\b(?:tidak|tdk|gak|ga|gk|ngga|nggak|kurang)\s+halal\b"
    r"|\b(?:halalin|dihalalin|menghalalkan)\b"
    r"|\b(?:brand|merek|merk|produk)\s+halal\s+(?:lain|sebelah)\b",
    re.IGNORECASE,
)

# Reassurance / emphasis phrases containing 'ragu' or 'hanya' that must NOT trigger Halal doubt
HALAL_NON_DOUBT_RE = re.compile(
    r"\b(?:gak|ga|gk|tidak|tdk|tak|nggak|ngga|enggak)\s+(?:(?:perlu|usah|ada|bakal|akan)\s+)?(?:ragu|diragukan|meragukan|khawatir)"
    r"|\b(?:gak|ga|gk|tidak|tdk|tak|nggak|ngga|enggak|bukan)\s+(?:hanya|cuma|cuman|sekedar|sekadar)\s+(?:halal|ada\s+halal)\b",
    re.IGNORECASE,
)

HALAL_TARGET = (
    r"(?:logo\s+halal|label\s+halal|sertifikat\s+halal|sertifikasi\s+halal|kehalalan|"
    r"status\s+halal|klaim\s+halal|halal\s+mui|halal\s+bpjph|halalnya|halal)"
)

# Genuine Halal doubt / question patterns in a sentence about the cosmetic product (never crossing clause breaks)
HALAL_DOUBT_RE = re.compile(
    rf"\b(?:belum|blm|tidak|tdk|tak|gak|ga|gk|ngga|nggak|enggak|tanpa)\s+"
    rf"(?:ada\s+|punya\s+|memiliki\s+|ber(?:logo|label|sertifikat)?\s+|tercantum\s+|tertulis\s+|"
    rf"jelas\s+|tau\s+|tahu\s+|yakin\s+|pasti\s+|terdaftar\s+|resmi\s+)?{HALAL_TARGET}\b"
    rf"|\b(?:ragu|meragukan|diragukan|pertanyakan|mempertanyakan)\b[^,.;:!\n]{{0,18}}\b{HALAL_TARGET}\b"
    rf"|\b(?:(?:logo|label|sertifikat|sertifikasi|status|klaim)\s+(?:halal|mui|bpjph)|kehalalan|halalnya)(?:nya)?\s*"
    rf"(?:belum|blm|tidak|tdk|tak|gak|ga|gk|ngga|nggak|enggak|meragukan|diragukan|palsu|bodong|kurang\s+jelas)\b(?!\s+(?:sih|kan|ya)\b)"
    rf"|\b(?:apakah|beneran|benarkah)\b[^,.;:!\n]{{0,18}}\bhalal\b"
    rf"|\bhalal\s+(?:atau|apa)\s+(?:tidak|enggak|nggak|gak|ga|belum)\b",
    re.IGNORECASE,
)

# Genuine Halal affirmation / worship-safe product patterns in a sentence
HALAL_AFFIRMATION_RE = re.compile(
    r"\b(?:sertifikat|sertifikasi|bersertifikat|bersertifikasi|logo|berlogo|label|berlabel|jaminan|terjamin|terdaftar|resmi)\s+"
    r"(?:(?:ber\s*)?bpom\s+(?:dan|&|serta)\s+)?(?:halal|mui|bpjph|lppom)\b"
    r"|\bhalal\s+(?:mui|bpjph|lppom|dan\s+bpom|&\s*bpom|certified)\b"
    r"|\b(?:produk|produknya|kosmetik|skincare|makeup|make\s+up|lip\s*cream|lipstik|cushion|bedak|serum|krim|cream|"
    r"parfum|cologne|mist|bahan|bahannya|komposisi|formulanya|brand|merek)\b"
    r"[^,.;:!\n]{0,25}\b(?:sudah|udah|ini|juga|pasti|jelas|klaimnya|berlabel)?\s*halal(?:\s*nya)?\b"
    r"|\b(?:sudah|udah|karena|pastinya|alhamdulillah|tentunya|jelas|terbukti)\s+"
    r"(?:ada\s+)?(?:(?:ber\s*)?bpom\s+(?:dan|&|serta)\s+)?halal(?:\s*nya)?\b"
    r"|\bhalal,?\s+(?:dan|&|serta|jadi|sehingga|buat|untuk)\s+(?:aman|bpom|tenang|nyaman|dipakai|kulit|wajah|bibir|muslimah)\b"
    r"|\b(?:wudhu|wudu|sholat|salat)\s*friendly\b"
    r"|\b(?:sah|aman|nyaman|tembus\s+air)\s+(?:buat|untuk|dipakai|saat|waktu)\s+(?:wudhu|wudu|sholat|salat|ibadah)\b",
    re.IGNORECASE,
)

HYPOTHETICAL_OTHER_PRODUCT_RE = re.compile(
    r"\b(?:daripada|ketimbang|takut\s+pakai|hindari)\s+(?:produk|krim|skincare)\s+(?:lain|abal|yang)\s+"
    r"(?:belum|tidak|tanpa)\s+(?:ada\s+)?(?:bpom|halal)",
    re.IGNORECASE,
)

BPOM_DOUBT_RE = re.compile(
    r"\b(?:belum|blm|tidak|tdk|tak|gak|ga|gk|ngga|nggak|tanpa|ragu)\b"
    r".{0,24}\b(?:terdaftar\s+(?:di\s+)?)?(?:nomor\s+|no\s+|izin\s+|kode\s+|barcode\s+)?(?:bpom|bpon|pom\s+na|izin\s+edar)(?:nya)?\b"
    r"|\b(?:bpom|bpon|nomor\s+pom|izin\s+edar)(?:nya)?\b.{0,22}\b(?:tidak\s+terdaftar|tidak\s+muncul|gak\s+muncul|nggak\s+ada|palsu|bodong|dicabut|meragukan|diragukan)\b",
    re.IGNORECASE,
)

BPOM_AFFIRMATION_RE = re.compile(
    r"\b(?:bpom|bpon|pom\s+na|nomor\s+pom|no\s+pom|izin\s+edar\s+bpom)\b",
    re.IGNORECASE,
)

HAZARD_TERMS = (
    "merkuri", "mercury", "hidrokuinon", "hydroquinone", "etiket biru",
    "steroid", "abal-abal", "krim abal", "produk palsu", "barang palsu", "barang kw", "overclaim",
)
HAZARD_RE = re.compile(r"\b(?:" + "|".join(re.escape(t) for t in sorted(HAZARD_TERMS, key=len, reverse=True)) + r")\b", re.IGNORECASE)
HAZARD_NEGATION_END_RE = re.compile(
    r"(?:"
    r"\b(?:bebas|tanpa|tidak|tdk|tak|gak|ga|gk|nggak|ngga|enggak|engga|ndak|bukan|anti|nol|no|free|non)\s+"
    r"(?:ada\s+|mengandung\s+|pakai\s+|pake\s+|termasuk\s+|terbukti\s+|terkesan\s+|pernah\s+|bikin\s+|yang\s+|yg\s+)?"
    r"|\b(?:bebas|tanpa|tidak\s+mengandung|aman\s+dari|free|non)\b[^,.;:!\n]{0,28}"
    r"|\b(?:jangan\s+beli|hindari)\s+(?:yang\s+|yg\s+|produk\s+|krim\s+)?"
    r"|\b(?:dulu|sebelumnya|bekas|akibat|karena\s+krim|era\s+gempuran)\b[^,.;:!\n]{0,32}"
    r")$",
    re.IGNORECASE,
)


def split_review_sentences(raw_text: str) -> List[str]:
    """Splits review text into clean sentences while keeping original wording intact."""
    cleaned = re.sub(r"[ \t]+", " ", str(raw_text or "")).strip()
    if not cleaned:
        return []
    parts = [s.strip() for s in SENTENCE_SPLIT_RE.split(cleaned) if s and s.strip()]
    return parts


def _has_unnegated_hazard(sentence_lower: str) -> bool:
    """Returns True when a sentence mentions hazardous/counterfeit terms without preceding negation."""
    for m in HAZARD_RE.finditer(sentence_lower):
        prefix = sentence_lower[max(0, m.start() - 42): m.start()]
        if not HAZARD_NEGATION_END_RE.search(prefix):
            return True
    return False


def analyze_halal_and_safety_sentences(raw_text: str) -> Dict[str, Any]:
    """
    Analyzes a review sentence-by-sentence for genuine product Halal claims/doubts,
    genuine BPOM registration claims/doubts, and unnegated hazardous/counterfeit doubts.
    """
    sentences = split_review_sentences(raw_text)
    halal_sentences: List[str] = []
    bpom_sentences: List[str] = []
    has_halal_aff, has_halal_dbt = False, False
    has_bpom_aff, has_bpom_dbt = False, False
    has_hazard = False

    for sent in sentences:
        s_low = sent.lower()
        s_scoped = HYPOTHETICAL_OTHER_PRODUCT_RE.sub(" ", HALAL_IDIOM_OR_UNRELATED_RE.sub(" ", s_low))

        # 1. Contextual Halal check on this exact sentence
        s_doubt = HALAL_NON_DOUBT_RE.sub(" ", s_scoped)
        if HALAL_DOUBT_RE.search(s_doubt):
            has_halal_dbt = True
            halal_sentences.append(sent)
        elif HALAL_AFFIRMATION_RE.search(s_scoped):
            has_halal_aff = True
            halal_sentences.append(sent)

        # 2. Contextual BPOM check on this exact sentence
        bpom_scoped = HYPOTHETICAL_OTHER_PRODUCT_RE.sub(" ", s_low)
        if BPOM_DOUBT_RE.search(bpom_scoped):
            has_bpom_dbt = True
            bpom_sentences.append(sent)
        elif BPOM_AFFIRMATION_RE.search(bpom_scoped):
            has_bpom_aff = True
            bpom_sentences.append(sent)

        # 3. Unnegated hazardous ingredient / counterfeit / overclaim check
        if _has_unnegated_hazard(s_low):
            has_hazard = True

    halal_polarity: Optional[str] = "doubt" if has_halal_dbt else ("affirmation" if has_halal_aff else None)
    bpom_polarity: Optional[str] = "doubt" if has_bpom_dbt else ("affirmation" if has_bpom_aff else None)

    return {
        "has_halal_sentence": len(halal_sentences) > 0,
        "halal_sentences": halal_sentences,
        "halal_polarity": halal_polarity,
        "has_bpom_sentence": len(bpom_sentences) > 0,
        "bpom_sentences": bpom_sentences,
        "bpom_polarity": bpom_polarity,
        "has_hazard_doubt": has_hazard,
    }


def highlight_halal_sentences_html(raw_text: str) -> str:
    """Escapes HTML safely and wraps ONLY verified genuine Halal sentences in a dedicated highlight tag."""
    text_str = str(raw_text or "").strip()
    if not text_str:
        return ""
    analysis = analyze_halal_and_safety_sentences(text_str)
    escaped_full = html.escape(text_str, quote=False)
    if not analysis["has_halal_sentence"]:
        return escaped_full

    for sent in sorted(set(analysis["halal_sentences"]), key=len, reverse=True):
        esc_sent = html.escape(sent, quote=False)
        cls = "halal-sentence-highlight is-doubt" if analysis["halal_polarity"] == "doubt" else "halal-sentence-highlight"
        escaped_full = escaped_full.replace(esc_sent, f'<mark class="{cls}">{esc_sent}</mark>')
    return escaped_full
