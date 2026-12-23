"""
PartitionSHAP Word Attributions, Trust Explanation Cache, and Combined Halal + SHAP Highlighter (<= 256 LOC).
Uses shap.Explainer(..., algorithm='partition') on one model folder at a time; the fidelity tests live
in xai_fidelity.py.
"""

import hashlib, html, json, os, re, threading
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple
import numpy as np
from backend import config
from backend.config import SHAP_CACHE_PATH
from backend.services.halal_detector import analyze_halal_and_safety_sentences, split_review_sentences
from backend.services.indobert_model import DEFAULT_MODEL_DIR, load_classifier, predict_proba_matrix
from backend.services.preprocessor import preprocess_text_advanced
from backend.services.trust_annotator import TRUST_ID_TO_LABEL

LOW_IDX, MOD_IDX, HIGH_IDX, SCORE_THRESHOLD = 0, 1, 2, 0.015
EMPTY_TEXT = "produk"

STOPWORDS = {
    "dan", "di", "ke", "dari", "ini", "itu", "buat", "yang", "untuk", "ada", "aku", "saya", "kamu", "dia", "mereka", "kita", "nya", "banget", "bgt", "bangett", "bgtt", "juga", "bisa", "karena", "krn", "kalau", "kalo", "udah", "sudah",
    "tapi", "tp", "lagi", "jadi", "jd", "sama", "agak", "terus", "trus", "sih", "dong", "kok", "ya", "yaa", "kan", "deh", "aja", "saja", "pada", "dengan", "dgn", "atau", "lebih", "paling", "selalu", "pernah", "masih", "cuma", "cuman",
    "kali", "baru", "pas", "kulit", "kulitku", "wajah", "wajahku", "muka", "mukaku", "produk", "produknya", "pakai", "pake", "makai", "beli", "coba", "nyoba", "far", "so", "the", "and", "tidak", "tak", "enggak", "nggak", "engga", "ngga",
    "gak", "gaakan", "gapernah", "bukan", "belum", "tanpa", "jangan", "bikin", "membuat", "ngebuat", "sehingga", "telah", "menurut", "menurutku", "seperti", "kayak", "kyk", "sangat", "sekali", "terlalu", "cukup", "lumayan", "hanya",
    "malah", "justru", "padahal", "walaupun", "walau", "meski", "meskipun", "namun", "tetapi", "serta", "bahwa", "oleh", "dalam", "antara", "sampai", "sampe", "sejak", "setelah", "habis", "abis", "sebelum", "saat", "ketika", "waktu",
    "awal", "akhir", "hari", "minggu", "bulan", "tahun", "orang", "teman", "kakak", "anak", "loh", "lah", "pun", "huhu", "hehe", "wkwk", "hihi", "gitu", "gituu", "gini", "begitu", "sejauh", "hampir", "seharian", "sendiri", "dapat", "dapet", "bener", "beneran", "hiks", "sayang", "sayangnya", "minusnya", "gunakan", "digunakan", "pemakaian", "wardah", "emina", "viva", "azarine", "avoskin", "somethinc", "hanasui", "implora", "roro", "mendut", "envygreen", "raiku", "kleveru", "organics",
}
POS_ONLY = {"halal", "bpom", "mui", "bpjph", "aman", "terjamin", "bagus", "suka", "nyaman", "lembut", "halus", "cerah", "lembab", "melembabkan", "bersih", "awet", "ringan", "murah", "terjangkau", "enak", "kilap"}
NEG_ONLY = {"iritasi", "perih", "panas", "bruntusan", "beruntusan", "jerawat", "jerawatan", "breakout", "kering", "ketarik", "mengelupas", "kusam", "lengket", "gatal", "merah", "bahaya", "merkuri", "rusak"}
_EXPLAINER_CACHE: Dict[str, Any] = {}
_DISK_CACHE: Optional[Dict[str, Dict[str, Any]]] = None
# shap keeps the review being explained on the explainer itself, so requests must take turns
SHAP_LOCK = threading.RLock()


