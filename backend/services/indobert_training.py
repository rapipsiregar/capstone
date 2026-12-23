"""
Fine-Tuning of One Single-Task IndoBERT Model at a Time (CD-3 §1.3.3 and §3.4) (<= 256 LOC).
AdamW 2e-5, batch 16, 128 tokens, dropout 0.3 on [CLS], 3 to 5 epochs with early stopping on validation
Macro F1, and focal loss with gamma 2. A resume file is written after every epoch, so an interrupted run
continues where it stopped and reaches the same result.
"""

from dataclasses import asdict, dataclass
import hashlib
import json
import os
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
import torch
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

from backend.config import SPLITS_DIR
from backend.services.indobert_utils import (
    BinaryFocalLoss, ClassWeightedFocalLoss, ReviewDataset, collect_probabilities, compute_class_weights,
    compute_positive_weights, get_device, select_thresholds, set_seed, trim_batch,
)
from backend.services.model_targets import TARGETS, TargetSpec, encode_labels

DEFAULT_BASE_MODEL = os.environ.get("INDOBERT_MODEL_NAME", "indobenchmark/indobert-base-p1")
MIN_VAL_SUPPORT = 10


@dataclass(frozen=True)
class TrainingConfig:
    """Training parameters fixed by CD-3 §1.3.3; patience and warm-up are project choices."""

    max_length: int = 128
    learning_rate: float = 2e-5
    batch_size: int = 16
    dropout: float = 0.3
    gamma: float = 2.0
    min_epochs: int = 3
    max_epochs: int = 5
    patience: int = 1
    warmup_ratio: float = 0.1
    weight_decay: float = 0.01
    max_grad_norm: float = 1.0
    seed: int = 42


def _load_training_rows(spec: TargetSpec, data_dir: str) -> Tuple[pd.DataFrame, pd.DataFrame, int]:
    """Loads train and val rows; only the aspect target adds the archive file to its training rows."""
    train = pd.read_csv(os.path.join(data_dir, "train.csv"), keep_default_na=False)
    val = pd.read_csv(os.path.join(data_dir, "val.csv"), keep_default_na=False)
    columns, archive_rows = ["teks_ulasan_bersih", spec.label_column], 0
    extra_path = os.path.join(data_dir, "aspect_extra_train.csv")
    if spec.name == "aspect" and os.path.exists(extra_path):
        extra = pd.read_csv(extra_path, keep_default_na=False)
        archive_rows = len(extra)
        train = pd.concat([train[columns], extra[columns]], ignore_index=True)
    return train[columns], val[columns], archive_rows


def _validation_scores(spec: TargetSpec, probs: np.ndarray, y_val: np.ndarray) -> Tuple[Dict[str, float], List[float]]:
    """Scores validation predictions; aspects use thresholds tuned on the same validation data."""
    if not spec.multi_label:
        preds = probs.argmax(axis=1)
        macro = f1_score(y_val, preds, average="macro", labels=range(len(spec.labels)), zero_division=0)
        return {"accuracy": float(accuracy_score(y_val, preds)), "macro_f1": float(macro)}, []
    thresholds = select_thresholds(probs, y_val)
    preds = (probs >= np.array(thresholds)).astype(int)
    usable = [j for j in range(y_val.shape[1]) if y_val[:, j].sum() >= MIN_VAL_SUPPORT] or list(range(y_val.shape[1]))
    macro = np.mean([f1_score(y_val[:, j], preds[:, j], zero_division=0) for j in usable])
    return {"accuracy": float((preds == y_val).mean()), "macro_f1": float(macro)}, thresholds


def _signature(target: str, config: TrainingConfig, train: pd.DataFrame, val: pd.DataFrame, base_model: str) -> str:
    """Fingerprints data and parameters so a resume file is never reused for a different run."""
    digest = hashlib.md5(json.dumps([target, asdict(config), base_model], sort_keys=True).encode("utf-8"))
    for frame in (train, val):
        digest.update(pd.util.hash_pandas_object(frame, index=False).to_numpy().tobytes())
    return digest.hexdigest()


