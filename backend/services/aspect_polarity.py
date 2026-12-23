"""
Clause-Level Polarity Rules for Skin Problems and Product Flaws (Tabel 3.1 CD-3).
Decides whether an adverse word blames the product, or only describes skin that was already
troubled, skin that improved, a negated problem, or an unfulfilled worry (<= 256 LOC).
"""

import re

_NEG = (
    r"(?:tidak|tdk|tak|gak|gag|ga|gk|(?<!\d)(?<!\d\s)g|ngga|ngak|nggak|nggk|gx|enggak|engga|engg|ndak|nda|kagak|bukan|tanpa|bebas|anti|no|non|"
    r"not|free|minim|jarang|gada|gaada|gak?ada|ngg?ada|nggaada|nggakada|gabikin|gakbikin|nggabikin|gabuat|aman\s+dari|"
    r"(?:belum|blm|blom)(?:\s+(?:pernah|ada|nemu|ngerasa|muncul))?|dulu|sebelumnya)"
)
NEG_NEAR_RE = re.compile(rf"^.*\b{_NEG}\b(?P<gap>[^.!?;]{{0,36}})$", re.IGNORECASE)
NEG_LIST_RE = re.compile(
    rf"^.*\b{_NEG}\s+(?:ada|bikin|buat|membuat|menimbulkan|nimbulin|menyebabkan|pernah|terasa|terlalu)\b(?P<gap>[^.!?;]{{0,64}})$",
    re.IGNORECASE,
)
NEG_LIST_FUSED_RE = re.compile(
    r"^.*\b(?:gaada|gada|gakada|nggaada|nggakada|gabikin|tanpa|bebas)\b(?P<gap>[^.!?;]{0,64})$", re.IGNORECASE,
)
NEG_BREAK_RE = re.compile(r"\b(?:malah|malahan|justru|langsung|lgsg|cocok|tapi|tp|cuma|ilang|hilang|stop)\b", re.IGNORECASE)
NEG_TIGHT_RE = re.compile(
    rf"\b{_NEG}\s+(?:(?:ada|pernah|merasa|ngerasa|tanda\s?2|tanda-tanda|bikin|yang|yg|rasa|sampai|sampe|kok|begitu)\s+)*$",
    re.IGNORECASE,
)
WORRY_RE = re.compile(
    r"\b(?:takut|takutnya|khawatir|kuatir|was-was|kirain|kira|pikir|mikir|ragu|salah\s+pilih|biar|supaya|agar|prefer|lebih\s+suka|mencegah|cegah|daripada)\b[^.!?;,]{0,40}$",
    re.IGNORECASE,
)

