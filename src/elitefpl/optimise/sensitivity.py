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
    n: int  # re-solves that produced a plan (shares below are fractions of this)
    move_freq: pd.DataFrame  # transfer-pair sets and frequencies
    in_freq: pd.Series
    out_freq: pd.Series
    captain_freq: pd.Series
    n_transfers_freq: pd.Series
    n_requested: int = 0
    n_failed: int = 0  # re-solves that hit the time limit without an incumbent (excluded, not fatal)
    failures: list[str] | None = None


def perturb(proj: Projection, seed: int, base_sd: float = 0.12, rotation_sd: float = 0.25,
            gw_sd: float = 0.05, team_sd: float = 0.10, team_gw_sd: float = 0.05) -> Projection:
    """Draw one 'what if our model is wrong' world.

    Besides the per-player persistent error, each *team* gets a persistent defensive error (shared by its GK/DEF)
    and a persistent attacking error (shared by its MID/FWD), plus a per-gameweek team shock of the same kind. A
    club's xG/xGA rating is estimated from ~10 matches, so if Brighton's defence is over-rated then Verbruggen,
    De Cuyper and Vuskovic are all over-rated together: independent noise understated how often a stacked
    defence moves as one. ``team_sd`` is an assumption (about a 10% error in a club's goal rates after shrinkage),
    not a fitted value. The multiplicative noise is mean-preserving.
    """
    rng = np.random.default_rng(seed)
    p = copy.copy(proj)
    w = proj.players.copy()
    persistent = rng.standard_normal(len(w))
    team = w["team"].to_numpy()
    defender = (w["element_type"].to_numpy() <= 2)
    clubs = np.unique(team)
    pos_of = {c: k for k, c in enumerate(clubs)}
    club_ix = np.array([pos_of[c] for c in team])
    t_def = rng.standard_normal(len(clubs))
    t_att = rng.standard_normal(len(clubs))
    shared = np.where(defender, t_def[club_ix], t_att[club_ix])
    for g in proj.gws:
        xm = (w[f"{g}_xMins"] / 90).clip(0, 1)
        sd = base_sd + rotation_sd * (1 - xm)
        gw_def = rng.standard_normal(len(clubs))
        gw_att = rng.standard_normal(len(clubs))
        shared_gw = np.where(defender, gw_def[club_ix], gw_att[club_ix])
        eps = (persistent * sd + gw_sd * rng.standard_normal(len(w)) + team_sd * shared + team_gw_sd * shared_gw)
        var = sd**2 + gw_sd**2 + team_sd**2 + team_gw_sd**2
        w[f"{g}_Pts"] = (w[f"{g}_Pts"] * np.exp(eps - 0.5 * var)).clip(lower=0)
    p.players = w
    return p


def _job(args):
    """One perturbed re-solve. A solve that finds no incumbent in its time limit is returned as an error string
    rather than raised: one hard instance must not abort the whole run (it did, with 48 solves: 'sens4')."""
    proj, state, bootstrap, horizon, seed, overrides = args
    pp = perturb(proj, seed)
    try:
        r = run_solver(pp, state, bootstrap, horizon=horizon, label=f"sens{seed}", overrides=overrides)
    except Exception as err:  # noqa: BLE001 - counted and reported by run_sensitivity
        return f"sens{seed}: {type(err).__name__}: {err}"
    gp = r.first
    return sorted(gp.transfers_in), sorted(gp.transfers_out), gp.captain, gp.chip


def run_sensitivity(proj: Projection, state, bootstrap: dict, horizon: int = 5, n: int = 24, workers: int = 4,
                    overrides: dict | None = None) -> SensitivityResult:
    overrides = {"secs": 45, "gap": 0.01, **(overrides or {})}
    jobs = [(proj, state, bootstrap, horizon, seed, overrides) for seed in range(n)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        results = list(ex.map(_job, jobs))
    retry = [k for k, r in enumerate(results) if isinstance(r, str)]
    if retry:  # seeds that timed out in the pool solved in 1-4 s alone, so the stalls were transient: retry once
        slow = {**overrides, "secs": 3 * overrides["secs"]}
        with ProcessPoolExecutor(max_workers=min(workers, len(retry))) as ex:
            again = list(ex.map(_job, [(proj, state, bootstrap, horizon, k, slow) for k in retry]))
        for k, r in zip(retry, again, strict=True):
            results[k] = r
    failures = [r for r in results if isinstance(r, str)]
    out = [r for r in results if not isinstance(r, str)]
    if not out:
        raise RuntimeError(f"every robustness re-solve failed: {failures[:3]}")
    n_requested, n = n, len(out)  # shares are fractions of the solves that actually returned a plan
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
                             n_transfers_freq=to_s(nt), n_requested=n_requested, n_failed=len(failures),
                             failures=failures)
