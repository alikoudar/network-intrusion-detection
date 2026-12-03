"""Loading, cleaning, sampling and splitting CIC-IDS2017 flows."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from . import config as C


def load_raw(raw_dir: Path = C.RAW_DIR) -> pd.DataFrame:
    """Concatenate the eight daily parquet captures into one frame."""
    files = sorted(Path(raw_dir).glob("*.parquet"))
    if not files:
        raise FileNotFoundError(
            f"No parquet files in {raw_dir}. Run scripts/download_data.sh first."
        )
    frames = []
    for f in files:
        df = pd.read_parquet(f)
        df["capture"] = f.stem.replace("-no-metadata", "")
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def normalise_labels(labels: pd.Series) -> pd.Series:
    return labels.str.replace("�", "-", regex=False).str.replace(r"\s+", " ", regex=True).str.strip()


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Return a cleaned frame plus a log of every row removed and why."""
    log: dict[str, int] = {"rows_in": len(df)}
    df = df.copy()
    df[C.LABEL_COL] = normalise_labels(df[C.LABEL_COL])

    num = df.select_dtypes("number").columns
    df[num] = df[num].replace([np.inf, -np.inf], np.nan)
    n = len(df)
    df = df.dropna(subset=num)
    log["dropped_nan_inf"] = n - len(df)

    n = len(df)
    df = df.drop_duplicates(subset=[c for c in df.columns if c != "capture"])
    log["dropped_duplicates"] = n - len(df)

    unknown = set(df[C.LABEL_COL].unique()) - set(C.FAMILY_MAP)
    if unknown:
        raise ValueError(f"Unmapped labels: {unknown}")
    df[C.TARGET_COL] = df[C.LABEL_COL].map(C.FAMILY_MAP)
    n = len(df)
    df = df[df[C.TARGET_COL].notna()]
    log["dropped_rare_classes"] = n - len(df)
    log["rows_out"] = len(df)
    return df.reset_index(drop=True), log


def stratified_cap(df: pd.DataFrame, caps: dict[str, int] = C.SAMPLING_CAPS,
                   seed: int = C.SEED) -> pd.DataFrame:
    """Down-sample the largest families to their cap, keep the others whole.

    Within a capped family, sub-labels (e.g. DoS Hulk vs slowloris) are sampled
    proportionally so that no attack variant disappears.
    """
    parts = []
    for fam, grp in df.groupby(C.TARGET_COL, sort=False):
        cap = caps.get(fam)
        if cap is None or len(grp) <= cap:
            parts.append(grp)
            continue
        frac = cap / len(grp)
        for _, sub in grp.groupby(C.LABEL_COL, sort=False):
            parts.append(sub.sample(max(1, int(round(len(sub) * frac))), random_state=seed))
    return pd.concat(parts).sample(frac=1.0, random_state=seed).reset_index(drop=True)


def split(df: pd.DataFrame, seed: int = C.SEED):
    """Stratified 70 / 15 / 15 train / validation / test split on the fine label."""
    train_val, test = train_test_split(
        df, test_size=C.TEST_SIZE, stratify=df[C.LABEL_COL], random_state=seed
    )
    val_rel = C.VAL_SIZE / (1 - C.TEST_SIZE)
    train, val = train_test_split(
        train_val, test_size=val_rel, stratify=train_val[C.LABEL_COL], random_state=seed
    )
    return train.reset_index(drop=True), val.reset_index(drop=True), test.reset_index(drop=True)
