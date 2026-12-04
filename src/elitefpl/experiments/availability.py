"""Stage 7, Experiment U: a statistically calibrated conversion of *verified* availability information into minutes-class probabilities (framework; deployed nowhere).

Rules enforced in code (``admissible``): every item has a source class, a publication time and a collection time (publication never after collection); only verified items
from the *updating* classes may change a probability; reports from other classes change it only through a measured reliability weight (not implemented until their track record
exists); rumours never. A language model may extract structure from text but cannot supply a probability: the only way a probability moves is ``apply`` with coefficients fitted
by ``fit`` on archived items and realised minutes, trained chronologically.
Model: logit P(minutes >= 60 | item) = logit(prior) + beta[level], level = discrete flag state; beta ridge-shrunk toward 0 (0 = trust the minutes model).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

SOURCE_CLASSES = ("official_flag", "club_statement", "press_conference", "named_journalist", "aggregator", "rumour")
UPDATING = ("official_flag", "club_statement")


@dataclass(frozen=True)
class InfoItem:
    player_id: int
    source: str
    source_class: str
    published_at: str  # ISO UTC, as stated by the source (None if unknown)
    collected_at: str  # ISO UTC, when we captured it
    verified: bool
    claim: str  # the statement as published
    interpretation: str  # explicit reading, e.g. "ruled out of the next match"
    confidence: str  # "verified fact" | "report" | "rumour"


def admissible(item: InfoItem) -> bool:
    if item.source_class not in SOURCE_CLASSES or item.confidence not in ("verified fact", "report", "rumour"):
        return False
    if item.published_at and item.published_at > item.collected_at:  # information cannot be older than its collection stamp reversed
        return False
    return bool(item.verified and item.source_class in UPDATING and item.confidence == "verified fact")


def flag_level(status: str, chance: float | None) -> str:
    """Discrete flag state from the official fields."""
    c = 100 if chance is None or chance != chance else int(chance)
    if status == "a" and c >= 100:
        return "available"
    if status in ("i", "s", "u", "n") or c == 0:
        return "out"
    return f"doubt_{25 * round(c / 25)}"


def _logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit(prior: np.ndarray, level: np.ndarray, y: np.ndarray, ridge: float = 5.0, iters: int = 50) -> dict[str, float]:
    """Offset logistic regression with one ridge-penalised coefficient per level (IRLS)."""
    levels = sorted(set(level))
    X = np.stack([(level == lv).astype(float) for lv in levels], axis=1)
    off = _logit(prior)
    beta = np.zeros(len(levels))
    for _ in range(iters):
        eta = off + X @ beta
        p = 1 / (1 + np.exp(-eta))
        W = p * (1 - p)
        g = X.T @ (y - p) - ridge * beta
        H = X.T @ (X * W[:, None]) + ridge * np.eye(len(levels))
        step = np.linalg.solve(H, g)
        beta += step
        if np.abs(step).max() < 1e-8:
            break
    return dict(zip(levels, beta.tolist(), strict=True))


def apply(prior: np.ndarray, level: np.ndarray, beta: dict[str, float]) -> np.ndarray:
    b = np.array([beta.get(lv, 0.0) for lv in level])
    return 1 / (1 + np.exp(-(_logit(prior) + b)))
