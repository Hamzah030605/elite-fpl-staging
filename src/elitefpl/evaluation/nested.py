"""Nested walk-forward selection.

Any setting chosen on the same data it is evaluated on is optimistically biased. Here every outer block (a run of
gameweeks) is predicted with the candidate that minimised loss on *targets already known* before that block began,
so the reported out-of-sample loss includes the cost of having to choose. Selection can be done per group
(e.g. per position). Time is ordered by (season index, gameweek); a training row is usable only if its *target*
gameweek lies strictly before the first forecast gameweek of the block, exactly as the production ridge is trained.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd


def add_time(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "season_idx" not in df:
        df["season_idx"] = df["season"].map({s: i for i, s in enumerate(sorted(df["season"].unique()))})
    df["time"] = df["season_idx"] * 100 + df["k"]
    df["target_time"] = df["season_idx"] * 100 + df["t"]
    return df


def outer_blocks(df: pd.DataFrame, block: int = 5, first_k: int = 3):
    """Yield (block_label, test_index, train_index) with train = rows whose target time precedes the block's first forecast."""
    df = add_time(df)
    for (s_idx, b), g in df.groupby(["season_idx", (df["k"] - first_k) // block]):
        cutoff = s_idx * 100 + g["k"].min()
        yield (int(s_idx), int(b)), g.index, df.index[df["target_time"] < cutoff]


def nested_select(df: pd.DataFrame, candidates: Sequence, predict: Callable[[pd.DataFrame, object], np.ndarray],
                  group: str | None = None, block: int = 5, min_train_rows: int = 5000, target: str = "actual"):
    """Returns (predictions aligned to df.index with NaN where no training data existed, log of the chosen candidates)."""
    df = add_time(df)
    out = pd.Series(np.nan, index=df.index)
    log = []
    groups = [None] if group is None else sorted(df[group].dropna().unique())
    for label, test_idx, train_idx in outer_blocks(df, block):
        if len(train_idx) < min_train_rows:
            continue
        for g in groups:
            tr = df.loc[train_idx] if g is None else df.loc[train_idx][df.loc[train_idx, group] == g]
            te = df.loc[test_idx] if g is None else df.loc[test_idx][df.loc[test_idx, group] == g]
            if len(tr) == 0 or len(te) == 0:
                continue
            losses = [float(np.nanmean((predict(tr, c) - tr[target].to_numpy()) ** 2)) for c in candidates]
            best = candidates[int(np.argmin(losses))]
            out.loc[te.index] = predict(te, best)
            log.append({"block": label, "group": g, "chosen": best, "train_rows": len(tr), "train_mse": min(losses)})
    return out, pd.DataFrame(log)
