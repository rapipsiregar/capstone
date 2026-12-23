"""
Multi-Indicator Text-Grounded 3-Class Trust Rubric.
Assigns 'Low Trust', 'Moderate Trust', or 'High Trust' purely from linguistic evidence
in the review text (zero star-rating shortcut leakage, zero aspect forcing) (<= 256 LOC).
"""

import re
from typing import Any, Dict, Optional, Tuple

from backend.services.halal_detector import analyze_halal_and_safety_sentences

TRUST_LABELS: Tuple[str, str, str] = ("Low Trust", "Moderate Trust", "High Trust")
TRUST_LABEL_TO_ID: Dict[str, int] = {"Low Trust": 0, "Moderate Trust": 1, "High Trust": 2}
TRUST_ID_TO_LABEL: Dict[int, str] = {0: "Low Trust", 1: "Moderate Trust", 2: "High Trust"}

UNTESTED_OR_COURIER_ONLY_RE = re.compile(
    r"\b(?:belum|blm|baru\s+mau)\s+(?:di\s*)?(?:coba|cobain|pakai|pake|dicoba|dipakai|dipake|tes)\b|\bpreloved\b|\bminat\s+(?:bisa\s+)?dm\b", re.I,
)

SEVERE_DISTRUST_TERMS: Tuple[str, ...] = (
    "kapok", "menyesal", "nyesel", "berhenti pakai", "stop pakai", "kecewa berat", "mengecewakan", "kecewa banget", "kecewa", "disappointed",
    "zonk", "tidak merekomendasikan", "gak rekomen", "ga rekomen", "nggak rekomen", "jangan beli", "rugi beli", "buang aja", "palsu",
    "overclaim", "bohong", "tidak sesuai klaim", "gak sesuai klaim", "ga sesuai klaim", "tidak sesuai ekspektasi", "ga sesuai ekspektasi",
    "ga sesuai ekspetasi", "malah bruntusan", "malah beruntusan", "malah muncul", "jerawat makin", "jerawat nambah", "malah nambah",
    "tidak ada efek sama sekali", "tidak melembapkan sama sekali", "tidak melembabkan sama sekali",
)

ADVERSE_REACTION_TERMS: Tuple[str, ...] = (
    "breakout", "bruntusan", "beruntusan", "iritasi", "alergi", "gatal", "gatel", "perih", "cekit", "nyelekit", "terbakar",
    "mengelupas", "ngelupas", "bengkak", "ruam", "malah jerawatan", "bikin jerawatan", "muncul jerawat", "malah kusam", "bikin kusam",
    "bocor", "pecah", "rusak", "tumpah", "tidak cocok", "gak cocok", "ga cocok", "nggak cocok", "tdk cocok", "tidak ngaruh",
    "gak ngaruh", "ga ngaruh", "nggak ngaruh", "tidak mempan", "patchy parah", "cakey parah", "oksidasi parah",
)

SKIN_HEAT_OR_RED_RE = re.compile(r"\b(?:kulit|wajah|muka|pipi|bibir|mata)\b.{0,22}\b(?:panas|merah|kemerahan)\b|\b(?:bikin|jadi|terasa|rasa)\s+(?:panas|perih|merah|kemerahan)\b", re.I)

MODERATE_HEDGE_TERMS: Tuple[str, ...] = (
    "biasa saja", "biasa aja", "standar aja", "b aja", "so so", "lumayan", "cukup oke", "cukup bagus", "kurang nampol", "kurang maksimal",
    "kurang lembap", "kurang melembapkan", "kurang mencerahkan", "kurang tahan", "cepat hilang", "cepat luntur", "agak lengket",
    "agak berat", "agak kering", "agak lama", "agak perih", "belum kelihatan", "belum terlihat", "belum terlalu", "masih ragu",
    "cocok cocokan", "cocok-cocokan", "sayangnya", "minusnya", "kekurangannya", "kurangnya", "tapi kurang", "tapi agak", "tapi belum",
    "namun kurang", "cuma agak", "cuma kurang", "so far", "baru coba", "semoga cocok",
)

POSITIVE_TRUST_TERMS: Tuple[str, ...] = (
    "cocok", "cocokk", "bagus", "baguss", "suka", "sukaa", "cinta", "love", "favorit", "holy grail", "andalan", "ampuh", "efektif",
    "melembapkan", "melembabkan", "lembap", "lembab", "lembabnya", "lembapnya", "ngelembabin", "ngelembapin", "mencerahkan", "cerah", "cerahan",
    "glowing", "halus", "lembut", "lembutt", "ringan", "meresap", "menyerap", "nyerep", "nyerap", "nyaman", "tahan lama", "awet", "pigmented",
    "flawless", "aman", "tenang", "repurchase", "beli lagi", "repeat order", "worth it", "recommended", "rekomen", "puas", "adem", "segar", "seger",
    "fresh", "menenangkan", "calming", "soothing", "bersih", "kenyal", "plumpy", "kempes", "mereda", "sembuh", "membaik", "terhidrasi", "hydrate",
    "menyegarkan", "manjur", "works", "membantu", "alhamdulillah", "mantul", "mantap", "enak", "juara", "gentle",
)

