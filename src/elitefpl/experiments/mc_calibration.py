"""Calibrated predictive distributions of one-gameweek points, and a copula for joint scenarios (Experiment E).

Marginal: Y = 0 with probability p_absent (the minutes model of Experiment D), otherwise Y | played has an *empirical,
integer-valued* distribution estimated, per position, in ten bins of the expected points given that the player plays
(forecast / (1 - p_absent)), with linear mixing of neighbouring bins and pseudo-count shrinkage towards the position's pooled
distribution. Because the distributions come from earlier realised points they are calibrated by construction (up to
stationarity), they are discrete, and they keep the absence mass at zero.

Joint: a Gaussian copula on the normal scores of the randomised probability-integral transform. Correlations are estimated, by
position group and by relation (same club; opposing clubs in the same fixture), from earlier gameweeks. The structural
Monte Carlo of the production pipeline has no such terms between players.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

LO, HI = -4, 30
SUPPORT = np.arange(LO, HI + 1)
GROUP = {1: "D", 2: "D", 3: "M", 4: "F"}  # goalkeepers share the defensive group (clean sheets, goals conceded)
PAIR_TYPES = [("D", "D"), ("D", "M"), ("D", "F"), ("M", "M"), ("M", "F"), ("F", "F")]


def _hist(y: np.ndarray) -> np.ndarray:
    h = np.bincount(np.clip(y, LO, HI).astype(int) - LO, minlength=len(SUPPORT)).astype(float)
    return h


def tilt(pmf: np.ndarray, target: np.ndarray, lo: float = -8.0, hi: float = 8.0, iters: int = 60) -> np.ndarray:
    """Exponentially tilt each pmf row so that its mean equals ``target`` (integer support and the shape are preserved)."""
    s = SUPPORT.astype(float)

    def weights(theta):
        z = theta[:, None] * s[None, :]
        z -= z.max(axis=1, keepdims=True)  # per-row normalisation keeps exp() in range for either sign of theta
        return pmf * np.exp(z)

    a, b = np.full(len(pmf), lo), np.full(len(pmf), hi)
    for _ in range(iters):
        mid = (a + b) / 2
        w = weights(mid)
        up = (w @ s) / w.sum(axis=1) < target
        a, b = np.where(up, mid, a), np.where(up, b, mid)
    w = weights((a + b) / 2)
    return w / w.sum(axis=1, keepdims=True)


class Marginals:
    """Y = 0 with probability p_absent, else an empirical integer distribution whose *mean* is aligned (by exponential tilting)
    to a target: ``mode='ens'`` the forecast itself (divided by the probability of playing), ``'cal'`` an empirically
    calibrated version of it (per-position linear map fitted on earlier data), ``'none'`` the raw nearest-bin distribution."""

    def __init__(self, bins: int = 12, kappa: float = 25.0, mode: str = "cal"):
        self.bins, self.kappa, self.mode = bins, kappa, mode
        self.pos: dict[int, dict] = {}

    @staticmethod
    def played_mean(mu: np.ndarray, p_abs: np.ndarray) -> np.ndarray:
        return np.clip(mu, 0.05, None) / np.clip(1.0 - p_abs, 0.15, 1.0)

    def fit(self, train: pd.DataFrame, mu_col: str, p_abs_col: str) -> Marginals:
        d = train[train["actual_minutes"] > 0]
        for et in (1, 2, 3, 4):
            g = d[d["element_type"] == et]
            if len(g) < 300:
                continue
            x = self.played_mean(g[mu_col].to_numpy(), g[p_abs_col].to_numpy())
            y = g["actual"].to_numpy()
            pooled = _hist(y) + 0.5
            pooled /= pooled.sum()
            qs = np.unique(np.r_[np.linspace(0, 0.9, self.bins - 2 + 1)[1:-1], 0.95, 0.985])
            edges = np.unique(np.quantile(x, qs))
            ids = np.searchsorted(edges, x, side="right")
            centers, pmfs = [], []
            for b in range(len(edges) + 1):
                m = ids == b
                if m.sum() < 30:
                    continue
                h = _hist(y[m]) + self.kappa * pooled
                pmfs.append(h / h.sum())
                centers.append(float(x[m].mean()))
            slope, intercept = np.polyfit(x, y, 1)
            self.pos[et] = {"edges": edges, "centers": np.array(centers), "pmfs": np.array(pmfs), "a": float(intercept), "b": float(slope)}
        return self

    def target_mean(self, et: int, x: np.ndarray) -> np.ndarray:
        m = self.pos[et]
        return np.clip(m["a"] + m["b"] * x, 0.3, 20.0) if self.mode == "cal" else np.clip(x, 0.3, 20.0)

    def pmf_played(self, et: np.ndarray, x: np.ndarray) -> np.ndarray:
        out = np.full((len(x), len(SUPPORT)), np.nan)
        for e, m in self.pos.items():
            sel = et == e
            if not sel.any():
                continue
            j = np.argmin(np.abs(x[sel][:, None] - m["centers"][None, :]), axis=1)
            base = m["pmfs"][j]
            out[sel] = base if self.mode == "none" else tilt(base, self.target_mean(e, x[sel]))
        return out

    def pmf(self, et: np.ndarray, mu: np.ndarray, p_abs: np.ndarray) -> np.ndarray:
        pp = self.pmf_played(et, self.played_mean(mu, p_abs))
        out = (1 - p_abs)[:, None] * pp
        out[:, 0 - LO] += p_abs  # absent -> exactly zero points
        return out


def randomised_pit(pmf: np.ndarray, y: np.ndarray, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    cdf = np.cumsum(pmf, axis=1)
    yi = np.clip(y, LO, HI).astype(int) - LO
    hi = cdf[np.arange(len(y)), yi]
    lo = hi - pmf[np.arange(len(y)), yi]
    return lo + rng.random(len(y)) * (hi - lo), lo, hi


def fit_correlations(train: pd.DataFrame, marg: Marginals, mu_col: str, p_abs_col: str, seed: int = 0) -> dict:
    """Average correlation of played-conditional normal scores by pair type, for team-mates and for opponents."""
    d = train[(train["actual_minutes"] > 0) & (train["nfix"] == 1) & (train["lead"] == 0)].copy()
    x = marg.played_mean(d[mu_col].to_numpy(), d[p_abs_col].to_numpy())
    pmf = marg.pmf_played(d["element_type"].to_numpy(), x)
    ok = ~np.isnan(pmf).any(axis=1)
    d, pmf = d[ok], pmf[ok]
    u, _, _ = randomised_pit(pmf, d["actual"].to_numpy(), np.random.default_rng(seed))
    d["z"] = norm.ppf(np.clip(u, 1e-4, 1 - 1e-4))
    d["grp"] = d["element_type"].map(GROUP)
    sums = {("same", p): [0.0, 0] for p in PAIR_TYPES} | {("opp", p): [0.0, 0] for p in PAIR_TYPES}
    for _, g in d.groupby(["season", "k"]):
        for _, tm in g.groupby("team"):
            opp = tm["opp"].iloc[0]
            mine = tm
            theirs = g[g["team"] == opp]
            for rel, other in (("same", mine), ("opp", theirs)):
                if len(other) == 0:
                    continue
                for (ga, gb) in PAIR_TYPES:
                    a = mine[mine["grp"] == ga]["z"].to_numpy()
                    b = other[other["grp"] == gb]["z"].to_numpy()
                    if len(a) == 0 or len(b) == 0:
                        continue
                    prod = np.outer(a, b)
                    if rel == "same" and ga == gb:
                        n = len(a) * (len(a) - 1)
                        s = prod.sum() - np.trace(prod)
                    else:
                        n, s = prod.size, prod.sum()
                    sums[(rel, (ga, gb))][0] += s
                    sums[(rel, (ga, gb))][1] += n
    return {k: (v[0] / v[1] if v[1] > 100 else 0.0) for k, v in sums.items()}


def correlation_matrix(pool: pd.DataFrame, rho: dict) -> np.ndarray:
    """Correlation of the normal scores of the pool's players (rows carry element_type, team, opp)."""
    g = pool["element_type"].map(GROUP).to_numpy()
    tm, op = pool["team"].to_numpy(), pool["opp"].to_numpy()
    n = len(pool)
    R = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            rel = "same" if tm[i] == tm[j] else ("opp" if op[i] == tm[j] else None)
            if rel is None:
                continue
            key = (g[i], g[j]) if (g[i], g[j]) in PAIR_TYPES else (g[j], g[i])
            R[i, j] = R[j, i] = rho.get((rel, key), 0.0)
    w, v = np.linalg.eigh(R)
    R = (v * np.clip(w, 1e-3, None)) @ v.T
    d = np.sqrt(np.diag(R))
    return R / np.outer(d, d)


