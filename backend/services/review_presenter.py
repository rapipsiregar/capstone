"""
Reviewer Privacy Masking, Skin-Type Normalization, and Context-Aware Per-Review XAI Presenter.
Anchors PartitionSHAP attributions to negation-aware phrases in the review text (<= 256 LOC).
"""

import html
import re
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

import pandas as pd

from backend.services.aspect_lexicon import ACNE_EFFICACY_RE
from backend.services.communication_aspects import split_contrast_clauses
from backend.services.halal_detector import analyze_halal_and_safety_sentences, split_review_sentences
from backend.services.xai_explainer import _is_meaningful

_AGE_OR_GENERIC_RE = re.compile(r"\d|\b(?:under|over|tahun|thn|age|umum|nan|none)\b", re.IGNORECASE)
_EMOJI_STRIP_RE = re.compile(r"[\U0001F000-\U0010FFFF\u2600-\u27BF\uFE00-\uFE0F\u200D\uE000-\uF8FF]")
_PAST_CONTEXT_RE = re.compile(r"\b(?:waktu\s+itu|sebelum\s+beli|sebelumnya|dulu\s+pas|awalnya\s+lagi)\b[^,.;]{0,24}$", re.I)
_GOOD_REGRET_RE = re.compile(r"\bnyesel\s+baru\s+(?:coba|nyoba|nyobain|beli|tau|tahu)\b", re.IGNORECASE)

_NEGATED_FLAW_RE = re.compile(
    r"\b(?:gak|ga|gk|nggak|ngga|enggak|engga|tidak|tdk|tak|tanpa|bebas|anti|minim|gabikin|gakbikin|nggabikin)\s+"
    r"(?:(?:bikin|membuat|ngebuat|buat|terasa|berasa|kelihatan|keliatan|terlihat|gampang|mudah|jadi|ada)\s+)?"
    r"(?:(?:di\s+)?(?:wajah|kulit|muka|bibir|mata|hidung)\s+)?"
    r"(?:keabuan|abu[\s-]*abu|abu2|dempul|cakey|patchy|lengket|greasy|kering|ketarik|kusam|iritasi|perih|panas|"
    r"gatal|gatel|bruntusan|beruntusan|brentusan|jerawat(?:an)?|breakout|komedo(?:an)?|oksidasi|oxide|"
    r"white\s*cast|flashback|kilap|minyak(?:an)?|berminyak|over\s*claim|mengelupas|ngelupas|geser|luntur|tebel|tebal|berat)\b",
    re.IGNORECASE,
)

_NEGATED_POS_OR_ONSET_FLAW_RE = re.compile(
    r"\b(?:kurang|gak|ga|gk|nggak|ngga|enggak|engga|tidak|tdk|tak|belum|blm)\s+"
    r"(?:(?:begitu|terlalu|bisa|malah)\s+)?"
    r"(?:cocok|suka|nyaman|halus|alus|lembut|ringan|lembab|lembap|melembabkan|melembapkan|cerah|mencerahkan|"
    r"meresap|menyerap|nyerep|tahan(?:\s+lama|\s+minyak)?|awet|bagus|oke|ampuh|efektif|manjur|ngaruh|ngefek|"
    r"pigmented|coverage|worth\s*it|rapi|aman|ramah|jelas|lengkap|terjangkau)\b"
    r"|\b(?:agak|terlalu|mudah|gampang|cepat|langsung|nimbulin|menimbulkan|muncul(?:in)?)\s+"
    r"(?:(?:terlihat|kelihatan|keliatan|muncul|bikin|jadi)\s+)?"
    r"(?:keputihan|cemong|kering|ketarik|lengket|berminyak|minyakan|retak|ancur|hancur|pecah|bocor|penyok|"
    r"luntur|hilang|pudar|habis|komedo(?:an)?|bruntusan|beruntusan|brentusan|jerawat(?:an)?|iritasi|perih|"
    r"panas|gatal|gatel|mengelupas|ngelupas|kemerahan|kusam|abu[\s-]*abu|abu2|dempul|cakey|patchy|oksidasi|"
    r"flashback|mahal|menyengat|kasar)\b",
    re.IGNORECASE,
)

_STANDALONE_FLAW_RE = re.compile(
    r"\b(?:flashback(?:\s+parah)?|komedoan|bruntusan|beruntusan|brentusan|iritasi|alergi|perih|cekit|nyelekit|"
    r"panas|gatal|gatel|bengkak|ruam|jerawatan|breakout|mengelupas|ngelupas|ketarik|lengket|greasy|kusam|"
    r"cakey|patchy|dempul|keabuan|oksidasi|white\s*cast|bocor|pecah|penyok|macet|over\s*claim|merkuri|mercury|"
    r"hidrokuinon|bahaya|produk\s+palsu|barang\s+palsu|abal-abal|kecewa|mengecewakan|zonk|boros|mahal|menyengat)\b",
    re.IGNORECASE,
)

