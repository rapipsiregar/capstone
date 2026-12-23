"""
Single-Method PartitionSHAP Explainer, Combined Halal + SHAP Highlighter, & Fidelity Evaluator.
Uses shap.Explainer(..., algorithm='partition') over the single 3-class IndoBERT Trust model,
providing stopword-filtered drivers, persistent caching, and deletion faithfulness metrics (<= 256 LOC).
"""

import hashlib, html, json, os, re
from typing import Any, Dict, List, Optional, Sequence, Tuple
import numpy as np, shap
from backend.config import SHAP_CACHE_PATH
from backend.services.halal_detector import analyze_halal_and_safety_sentences, split_review_sentences
from backend.services.indobert_model import DEFAULT_MODEL_DIR, load_trust_classifier, predict_proba_matrix
from backend.services.preprocessor import preprocess_text_advanced
from backend.services.trust_annotator import TRUST_ID_TO_LABEL, TRUST_LABELS

LOW_IDX, MOD_IDX, HIGH_IDX, SCORE_THRESHOLD = 0, 1, 2, 0.015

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
_EXPLAINER_CACHE: Dict[str, shap.Explainer] = {}
_DISK_CACHE: Optional[Dict[str, Dict[str, Any]]] = None


def reset_explainer_cache() -> None:
    """Clears in-memory PartitionSHAP explainer instances and loaded JSON cache."""
    global _DISK_CACHE
    _EXPLAINER_CACHE.clear(); _DISK_CACHE = None


def text_md5(text: str) -> str:
    """Computes canonical MD5 hex digest for a trimmed review text string."""
    return hashlib.md5(str(text or "").strip().encode("utf-8")).hexdigest()


def get_partition_shap_explainer(model_dir: str = DEFAULT_MODEL_DIR) -> shap.Explainer:
    """Initializes and caches an explicit PartitionSHAP text explainer (algorithm='partition')."""
    if model_dir not in _EXPLAINER_CACHE:
        _, tokenizer = load_trust_classifier(model_dir)

        def _predict_fn(texts: Any) -> np.ndarray:
            """Predicts 3-class probability matrix for masked PartitionSHAP text perturbations."""
            if isinstance(texts, str):
                texts = [texts]
            return predict_proba_matrix([str(t) for t in texts], model_dir=model_dir)

        masker = shap.maskers.Text(tokenizer)
        _EXPLAINER_CACHE[model_dir] = shap.Explainer(_predict_fn, masker, algorithm="partition", output_names=list(TRUST_LABELS))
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


def explain_review_partition_shap(raw_text: str, model_dir: str = DEFAULT_MODEL_DIR, max_evals: int = 64) -> Dict[str, Any]:
    """Computes PartitionSHAP attributions explaining IndoBERT's 3-class Trust prediction."""
    cleaned = preprocess_text_advanced(str(raw_text or ""))
    eval_text = cleaned if cleaned.strip() else (str(raw_text or "").strip() or "produk")

    probs = predict_proba_matrix([eval_text], model_dir=model_dir)[0]
    pred_idx = int(np.argmax(probs))
    pred_label = TRUST_ID_TO_LABEL[pred_idx]

    explainer = get_partition_shap_explainer(model_dir)
    shap_out = explainer([eval_text], max_evals=max_evals)
    merged = _merge_subwords(shap_out.data[0], shap_out.values[0])

    attributions: List[Dict[str, Any]] = []
    for word, vec in merged:
        # Signed trust direction: positive pushes toward High Trust, negative pushes toward Low Trust
        net_score = float(vec[HIGH_IDX] - vec[LOW_IDX])
        if pred_idx == LOW_IDX and float(vec[LOW_IDX]) > SCORE_THRESHOLD:
            net_score = -abs(float(vec[LOW_IDX]))
        elif pred_idx == HIGH_IDX and float(vec[HIGH_IDX]) > SCORE_THRESHOLD:
            net_score = abs(float(vec[HIGH_IDX]))

        impact = "High Trust" if net_score > SCORE_THRESHOLD else ("Low Trust" if net_score < -SCORE_THRESHOLD else "Moderate Trust")
        attributions.append({"token": word, "score": round(net_score, 4), "impact": impact})

    meaningful = [a for a in attributions if _is_meaningful(a["token"])]
    top_high = [a["token"] for a in sorted((a for a in meaningful if a["impact"] == "High Trust"), key=lambda x: -x["score"])[:5]]
    top_low = [a["token"] for a in sorted((a for a in meaningful if a["impact"] == "Low Trust"), key=lambda x: x["score"])[:5]]

    return {
        "text_hash": text_md5(raw_text),
        "xai_method": "PartitionSHAP",
        "predicted_trust": pred_label,
        "confidence": round(float(probs[pred_idx]), 4),
        "attributions": attributions,
        "top_high_words": top_high,
        "top_low_words": top_low,
    }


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
    if not compute_if_missing:
        return None
    rec = explain_review_partition_shap(raw_text, model_dir=model_dir)
    cache[key] = rec
    save_shap_cache(cache, cache_path)
    return rec


def aggregate_shap_drivers(texts: List[str], cache_path: str = SHAP_CACHE_PATH, top_k: int = 6) -> Dict[str, List[Dict[str, Any]]]:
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
            if len(tok) < 3 or tok in STOPWORDS:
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


def evaluate_xai_fidelity(
    texts: List[str], model_dir: str = DEFAULT_MODEL_DIR, max_evals: int = 64, top_k_delete: int = 3,
) -> Dict[str, Any]:
    """Quantitative PartitionSHAP evaluation: coverage rate + deletion faithfulness confidence drop."""
    if not texts:
        return {"xai_method": "PartitionSHAP", "num_evaluated": 0, "coverage_rate": 0.0, "mean_confidence_drop": 0.0}

    explained, drops = 0, []
    explainer = get_partition_shap_explainer(model_dir)
    for raw_t in texts:
        try:
            cln = preprocess_text_advanced(str(raw_t or "")) or str(raw_t or "produk")
            orig_probs = predict_proba_matrix([cln], model_dir=model_dir)[0]
            pred_idx = int(np.argmax(orig_probs))
            out = explainer([cln], max_evals=max_evals)
            merged = _merge_subwords(out.data[0], out.values[0])
            explained += 1

            ranked = sorted(merged, key=lambda item: float(item[1][pred_idx]), reverse=True)
            to_drop = {w.lower() for w, vec in ranked[:top_k_delete] if float(vec[pred_idx]) > 0}
            if to_drop:
                kept_words = [w for w in cln.split() if w.lower() not in to_drop]
                masked_txt = " ".join(kept_words) if kept_words else "produk"
                new_prob = float(predict_proba_matrix([masked_txt], model_dir=model_dir)[0][pred_idx])
                drops.append(float(orig_probs[pred_idx]) - new_prob)
            else:
                drops.append(0.0)
        except Exception:
            continue

    return {
        "xai_method": "PartitionSHAP", "num_evaluated": len(texts), "coverage_rate": round(explained / len(texts), 4),
        "mean_confidence_drop": round(float(np.mean(drops)) if drops else 0.0, 4),
        "positive_faithfulness_rate": round(float(sum(1 for d in drops if d >= 0.0) / max(1, len(drops))), 4),
    }