def draw_joint(pool: pd.DataFrame, pmf: np.ndarray, p_abs: np.ndarray, rho: dict | None, n: int = 20000, seed: int = 0, return_played: bool = False):
    """n joint scenarios of the pool's points (n x players). ``rho=None`` gives independent draws. With ``return_played`` also
    returns the matrix of who played (absent players score zero and cannot be auto-substituted into the XI)."""
    rng = np.random.default_rng(seed)
    m = len(pool)
    pp = (pmf - p_abs[:, None] * (np.arange(len(SUPPORT)) == -LO)[None, :]) / np.clip(1 - p_abs, 1e-6, None)[:, None]  # played-conditional pmf
    pp = np.clip(pp, 0, None)
    pp[:, -LO] += 1e-12  # a player who is certainly absent has no played-conditional distribution; any placeholder is masked below
    pp /= pp.sum(axis=1, keepdims=True)
    cdf = np.cumsum(pp, axis=1)
    z = rng.standard_normal((n, m))
    if rho is not None:
        z = z @ np.linalg.cholesky(correlation_matrix(pool, rho)).T
    u = norm.cdf(z)
    y = np.empty((n, m))
    for j in range(m):
        y[:, j] = SUPPORT[np.minimum(np.searchsorted(cdf[j], u[:, j]), len(SUPPORT) - 1)]
    absent = rng.random((n, m)) < p_abs[None, :]
    pts = np.where(absent, 0.0, y)
    return (pts, ~absent) if return_played else pts
