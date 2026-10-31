"""Robustness analysis: re-solve under perturbed projections and count recurring decisions.

Projection error is mostly persistent per player (if we over-rate a player we
over-rate him every week), so each simulation draws one multiplicative error per
player, shared across the horizon, plus a small independent per-GW term. The
epistemic error is larger for rotation risks (low expected minutes).
"""

from __future__ import annotations

import copy
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
import pandas as pd

from elitefpl.models.xp import Projection
from elitefpl.optimise.solver_adapter import run_solver


@dataclass
class SensitivityResult:
    n: int
    move_freq: pd.DataFrame  # transfer-pair sets and frequencies
    in_freq: pd.Series
    out_freq: pd.Series
    captain_freq: pd.Series
    n_transfers_freq: pd.Series


def perturb(proj: Projection, seed: int, base_sd: float = 0.12, rotation_sd: float = 0.25,
            gw_sd: float = 0.05) -> Projection:
    rng = np.random.default_rng(seed)
    p = copy.copy(proj)
    w = proj.players.copy()
    persistent = rng.standard_normal(len(w))
    for g in proj.gws:
        xm = (w[f"{g}_xMins"] / 90).clip(0, 1)
        sd = base_sd + rotation_sd * (1 - xm)
        eps = persistent * sd + gw_sd * rng.standard_normal(len(w))
        w[f"{g}_Pts"] = (w[f"{g}_Pts"] * np.exp(eps - 0.5 * sd**2)).clip(lower=0)
    p.players = w
    return p


def _job(args):
    proj, state, bootstrap, horizon, seed, overrides = args
    pp = perturb(proj, seed)
    r = run_solver(pp, state, bootstrap, horizon=horizon, label=f"sens{seed}", overrides=overrides)
    gp = r.first
    return sorted(gp.transfers_in), sorted(gp.transfers_out), gp.captain, gp.chip


def run_sensitivity(proj: Projection, state, bootstrap: dict, horizon: int = 5, n: int = 24, workers: int = 4,
                    overrides: dict | None = None) -> SensitivityResult:
    overrides = {"secs": 45, "gap": 0.01, **(overrides or {})}
    jobs = [(proj, state, bootstrap, horizon, seed, overrides) for seed in range(n)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        out = list(ex.map(_job, jobs))
    names = proj.players["web_name"].to_dict()
    pairs = Counter()
    ins, outs, caps, nt = Counter(), Counter(), Counter(), Counter()
    for t_in, t_out, cap, _chip in out:
        key = (" + ".join(names[i] for i in t_out) or "-") + "  ->  " + (" + ".join(names[i] for i in t_in) or "-")
        pairs[key] += 1
        ins.update(names[i] for i in t_in)
        outs.update(names[i] for i in t_out)
        caps[names[cap]] += 1
        nt[len(t_in)] += 1
    mf = pd.DataFrame([{"moves": k, "count": v, "share": v / n} for k, v in pairs.most_common()])
    to_s = lambda c: pd.Series(dict(c.most_common())) / n  # noqa: E731
    return SensitivityResult(n=n, move_freq=mf, in_freq=to_s(ins), out_freq=to_s(outs), captain_freq=to_s(caps),
                             n_transfers_freq=to_s(nt))
