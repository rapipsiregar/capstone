"""
TDD tests for single-model IndoBERT 3-class Trust service (backend/services/indobert_model.py).
Verifies Class-Weighted Focal Loss (gamma=2.0), inverse-frequency class weights,
and the 3-class output contract (Low Trust, Moderate Trust, High Trust).
"""

import dataclasses

import torch
from transformers import BertConfig, BertForSequenceClassification, BertTokenizerFast
from tokenizers import Tokenizer
from tokenizers.models import WordPiece
from tokenizers.pre_tokenizers import Whitespace

from backend.services.indobert_model import predict_trust_batch, reset_model_cache
from backend.services.indobert_utils import ClassWeightedFocalLoss, compute_class_weights
from backend.services.model_targets import TARGETS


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


def use_tiny_models(tmp_path, monkeypatch):
    """Points the sentiment and aspect targets at tiny local models, so tests never need the real weights."""
    for target in ("sentiment", "aspect"):
        spec, folder = TARGETS[target], tmp_path / f"tiny_{target}"
        folder.mkdir()
        _create_tiny_local_bert(folder)
        cfg = BertConfig(
            vocab_size=14, hidden_size=32, num_hidden_layers=1, num_attention_heads=2, intermediate_size=64,
            id2label=dict(enumerate(spec.labels)), label2id={n: i for i, n in enumerate(spec.labels)},
            problem_type="multi_label_classification" if spec.multi_label else "single_label_classification",
        )
        BertForSequenceClassification(cfg).save_pretrained(str(folder))
        monkeypatch.setitem(TARGETS, target, dataclasses.replace(spec, model_dir=str(folder)))


def test_focal_loss_downweights_easy_examples_and_applies_class_weights():
    weights = compute_class_weights([0, 1, 2, 2, 2, 2])
    assert weights[0] > weights[2]
    assert weights[1] > weights[2]

    focal = ClassWeightedFocalLoss(alpha=torch.tensor([1.0, 1.0, 1.0]), gamma=2.0)
    ce = ClassWeightedFocalLoss(alpha=torch.tensor([1.0, 1.0, 1.0]), gamma=0.0)

    easy_logits = torch.tensor([[0.1, 0.1, 4.0]])
    target = torch.tensor([2])
    assert focal(easy_logits, target).item() < ce(easy_logits, target).item() * 0.1


def test_predict_trust_batch_returns_three_class_probabilities(tmp_path):
    """Training and evaluation are covered per target in tests/test_target_training.py."""
    tiny = tmp_path / "tiny_indobert"
    tiny.mkdir()
    _create_tiny_local_bert(tiny)
    reset_model_cache()
    preds = predict_trust_batch(["Produk halal bagus cocok!", "Panas iritasi kapok!"], model_dir=str(tiny))
    assert len(preds) == 2
    assert preds[0]["label"] in ("Low Trust", "Moderate Trust", "High Trust")
    assert abs(sum(preds[0]["probabilities"].values()) - 1.0) < 1e-3
    reset_model_cache()