_STANDALONE_POS_RE = re.compile(
    r"\b(?:packaging(?:nya)?\s+bagus|kemasan(?:nya)?\s+(?:cantik|bagus|rapi|aman)|packing(?:nya)?\s+(?:aman|rapi)|"
    r"pengiriman(?:nya)?\s+cepat|fast\s*respon(?:s|se)?|harga(?:nya)?\s+(?:terjangkau|murah)|"
    r"lumayan\s+(?:awet|halus|lembab|lembap|oke|bagus)|tahan\s+lama|"
    r"(?:cepat|gampang|mudah)\s+(?:meresap|menyerap|nyerep|dibawa|dibaurkan|diratakan|diaplikasikan|diblend|menyatu|nyatu|dibilas)|"
    r"nyaman\s+di\s*gunakan|cocok\s+di\s*gunakan|sesuai\s+(?:klaim|kebutuhan|ekspektasi)|worth\s*it|"
    r"highly\s+recommended|teruji\s+klinis|terfavorit|favorit|rekomen|recommended|terjangkau|murah|ringan|halus|"
    r"lembut|nyaman|cocok|aman|lembab|lembap|melembabkan|melembapkan|lembabin|nyerep|meresap|menyerap|cerah|"
    r"mencerahkan|glowing|kenyal|plumpy|segar|seger|adem|calming|soothing|bersih|mulus|rapi|responsif|ramah|"
    r"ampuh|efektif|manjur|cantik|baguss?|enak|suka|awet|praktis|dibaurkan|diratakan|diaplikasikan|diblend)\b",
    re.IGNORECASE,
)

_NON_DRIVER_WORDS: Set[str] = {
    "dapat", "dapet", "sendiri", "hampir", "seharian", "selain", "gunakan", "digunakan", "pemakaian", "aplikasi",
    "pertama", "kedua", "kurleb", "sekitar", "biasanya", "akhirnya", "sebenernya", "sebenarnya", "pokoknya",
    "pokonya", "bangt", "bener", "beneran", "gays", "guys", "ohya", "hiks", "hiksss", "wah", "dehh", "kuu", "kuuu",
    "yanh", "nyah", "somehow", "makan", "tempat", "satu", "dua", "tiga", "coba", "nyobain", "preloved", "shopeepay",
    "thankyou", "freeongkir", "sayang", "sayangnya", "minusnya", "bedak", "bedaknya", "powder", "powdernya",
    "pressed", "translucent", "transclusent", "tansparant", "transparan", "cushion", "cushionnya", "mist", "serum",
    "toner", "cream", "sunscreen", "sunscren", "skincare", "makeup", "tekstur", "teksturnya", "warna", "warnanya",
    "harga", "harganya", "ukuran", "ukurannya", "semprotan", "semprotannya", "katup", "botol", "botolnya", "puff",
    "puffnya", "spons", "cermin", "packednya", "packaging", "packagingnya", "kemasan", "kemasannya", "prodaknya",
    "kulitnya", "kukit", "mata", "hidung", "bibir", "glycerin", "hyaluronic", "hydrating", "hydraiting", "salicylic",
}


def mask_reviewer_name(author: str) -> str:
    """Masks a reviewer username by showing the first 3 characters and replacing the rest with asterisks."""
    cleaned = str(author or "").strip()
    if not cleaned or cleaned.lower() in {"pembeli", "anonim", "nan", "none"}:
        return "Pem****"
    if len(cleaned) <= 3:
        return f"{cleaned}***"
    return f"{cleaned[:3]}{'*' * (len(cleaned) - 3)}"


def extract_skin_type_only(raw_profile: str) -> str:
    """Extracts clean skin type (e.g. 'Dry Skin') and strips reviewer age ranges (e.g. '25 - 29')."""
    head = str(raw_profile or "").split(",")[0].strip(" -·.")
    if not head or _AGE_OR_GENERIC_RE.search(head):
        return ""
    return head


def _overlaps(spans: List[Tuple[int, int]], start: int, end: int) -> bool:
    """Returns True if [start, end) overlaps any recorded character interval."""
    return any(start < e and end > s for s, e in spans)


def _phrase_weight(phrase: str, att_scores: Dict[str, float], bonus: float = 0.0) -> float:
    """Computes PartitionSHAP-backed ranking weight for an extracted surface phrase."""
    toks = [t for t in re.findall(r"[a-z]+", phrase.lower()) if len(t) >= 3]
    shap_sum = sum(abs(att_scores.get(t, 0.0)) for t in toks)
    return shap_sum + bonus + (0.012 if len(toks) >= 2 else 0.0)


