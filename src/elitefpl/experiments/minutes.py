"""Point-in-time minutes-history features, suspension tracking and class-probability scoring for Experiment D.

Everything is computed from matches with gameweek < k only (the same cut-off as every other feature in the frame).

Minutes classes (one fixture): 0 = did not play, 1 = 1-59 minutes (substitute, or taken off early), 2 = 60+ minutes.
The structural model's implied class probabilities are P(2) = p60, P(1) = P(appear) - p60, P(0) = 1 - P(appear), where
P(appear) = (appearance points) - p60 because an appearance is worth 1 point and 60+ minutes a further 1.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from elitefpl.backtest.history import SeasonData

BAN_THRESHOLDS = ((5, 19), (10, 32), (15, 37))  # (yellow cards, last gameweek by which they count) -> 1, 2, 3 match bans


def class_of(minutes: pd.Series | np.ndarray) -> np.ndarray:
    m = np.asarray(minutes, dtype=float)
    return np.where(m >= 60, 2, np.where(m > 0, 1, 0))


def structural_class_probs(df: pd.DataFrame) -> np.ndarray:
    p60 = df["c_p60"].to_numpy(float)
    papp = np.clip(df["c_pts_app"].to_numpy(float) - p60, p60, 1.0)
    p = np.c_[1 - papp, papp - p60, p60]
    return np.clip(p, 1e-6, 1.0) / np.clip(p, 1e-6, 1.0).sum(1, keepdims=True)


def history_features(season: str) -> pd.DataFrame:
    """For every (player, k): matches, appearances, starts, 60+ games before k; minutes in the latest match; current zero-minute run."""
    return history_from_matches(SeasonData(season).gw[["player_id", "event", "kickoff_time", "minutes", "starts", "yellow_cards", "red_cards"]])


def history_from_matches(matches: pd.DataFrame) -> pd.DataFrame:
    g = matches.sort_values(["player_id", "kickoff_time"]).copy()
    g["app"] = (g["minutes"] > 0).astype(int)
    g["m60"] = (g["minutes"] >= 60).astype(int)
    g["zero"] = (g["minutes"] == 0).astype(int)
    grp = g.groupby("player_id")
    for c in ("app", "m60", "starts", "yellow_cards", "red_cards"):
        g[f"cum_{c}"] = grp[c].cumsum()
    g["cum_n"] = grp.cumcount() + 1
    g["red_event"] = np.where(g["red_cards"] > 0, g["event"], np.nan)
    g["last_red_event"] = g.groupby("player_id")["red_event"].ffill()
    run = (g["zero"] != grp["zero"].shift()).cumsum()
    g["zero_run"] = g["zero"] * (g.groupby(["player_id", run]).cumcount() + 1)
    last = int(g["event"].max())
    frames = []
    for k in range(2, last + 2):
        prev = g[g["event"] < k].groupby("player_id").tail(1).set_index("player_id")
        f = prev[["cum_n", "cum_app", "cum_m60", "cum_starts", "minutes", "zero_run", "cum_yellow_cards", "cum_red_cards", "last_red_event"]].copy()
        f.columns = ["h_n", "h_app", "h_m60", "h_starts", "h_last_min", "h_zero_run", "h_yc", "h_rc", "h_last_red_event"]
        f["h_red_age"] = k - f["h_last_red_event"]  # gameweeks since the latest red card (1 = shown in the previous gameweek)
        f["k"] = k
        # yellow and red cards shown in the latest gameweek before k (exact suspension tracking needs the very last match)
        latest = g[g["event"] == k - 1].groupby("player_id")[["yellow_cards", "red_cards"]].sum()
        f["h_yc_last"] = latest["yellow_cards"].reindex(f.index).fillna(0)
        f["h_rc_last"] = latest["red_cards"].reindex(f.index).fillna(0)
        prev3 = g[(g["event"] >= k - 3) & (g["event"] < k)].groupby("player_id")["red_cards"].sum()
        f["h_rc_last3"] = prev3.reindex(f.index).fillna(0)
        frames.append(f.reset_index())
    return pd.concat(frames, ignore_index=True)


def add_history(df: pd.DataFrame, hist_by_season: dict[str, pd.DataFrame] | None = None) -> pd.DataFrame:
    """Join history features and derive empirical-Bayes availability rates (partial pooling towards the position mean).
    ``hist_by_season`` supplies precomputed history (e.g. from a live snapshot) instead of reading the archive."""
    parts = []
    for s in sorted(df["season"].unique()):
        h = (hist_by_season or {}).get(s)
        h = history_features(s) if h is None else h.copy()
        h["season"] = s
        parts.append(h)
    h = pd.concat(parts, ignore_index=True)
    out = df.merge(h, on=["season", "k", "player_id"], how="left")
    for c in ("h_n", "h_app", "h_m60", "h_starts", "h_zero_run", "h_yc", "h_rc", "h_yc_last", "h_rc_last", "h_rc_last3"):
        out[c] = out[c].fillna(0)
    out["h_last_min"] = out["h_last_min"].fillna(out["f_prev_min"])
    # partial pooling: (events + m * prior) / (matches + m); the prior is last season's minutes share when known, else the position mean
    m = 6.0
    prior_m60 = (out["f_prev_min"] / 90.0).clip(0, 1)
    pos_m60 = out.groupby(["season", "k", "element_type"])["h_m60"].transform("sum") / out.groupby(["season", "k", "element_type"])["h_n"].transform("sum").clip(lower=1)
    prior_m60 = prior_m60.fillna(pos_m60).fillna(0.5)
    out["eb_p60"] = (out["h_m60"] + m * prior_m60) / (out["h_n"] + m)
    out["eb_papp"] = (out["h_app"] + m * prior_m60.clip(lower=0.1)) / (out["h_n"] + m)
    out["eb_pstart"] = (out["h_starts"] + m * prior_m60) / (out["h_n"] + m)
    # Exact suspension tracking. A straight red costs the next three matches (a second-yellow red only one, which this rule
    # over-counts); a yellow-card ban (5 yellows by GW19, 10 by GW32, 15 by GW37) costs the next 1, 2 or 3 matches. A target
    # gameweek t is affected when it falls within the ban counted from the gameweek in which the card was shown.
    lead = (out["t"] - out["k"]) if "t" in out else 0
    red_age = out["h_red_age"]
    out["susp_red"] = (red_age.notna() & ((lead + red_age) <= 3)).astype(float)
    ban = np.zeros(len(out))
    for n_yc, until, length in ((5, 19, 1), (10, 32, 2), (15, 37, 3)):
        hit = (out["h_yc"] == n_yc) & (out["h_yc_last"] > 0) & ((out["k"] - 1) <= until)
        ban = np.maximum(ban, (hit & ((lead + 1) <= length)).to_numpy(float))
    out["susp_yellow"] = ban
    out["yc_to_ban"] = out["h_yc"].map(lambda v: min([n - v for n, _ in BAN_THRESHOLDS if n - v > 0] or [9]))
    return out