def reset_explainer_cache() -> None:
    """Clears in-memory PartitionSHAP explainer instances and loaded JSON cache."""
    global _DISK_CACHE
    _EXPLAINER_CACHE.clear(); _DISK_CACHE = None


def text_md5(text: str) -> str:
    """Computes canonical MD5 hex digest for a trimmed review text string."""
    return hashlib.md5(str(text or "").strip().encode("utf-8")).hexdigest()


def get_partition_shap_explainer(model_dir: str = DEFAULT_MODEL_DIR) -> Any:
    """Initializes and caches an explicit PartitionSHAP text explainer (algorithm='partition')."""
    import shap  # loaded only when a model runs; the public server never needs it

    if model_dir not in _EXPLAINER_CACHE:
        model, tokenizer = load_classifier(model_dir)

        def _predict_fn(texts: Any) -> np.ndarray:
            """Predicts the probabilities of masked PartitionSHAP text variations."""
            if isinstance(texts, str):
                texts = [texts]
            return predict_proba_matrix([str(t) for t in texts], model_dir=model_dir)

        masker = shap.maskers.Text(tokenizer)
        _EXPLAINER_CACHE[model_dir] = shap.Explainer(_predict_fn, masker, algorithm="partition", output_names=list(model.config.id2label.values()))
    return _EXPLAINER_CACHE[model_dir]


def _merge_subwords(raw_tokens: Sequence[str], values: np.ndarray) -> List[Tuple[str, np.ndarray]]:
    """Aggregates subword token Shapley vectors back into whole whitespace-delimited words."""
    words: List[Tuple[str, np.ndarray]] = []
    buf, acc = "", np.zeros(values.shape[1], dtype=float)
    for tok, val in zip(raw_tokens, values):
        piece = str(tok)
        stripped = piece.strip()
        if stripped:
            buf += stripped
            acc = acc + np.asarray(val, dtype=float)
        if piece[-1:].isspace() and buf:
            words.append((buf, acc))
            buf, acc = "", np.zeros(values.shape[1], dtype=float)
    if buf:
        words.append((buf, acc))
    return words


def _is_meaningful(word: str) -> bool:
    """Returns True when an alphabetic word has length >= 3 and is not in STOPWORDS."""
    clean = re.sub(r"[^a-zA-Z]", "", word.lower())
    return len(clean) >= 3 and clean not in STOPWORDS


def compute_word_attributions(
    raw_text: str, model_dir: str = DEFAULT_MODEL_DIR, max_evals: int = 48,
) -> Tuple[np.ndarray, List[str], np.ndarray, np.ndarray]:
    """Returns the probabilities, the words, their (words, outputs) Shapley values, and the base values."""
    raw = str(raw_text or "")
    clean = preprocess_text_advanced(raw).strip() or raw.strip() or EMPTY_TEXT
    probs = predict_proba_matrix([clean], model_dir=model_dir)[0]
    with SHAP_LOCK:
        shap_out = get_partition_shap_explainer(model_dir)([clean], max_evals=max_evals)
    merged = _merge_subwords(shap_out.data[0], shap_out.values[0])
    return probs, [w for w, _ in merged], np.array([v for _, v in merged]), np.asarray(shap_out.base_values[0], dtype=float)


def top_words(words: Sequence[str], values: np.ndarray, sign: int, limit: int = 5) -> List[str]:
    """Returns up to five distinct meaningful words that push one output up (sign 1) or down (sign -1)."""
    picked: List[str] = []
    for i in np.argsort(-sign * values, kind="stable"):
        if sign * values[i] <= 0 or len(picked) == limit:
            break
        if _is_meaningful(words[i]) and words[i] not in picked:
            picked.append(words[i])
    return picked


