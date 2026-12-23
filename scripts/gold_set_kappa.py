"""
Task 5.1: Stratified Blind Gold-Set Sampler & Cohen's Kappa Agreement Evaluator.
Samples authentic 5-brand UMKM reviews from data/used/splits/test.csv into a blind human
annotation worksheet (zero label leakage, zero dummy labels) and evaluates inter-annotator
Cohen's kappa plus IndoBERT-vs-Human agreement (<= 256 LOC).
"""

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional

import pandas as pd
from sklearn.metrics import accuracy_score, cohen_kappa_score, confusion_matrix, f1_score

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from backend.config import MODEL_DIR, SPLITS_DIR  # noqa: E402
from backend.services.indobert_model import predict_trust_batch  # noqa: E402
from backend.services.trust_annotator import TRUST_LABELS  # noqa: E402

DEFAULT_GOLD_DIR = os.path.join("data", "used", "gold_set")
DEFAULT_BLIND_CSV = os.path.join(DEFAULT_GOLD_DIR, "gold_set_blind_sheet.csv")
DEFAULT_KEY_CSV = os.path.join(DEFAULT_GOLD_DIR, "gold_set_reference_key.csv")
VALID_TRUST_SET = set(TRUST_LABELS)


def _sample_stratum_across_brands(grp: pd.DataFrame, k: int, seed: int) -> pd.DataFrame:
    """Samples k rows from one trust stratum while ensuring representation across available UMKM brands."""
    if len(grp) <= k:
        return grp.copy()
    shuffled = grp.sample(frac=1.0, random_state=seed)
    claim_mask = (
        shuffled["ada_kalimat_halal"].fillna(False).astype(bool)
        | shuffled["ada_kalimat_bpom"].fillna(False).astype(bool)
        | shuffled["isu_keamanan"].fillna(False).astype(bool)
    )
    picked_idx: List[Any] = list(shuffled[claim_mask].index[: max(1, k // 4)])
    remaining = shuffled.drop(index=picked_idx)
    for _, b_grp in remaining.groupby("merek_umkm", sort=True):
        if len(picked_idx) < k and not b_grp.empty:
            picked_idx.append(b_grp.index[0])
    rest = shuffled.drop(index=picked_idx)
    need = max(0, k - len(picked_idx))
    if need > 0:
        picked_idx.extend(rest.index[:need].tolist())
    return shuffled.loc[picked_idx[:k]].copy()


def export_blind_gold_set(
    test_csv_path: str = os.path.join(SPLITS_DIR, "test.csv"),
    blind_output_path: str = DEFAULT_BLIND_CSV,
    key_output_path: str = DEFAULT_KEY_CSV,
    per_class: int = 40,
    seed: int = 42,
) -> Dict[str, Any]:
    """Exports a shuffled blind human-annotation CSV and a separate reference-key CSV from test.csv."""
    df_test = pd.read_csv(test_csv_path)
    parts = [
        _sample_stratum_across_brands(df_test[df_test["label_trust"] == lbl], per_class, seed + idx)
        for idx, lbl in enumerate(TRUST_LABELS)
    ]
    merged = pd.concat(parts, ignore_index=True).sample(frac=1.0, random_state=seed).reset_index(drop=True)
    merged["sample_id"] = [f"GS-{i:03d}" for i in range(1, len(merged) + 1)]

    blind_df = pd.DataFrame({
        "sample_id": merged["sample_id"],
        "merek_umkm": merged["merek_umkm"],
        "nama_produk": merged["nama_produk"],
        "kategori_produk": merged["kategori_produk"],
        "teks_ulasan_mentah": merged["teks_ulasan_mentah"],
        "anotator_1_trust": [""] * len(merged),
        "anotator_2_trust": [""] * len(merged),
        "label_emas_final": [""] * len(merged),
        "catatan_anotator": [""] * len(merged),
    })
    key_df = pd.DataFrame({
        "sample_id": merged["sample_id"],
        "merek_umkm": merged["merek_umkm"],
        "nama_produk": merged["nama_produk"],
        "kategori_produk": merged["kategori_produk"],
        "teks_ulasan_mentah": merged["teks_ulasan_mentah"],
        "silver_label_rubric": merged["label_trust"],
    })

    os.makedirs(os.path.dirname(blind_output_path) or ".", exist_ok=True)
    os.makedirs(os.path.dirname(key_output_path) or ".", exist_ok=True)
    blind_df.to_csv(blind_output_path, index=False, encoding="utf-8-sig")
    key_df.to_csv(key_output_path, index=False, encoding="utf-8-sig")

    return {
        "total_samples": len(merged),
        "per_class_counts": key_df["silver_label_rubric"].value_counts().to_dict(),
        "brand_counts": blind_df["merek_umkm"].value_counts().to_dict(),
        "blind_output_path": blind_output_path,
        "key_output_path": key_output_path,
    }


def _pair_metrics(y_true: List[str], y_pred: List[str]) -> Dict[str, Any]:
    """Computes accuracy, macro F1, Cohen's kappa, and 3x3 confusion matrix over 3-class Trust labels."""
    labels_ord = list(TRUST_LABELS)
    return {
        "samples": len(y_true),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, labels=labels_ord, average="macro", zero_division=0)), 4),
        "cohen_kappa": round(float(cohen_kappa_score(y_true, y_pred, labels=labels_ord)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels_ord).tolist(),
    }


def evaluate_gold_set_agreement(
    annotated_csv_path: str = DEFAULT_BLIND_CSV,
    key_csv_path: str = DEFAULT_KEY_CSV,
    model_dir: str = MODEL_DIR,
    output_json_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Evaluates inter-annotator Cohen's kappa and IndoBERT/Rubric agreement against human gold labels."""
    df_ann = pd.read_csv(annotated_csv_path, keep_default_na=False)
    df_key = pd.read_csv(key_csv_path, keep_default_na=False)
    joined = pd.merge(df_ann, df_key[["sample_id", "silver_label_rubric"]], on="sample_id", how="inner")

    a1 = joined["anotator_1_trust"].astype(str).str.strip()
    a2 = joined["anotator_2_trust"].astype(str).str.strip()
    valid_pair = joined[a1.isin(VALID_TRUST_SET) & a2.isin(VALID_TRUST_SET)].copy()
    if valid_pair.empty:
        raise ValueError("Belum ada baris anotasi manual lengkap (High Trust / Moderate Trust / Low Trust).")

    v1 = valid_pair["anotator_1_trust"].astype(str).str.strip().tolist()
    v2 = valid_pair["anotator_2_trust"].astype(str).str.strip().tolist()
    kappa_inter = float(cohen_kappa_score(v1, v2, labels=list(TRUST_LABELS)))
    raw_agree = sum(x == y for x, y in zip(v1, v2)) / len(v1)

    final_col = valid_pair["label_emas_final"].astype(str).str.strip() if "label_emas_final" in valid_pair.columns else pd.Series([""] * len(valid_pair), index=valid_pair.index)
    gold_labels: List[str] = []
    keep_rows: List[int] = []
    for idx_pos, (_, row) in enumerate(valid_pair.iterrows()):
        fin = str(final_col.iloc[idx_pos]).strip()
        r1, r2 = str(row["anotator_1_trust"]).strip(), str(row["anotator_2_trust"]).strip()
        if fin in VALID_TRUST_SET:
            gold_labels.append(fin)
            keep_rows.append(idx_pos)
        elif r1 == r2:
            gold_labels.append(r1)
            keep_rows.append(idx_pos)

    cons_df = valid_pair.iloc[keep_rows].reset_index(drop=True)
    preds = [p["label"] for p in predict_trust_batch(cons_df["teks_ulasan_mentah"].astype(str).tolist(), model_dir=model_dir)]
    rubric = cons_df["silver_label_rubric"].astype(str).str.strip().tolist()

    report: Dict[str, Any] = {
        "annotated_pairs": len(valid_pair),
        "consensus_samples": len(cons_df),
        "inter_annotator_raw_agreement": round(float(raw_agree), 4),
        "inter_annotator_cohen_kappa": round(kappa_inter, 4),
        "labels": list(TRUST_LABELS),
        "model_vs_human_consensus": _pair_metrics(gold_labels, preds) if gold_labels else {},
        "rubric_vs_human_consensus": _pair_metrics(gold_labels, rubric) if gold_labels else {},
    }
    if output_json_path:
        os.makedirs(os.path.dirname(output_json_path) or ".", exist_ok=True)
        with open(output_json_path, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2, ensure_ascii=False)
    return report


def main(argv: Optional[List[str]] = None) -> None:
    """CLI entrypoint for exporting the blind Gold Set worksheet or evaluating Cohen's kappa."""
    ap = argparse.ArgumentParser(description="Sensereine UMKM Gold Set Sampler & Cohen's Kappa Evaluator.")
    ap.add_argument("--mode", choices=("export", "evaluate"), default="export")
    ap.add_argument("--per-class", type=int, default=40)
    ap.add_argument("--blind-csv", default=DEFAULT_BLIND_CSV)
    ap.add_argument("--key-csv", default=DEFAULT_KEY_CSV)
    ap.add_argument("--output-json", default=os.path.join("models", "gold_set_agreement.json"))
    args = ap.parse_args(argv)
    if args.mode == "export":
        res = export_blind_gold_set(blind_output_path=args.blind_csv, key_output_path=args.key_csv, per_class=args.per_class)
    else:
        res = evaluate_gold_set_agreement(annotated_csv_path=args.blind_csv, key_csv_path=args.key_csv, output_json_path=args.output_json)
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
