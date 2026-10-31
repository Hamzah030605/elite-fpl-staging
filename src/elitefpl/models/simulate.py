"""Monte Carlo points distributions built from the structural model's own parameters.

Used for captaincy (P(haul), P(blank), P(best pick)) and uncertainty bands. The
simulation re-uses exactly the fitted rates in ``Projection.detail`` so that its
mean matches the deterministic xP (up to the small bonus approximation).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from elitefpl.models.xp import DC_THRESHOLD, POS, Projection


def simulate_players(proj: Projection, player_ids: list[int], gw: int, scoring: dict, n: int = 20000,
                     seed: int = 7) -> pd.DataFrame:
    """Return an (n x players) matrix of simulated FPL points for gameweek ``gw``."""
    rng = np.random.default_rng(seed)
    d = proj.detail[(proj.detail["event"] == gw) & (proj.detail["player_id"].isin(player_ids))]
    sims = {pid: np.zeros(n) for pid in player_ids}
    team_ga: dict[int, np.ndarray] = {}
    for f in d.itertuples():
        key = (f.fixture, f.team)
        if key not in team_ga:
            team_ga[key] = rng.poisson(f.lam_against, n)
        ga = team_ga[key]
        et = int(f.element_type)
        avail = rng.random(n) < f.avail
        start = avail & (rng.random(n) < f.p_start_fx)
        sub = avail & ~start & (rng.random(n) < f.q_sub)
        full = start & (rng.random(n) < f.s60)
        mins = np.where(full, np.clip(rng.normal(f.m_start, 6, n), 60, 90),
                        np.where(start, rng.uniform(30, 59, n), np.where(sub, np.clip(rng.normal(f.m_sub, 8, n), 1, 45), 0)))
        frac = mins / 90.0
        played = mins > 0
        goals = rng.poisson(f.xg90 * f.att_mult * frac)
        assists = rng.poisson(f.xa90 * f.att_mult * frac)
        # goals conceded while on the pitch: thin the team's total by fraction of match played
        ga_on = rng.binomial(ga, np.clip(frac, 0, 1))
        pts = np.where(mins >= 60, scoring["long_play"], np.where(played, scoring["short_play"], 0)).astype(float)
        pos = POS[et]
        pts += goals * scoring["goals_scored"][pos] + assists * scoring["assists"]
        cs = (ga_on == 0) & (mins >= 60)
        pts += cs * scoring["clean_sheets"][pos]
        pts += scoring["goals_conceded"][pos] * (ga_on // 2)
        if et == 1:
            saves = rng.poisson(f.saves90 * f.def_mult * frac)
            pts += scoring["saves"] * (saves // 3)
        else:
            r = 8.0
            mean = np.clip(f.dc90 * frac, 1e-6, None)
            dc = stats.nbinom.rvs(r, r / (r + mean), random_state=rng)
            pts += scoring["defensive_contribution"][pos] * (dc >= DC_THRESHOLD[et]) * played
        # Bonus: Poisson around the model's bonus rate, boosted when the player returns.
        base_b = f.pts_bonus / max(f.p_app, 1e-9) if f.p_app > 0 else 0.0
        involvement = goals + 0.6 * assists + 0.5 * cs * (et <= 2)
        lam_b = np.clip(base_b * 0.45 + involvement * 0.9, 0, None) * played
        pts += np.minimum(rng.poisson(lam_b), 3)
        cards = rng.random(n) < (f.yc90 * frac)
        pts += scoring["yellow_cards"] * cards
        sims[f.player_id] += pts
    return pd.DataFrame(sims)


def captaincy_table(proj: Projection, candidates: list[int], gw: int, scoring: dict, n: int = 20000) -> pd.DataFrame:
    sims = simulate_players(proj, candidates, gw, scoring, n=n)
    best = sims.to_numpy().argmax(axis=1)
    p_best = np.bincount(best, minlength=sims.shape[1]) / n
    w = proj.players
    rows = []
    for i, pid in enumerate(sims.columns):
        s = sims[pid].to_numpy()
        rows.append({
            "player_id": pid, "web_name": w.at[pid, "web_name"], "xP": float(w.at[pid, f"{gw}_Pts"]),
            "sim_mean": float(s.mean()), "sd": float(s.std()), "p10": float(np.percentile(s, 10)),
            "p90": float(np.percentile(s, 90)), "p_haul": float((s >= 10).mean()), "p_blank": float((s <= 2).mean()),
            "p_best": float(p_best[i]), "captain_ev": float(2 * w.at[pid, f"{gw}_Pts"]),
        })
    return pd.DataFrame(rows).sort_values("xP", ascending=False).reset_index(drop=True)