def build_trust_record(raw_text: str, probs: np.ndarray, words: Sequence[str], values: np.ndarray) -> Dict[str, Any]:
    """Builds the trust explanation: each word leans to High Trust, to Low Trust, or to neither."""
    pred_idx = int(np.argmax(probs))
    attributions: List[Dict[str, Any]] = []
    for word, vec in zip(words, values):
        # Signed trust direction: positive pushes toward High Trust, negative pushes toward Low Trust
        net_score = float(vec[HIGH_IDX] - vec[LOW_IDX])
        if pred_idx == LOW_IDX and float(vec[LOW_IDX]) > SCORE_THRESHOLD:
            net_score = -abs(float(vec[LOW_IDX]))
        elif pred_idx == HIGH_IDX and float(vec[HIGH_IDX]) > SCORE_THRESHOLD:
            net_score = abs(float(vec[HIGH_IDX]))
        impact = "High Trust" if net_score > SCORE_THRESHOLD else ("Low Trust" if net_score < -SCORE_THRESHOLD else "Moderate Trust")
        attributions.append({"token": word, "score": round(net_score, 4), "impact": impact})

    meaningful = [a for a in attributions if _is_meaningful(a["token"])]
    return {
        "text_hash": text_md5(raw_text), "xai_method": "PartitionSHAP", "predicted_trust": TRUST_ID_TO_LABEL[pred_idx],
        "confidence": round(float(probs[pred_idx]), 4), "attributions": attributions,
        "top_high_words": [a["token"] for a in sorted((a for a in meaningful if a["impact"] == "High Trust"), key=lambda x: -x["score"])[:5]],
        "top_low_words": [a["token"] for a in sorted((a for a in meaningful if a["impact"] == "Low Trust"), key=lambda x: x["score"])[:5]],
    }


def explain_review_partition_shap(raw_text: str, model_dir: str = DEFAULT_MODEL_DIR, max_evals: int = 64) -> Dict[str, Any]:
    """Computes PartitionSHAP attributions explaining IndoBERT's 3-class Trust prediction."""
    probs, words, values, _ = compute_word_attributions(raw_text, model_dir, max_evals)
    return build_trust_record(raw_text, probs, words, values)


def load_shap_cache(cache_path: str = SHAP_CACHE_PATH) -> Dict[str, Dict[str, Any]]:
    """Loads persistent PartitionSHAP attribution dictionary from JSON disk cache."""
    global _DISK_CACHE
    if _DISK_CACHE is None:
        if os.path.exists(cache_path):
            try:
                with open(cache_path, encoding="utf-8") as fh:
                    _DISK_CACHE = json.load(fh)
            except Exception:
                _DISK_CACHE = {}
        else:
            _DISK_CACHE = {}
    return _DISK_CACHE


def save_shap_cache(cache_data: Dict[str, Dict[str, Any]], cache_path: str = SHAP_CACHE_PATH) -> None:
    """Atomically writes PartitionSHAP attribution dictionary to JSON disk cache."""
    global _DISK_CACHE
    _DISK_CACHE = cache_data
    os.makedirs(os.path.dirname(cache_path) or ".", exist_ok=True)
    tmp = cache_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cache_data, fh, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, cache_path)


def get_or_compute_shap(
    raw_text: str, model_dir: str = DEFAULT_MODEL_DIR, cache_path: str = SHAP_CACHE_PATH, compute_if_missing: bool = False,
) -> Optional[Dict[str, Any]]:
    """Fetches cached PartitionSHAP record by text MD5, optionally computing and caching on miss."""
    cache = load_shap_cache(cache_path)
    key = text_md5(raw_text)
    if key in cache:
        return cache[key]
    if not compute_if_missing or not config.RUN_MODEL_ON_REQUEST:
        return None
    with SHAP_LOCK:
        if key not in cache:
            cache[key] = explain_review_partition_shap(raw_text, model_dir=model_dir)
            save_shap_cache(cache, cache_path)
    return cache[key]


