"""
Single-Model IndoBERT 3-Class Trust Classifier Service (Low Trust, Moderate Trust, High Trust).
Implements Class-Weighted Focal Loss (gamma=2.0), deterministic FP16 GPU fine-tuning,
best validation Macro-F1 checkpointing, honest 20% test evaluation, and batched inference (<= 256 LOC).
"""

import json
import os
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score, precision_score, recall_score
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

from backend.config import EVAL_METRICS_PATH, MODEL_DIR, SPLITS_DIR
from backend.services.indobert_utils import (
    ClassWeightedFocalLoss,
    TrustReviewDataset,
    compute_class_weights,
    get_device,
    set_seed,
    trim_batch,
)
from backend.services.preprocessor import preprocess_text_advanced
from backend.services.trust_annotator import TRUST_ID_TO_LABEL, TRUST_LABELS, TRUST_LABEL_TO_ID

DEFAULT_BASE_MODEL = os.environ.get("INDOBERT_MODEL_NAME", "indobenchmark/indobert-base-p1")
DEFAULT_MODEL_DIR = MODEL_DIR

_CACHED_MODEL: Any = None
_CACHED_TOKENIZER: Any = None
_CACHED_PATH: Optional[str] = None


def _eval_loader(
    model: Any, loader: DataLoader, criterion: nn.Module, device: torch.device,
) -> Tuple[Dict[str, float], List[int], List[int]]:
    """Evaluates loss, accuracy, macro precision/recall, and macro F1 on a DataLoader."""
    model.eval()
    total_loss, preds, trues = 0.0, [], []
    with torch.no_grad():
        for batch in loader:
            ids, mask, lbls = batch["input_ids"].to(device), batch["attention_mask"].to(device), batch["labels"].to(device)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
                logits = model(input_ids=ids, attention_mask=mask).logits
            total_loss += criterion(logits, lbls).item() * len(lbls)
            preds.extend(torch.argmax(logits, dim=-1).cpu().tolist())
            trues.extend(lbls.cpu().tolist())
    metrics = {
        "loss": round(total_loss / max(1, len(trues)), 4),
        "accuracy": round(float(accuracy_score(trues, preds)), 4),
        "macro_precision": round(float(precision_score(trues, preds, average="macro", zero_division=0)), 4),
        "macro_recall": round(float(recall_score(trues, preds, average="macro", zero_division=0)), 4),
        "macro_f1": round(float(f1_score(trues, preds, average="macro", zero_division=0)), 4),
    }
    return metrics, trues, preds


