"""Team attack/defence model.

A Poisson log-linear model (Maher / Dixon-Coles family, without the low-score
correction) fitted with an L2 penalty so that small samples shrink towards the
league average:

    log E[goals_for] = mu + home * is_home + attack[team] + defence_weakness[opponent]

The target is a blend of non-penalty-agnostic match xG and actual goals (xG is
the better predictor of future scoring; goals carry information about finishing
and xG-model error). Observations are time-decayed.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor


@dataclass
class TeamModel:
    teams: list[int]
    intercept: float
    home: float
    attack: dict[int, float]
    defence: dict[int, float]  # positive = concedes more
    n_matches: dict[int, int]

    def rate(self, team: int, opp: int, is_home: bool) -> float:
        return float(np.exp(self.intercept + self.home * is_home + self.attack.get(team, 0.0) + self.defence.get(opp, 0.0)))

    def table(self) -> pd.DataFrame:
        rows = []
        for t in self.teams:
            rows.append({
                "team": t,
                "attack": self.attack[t],
                "defence": self.defence[t],
                "xg_for_vs_avg_home": self.rate(t, -1, True),
                "xg_against_vs_avg_away": float(np.exp(self.intercept + self.attack.get(-1, 0) + self.defence[t])),
                "matches": self.n_matches.get(t, 0),
            })
        return pd.DataFrame(rows)


def match_table(player_gw: pd.DataFrame, fixtures: pd.DataFrame) -> pd.DataFrame:
    """One row per (finished fixture, team) with xG for/against and goals."""
    pg = player_gw.copy()
    fx = fixtures.set_index("id")
    pg = pg[pg["fixture"].isin(fx.index)]
    pg["team"] = np.where(pg["was_home"], pg["fixture"].map(fx["team_h"]), pg["fixture"].map(fx["team_a"]))
    xg = pg.groupby(["fixture", "team"], as_index=False)["expected_goals"].sum()
    rows = []
    done = fixtures[fixtures["finished"] == True]  # noqa: E712
    xg_map = {(r.fixture, r.team): r.expected_goals for r in xg.itertuples()}
    for f in done.itertuples():
        for team, opp, home, gf, ga in ((f.team_h, f.team_a, 1, f.team_h_score, f.team_a_score),
                                        (f.team_a, f.team_h, 0, f.team_a_score, f.team_h_score)):
            rows.append({
                "fixture": f.id, "event": f.event, "kickoff_time": f.kickoff_time, "team": team, "opp": opp,
                "is_home": home, "goals_for": gf, "goals_against": ga,
                "xg_for": xg_map.get((f.id, team), np.nan), "xg_against": xg_map.get((f.id, opp), np.nan),
            })
    return pd.DataFrame(rows)


def fit_team_model(matches: pd.DataFrame, teams: list[int], xg_weight: float = 0.7, alpha: float = 0.02,
                   half_life_matches: float = 20.0, as_of_event: int | None = None) -> TeamModel:
    m = matches.dropna(subset=["goals_for"]).copy()
    if as_of_event is not None:
        m = m[m["event"] < as_of_event]
    m["xg_for"] = m["xg_for"].fillna(m["goals_for"])
    y = xg_weight * m["xg_for"] + (1 - xg_weight) * m["goals_for"]
    latest = m["event"].max()
    w = 0.5 ** ((latest - m["event"]) / half_life_matches)
    if "w_extra" in m:  # pre-season prior rows carry a tapering weight
        w = w * m["w_extra"].fillna(1.0)

    idx = {t: i for i, t in enumerate(teams)}
    n = len(teams)
    X = np.zeros((len(m), 2 * n + 1))
    for row, (t, o, h) in enumerate(zip(m["team"], m["opp"], m["is_home"], strict=True)):
        X[row, idx[t]] = 1.0
        X[row, n + idx[o]] = 1.0
        X[row, 2 * n] = h
    # alpha in sklearn is per-sample scaled; this setting is equivalent to a handful of
    # league-average pseudo-matches per team (validated in the backtest module).
    reg = PoissonRegressor(alpha=alpha, max_iter=1000)
    reg.fit(X, y.to_numpy(), sample_weight=w.to_numpy())
    coef = reg.coef_
    att = {t: float(coef[idx[t]]) for t in teams}
    dfn = {t: float(coef[n + idx[t]]) for t in teams}
    # Identifiability: centre attack and defence at zero, fold means into the intercept.
    a_mean = np.mean(list(att.values()))
    d_mean = np.mean(list(dfn.values()))
    att = {t: v - a_mean for t, v in att.items()}
    dfn = {t: v - d_mean for t, v in dfn.items()}
    counts = m.groupby("team").size().to_dict()
    return TeamModel(teams=teams, intercept=float(reg.intercept_ + a_mean + d_mean), home=float(coef[2 * n]),
                     attack=att, defence=dfn, n_matches={int(k): int(v) for k, v in counts.items()})
