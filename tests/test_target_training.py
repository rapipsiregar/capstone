"""TDD for the three separately trained single-task models (Tasks 2.1 to 2.3, CD-3 §1.3.3 and §3.4)."""

import json

import numpy as np
import pandas as pd
import pytest
import torch

from backend.services.indobert_evaluation import evaluate_target_model, select_thresholds
from backend.services.indobert_model import predict_proba_matrix, reset_model_cache
from backend.services.indobert_training import TrainingConfig, train_target_model
from backend.services.indobert_utils import (
    BinaryFocalLoss, ClassWeightedFocalLoss, compute_class_weights, compute_positive_weights,
)
from backend.services.model_targets import TARGETS, encode_labels
from tests.test_indobert_model import _create_tiny_local_bert

ROWS = [
    {"key": "a", "teks_ulasan_bersih": "produk halal bagus cocok", "label_trust": "High Trust", "label_sentimen": "Positif", "label_aspek": "Kualitas | Kehalalan"},
    {"key": "b", "teks_ulasan_bersih": "produk biasa saja", "label_trust": "Moderate Trust", "label_sentimen": "Netral", "label_aspek": "Kualitas"},
    {"key": "c", "teks_ulasan_bersih": "panas iritasi kapok", "label_trust": "Low Trust", "label_sentimen": "Negatif", "label_aspek": "Keamanan"},
]


@pytest.fixture()
def tiny(tmp_path):
    """Provides a tiny local BERT and small splits for fast pipeline checks."""
    base, data = tmp_path / "tiny", tmp_path / "splits"
    base.mkdir(), data.mkdir()
    _create_tiny_local_bert(base)
    for name in ("train", "val", "test"):
        pd.DataFrame(ROWS * 4).to_csv(data / f"{name}.csv", index=False)
    yield tmp_path, str(base), str(data)
    reset_model_cache()


def test_defaults_follow_cd3() -> None:
    """CD-3 §1.3.3: 128 tokens, AdamW 2e-5, batch 16, dropout 0.3, 3 to 5 epochs, early stopping, gamma 2."""
    cfg = TrainingConfig()
    assert (cfg.max_length, cfg.learning_rate, cfg.batch_size, cfg.dropout, cfg.gamma) == (128, 2e-5, 16, 0.3, 2.0)
    assert (cfg.min_epochs, cfg.max_epochs) == (3, 5) and cfg.patience >= 1


def test_class_weights_follow_equation_4() -> None:
    """alpha_c = N / (C * N_c), without smoothing."""
    weights = compute_class_weights([0] + [1] * 2 + [2] * 7, num_classes=3)
    assert torch.allclose(weights, torch.tensor([10 / 3, 10 / 6, 10 / 21]))


def test_binary_focal_loss_follows_equation_6() -> None:
    """Mean over the labels of the positive-weighted binary focal terms, checked against a manual sum."""
    targets = np.array([[1, 0], [0, 0], [0, 1], [0, 0]], dtype=np.float32)
    alpha = compute_positive_weights(targets)
    assert torch.allclose(alpha, torch.tensor([3.0, 3.0]))
    logits = torch.tensor([[0.4, -1.2]])
    p = torch.sigmoid(logits)[0]
    manual = -(3 * (1 - p[0]) ** 2 * torch.log(p[0]) + p[1] ** 2 * torch.log(1 - p[1])) / 2
    assert torch.isclose(BinaryFocalLoss(alpha, 2.0)(logits, torch.tensor([[1.0, 0.0]])), manual)


def test_targets_are_three_separate_single_task_models() -> None:
    """Every target has its own folder and head; no model predicts two targets."""
    assert set(TARGETS) == {"sentiment", "aspect", "trust"}
    assert len({t.model_dir for t in TARGETS.values()}) == 3
    assert [len(TARGETS[n].labels) for n in ("sentiment", "aspect", "trust")] == [3, 7, 3]
    assert TARGETS["aspect"].multi_label and not TARGETS["trust"].multi_label
    encoded = encode_labels(pd.DataFrame(ROWS), TARGETS["aspect"])
    assert encoded.shape == (3, 7) and encoded.sum() == 4


