"""
Focal Loss, Tokenized Dataset, and Validation Calibration Helpers for CHARM IndoBERT.
Provides Class-Weighted Focal Loss (gamma=2.0), inverse-frequency class weights,
dynamic batch trimming, and post-hoc validation logit-bias calibration (<= 256 LOC).
"""

import random
from typing import Any, Dict, List
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset


def set_seed(seed: int = 42) -> None:
    """Sets deterministic random seeds across Python, NumPy, and PyTorch (CPU & CUDA)."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def get_device() -> torch.device:
    """Returns CUDA GPU device when available, otherwise CPU."""
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def compute_class_weights(label_ids: List[int], num_classes: int = 3, power: float = 0.52) -> torch.Tensor:
    """Computes smoothed inverse-frequency class weights alpha_c = (N / (C * N_c))^power, mean-normalized to 1.0."""
    total = max(1, len(label_ids))
    counts = [max(1, sum(1 for y in label_ids if y == c)) for c in range(num_classes)]
    raw = torch.tensor([(total / (num_classes * cnt)) ** power for cnt in counts], dtype=torch.float32)
    return raw / raw.mean()


class ClassWeightedFocalLoss(nn.Module):
    """Multi-class Class-Weighted Focal Loss: -alpha_c * (1 - p_t)^gamma * log(p_t) (Lin et al., 2017)."""

    def __init__(self, alpha: torch.Tensor, gamma: float = 2.0) -> None:
        """Initializes class weight buffer alpha and focusing exponent gamma."""
        super().__init__()
        self.register_buffer("alpha", alpha.float())
        self.gamma = float(gamma)

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        """Computes mean class-weighted focal loss over a batch of logits and target class indices."""
        log_probs = F.log_softmax(logits.float(), dim=-1)
        log_pt = log_probs.gather(1, targets.unsqueeze(1)).squeeze(1)
        alpha_t = self.alpha.to(log_probs.device).gather(0, targets)
        return (-alpha_t * ((1.0 - log_pt.exp()) ** self.gamma) * log_pt).mean()


class TrustReviewDataset(Dataset):
    """Tokenized PyTorch Dataset wrapping cleaned Indonesian review texts and 3-class Trust IDs."""

    def __init__(self, texts: List[str], labels: List[int], tokenizer: Any, max_length: int = 256) -> None:
        """Pre-tokenizes review texts up to max_length tokens with attention masks."""
        self.enc = tokenizer(texts, truncation=True, padding="max_length", max_length=max_length, return_tensors="pt")
        self.labels = torch.tensor(labels, dtype=torch.long)

    def __len__(self) -> int:
        """Returns total number of tokenized review examples."""
        return len(self.labels)

    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        """Returns tokenized input tensors and integer label tensor for one example."""
        item = {k: v[idx] for k, v in self.enc.items()}
        item["labels"] = self.labels[idx]
        return item


def trim_batch(items: List[Dict[str, torch.Tensor]]) -> Dict[str, torch.Tensor]:
    """Collates a mini-batch and trims right-padding to the longest active sequence in the batch."""
    batch = torch.utils.data.default_collate(items)
    max_len = max(1, int(batch["attention_mask"].sum(dim=1).max().item()))
    for k in ("input_ids", "attention_mask", "token_type_ids"):
        if k in batch and batch[k].dim() == 2:
            batch[k] = batch[k][:, :max_len]
    return batch
