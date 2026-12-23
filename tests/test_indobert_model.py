"""
TDD tests for single-model IndoBERT 3-class Trust service (backend/services/indobert_model.py).
Verifies Class-Weighted Focal Loss (gamma=2.0), inverse-frequency class weights,
3-class output contract (Low Trust, Moderate Trust, High Trust), and honest test.csv evaluation.
"""

import json
import pandas as pd
import pytest
import torch
from transformers import BertConfig, BertForSequenceClassification, BertTokenizerFast
from tokenizers import Tokenizer
from tokenizers.models import WordPiece
from tokenizers.pre_tokenizers import Whitespace

from backend.services.indobert_model import (
    ClassWeightedFocalLoss,
    compute_class_weights,
    evaluate_trust_model,
    predict_trust_batch,
    reset_model_cache,
    train_trust_model,
)


def _create_tiny_local_bert(base_dir):
    vocab = {"[PAD]": 0, "[UNK]": 1, "[CLS]": 2, "[SEP]": 3, "[MASK]": 4,
             "produk": 5, "halal": 6, "bagus": 7, "cocok": 8, "biasa": 9, "saja": 10, "panas": 11, "iritasi": 12, "kapok": 13}
    tok_obj = Tokenizer(WordPiece(vocab=vocab, unk_token="[UNK]"))
    tok_obj.pre_tokenizer = Whitespace()
    fast_tok = BertTokenizerFast(
        tokenizer_object=tok_obj, unk_token="[UNK]", sep_token="[SEP]",
        pad_token="[PAD]", cls_token="[CLS]", mask_token="[MASK]",
    )
    cfg = BertConfig(
        vocab_size=len(vocab), hidden_size=32, num_hidden_layers=1,
        num_attention_heads=2, intermediate_size=64, num_labels=3,
    )
    model = BertForSequenceClassification(cfg)
    fast_tok.save_pretrained(str(base_dir))
    model.save_pretrained(str(base_dir))


def test_focal_loss_downweights_easy_examples_and_applies_class_weights():
    weights = compute_class_weights([0, 1, 2, 2, 2, 2])
    assert weights[0] > weights[2]
    assert weights[1] > weights[2]

    focal = ClassWeightedFocalLoss(alpha=torch.tensor([1.0, 1.0, 1.0]), gamma=2.0)
    ce = ClassWeightedFocalLoss(alpha=torch.tensor([1.0, 1.0, 1.0]), gamma=0.0)

    easy_logits = torch.tensor([[0.1, 0.1, 4.0]])
    target = torch.tensor([2])
    assert focal(easy_logits, target).item() < ce(easy_logits, target).item() * 0.1


def test_train_evaluate_and_predict_single_trust_model_pipeline(tmp_path):
    tiny_pretrained = tmp_path / "tiny_indobert"
    tiny_pretrained.mkdir()
    _create_tiny_local_bert(tiny_pretrained)

    data_dir = tmp_path / "splits"
    data_dir.mkdir()
    sample_rows = [
        {"teks_ulasan_bersih": "produk halal bagus cocok", "label_trust": "High Trust"},
        {"teks_ulasan_bersih": "produk biasa saja", "label_trust": "Moderate Trust"},
        {"teks_ulasan_bersih": "panas iritasi kapok", "label_trust": "Low Trust"},
    ] * 4
    for split in ("train.csv", "val.csv", "test.csv"):
        pd.DataFrame(sample_rows).to_csv(data_dir / split, index=False)

    out_model = tmp_path / "saved_trust_model"
    metrics_json = tmp_path / "evaluation_metrics.json"

    train_res = train_trust_model(
        data_dir=str(data_dir), output_dir=str(out_model),
        base_model_name=str(tiny_pretrained), epochs=1, batch_size=4, max_length=16,
    )
    assert train_res["status"] == "success"
    assert (out_model / "config.json").exists()

    eval_res = evaluate_trust_model(
        model_dir=str(out_model), test_csv_path=str(data_dir / "test.csv"),
        output_json_path=str(metrics_json), batch_size=4, max_length=16,
    )
    assert metrics_json.exists()
    saved = json.loads(metrics_json.read_text(encoding="utf-8"))
    assert saved["labels"] == ["Low Trust", "Moderate Trust", "High Trust"]
    assert saved["num_test_samples"] == 12
    assert "aspect_classifier" not in saved

    reset_model_cache()
    preds = predict_trust_batch(["Produk halal bagus cocok!", "Panas iritasi kapok!"], model_dir=str(out_model))
    assert len(preds) == 2
    assert preds[0]["label"] in ("Low Trust", "Moderate Trust", "High Trust")
    assert abs(sum(preds[0]["probabilities"].values()) - 1.0) < 1e-3
    reset_model_cache()