@pytest.mark.parametrize("target", ("sentiment", "aspect", "trust"))
def test_train_reload_and_evaluate_each_target(tiny, target) -> None:
    """Each target trains, records its parameters, reloads from disk, and is scored on test.csv."""
    root, base, data = tiny
    out, metrics_path = root / target, root / "metrics.json"
    cfg = TrainingConfig(min_epochs=1, max_epochs=1, batch_size=4, max_length=16)
    train_target_model(target, cfg, data_dir=data, output_dir=str(out), base_model_name=base)
    history = json.loads((out / "training_history.json").read_text(encoding="utf-8"))
    for key in ("max_length", "learning_rate", "batch_size", "dropout", "class_weights", "gamma", "splits_dir"):
        assert key in history
    assert not list(out.glob("*.pt")), "finished training must not leave its resume file behind"

    result = evaluate_target_model(target, model_dir=str(out), data_dir=data, output_json_path=str(metrics_path))
    saved = json.loads(metrics_path.read_text(encoding="utf-8"))[target]
    assert saved["num_test_samples"] == 12 and "silver label" in saved["label_source"]
    assert saved["target_85_met"] == (saved["accuracy"] >= 0.85 and saved["macro_f1"] >= 0.85)
    reset_model_cache()
    probs = predict_proba_matrix(["produk halal"], model_dir=str(out))
    assert probs.shape == (1, len(TARGETS[target].labels))
    if target == "aspect":
        assert {"exact_match_ratio", "hamming_loss"} <= set(result) and len(result["per_class"]) == 7
        assert all({"precision", "recall", "f1", "support", "threshold", "stable"} <= set(v) for v in result["per_class"].values())
    else:
        assert abs(float(probs.sum()) - 1.0) < 1e-4 and len(result["confusion_matrix"]) == 3


def test_interrupted_training_resumes_to_the_same_result(tiny) -> None:
    """Stopping after epoch 1 and resuming gives the same history as an uninterrupted run."""
    root, base, data = tiny
    cfg = TrainingConfig(min_epochs=2, max_epochs=2, batch_size=4, max_length=16)
    train_target_model("trust", cfg, data_dir=data, output_dir=str(root / "full"), base_model_name=base)
    with pytest.raises(KeyboardInterrupt):
        train_target_model("trust", cfg, data_dir=data, output_dir=str(root / "cut"), base_model_name=base, stop_after_epoch=1)
    train_target_model("trust", cfg, data_dir=data, output_dir=str(root / "cut"), base_model_name=base)
    runs = [json.loads((root / d / "training_history.json").read_text(encoding="utf-8")) for d in ("full", "cut")]
    losses = [[round(e["train_loss"], 3) for e in run["history"]] for run in runs]
    assert losses[0] == losses[1] and len(losses[0]) == 2


def test_archive_rows_are_added_to_aspect_training_only(tiny) -> None:
    """aspect_extra_train.csv is counted separately and is ignored by the other two targets."""
    root, base, data = tiny
    extra = [{"key": "z", "teks_ulasan_bersih": "produk halal cocok", "label_aspek": "Kehalalan"}] * 5
    pd.DataFrame(extra).to_csv(f"{data}/aspect_extra_train.csv", index=False)
    cfg = TrainingConfig(min_epochs=1, max_epochs=1, batch_size=4, max_length=16)
    counts = {}
    for target in ("aspect", "trust"):
        train_target_model(target, cfg, data_dir=data, output_dir=str(root / target), base_model_name=base)
        counts[target] = json.loads((root / target / "training_history.json").read_text(encoding="utf-8"))
    assert (counts["aspect"]["train_samples_5_brands"], counts["aspect"]["train_samples_archive"]) == (12, 5)
    assert (counts["trust"]["train_samples_5_brands"], counts["trust"]["train_samples_archive"]) == (12, 0)


def test_thresholds_come_from_validation_plateau() -> None:
    """The threshold is the middle of the best-F1 range on validation data."""
    probs = np.array([[0.9], [0.8], [0.3], [0.1]])
    thresholds = select_thresholds(probs, np.array([[1], [1], [0], [0]]))
    assert 0.5 <= thresholds[0] <= 0.6


def test_multiclass_focal_loss_uses_class_weights() -> None:
    """The softmax focal loss of equation 5 multiplies each example by its class weight."""
    logits, target = torch.tensor([[0.2, 0.1, 0.0]]), torch.tensor([0])
    one = ClassWeightedFocalLoss(torch.ones(3))(logits, target)
    assert torch.isclose(ClassWeightedFocalLoss(torch.tensor([4.0, 1.0, 1.0]))(logits, target), 4 * one)