NEGATION_CUES: Tuple[str, ...] = (
    "tidak ", "tdk ", "tak ", "gak ", "ga ", "gk ", "ngga ", "nggak ", "enggak ", "engga ",
    "bukan ", "tanpa ", "bebas ", "anti ", "no ", "non ", "free ", "minim ",
    "meredakan ", "mengurangi ", "hilang", "mengatasi ", "sembuh", "reda ", "kalem",
    "dulu ", "produk lain", "krim lain", "brand lain", "merk lain", "sebelumnya",
)
CAUSAL_OR_HEALING_RE = re.compile(
    r"\b(?:(?:tidak|tdk|tak|gak|ga|gk|ngga|nggak|tanpa|bebas|anti)\s+(?:bikin|membuat|menyebabkan)"
    r"|bantu|membantu|sembuhin|menyembuhkan|obatin|mengobati|meredakan|mengurangi|mengatasi"
    r"|kalau\s+lagi|kalo\s+lagi|saat\s+muncul)\b",
    re.IGNORECASE,
)
HEALING_SUFFIX_CUES: Tuple[str, ...] = (
    "hilang", "ilang", "ilg", "kempes", "mereda", "reda", "sembuh", "membaik", "berkurang", "mendingan",
)


def _compile_terms_re(terms: Tuple[str, ...]) -> re.Pattern:
    """Compiles a whole-word regex matching longer phrases first."""
    ordered = sorted(terms, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(t) for t in ordered) + r")\b")


SEVERE_RE = _compile_terms_re(SEVERE_DISTRUST_TERMS)
ADVERSE_RE = _compile_terms_re(ADVERSE_REACTION_TERMS)
POSITIVE_RE = _compile_terms_re(POSITIVE_TRUST_TERMS)
HEDGE_RE = re.compile("|".join(re.escape(t) for t in sorted(MODERATE_HEDGE_TERMS, key=len, reverse=True)))
POS_NEG_ONLY = (
    "tidak ", "tdk ", "tak ", "gak ", "ga ", "gk ", "ngga ", "nggak ", "kurang ", "belum ", "blm ",
    "berharap ", "ekspektasi ", "kirain ", "reviewnya ", "riview nya ",
)


def count_unnegated_cues(text_lower: str, pat: re.Pattern, window: int = 22) -> int:
    """Counts unique regex matches not directly negated, healed, or inside a 'ga bikin ...' clause."""
    seen = set()
    for m in pat.finditer(text_lower):
        tok = m.group(0)
        if tok in seen:
            continue
        near_pre = re.split(r"[,.;!?]", text_lower[max(0, m.start() - window): m.start()])[-1]
        wide_pre = re.split(r"[.!?;]", text_lower[max(0, m.start() - 50): m.start()])[-1]
        clause_suf = re.split(r"[.!?;]", text_lower[m.end(): m.end() + 32])[0]
        if (
            not any(neg in near_pre for neg in NEGATION_CUES)
            and not CAUSAL_OR_HEALING_RE.search(wide_pre)
            and not any(h in clause_suf for h in HEALING_SUFFIX_CUES)
        ):
            seen.add(tok)
    return len(seen)


def count_positive_cues(text_lower: str) -> int:
    """Counts unique positive trust cues not directly negated or hypothetical within 28 characters."""
    seen = set()
    for m in POSITIVE_RE.finditer(text_lower):
        tok = m.group(0)
        if tok in seen:
            continue
        prefix = text_lower[max(0, m.start() - 28): m.start()]
        if not any(neg in prefix for neg in POS_NEG_ONLY):
            seen.add(tok)
    return len(seen)


def assign_text_trust_label(raw_text: str, reg: Optional[Dict[str, Any]] = None) -> str:
    """Determines 'Low Trust', 'Moderate Trust', or 'High Trust' purely from review text cues."""
    text_str = str(raw_text or "").strip()
    t_low = re.sub(r"([a-z])\1{2,}", r"\1", text_str.lower())
    if reg is None:
        reg = analyze_halal_and_safety_sentences(text_str)

    if reg["halal_polarity"] == "doubt" or reg["bpom_polarity"] == "doubt" or reg["has_hazard_doubt"]:
        return "Low Trust"
    if count_unnegated_cues(t_low, SEVERE_RE) >= 1:
        return "Low Trust"

    adverse_hits = count_unnegated_cues(t_low, ADVERSE_RE)
    if SKIN_HEAT_OR_RED_RE.search(t_low):
        if not any(n in t_low for n in ("meredakan", "mengurangi", "mereda", "bantu", "sembuh", "tidak panas", "gak panas", "nggak panas")):
            adverse_hits += 1

    pos_hits = count_positive_cues(t_low) + (1 if (reg["halal_polarity"] == "affirmation" or reg["bpom_polarity"] == "affirmation") else 0)
    hedge_hits = len(set(HEDGE_RE.findall(t_low)))

    if adverse_hits >= 2 or (adverse_hits == 1 and pos_hits == 0):
        return "Low Trust"
    if hedge_hits >= 1 or (adverse_hits == 1 and pos_hits >= 1):
        return "Moderate Trust"
    if pos_hits >= 1 and adverse_hits == 0 and hedge_hits == 0:
        return "High Trust"
    return "Moderate Trust"


def is_informative_training_row(raw_text: str, clean_text: str, label: str, rating: int, recommend: str) -> bool:
    """Excludes untested courier/preloved rows and blatant star-vs-text contradictions from ML splits."""
    if UNTESTED_OR_COURIER_ONLY_RE.search(raw_text) or len(clean_text.split()) < 5:
        return False
    not_rec = "does not recommend" in str(recommend or "").lower()
    if label == "High Trust" and (rating <= 2 or not_rec):
        return False
    if label == "Low Trust" and rating >= 4 and not not_rec:
        return False
    if label == "Moderate Trust" and (rating == 5 or rating <= 2 or not_rec):
        tl = re.sub(r"([a-z])\1{2,}", r"\1", str(raw_text or "").lower())
        if not HEDGE_RE.search(tl) and count_unnegated_cues(tl, ADVERSE_RE) == 0:
            return False
    return True
