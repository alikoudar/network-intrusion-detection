"""Feature selection and the signed-log + standardisation transform."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C

NON_FEATURES = {C.LABEL_COL, C.TARGET_COL, "capture"}


def signed_log1p(x: np.ndarray) -> np.ndarray:
    return np.sign(x) * np.log1p(np.abs(x))


@dataclass
class FeatureSelector:
    """Drops constant columns, then one column of every highly correlated pair.

    Fitted on the training split only to avoid leaking information from the
    validation and test sets.
    """

    corr_threshold: float = C.CORR_THRESHOLD
    features_: list[str] = field(default_factory=list)
    dropped_constant_: list[str] = field(default_factory=list)
    dropped_correlated_: dict[str, str] = field(default_factory=dict)

    def fit(self, df: pd.DataFrame) -> "FeatureSelector":
        cols = [c for c in df.columns if c not in NON_FEATURES]
        X = df[cols].astype("float64")
        nunique = X.nunique()
        self.dropped_constant_ = nunique[nunique <= 1].index.tolist()
        X = X.drop(columns=self.dropped_constant_)

        corr = X.corr(method="pearson").abs()
        upper = corr.where(np.triu(np.ones(corr.shape, dtype=bool), k=1))
        self.dropped_correlated_ = {}
        for col in upper.columns:
            partners = upper.index[upper[col] > self.corr_threshold].tolist()
            partners = [p for p in partners if p not in self.dropped_correlated_]
            if partners and col not in self.dropped_correlated_:
                self.dropped_correlated_[col] = partners[0]
        self.features_ = [c for c in X.columns if c not in self.dropped_correlated_]
        return self

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        return df[self.features_].to_numpy(dtype=np.float32)

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps({
            "features": self.features_,
            "dropped_constant": self.dropped_constant_,
            "dropped_correlated": self.dropped_correlated_,
        }, indent=2))

    @classmethod
    def load(cls, path: Path) -> "FeatureSelector":
        d = json.loads(Path(path).read_text())
        fs = cls()
        fs.features_ = d["features"]
        fs.dropped_constant_ = d["dropped_constant"]
        fs.dropped_correlated_ = d["dropped_correlated"]
        return fs


@dataclass
class LogStandardiser:
    """signed_log1p followed by z-scoring; used by the linear model and the MLP."""

    mean_: np.ndarray | None = None
    std_: np.ndarray | None = None

    def fit(self, X: np.ndarray) -> "LogStandardiser":
        Z = signed_log1p(X.astype(np.float64))
        self.mean_ = Z.mean(axis=0)
        self.std_ = Z.std(axis=0)
        self.std_[self.std_ < 1e-8] = 1.0
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return ((signed_log1p(X.astype(np.float64)) - self.mean_) / self.std_).astype(np.float32)
