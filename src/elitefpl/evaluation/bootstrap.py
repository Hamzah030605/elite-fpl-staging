"""Resampling and power tools for comparing decision policies and forecasts.

Weekly FPL outcomes are autocorrelated (a squad persists across weeks) and decisions made in the same gameweek share
shocks, so an i.i.d. bootstrap understates uncertainty. Two resampling schemes are provided:

* ``circular_block_bootstrap`` - for an ordered series (e.g. weekly paired differences along one season path);
* ``cluster_bootstrap``        - for observations grouped by gameweek (e.g. many player-level or decision-level
                                 differences sharing the same week); whole clusters are resampled.

``power`` helpers report the smallest effect that a given standard error could reliably detect, which is how we
decide whether a "no significant difference" result means "equal" or merely "unmeasurable".
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import NormalDist

import numpy as np

_N = NormalDist()


@dataclass
class Interval:
    mean: float
    se: float
    lo: float
    hi: float
    n: int
    method: str

    def contains(self, x: float) -> bool:
        return self.lo <= x <= self.hi

    def as_dict(self) -> dict:
        return {"mean": self.mean, "se": self.se, "ci95": [self.lo, self.hi], "n": self.n, "method": self.method}


def _interval(point: float, boots: np.ndarray, n: int, method: str, level: float = 0.95) -> Interval:
    a = (1 - level) / 2
    return Interval(float(point), float(np.std(boots, ddof=1)), float(np.quantile(boots, a)), float(np.quantile(boots, 1 - a)), int(n), method)


def circular_block_bootstrap(x, block: int = 4, n_boot: int = 4000, seed: int = 0, stat=np.mean) -> Interval:
    """Circular block bootstrap of ``stat`` for an ordered series (preserves short-range dependence)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n == 0:
        raise ValueError("empty series")
    block = max(1, min(block, n))
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(n_boot, n_blocks))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % n
    idx = idx.reshape(n_boot, -1)[:, :n]
    boots = stat(x[idx], axis=1)
    return _interval(stat(x), boots, n, f"circular block bootstrap (block={block})")


def cluster_bootstrap(values, clusters, n_boot: int = 4000, seed: int = 0) -> Interval:
    """Resample whole clusters (e.g. gameweeks) with replacement; mean of all observations in the drawn clusters."""
    v = np.asarray(values, dtype=float)
    c = np.asarray(clusters)
    uniq, inv = np.unique(c, return_inverse=True)
    sums = np.bincount(inv, weights=v)
    cnts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(uniq), size=(n_boot, len(uniq)))
    boots = sums[pick].sum(axis=1) / cnts[pick].sum(axis=1)
    return _interval(v.mean(), boots, len(v), f"cluster bootstrap ({len(uniq)} clusters)")


def paired_difference(a, b, block: int = 4, n_boot: int = 4000, seed: int = 0) -> Interval:
    """Mean of (a - b) for two aligned ordered series, with a circular block bootstrap interval."""
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    return circular_block_bootstrap(d, block=block, n_boot=n_boot, seed=seed)


def effective_sample_size(x) -> float:
    """n / (1 + 2 * sum of positive-lag autocorrelations) with Geyer's initial-positive-sequence truncation."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 4:
        return float(n)
    xc = x - x.mean()
    var = (xc**2).sum()
    if var == 0:
        return float(n)
    acf = np.correlate(xc, xc, mode="full")[n - 1:] / var
    total = 0.0
    for lag in range(1, n - 1, 2):
        pair = acf[lag] + (acf[lag + 1] if lag + 1 < n else 0.0)
        if pair <= 0:
            break
        total += pair
    return float(n / (1 + 2 * total))


def minimum_detectable_effect(se: float, alpha: float = 0.05, power: float = 0.8) -> float:
    """Smallest true effect detected with the given power by a two-sided test at level alpha."""
    return (_N.inv_cdf(1 - alpha / 2) + _N.inv_cdf(power)) * se


def required_n(sd: float, effect: float, alpha: float = 0.05, power: float = 0.8) -> float:
    """Independent observations needed to detect ``effect`` when single observations have standard deviation ``sd``."""
    return ((_N.inv_cdf(1 - alpha / 2) + _N.inv_cdf(power)) * sd / effect) ** 2


def power_at(effect: float, se: float, alpha: float = 0.05) -> float:
    z = _N.inv_cdf(1 - alpha / 2)
    return 1 - _N.cdf(z - abs(effect) / se) + _N.cdf(-z - abs(effect) / se)


def summarise_power(diffs, se: float | None = None, effect_of_interest: float = 1.0) -> dict:
    """Plain-language power summary for a set of paired per-period differences."""
    d = np.asarray(diffs, dtype=float)
    sd = float(d.std(ddof=1))
    se = se if se is not None else sd / np.sqrt(effective_sample_size(d))
    return {"n": int(len(d)), "sd_per_period": sd, "effective_n": effective_sample_size(d), "se": float(se),
            "mde_80pct_power": minimum_detectable_effect(se), "power_to_detect_effect_of_interest": power_at(effect_of_interest, se),
            "effect_of_interest": effect_of_interest, "n_needed_for_effect_of_interest": required_n(sd, effect_of_interest)}
