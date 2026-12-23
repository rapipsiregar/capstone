"""
Focal Losses, Class Weights, Threshold Selection, and Batching Helpers for Sensereine IndoBERT.
Implements CD-3 equations 4 (class weights), 5 (softmax focal loss), and 6 (binary focal loss) (<= 256 LOC).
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


def compute_class_weights(label_ids: List[int], num_classes: int = 3) -> torch.Tensor:
    """Computes class weights of CD-3 equation 4: alpha_c = N / (C * N_c)."""
    total = max(1, len(label_ids))
    counts = [max(1, sum(1 for y in label_ids if y == c)) for c in range(num_classes)]
    return torch.tensor([total / (num_classes * cnt) for cnt in counts], dtype=torch.float32)


def compute_positive_weights(targets: np.ndarray) -> torch.Tensor:
    """Computes the positive weight of CD-3 equation 6 per aspect: alpha_j = negatives_j / positives_j."""
    positives = np.maximum(targets.sum(axis=0), 1.0)
    return torch.tensor((len(targets) - targets.sum(axis=0)) / positives, dtype=torch.float32)


def select_thresholds(probs: np.ndarray, targets: np.ndarray) -> List[float]:
    """Chooses each aspect's threshold tau_j as the middle of the range that gives the best validation F1."""
    grid = np.round(np.arange(0.05, 0.96, 0.01), 2)
    chosen: List[float] = []
    for j in range(targets.shape[1]):
        truth = targets[:, j] > 0.5
        hits = probs[:, j][:, None] >= grid[None, :]
        true_pos = (hits & truth[:, None]).sum(axis=0)
        f1 = 2 * true_pos / np.maximum(hits.sum(axis=0) + truth.sum(), 1)
        best = np.flatnonzero(f1 >= f1.max() - 1e-12)
        run_end = best[0]
        while run_end + 1 in best:
            run_end += 1
        chosen.append(float((grid[best[0]] + grid[run_end]) / 2) if truth.any() else 0.5)
    return chosen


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


class BinaryFocalLoss(nn.Module):
    """Positive-weighted binary focal loss averaged over the labels (CD-3 equation 6)."""

    def __init__(self, alpha: torch.Tensor, gamma: float = 2.0) -> None:
        """Stores the positive weight of each label and the focusing exponent gamma."""
        super().__init__()
        self.register_buffer("alpha", alpha.float())
        self.gamma = float(gamma)

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        """Computes the mean loss over all labels and all examples of the batch."""
        logits, targets = logits.float(), targets.float()
        prob = torch.sigmoid(logits)
        positive = self.alpha.to(logits.device) * (1.0 - prob) ** self.gamma * targets * F.logsigmoid(logits)
        negative = prob ** self.gamma * (1.0 - targets) * F.logsigmoid(-logits)
        return -(positive + negative).mean()


class ReviewDataset(Dataset):
    """Tokenized reviews with class ids (softmax targets) or 0/1 vectors (aspect target)."""

    def __init__(self, texts: List[str], labels: np.ndarray, tokenizer: Any, max_length: int = 128) -> None:
        """Pre-tokenizes review texts up to max_length tokens with attention masks."""
        self.enc = tokenizer(texts, truncation=True, padding="max_length", max_length=max_length, return_tensors="pt")
        self.labels = torch.as_tensor(np.asarray(labels))

    def __len__(self) -> int:
        """Returns total number of tokenized review examples."""
        return len(self.labels)

    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        """Returns the tokenized inputs and the label of one example."""
        item = {k: v[idx] for k, v in self.enc.items()}
        item["labels"] = self.labels[idx]
        return item


def collect_probabilities(
    model: Any, tokenizer: Any, texts: List[str], max_length: int, multi_label: bool, batch_size: int = 32,
) -> np.ndarray:
    """Runs the model over cleaned texts and returns softmax or sigmoid probabilities in input order."""
    device = next(model.parameters()).device
    safe = [t if str(t).strip() else "produk" for t in texts]
    order = sorted(range(len(safe)), key=lambda i: len(safe[i]))
    result = np.zeros((len(safe), model.config.num_labels), dtype=np.float32)
    model.eval()
    for start in range(0, len(order), batch_size):
        picked = order[start: start + batch_size]
        enc = tokenizer([safe[i] for i in picked], padding=True, truncation=True, max_length=max_length, return_tensors="pt").to(device)
        with torch.no_grad(), torch.amp.autocast("cuda", enabled=device.type == "cuda"):
            logits = model(**enc).logits.float()
        result[picked] = (torch.sigmoid(logits) if multi_label else torch.softmax(logits, dim=-1)).cpu().numpy()
    return result


def trim_batch(items: List[Dict[str, torch.Tensor]]) -> Dict[str, torch.Tensor]:
    """Collates a mini-batch and trims right-padding to the longest active sequence in the batch."""
    batch = torch.utils.data.default_collate(items)
    max_len = max(1, int(batch["attention_mask"].sum(dim=1).max().item()))
    for k in ("input_ids", "attention_mask", "token_type_ids"):
        if k in batch and batch[k].dim() == 2:
            batch[k] = batch[k][:, :max_len]
    return batch
