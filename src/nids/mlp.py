"""A compact PyTorch MLP whose preprocessing lives inside the graph.

Embedding the signed-log transform and the standardisation as buffers means the
exported ONNX file takes raw flow features, exactly like the tree model.
"""
from __future__ import annotations

import copy

import numpy as np
import torch
from sklearn.metrics import f1_score
from torch import nn


class FlowMLP(nn.Module):
    def __init__(self, n_features: int, n_classes: int, mean: np.ndarray, std: np.ndarray,
                 hidden: tuple[int, ...] = (256, 128, 64), dropout: float = 0.2):
        super().__init__()
        self.register_buffer("mean", torch.tensor(mean, dtype=torch.float32))
        self.register_buffer("std", torch.tensor(std, dtype=torch.float32))
        layers: list[nn.Module] = []
        d = n_features
        for h in hidden:
            layers += [nn.Linear(d, h), nn.BatchNorm1d(h), nn.ReLU(), nn.Dropout(dropout)]
            d = h
        layers.append(nn.Linear(d, n_classes))
        self.net = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:  # raw features in, logits out
        z = torch.sign(x) * torch.log1p(torch.abs(x))
        return self.net((z - self.mean) / self.std)


def train_mlp(model: FlowMLP, X_tr, y_tr, X_va, y_va, class_weights: np.ndarray,
              epochs: int = 30, batch_size: int = 1024, lr: float = 2e-3,
              patience: int = 5, log=None, seed: int = 42) -> tuple[FlowMLP, list[dict]]:
    """AdamW + cosine schedule, early stopping on validation macro-F1."""
    torch.manual_seed(seed)
    Xt = torch.tensor(X_tr, dtype=torch.float32)
    yt = torch.tensor(y_tr, dtype=torch.long)
    Xv = torch.tensor(X_va, dtype=torch.float32)
    loss_fn = nn.CrossEntropyLoss(weight=torch.tensor(class_weights, dtype=torch.float32))
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)

    best, best_state, wait, history = -1.0, None, 0, []
    for epoch in range(epochs):
        model.train()
        perm = torch.randperm(len(Xt))
        total = 0.0
        for i in range(0, len(Xt), batch_size):
            idx = perm[i:i + batch_size]
            opt.zero_grad()
            loss = loss_fn(model(Xt[idx]), yt[idx])
            loss.backward()
            opt.step()
            total += loss.item() * len(idx)
        sched.step()
        model.eval()
        with torch.no_grad():
            pred = model(Xv).argmax(1).numpy()
        f1 = f1_score(y_va, pred, average="macro")
        rec = {"epoch": epoch + 1, "train_loss": total / len(Xt), "val_macro_f1": f1}
        history.append(rec)
        if log:
            log(rec)
        if f1 > best:
            best, best_state, wait = f1, copy.deepcopy(model.state_dict()), 0
        else:
            wait += 1
            if wait >= patience:
                break
    model.load_state_dict(best_state)
    model.eval()
    return model, history


@torch.no_grad()
def predict_proba(model: FlowMLP, X: np.ndarray) -> np.ndarray:
    model.eval()
    return torch.softmax(model(torch.tensor(X, dtype=torch.float32)), 1).numpy()