def aggregate_shap_drivers(
    texts: List[str], cache_path: str = SHAP_CACHE_PATH, top_k: int = 6, vocabulary: Optional[Set[str]] = None,
) -> Dict[str, List[Dict[str, Any]]]:
    """Aggregates top positive driver words and negative complaint trigger words across cached reviews."""
    cache = load_shap_cache(cache_path)
    hi_sum, hi_cnt, lo_sum, lo_cnt = {}, {}, {}, {}
    for t in texts:
        rec = cache.get(text_md5(t))
        if not rec:
            continue
        pred = rec.get("predicted_trust", "")
        for att in rec.get("attributions", []):
            tok = re.sub(r"[^a-zA-Z]", "", str(att.get("token", "")).lower())
            if len(tok) < 3 or tok in STOPWORDS or (vocabulary is not None and tok not in vocabulary):
                continue
            sc = abs(float(att.get("score", 0.0)))
            if att.get("impact") == "High Trust" and pred != "Low Trust" and tok not in NEG_ONLY:
                hi_sum[tok], hi_cnt[tok] = hi_sum.get(tok, 0.0) + sc, hi_cnt.get(tok, 0) + 1
            elif att.get("impact") == "Low Trust" and pred != "High Trust":
                key = "kurang cocok" if tok == "cocok" else ("" if tok in POS_ONLY else tok)
                if key:
                    lo_sum[key], lo_cnt[key] = lo_sum.get(key, 0.0) + sc, lo_cnt.get(key, 0) + 1

    hi_top, lo_top = sorted(hi_sum.items(), key=lambda x: -x[1])[:top_k], sorted(lo_sum.items(), key=lambda x: -x[1])[:top_k]
    return {
        "high_drivers": [{"word": w, "score": round(s / hi_cnt[w], 4), "count": hi_cnt[w]} for w, s in hi_top],
        "low_triggers": [{"word": w, "score": round(-s / lo_cnt[w], 4), "count": lo_cnt[w]} for w, s in lo_top],
    }


def render_combined_highlights_html(raw_text: str, shap_rec: Optional[Dict[str, Any]]) -> str:
    """Renders PartitionSHAP word highlights (green/red) AND wraps genuine Halal sentences distinctly."""
    text_str = re.sub(r"\s+", " ", re.sub(r"[\U0001F000-\U0010FFFF\u2600-\u27BF\uFE00-\uFE0F\u200D\uE000-\uF8FF]", " ", str(raw_text or ""))).strip()
    if not text_str:
        return ""
    halal_info = analyze_halal_and_safety_sentences(text_str)
    halal_set, word_cls = set(halal_info["halal_sentences"]), {}
    if shap_rec:
        for w in shap_rec.get("top_low_words", []):
            if _is_meaningful(w): word_cls[w.lower()] = "xai-low"
        for w in shap_rec.get("top_high_words", []):
            if _is_meaningful(w): word_cls.setdefault(w.lower(), "xai-high")

    ordered_words = sorted(word_cls.keys(), key=len, reverse=True)
    word_re = re.compile(r"\b(" + "|".join(re.escape(html.escape(w, quote=False)) for w in ordered_words) + r")\b", re.I) if ordered_words else None

    rendered_parts: List[str] = []
    for sent in split_review_sentences(text_str):
        esc_s = html.escape(sent, quote=False)
        if word_re:
            esc_s = word_re.sub(lambda m: f'<span class="{word_cls.get(html.unescape(m.group(1)).lower(), "xai-high")}">{m.group(1)}</span>', esc_s)
        if sent in halal_set:
            h_cls = "halal-sentence-highlight is-doubt" if halal_info["halal_polarity"] == "doubt" else "halal-sentence-highlight"
            esc_s = f'<mark class="{h_cls}" title="Kalimat Kosmetik Halal">{esc_s}</mark>'
        rendered_parts.append(esc_s)
    return " ".join(rendered_parts)