def _dedup_ranked(items: Sequence[Tuple[str, float]], limit: int = 4) -> List[str]:
    """Deduplicates candidate phrases by normalized form and containment while keeping highest-ranked spans."""
    ordered = [re.sub(r"\s+", " ", p.strip().lower()) for p, _ in sorted(items, key=lambda x: -x[1]) if p.strip()]
    kept: List[str] = []
    for cand in ordered:
        if any(cand == ex or cand in ex for ex in kept):
            continue
        kept = [ex for ex in kept if ex not in cand]
        kept.append(cand)
        if len(kept) >= limit:
            break
    return kept


def _fmt_quoted(phrases: Sequence[str]) -> str:
    """Formats a short sequence of verbatim review phrases in double quotes."""
    return ", ".join(f'"{p}"' for p in phrases)


def _render_phrase_highlights_html(
    text_str: str, halal_info: Dict[str, Any], high_phrases: Sequence[str], low_phrases: Sequence[str],
) -> str:
    """Renders combined Halal sentence marks and polarity-verified green/red XAI phrase highlights."""
    if not text_str:
        return ""
    halal_set = set(halal_info.get("halal_sentences", []))
    phrase_cls: Dict[str, str] = {}
    for p in low_phrases:
        phrase_cls[p.lower()] = "xai-low"
    for p in high_phrases:
        phrase_cls.setdefault(p.lower(), "xai-high")

    ordered = sorted(phrase_cls.keys(), key=len, reverse=True)
    pat = re.compile(r"\b(" + "|".join(re.escape(html.escape(p, quote=False)) for p in ordered) + r")\b", re.I) if ordered else None
    parts: List[str] = []
    for sent in split_review_sentences(text_str):
        esc_s = html.escape(sent, quote=False)
        if pat:
            esc_s = pat.sub(lambda m: f'<span class="{phrase_cls.get(html.unescape(m.group(1)).lower(), "xai-high")}">{m.group(1)}</span>', esc_s)
        if sent in halal_set:
            cls = "halal-sentence-highlight is-doubt" if halal_info.get("halal_polarity") == "doubt" else "halal-sentence-highlight"
            esc_s = f'<mark class="{cls}" title="Kalimat Kosmetik Halal">{esc_s}</mark>'
        parts.append(esc_s)
    return " ".join(parts)


def predicted_level(row: Dict[str, Any], shap_rec: Optional[Dict[str, Any]]) -> Optional[str]:
    """Returns the stored trust prediction of a review, or None when the model has not read it yet."""
    stored = row.get("pred_trust_level")
    return stored if isinstance(stored, str) and stored else (shap_rec or {}).get("predicted_trust")


def predicted_confidence(row: Dict[str, Any], shap_rec: Optional[Dict[str, Any]]) -> Optional[float]:
    """Returns how sure the model is of the trust prediction, or None when there is no prediction."""
    stored = pd.to_numeric(row.get("conf_trust"), errors="coerce")
    return round(float(stored), 4) if pd.notna(stored) else (shap_rec or {}).get("confidence")


