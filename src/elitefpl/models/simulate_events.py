"""Match-event-consistent Monte Carlo (Stage 3, S3.4).

The production simulator draws each player's goals independently of the team's goals, never draws the goals the *opponent* scores (clean sheets and
goals conceded come from a separate draw), and keeps no dependence between team-mates. Here one fixture is simulated as a whole:

  1. team goals  G_a ~ Poisson(lam_a), G_b ~ Poisson(lam_b)  (rates from the structural team model; independent)
  2. minutes of every player of both squads from the full class distribution (absent / 1-59 with substitution timing / 60+), optionally overridden by
     the class probabilities of the minutes model of Experiment D
  3. each of a team's G goals is scored by one of its on-pitch players with probability proportional to xg90 x minutes; each goal has an assist with
     probability 0.75 from another on-pitch team-mate in proportion to xa90 x minutes (so goals and assists are coherent with the team total)
  4. clean sheet / goals conceded for a player come from the *opposing* team's goals G, thinned by the share of the match he was on the pitch
  5. saves, defensive contribution, cards and bonus as in the production simulator (bonus now driven by the simulated involvement)
Points of the same player in a double gameweek add across fixtures. Everything is vectorised over the n simulated matches.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from elitefpl.models.xp import DC_THRESHOLD, POS

ASSIST_PER_GOAL = 0.75
NB_R = 8.0


def _minutes(rows: pd.DataFrame, n: int, rng: np.random.Generator, class_probs: dict | None) -> np.ndarray:
    m = np.zeros((len(rows), n))
    for i, f in enumerate(rows.itertuples()):
        cp = class_probs.get(int(f.player_id)) if class_probs else None
        if cp is not None:
            u = rng.random(n)
            cls = np.where(u < cp[0], 0, np.where(u < cp[0] + cp[1], 1, 2))
            full = np.clip(rng.normal(f.m_start, 6, n), 60, 90)
            part = np.clip(rng.normal(f.m_sub, 10, n), 1, 59)
            m[i] = np.where(cls == 2, full, np.where(cls == 1, part, 0.0))
        else:
            avail = rng.random(n) < f.avail
            start = avail & (rng.random(n) < f.p_start_fx)
            sub = avail & ~start & (rng.random(n) < f.q_sub)
            full = start & (rng.random(n) < f.s60)
            m[i] = np.where(full, np.clip(rng.normal(f.m_start, 6, n), 60, 90), np.where(start, rng.uniform(30, 59, n), np.where(sub, np.clip(rng.normal(f.m_sub, 8, n), 1, 45), 0.0)))
    return m


def _goals_and_assists(goals: np.ndarray, xg_w: np.ndarray, xa_w: np.ndarray, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Goal by goal: a scorer among the on-pitch players (weights xg90 x minutes), then, with probability ``ASSIST_PER_GOAL``, an assister among the
    *other* on-pitch team-mates (weights xa90 x minutes). Team goals are exact by construction."""
    m, n = xg_w.shape
    g_out, a_out = np.zeros((m, n), dtype=int), np.zeros((m, n), dtype=int)
    cols = np.arange(n)
    for j in range(int(goals.max()) if n else 0):
        live = goals > j
        if not live.any():
            break
        tot = xg_w.sum(axis=0)
        ok = live & (tot > 0)
        scorer = np.minimum((np.cumsum(xg_w, axis=0) < (rng.random(n) * tot)[None, :]).sum(axis=0), m - 1)
        g_out[scorer[ok], cols[ok]] += 1
        w = xa_w.copy()
        w[scorer, cols] = 0.0
        tw = w.sum(axis=0)
        has = ok & (rng.random(n) < ASSIST_PER_GOAL) & (tw > 0)
        assister = np.minimum((np.cumsum(w, axis=0) < (rng.random(n) * tw)[None, :]).sum(axis=0), m - 1)
        a_out[assister[has], cols[has]] += 1
    return g_out, a_out