SKIN_PROBLEM_RE = re.compile(
    r"\b(?:breakout|bruntusan|beruntusan|iritasi|alergi|gatal|gatel|bengkak|ruam|komedoan|jerawatan|jerawat|kemerahan|merah|terbakar)\b",
    re.IGNORECASE,
)
_HEAL_VERB = (
    r"(?:(?:meng?|ng|nge|di)?(?:hilang|ilang|reda|redain|atas|atasi|sembuh|obat|kering|kempes|usir|basmi|lawan|samar|pudar|tenang|"
    r"kurang|minimalis)(?:kan|in|i|ir)?|meredakan|ngeredain|ngredain|redain|mengurangi|ngurangi|ngurangin|menghilangkan|"
    r"memudarkan|menyembuhkan|nyembuhin|menenangkan|ngecalming|calming(?:in|kan)?|nyalmingin|menyamarkan|nyamarin|"
    r"membantu|ngebantu|ngebantuin|bantu|bantuin|membasmi|melawan|memperbaiki|penyelamat|nolongin|mengempeskan|ngempesin)"
)
HEAL_BEFORE_RE = re.compile(rf"^.*(?P<cue>\b{_HEAL_VERB})\b(?P<gap>[^.!?;]{{0,48}})$", re.IGNORECASE)
HEAL_AFTER_RE = re.compile(
    r"^(?P<gap>[^.!?;]{0,64}?)\b(?:hilang|ilang|ngilang|menghilang|ilg|gone|sirna|kempes|mengempes|mereda|reda|sembuh|membaik|"
    r"mendingan|berkurang|memudar|pudar|mengering|hempas|teratasi|minggat|pergi|kalem|terbantu|jarang|(?:ilang|hilang|ilng|sembuh)nya|"
    r"(?:nge|mem)?bantu(?:in)?(?:\s+banget)?)\b",
    re.IGNORECASE,
)
ONSET_RE = re.compile(
    r"^.*(?P<cue>\b(?:bikin|buat|jadi|menjadi|malah|malahan|muncul|timbul|menimbulkan|menyebabkan|makin|semakin|tambah|nambah|langsung|"
    r"lgsg|mulai|kena|keluar|tumbuh))\b[^.!?;,]{0,24}$",
    re.IGNORECASE,
)
STOPPED_USE_RE = re.compile(r"\b(?:stop|berhenti|berenti|stopped)\b", re.IGNORECASE)
PRIOR_CONDITION_RE = re.compile(
    r"\b(?:lagi|lg|masih|punya|masalah|tipe|jenis|cenderung|rentan|prone|gampang|mudah|sering|penyelamat|awalnya|biasanya|sempat|sempet|"
    r"bekas|untuk\s+(?:kulit|wajah|muka)?|(?:ampuh|bagus|cocok|efektif|works|ngaruh)\s+(?:untuk|buat))\s*(?:\w+\s+){0,3}$"
    r"|\b(?:waktu|saat|disaat|pas|kalo|kalau|klo|kl|ketika)\b(?!.{0,40}\b(?:pake|pakai|makai|dipake|dipakai|coba|nyoba|digosok|diaplikasikan)\b)"
    r"[^.!?;]{0,32}$"
    r"|\b(?:kulit|wajah|muka)\w*\s+(?:\w+\s+){0,2}(?:yang|yg)\s+(?:\w+\s+){0,4}$",
    re.IGNORECASE,
)

ALREADY_THERE_RE = re.compile(r"\b(?:pas|kalo|kalau|klo|waktu|saat)\s+(?:lagi|lg|ada)\s+(?:\w+\s+){0,2}$", re.IGNORECASE)
DULL_RE = re.compile(r"\bkusam\b", re.IGNORECASE)
DULL_ONSET_RE = re.compile(
    r"\b(?:bikin|jadi|malah|makin|semakin|tambah|tetep|tetap|masih|keliatan|kelihatan|terlihat)\b\s*(?:\w+\s+){0,3}$", re.IGNORECASE,
)
OUTSIDE_CAUSE_BEFORE_RE = re.compile(
    r"\b(?:haid|menstruasi|mens|hormon|hormonal|pms|begadang|cuaca)\b[^.!?;]{0,48}$", re.IGNORECASE,
)
OUTSIDE_CAUSE_AFTER_RE = re.compile(
    r"^\s*(?:\w+\s+){0,2}(?:kalo|kalau|klo|karena|karna|krn|gara-gara|pas|saat|efek)\s+(?:\w+\s+){0,3}"
    r"(?:panas|haid|menstruasi|mens|hormon|begadang|debu|stres|cuaca)", re.IGNORECASE,
)
OTHER_PRODUCT_RE = re.compile(
    r"\b(?:(?:produk|product|brand|merk|merek|skincare|serum|toner|cream|krim|moist\w*|sunscreen|pelembab|fw|oil)(?:nya)?\s+"
    r"(?:yang\s+|yg\s+)?(?:lain|lainnya|sebelumnya|luar)|biasanya|somethinc|wardah|emina|avoskin|scarlett|azarine|whitelab|skintific)\b"
    r"(?!.{0,60}\b(?:ini|yang\s+ini)\b)[^.!?;]{0,60}$",
    re.IGNORECASE,
)
OTHER_USER_RE = re.compile(
    r"\b(?:kalian|kamu|kalo|kalau|orang|mungkin|temen2?|yang\s+biasa)\s+(?:\w+\s+){0,2}(?:yang|yg)\b[^.!?;]{0,56}$", re.IGNORECASE,
)
IF_RE = re.compile(r"\b(?:kalo|kalau|klo|kl|jika|bila)\s+$", re.IGNORECASE)
FAST_GONE_RE = re.compile(r"^cepat\s+(?:hilang|pudar)$", re.IGNORECASE)
SKIN_SPOT_RE = re.compile(r"\b(?:jerawat|bekas|bruntusan|beruntusan|komedo|flek|noda|kemerahan)\w*\b[^.!?;]{0,30}$", re.IGNORECASE)
PACKAGING_NEAR_RE = re.compile(r"\b(?:kemasan|botol|packaging|jar)\w*\b[^.!?;,]{0,24}$", re.IGNORECASE)