def present_review_xai(raw_text: str, trust_label: Optional[str], shap_rec: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Produces polarity-consistent XAI phrases, highlighted HTML, and a coherent Indonesian XAI summary."""
    text_str = re.sub(r"\s+", " ", _EMOJI_STRIP_RE.sub(" ", str(raw_text or ""))).strip()
    halal_info = analyze_halal_and_safety_sentences(text_str)
    att_scores: Dict[str, float] = {}
    if shap_rec:
        for att in shap_rec.get("attributions", []):
            tok = re.sub(r"[^a-z]", "", str(att.get("token", "")).lower())
            if tok:
                att_scores[tok] = att_scores.get(tok, 0.0) + float(att.get("score", 0.0))

    hi_cands: List[Tuple[str, float]] = []
    lo_cands: List[Tuple[str, float]] = []

    if halal_info.get("has_halal_sentence"):
        m_h = re.search(r"\b(?:sertifikat\s+halal|sertifikasi\s+halal|logo\s+halal|halal\s+(?:mui|bpjph)|sudah\s+halal|halal)\b", text_str, re.I)
        if m_h:
            target = lo_cands if halal_info.get("halal_polarity") == "doubt" else hi_cands
            target.append((m_h.group(0), _phrase_weight(m_h.group(0), att_scores, bonus=0.09)))
    if halal_info.get("has_bpom_sentence"):
        m_b = re.search(r"\b(?:(?:belum|tidak)\s+(?:terdaftar\s+)?bpom|(?:sudah|terdaftar|izin)\s+bpom|bpom)\b", text_str, re.I)
        if m_b:
            target = lo_cands if halal_info.get("bpom_polarity") == "doubt" else hi_cands
            target.append((m_b.group(0), _phrase_weight(m_b.group(0), att_scores, bonus=0.08)))

    for clause in split_contrast_clauses(text_str):
        taken: List[Tuple[int, int]] = []
        for m in _GOOD_REGRET_RE.finditer(clause):
            taken.append(m.span())
        for rx, bucket, bonus in (
            (_NEGATED_FLAW_RE, hi_cands, 0.06),
            (ACNE_EFFICACY_RE, hi_cands, 0.05),
            (_NEGATED_POS_OR_ONSET_FLAW_RE, lo_cands, 0.06),
        ):
            for m in rx.finditer(clause):
                if not _overlaps(taken, m.start(), m.end()):
                    taken.append(m.span())
                    bucket.append((m.group(0), _phrase_weight(m.group(0), att_scores, bonus=bonus)))
        for m in _STANDALONE_FLAW_RE.finditer(clause):
            if not _overlaps(taken, m.start(), m.end()) and not _PAST_CONTEXT_RE.search(clause[:m.start()]):
                taken.append(m.span())
                lo_cands.append((m.group(0), _phrase_weight(m.group(0), att_scores, bonus=0.04)))
        for m in _STANDALONE_POS_RE.finditer(clause):
            if not _overlaps(taken, m.start(), m.end()):
                taken.append(m.span())
                hi_cands.append((m.group(0), _phrase_weight(m.group(0), att_scores, bonus=0.03)))

    if shap_rec:
        low_text = text_str.lower()
        hi_toks = {t for p, _ in hi_cands for t in re.findall(r"[a-z]+", p.lower())}
        lo_toks = {t for p, _ in lo_cands for t in re.findall(r"[a-z]+", p.lower())}
        for w in shap_rec.get("top_high_words", []):
            wl = w.lower().strip()
            if _is_meaningful(wl) and wl not in _NON_DRIVER_WORDS and wl not in lo_toks and not _STANDALONE_FLAW_RE.fullmatch(wl) and re.search(rf"\b{re.escape(wl)}\b", low_text):
                hi_cands.append((wl, abs(att_scores.get(wl, 0.01))))
        for w in shap_rec.get("top_low_words", []):
            wl = w.lower().strip()
            if _is_meaningful(wl) and wl not in _NON_DRIVER_WORDS and wl not in hi_toks and not _STANDALONE_POS_RE.fullmatch(wl) and re.search(rf"\b{re.escape(wl)}\b", low_text):
                lo_cands.append((wl, abs(att_scores.get(wl, 0.01))))

    hi_phrases = _dedup_ranked(hi_cands, limit=4)
    lo_phrases = [p for p in _dedup_ranked(lo_cands, limit=4) if not any(p == hp or p in hp for hp in hi_phrases)]
    hl_hi = hi_phrases if trust_label != "Low Trust" else []
    hl_lo = lo_phrases if (trust_label != "High Trust" or halal_info.get("halal_polarity") == "doubt") else []

    if trust_label is None:
        summary, hl_hi, hl_lo = "Ulasan ini belum dianalisis sistem.", [], []
    elif trust_label == "Low Trust":
        summary = f"Kata kunci keluhan atau keraguan: {_fmt_quoted(lo_phrases[:4])}." if lo_phrases else "Alasan keluhan atau keraguan: ulasan menyampaikan ketidakcocokan efek pemakaian."
    elif trust_label == "Moderate Trust":
        if hi_phrases and lo_phrases:
            summary = f"Ulasan campuran: positif pada {_fmt_quoted(hi_phrases[:3])} · catatan pada {_fmt_quoted(lo_phrases[:3])}."
        elif lo_phrases:
            summary = f"Catatan penahan kepercayaan: {_fmt_quoted(lo_phrases[:3])}."
        elif hi_phrases:
            summary = f"Kepercayaan sedang: apresiasi pada {_fmt_quoted(hi_phrases[:3])} dengan penilaian cukup."
        else:
            summary = "Kepercayaan sedang: pembeli menilai produk cukup baik namun belum menonjol."
    else:
        summary = f"Kata kunci kepercayaan tinggi: {_fmt_quoted(hi_phrases[:4])}." if hi_phrases else "Alasan kepercayaan tinggi: ulasan menyampaikan kepuasan pemakaian tanpa keluhan."

    return {
        "top_high_words": hi_phrases,
        "top_low_words": lo_phrases,
        "highlighted_html": _render_phrase_highlights_html(text_str, halal_info, hl_hi, hl_lo),
        "xai_summary": summary,
    }