def simulate_fixture(rows: pd.DataFrame, scoring: dict, n: int, rng: np.random.Generator, class_probs: dict | None = None, rate_sd: float = 0.0) -> dict:
    """``rows``: the projection detail of ONE fixture (both squads). Returns {player_id: (points, minutes, goals, assists)} arrays of length n."""
    teams = rows["team"].unique()
    assert len(teams) == 2, "one fixture has two teams"
    lam = {}
    for t in teams:
        mine, other = rows[rows["team"] == t], rows[rows["team"] != t]
        lam[t] = float(np.mean([mine["lam_for"].iloc[0], other["lam_against"].iloc[0]]))
    # rate_sd > 0 adds the epistemic uncertainty about each team's scoring rate (a log-normal multiplier with mean one, drawn per simulated match):
    # it widens every player's distribution coherently, and makes the team's players move together and the opponents move apart
    G = {t: rng.poisson(lam[t] * (np.exp(rate_sd * rng.standard_normal(n) - rate_sd**2 / 2) if rate_sd > 0 else 1.0), n) for t in teams}
    out = {}
    for t in teams:
        mine = rows[rows["team"] == t].reset_index(drop=True)
        opp_goals = G[[x for x in teams if x != t][0]]
        mins = _minutes(mine, n, rng, class_probs)
        frac = mins / 90.0
        played = mins > 0
        xg_w = mine["xg90"].to_numpy()[:, None] * frac * (mins > 0)
        xa_w = mine["xa90"].to_numpy()[:, None] * frac * (mins > 0)
        scorer_counts, assists = _goals_and_assists(G[t], xg_w, xa_w, rng)
        for i, f in enumerate(mine.itertuples()):
            et = int(f.element_type)
            pos = POS[et]
            pts = np.where(mins[i] >= 60, scoring["long_play"], np.where(played[i], scoring["short_play"], 0)).astype(float)
            g, a = scorer_counts[i], assists[i]
            pts += g * scoring["goals_scored"][pos] + a * scoring["assists"]
            ga_on = rng.binomial(opp_goals, np.clip(frac[i], 0, 1))
            cs = (opp_goals == 0) & (mins[i] >= 60)
            pts += cs * scoring["clean_sheets"][pos] + scoring["goals_conceded"][pos] * (ga_on // 2)
            if et == 1:
                pts += scoring["saves"] * (rng.poisson(f.saves90 * f.def_mult * frac[i]) // 3)
            else:
                dc = stats.nbinom.rvs(NB_R, NB_R / (NB_R + np.clip(f.dc90 * frac[i], 1e-6, None)), random_state=rng)
                pts += scoring["defensive_contribution"][pos] * (dc >= DC_THRESHOLD[et]) * played[i]
            base_b = f.pts_bonus / max(f.p_app, 1e-9) if f.p_app > 0 else 0.0
            lam_b = np.clip(base_b * 0.45 + (g + 0.6 * a + 0.5 * cs * (et <= 2)) * 0.9, 0, None) * played[i]
            pts += np.minimum(rng.poisson(lam_b), 3)
            pts += scoring["yellow_cards"] * (rng.random(n) < (f.yc90 * frac[i]))
            out[int(f.player_id)] = (pts, mins[i], g, a)
    return out


def simulate_players_events(proj, player_ids: list[int], gw: int, scoring: dict, n: int = 10000, seed: int = 7, class_probs: dict | None = None, rate_sd: float = 0.0) -> pd.DataFrame:
    """Drop-in analogue of ``models.simulate.simulate_players``: an (n x players) matrix of points for gameweek ``gw``."""
    rng = np.random.default_rng(seed)
    d = proj.detail[proj.detail["event"] == gw]
    wanted = set(player_ids)
    sims = {pid: np.zeros(n) for pid in player_ids}
    for _, fx in d.groupby("fixture"):
        if not wanted & set(fx["player_id"]):
            continue
        res = simulate_fixture(fx, scoring, n, rng, class_probs, rate_sd)
        for pid in wanted & set(res):
            sims[pid] += res[pid][0]
    return pd.DataFrame(sims)