def is_negated(text_lower: str, start_idx: int) -> bool:
    """Returns True if a nearby formal or informal negation still applies to the match at start_idx."""
    prefix = text_lower[max(0, start_idx - 84): start_idx]
    for pattern in (NEG_NEAR_RE, NEG_LIST_RE, NEG_LIST_FUSED_RE):
        match = pattern.search(prefix)
        if match and not NEG_BREAK_RE.search(match.group("gap")):
            return True
    return False


def adverse_blames_product(text_lower: str, start_idx: int, end_idx: int) -> bool:
    """Returns True if an unnegated adverse word is a reaction to the product, not prior or healing skin."""
    prefix = text_lower[max(0, start_idx - 84): start_idx]
    suffix = text_lower[end_idx: end_idx + 84]
    if WORRY_RE.search(prefix) or OUTSIDE_CAUSE_BEFORE_RE.search(prefix) or OUTSIDE_CAUSE_AFTER_RE.search(suffix):
        return False
    if OTHER_PRODUCT_RE.search(prefix):
        return False
    if not SKIN_PROBLEM_RE.search(text_lower[start_idx:end_idx]) or STOPPED_USE_RE.search(text_lower):
        return True
    healed = HEAL_AFTER_RE.search(suffix)
    if healed and not re.search(rf"\b(?:{_NEG}|malah|makin|kapan)\b", healed.group("gap")):
        return False
    onset, heal = ONSET_RE.search(prefix), HEAL_BEFORE_RE.search(prefix)
    if ALREADY_THERE_RE.search(prefix):
        return False
    if onset and (not heal or onset.start("cue") > heal.start("cue")):
        return True
    if heal and not NEG_BREAK_RE.search(heal.group("gap")) and not is_negated(prefix, heal.start("cue")):
        return False
    return not PRIOR_CONDITION_RE.search(prefix)


def _is_not_about_this_use(prefix: str) -> bool:
    """Returns True if the wording is a worry or talks about another product or another kind of user."""
    return any(rx.search(prefix) for rx in (WORRY_RE, OTHER_PRODUCT_RE, OTHER_USER_RE))


def flaw_blames_product(text_lower: str, start_idx: int, end_idx: int) -> bool:
    """Returns True if an inherent flaw word (sticky, dull, cakey, ...) is stated as the product's own flaw."""
    prefix = text_lower[max(0, start_idx - 84): start_idx]
    if is_negated(text_lower, start_idx) or _is_not_about_this_use(prefix):
        return False
    if DULL_RE.fullmatch(text_lower[start_idx:end_idx]):
        return bool(DULL_ONSET_RE.search(prefix)) and not PRIOR_CONDITION_RE.search(prefix[-24:])
    return True


def weak_praise_blames_product(text_lower: str, start_idx: int, end_idx: int) -> bool:
    """Returns True if 'kurang/tidak + quality' or 'terlalu + flaw' is not itself negated or only a worry."""
    prefix = text_lower[max(0, start_idx - 60): start_idx]
    phrase = text_lower[start_idx:end_idx]
    if NEG_TIGHT_RE.search(prefix) or IF_RE.search(prefix) or WORRY_RE.search(prefix) or OTHER_PRODUCT_RE.search(prefix):
        return False
    if phrase.endswith(("suka", "cocok")) and OTHER_USER_RE.search(prefix):
        return False
    listed = NEG_LIST_RE.search(prefix) if phrase.startswith("terlalu") else None
    if listed and not NEG_BREAK_RE.search(listed.group("gap")):
        return False
    if FAST_GONE_RE.match(phrase) and SKIN_SPOT_RE.search(prefix):
        return False
    return not (phrase.endswith("berat") and PACKAGING_NEAR_RE.search(prefix))