def train_trust_model(
    data_dir: str = SPLITS_DIR, output_dir: str = DEFAULT_MODEL_DIR,
    base_model_name: str = DEFAULT_BASE_MODEL, epochs: int = 4, batch_size: int = 16,
    lr: float = 3e-5, max_length: int = 256, gamma: float = 2.0, seed: int = 42,
) -> Dict[str, Any]:
    """Fine-tunes a single IndoBERT model on 3-class Trust with Class-Weighted Focal Loss."""
    set_seed(seed)
    start_t = time.time()
    df_train = pd.read_csv(os.path.join(data_dir, "train.csv"))
    df_val = pd.read_csv(os.path.join(data_dir, "val.csv"))
    x_train = df_train["teks_ulasan_bersih"].fillna("").astype(str).tolist()
    y_train = [TRUST_LABEL_TO_ID[lbl] for lbl in df_train["label_trust"]]
    x_val = df_val["teks_ulasan_bersih"].fillna("").astype(str).tolist()
    y_val = [TRUST_LABEL_TO_ID[lbl] for lbl in df_val["label_trust"]]

    device = get_device()
    tokenizer = AutoTokenizer.from_pretrained(base_model_name)
    model = AutoModelForSequenceClassification.from_pretrained(
        base_model_name, num_labels=3, id2label=TRUST_ID_TO_LABEL, label2id=TRUST_LABEL_TO_ID, ignore_mismatched_sizes=True,
    ).to(device)

    alpha = compute_class_weights(y_train, num_classes=3)
    criterion = ClassWeightedFocalLoss(alpha=alpha, gamma=gamma).to(device)
    train_loader = DataLoader(TrustReviewDataset(x_train, y_train, tokenizer, max_length), batch_size=batch_size, shuffle=True, collate_fn=trim_batch)
    val_loader = DataLoader(TrustReviewDataset(x_val, y_val, tokenizer, max_length), batch_size=batch_size, shuffle=False, collate_fn=trim_batch)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    total_steps = max(1, len(train_loader) * epochs)
    scheduler = get_linear_schedule_with_warmup(optimizer, int(total_steps * 0.1), total_steps)
    scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda"))

    os.makedirs(output_dir, exist_ok=True)
    best_f1, best_epoch, history = -1.0, 1, []
    for epoch in range(1, epochs + 1):
        model.train()
        ep_start, run_loss = time.time(), 0.0
        for step, batch in enumerate(train_loader, start=1):
            optimizer.zero_grad()
            ids, mask, lbls = batch["input_ids"].to(device), batch["attention_mask"].to(device), batch["labels"].to(device)
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
                loss = criterion(model(input_ids=ids, attention_mask=mask).logits, lbls)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            run_loss += loss.item() * len(lbls)
            if epoch >= 2 and step == max(2, len(train_loader) // 2):
                mid_m, _, _ = _eval_loader(model, val_loader, criterion, device)
                if mid_m["macro_f1"] >= best_f1:
                    best_f1, best_epoch = mid_m["macro_f1"], epoch
                    model.save_pretrained(output_dir)
                    tokenizer.save_pretrained(output_dir)
                model.train()

        val_m, _, _ = _eval_loader(model, val_loader, criterion, device)
        rec = {
            "epoch": epoch, "train_focal_loss": round(run_loss / max(1, len(x_train)), 4),
            "val_focal_loss": val_m["loss"], "val_accuracy": val_m["accuracy"],
            "val_macro_f1": val_m["macro_f1"], "duration_sec": round(time.time() - ep_start, 2),
        }
        history.append(rec)
        print(f"[Epoch {epoch}/{epochs}] TrainLoss={rec['train_focal_loss']} | ValAcc={rec['val_accuracy']} | ValMacroF1={rec['val_macro_f1']}", flush=True)
        if val_m["macro_f1"] >= best_f1:
            best_f1, best_epoch = val_m["macro_f1"], epoch
            model.save_pretrained(output_dir)
            tokenizer.save_pretrained(output_dir)

    meta = {
        "base_model": "indobenchmark/indobert-base-p1" if "indobert" in base_model_name.lower() else base_model_name,
        "data_dir": str(data_dir).replace("\\", "/"), "train_samples": len(x_train), "val_samples": len(x_val),
        "loss_function": f"Class-Weighted Focal Loss (gamma={gamma})",
        "class_weights": [round(float(w), 4) for w in alpha.tolist()],
        "epochs": epochs, "best_epoch": best_epoch, "best_val_macro_f1": best_f1,
        "batch_size": batch_size, "max_length": max_length, "learning_rate": lr,
        "training_time_sec": round(time.time() - start_t, 2), "history": history,
    }
    with open(os.path.join(output_dir, "training_history.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    return {"status": "success", "best_epoch": best_epoch, "best_val_macro_f1": best_f1, "output_dir": output_dir}


def evaluate_trust_model(
    model_dir: str = DEFAULT_MODEL_DIR, test_csv_path: str = os.path.join(SPLITS_DIR, "test.csv"),
    output_json_path: str = EVAL_METRICS_PATH, batch_size: int = 32, max_length: int = 256,
) -> Dict[str, Any]:
    """Evaluates fine-tuned IndoBERT honestly on the held-out 20% test.csv split."""
    df_test = pd.read_csv(test_csv_path)
    texts = df_test["teks_ulasan_bersih"].fillna("").astype(str).tolist()
    y_true = [TRUST_LABEL_TO_ID[lbl] for lbl in df_test["label_trust"]]
    device = get_device()
    tokenizer = AutoTokenizer.from_pretrained(model_dir)
    model = AutoModelForSequenceClassification.from_pretrained(model_dir).to(device)
    criterion = ClassWeightedFocalLoss(alpha=torch.ones(3), gamma=2.0).to(device)
    loader = DataLoader(TrustReviewDataset(texts, y_true, tokenizer, max_length), batch_size=batch_size, shuffle=False, collate_fn=trim_batch)
    metrics, trues, preds = _eval_loader(model, loader, criterion, device)
    labels_list = list(TRUST_LABELS)
    result = {
        "model_name": "indobenchmark/indobert-base-p1 (Fine-Tuned Single-Task Trust)",
        "loss_function": "Class-Weighted Focal Loss (gamma=2.0)", "test_split": "test.csv (20%)",
        "num_test_samples": len(trues), "labels": labels_list, "accuracy": metrics["accuracy"],
        "macro_precision": metrics["macro_precision"], "macro_recall": metrics["macro_recall"],
        "macro_f1": metrics["macro_f1"],
        "confusion_matrix": confusion_matrix(trues, preds, labels=[0, 1, 2]).tolist(),
        "per_class": classification_report(trues, preds, labels=[0, 1, 2], target_names=labels_list, output_dict=True, zero_division=0),
    }
    os.makedirs(os.path.dirname(output_json_path) or ".", exist_ok=True)
    with open(output_json_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)
    return result


def reset_model_cache() -> None:
    """Clears the in-memory singleton model and tokenizer cache."""
    global _CACHED_MODEL, _CACHED_TOKENIZER, _CACHED_PATH
    _CACHED_MODEL = _CACHED_TOKENIZER = _CACHED_PATH = None


def load_trust_classifier(model_dir: str = DEFAULT_MODEL_DIR) -> Tuple[Any, Any]:
    """Loads and caches the fine-tuned IndoBERT classifier and tokenizer from model_dir."""
    global _CACHED_MODEL, _CACHED_TOKENIZER, _CACHED_PATH
    if _CACHED_MODEL is None or _CACHED_PATH != model_dir:
        device = get_device()
        _CACHED_TOKENIZER = AutoTokenizer.from_pretrained(model_dir)
        _CACHED_MODEL = AutoModelForSequenceClassification.from_pretrained(model_dir).to(device)
        _CACHED_MODEL.eval()
        _CACHED_PATH = model_dir
    return _CACHED_MODEL, _CACHED_TOKENIZER


def predict_proba_matrix(
    cleaned_texts: List[str], model_dir: str = DEFAULT_MODEL_DIR, max_length: int = 256,
) -> np.ndarray:
    """Computes (N, 3) softmax probability matrix over cleaned Indonesian texts in mini-batches."""
    model, tokenizer = load_trust_classifier(model_dir)
    device = next(model.parameters()).device
    safe_texts = [t if str(t).strip() else "produk" for t in cleaned_texts]
    out_probs = []
    for i in range(0, len(safe_texts), 32):
        enc = tokenizer(safe_texts[i: i + 32], padding=True, truncation=True, max_length=max_length, return_tensors="pt").to(device)
        with torch.no_grad():
            with torch.amp.autocast("cuda", enabled=(device.type == "cuda")):
                probs = torch.softmax(model(**enc).logits.float(), dim=-1).cpu().numpy()
        out_probs.append(probs)
    return np.vstack(out_probs) if out_probs else np.zeros((0, 3), dtype=np.float32)


def predict_trust_batch(raw_texts: List[str], model_dir: str = DEFAULT_MODEL_DIR) -> List[Dict[str, Any]]:
    """Preprocesses raw consumer review strings and predicts 3-class Trust labels with probabilities."""
    cleaned = [preprocess_text_advanced(str(t)) or str(t) for t in raw_texts]
    probs = predict_proba_matrix(cleaned, model_dir=model_dir)
    return [
        {
            "raw_text": raw_t, "clean_text": cln_t, "label": TRUST_ID_TO_LABEL[int(np.argmax(p))],
            "confidence": round(float(p[int(np.argmax(p))]), 4),
            "probabilities": {TRUST_ID_TO_LABEL[i]: round(float(p[i]), 4) for i in range(3)},
        }
        for raw_t, cln_t, p in zip(raw_texts, cleaned, probs)
    ]