def train_target_model(
    target: str, config: TrainingConfig = TrainingConfig(), data_dir: str = SPLITS_DIR,
    output_dir: Optional[str] = None, base_model_name: str = DEFAULT_BASE_MODEL, stop_after_epoch: Optional[int] = None,
) -> Dict[str, Any]:
    """Trains one target model, keeps the epoch with the best validation Macro F1, and records its history."""
    spec = TARGETS[target]
    output_dir = output_dir or spec.model_dir
    os.makedirs(output_dir, exist_ok=True)
    set_seed(config.seed)
    device = get_device()
    train_df, val_df, archive_rows = _load_training_rows(spec, data_dir)
    y_train, y_val = encode_labels(train_df, spec), encode_labels(val_df, spec)

    tokenizer = AutoTokenizer.from_pretrained(base_model_name)
    model = AutoModelForSequenceClassification.from_pretrained(
        base_model_name, num_labels=len(spec.labels), classifier_dropout=config.dropout,
        id2label=dict(enumerate(spec.labels)), label2id={label: i for i, label in enumerate(spec.labels)},
        problem_type="multi_label_classification" if spec.multi_label else "single_label_classification",
        ignore_mismatched_sizes=True,
    ).to(device)
    if spec.multi_label:
        alpha = compute_positive_weights(y_train)
        criterion = BinaryFocalLoss(alpha, config.gamma).to(device)
    else:
        alpha = compute_class_weights(y_train.tolist(), len(spec.labels))
        criterion = ClassWeightedFocalLoss(alpha, config.gamma).to(device)

    train_set = ReviewDataset(train_df["teks_ulasan_bersih"].tolist(), y_train, tokenizer, config.max_length)
    val_texts = val_df["teks_ulasan_bersih"].tolist()
    steps_per_epoch = (len(train_set) + config.batch_size - 1) // config.batch_size
    total_steps = steps_per_epoch * config.max_epochs
    optimizer = torch.optim.AdamW(model.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay)
    scheduler = get_linear_schedule_with_warmup(optimizer, int(total_steps * config.warmup_ratio), total_steps)
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")

    resume_path = os.path.join(output_dir, "resume_checkpoint.pt")
    signature = _signature(target, config, train_df, val_df, base_model_name)
    state: Dict[str, Any] = {"epoch": 0, "best_f1": -1.0, "best_epoch": 0, "thresholds": [], "history": []}
    if os.path.exists(resume_path):
        saved = torch.load(resume_path, map_location=device, weights_only=False)
        if saved["signature"] == signature:
            model.load_state_dict(saved["model"])
            optimizer.load_state_dict(saved["optimizer"])
            scheduler.load_state_dict(saved["scheduler"])
            scaler.load_state_dict(saved["scaler"])
            state = saved["state"]
            print(f"[{target}] melanjutkan dari epoch {state['epoch']}", flush=True)
        del saved

    for epoch in range(state["epoch"] + 1, config.max_epochs + 1):
        if epoch > config.min_epochs and state["epoch"] - state["best_epoch"] >= config.patience:
            break
        set_seed(config.seed + epoch)
        started, running = time.time(), 0.0
        loader = DataLoader(train_set, batch_size=config.batch_size, shuffle=True, collate_fn=trim_batch)
        model.train()
        for step, batch in enumerate(loader, start=1):
            labels = batch.pop("labels").to(device)
            optimizer.zero_grad()
            with torch.amp.autocast("cuda", enabled=device.type == "cuda"):
                logits = model(input_ids=batch["input_ids"].to(device), attention_mask=batch["attention_mask"].to(device)).logits
            loss = criterion(logits, labels)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), config.max_grad_norm)
            scaler.step(optimizer)
            scaler.update()
            scheduler.step()
            running += loss.item() * len(labels)
            if step % 200 == 0:
                print(f"[{target}] epoch {epoch} langkah {step}/{steps_per_epoch} loss {running / (step * config.batch_size):.4f}", flush=True)
        probs = collect_probabilities(model, tokenizer, val_texts, config.max_length, spec.multi_label)
        scores, thresholds = _validation_scores(spec, probs, y_val)
        record = {
            "epoch": epoch, "train_loss": round(running / len(train_set), 5), "val_accuracy": round(scores["accuracy"], 4),
            "val_macro_f1": round(scores["macro_f1"], 4), "duration_sec": round(time.time() - started, 1),
        }
        state["history"].append(record)
        state["epoch"] = epoch
        print(f"[{target}] {record}", flush=True)
        if scores["macro_f1"] > state["best_f1"]:
            state.update(best_f1=scores["macro_f1"], best_epoch=epoch, thresholds=thresholds)
            model.save_pretrained(output_dir)
            tokenizer.save_pretrained(output_dir)
        torch.save({
            "signature": signature, "model": model.state_dict(), "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict(), "scaler": scaler.state_dict(), "state": state,
        }, resume_path + ".tmp")
        os.replace(resume_path + ".tmp", resume_path)
        if stop_after_epoch == epoch:
            raise KeyboardInterrupt(f"stopped after epoch {epoch}")

    history = {
        "target": target, "base_model": base_model_name, "splits_dir": str(data_dir).replace("\\", "/"),
        "label_source": "silver label dari rubrik teks, bukan label manusia",
        "train_samples": len(train_df), "train_samples_5_brands": len(train_df) - archive_rows,
        "train_samples_archive": archive_rows, "val_samples": len(val_df),
        "loss_function": "Binary Focal Loss (Persamaan 6)" if spec.multi_label else "Class-Weighted Focal Loss (Persamaan 5)",
        "class_weights": {label: round(float(w), 4) for label, w in zip(spec.labels, alpha.tolist())},
        "optimizer": "AdamW", **asdict(config), "epochs_run": state["epoch"], "best_epoch": state["best_epoch"],
        "best_val_macro_f1": round(state["best_f1"], 4), "history": state["history"],
        "training_time_sec": round(sum(e["duration_sec"] for e in state["history"]), 1),
    }
    if spec.multi_label:
        history["thresholds"] = {label: round(t, 4) for label, t in zip(spec.labels, state["thresholds"])}
        history["val_support"] = {label: int(n) for label, n in zip(spec.labels, y_val.sum(axis=0))}
    with open(os.path.join(output_dir, "training_history.json"), "w", encoding="utf-8") as fh:
        json.dump(history, fh, indent=2, ensure_ascii=False)
    os.remove(resume_path)
    return history
