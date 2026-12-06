"""Metrics that matter for an IDS, plus plotting helpers."""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    roc_auc_score,
)

from . import config as C

BENIGN = C.CLASSES.index("Benign")


def ids_metrics(y_true: np.ndarray, y_pred: np.ndarray, proba: np.ndarray | None = None) -> dict:
    """Standard multi-class metrics plus the two numbers a SOC cares about.

    * detection_rate: share of malicious flows flagged as *any* attack.
    * false_alarm_rate: share of benign flows flagged as an attack.
    """
    attack = y_true != BENIGN
    out = {
        "accuracy": accuracy_score(y_true, y_pred),
        "macro_f1": f1_score(y_true, y_pred, average="macro"),
        "weighted_f1": f1_score(y_true, y_pred, average="weighted"),
        "detection_rate": float((y_pred[attack] != BENIGN).mean()),
        "false_alarm_rate": float((y_pred[~attack] != BENIGN).mean()),
    }
    if proba is not None:
        out["roc_auc_ovr_macro"] = roc_auc_score(y_true, proba, multi_class="ovr", average="macro")
    return {k: float(v) for k, v in out.items()}


def per_class_report(y_true, y_pred) -> dict:
    return classification_report(
        y_true, y_pred, labels=range(len(C.CLASSES)), target_names=C.CLASSES,
        output_dict=True, zero_division=0,
    )


def plot_confusion(y_true, y_pred, title: str, ax=None, normalise: bool = True):
    cm = confusion_matrix(y_true, y_pred, labels=range(len(C.CLASSES)))
    if normalise:
        cm = cm / cm.sum(axis=1, keepdims=True)
    if ax is None:
        _, ax = plt.subplots(figsize=(7.5, 6))
    sns.heatmap(cm, annot=True, fmt=".3f" if normalise else "d", cmap="mako_r",
                xticklabels=C.CLASSES, yticklabels=C.CLASSES, cbar=False, ax=ax,
                annot_kws={"size": 8})
    ax.set_xlabel("Prédiction")
    ax.set_ylabel("Vraie famille")
    ax.set_title(title)
    return ax
