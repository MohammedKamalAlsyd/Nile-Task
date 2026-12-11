"""Deterministic stratified test subsetting and clean raw-rater lookup for ELLIPSE RQ #1."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import cohen_kappa_score
from sklearn.model_selection import StratifiedShuffleSplit

from model.schemas import CRITERIA

ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw"
TRAIT_COLS = [c.capitalize() for c in CRITERIA]


def score_band(overall: pd.Series) -> pd.Series:
    """Group Overall scores into Low (<=2.0), Mid (2.5-3.5), High (>=4.0)."""
    return pd.Series(
        np.where(overall <= 2.0, "Low", np.where(overall >= 4.0, "High", "Mid")),
        index=overall.index,
    )


def qwk_half(y_true, y_pred) -> float:
    """Quadratic Weighted Kappa on ELLIPSE's 9-level 0.5-increment grid (mapped to 2..10)."""
    return float(
        cohen_kappa_score(
            np.rint(np.asarray(y_true, dtype=float) * 2).astype(int),
            np.rint(np.asarray(y_pred, dtype=float) * 2).astype(int),
            labels=list(range(2, 11)),
            weights="quadratic",
        )
    )


def load_splits() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load published train.csv and test.csv with string IDs and actual word counts."""
    train = pd.read_csv(DATA_RAW / "ELLIPSE_Final_github_train.csv", dtype={"text_id_kaggle": str})
    test = pd.read_csv(DATA_RAW / "ELLIPSE_Final_github_test.csv", dtype={"text_id_kaggle": str})
    train["wc_actual"] = train["full_text"].str.split().str.len()
    test["wc_actual"] = test["full_text"].str.split().str.len()
    return train, test


def select_stratified_subset(
    df: pd.DataFrame,
    n: int = 200,
    seed: int = 42,
) -> pd.DataFrame:
    """Select a reproducible N-essay subset stratified by Overall band and prompt frequency."""
    bands = score_band(pd.Series(df["Overall"]))
    prompt_counts_map = df["prompt"].value_counts().to_dict()
    prompt_counts = pd.Series([prompt_counts_map[p] for p in df["prompt"]], index=df.index)
    prompt_tier = pd.Series(
        pd.qcut(prompt_counts, q=3, labels=["SmallP", "MedP", "LargeP"]),
        index=df.index,
    ).astype(str)
    strata = bands + "_" + prompt_tier

    # Fall back to score_band alone if any stratum has <2 samples
    if (strata.value_counts() < 2).any():
        strata = bands

    splitter = StratifiedShuffleSplit(n_splits=1, test_size=n, random_state=seed)
    _, subset_idx = next(splitter.split(df, strata))
    subset = df.iloc[subset_idx].sort_values("text_id_kaggle").reset_index(drop=True)
    subset["score_band"] = score_band(pd.Series(subset["Overall"]))
    return subset


def subset_sha256(df: pd.DataFrame) -> str:
    """Short deterministic fingerprint of the selected essay IDs for auditability."""
    joined = "\n".join(sorted(df["text_id_kaggle"].astype(str)))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:12]


def load_clean_raw_raters() -> pd.DataFrame:
    """Load raw individual-rater scores, resolving the 10 duplicate Filename pairs to Row 2."""
    raw = pd.read_csv(
        DATA_RAW / "ellipsis_raw_rater_scores_anon_all_essay.csv",
        dtype={"text_id_kaggle": str, "Filename": str},
    )
    dup_mask = raw["Filename"].duplicated(keep=False)
    dup_df = pd.DataFrame(raw.loc[dup_mask])
    drop_idx: list[int] = []
    for _, grp in dup_df.groupby("Filename"):
        with_id = pd.DataFrame(grp.loc[grp["text_id_kaggle"].notna()])
        without_id = pd.DataFrame(grp.loc[grp["text_id_kaggle"].isna()])
        if len(with_id) == 1 and len(without_id) == 1:
            raw.loc[without_id.index[0], "text_id_kaggle"] = with_id["text_id_kaggle"].iloc[0]
            drop_idx.append(int(str(with_id.index[0])))
    if drop_idx:
        raw = raw.drop(index=drop_idx)
    return raw.dropna(subset=["text_id_kaggle"]).drop_duplicates("text_id_kaggle")
