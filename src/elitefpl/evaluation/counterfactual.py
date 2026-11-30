"""Paired counterfactual decision evaluation.

Season-long policy simulations compare two *paths*; week-to-week noise (sd about 15 points) swamps all but huge
effects. This module evaluates single **decisions**: from one real squad state (taken from a reference path) we play
the first week with policy A and, from the identical state, with policy B; both branches then continue with the same
continuation policy for L-1 weeks, re-planning every week. The paired difference in realised net points over the L
weeks is the value of A's decision relative to B's *including* the opportunity cost of the squad it leaves behind,
the free-transfer state, hits, selling prices and later re-planning. Branches share the state, the gameweeks and the
realised outcomes, so almost all noise cancels.

Limitations (documented, not hidden): chips are not exercised (their counterfactual needs a horizon reaching the end
of the chip window); the solver is time-limited, so near-tied solves are not bit-reproducible; L is finite, so value
that arrives after L weeks is not credited.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from elitefpl.backtest.history import SeasonData
from elitefpl.backtest.policy import _projection_for, realised_points
from elitefpl.data.myteam import Pick, SquadState, selling_price
from elitefpl.optimise.solver_adapter import best_xi_for_squad, run_solver

_SD: dict[str, SeasonData] = {}


def season_data(season: str) -> SeasonData:
    if season not in _SD:
        _SD[season] = SeasonData(season)
    return _SD[season]


@dataclass
class PathState:
    k: int  # the gameweek about to be played
    squad: list[int] = field(default_factory=list)
    purchase: dict[int, int] = field(default_factory=dict)
    bank: int = 1000
    ft: int = 0


@dataclass
class Week:
    k: int
    net_points: float
    gross_points: float
    hits: int
    transfers: int
    captain_points: float


def _squad_state(ps: PathState, el: pd.DataFrame, nxt: pd.DataFrame, et: dict, captain: int | None = None, vice: int | None = None) -> SquadState:
    picks = []
    for p in ps.squad:
        now = int(nxt.at[p, "now_cost"]) if p in nxt.index else int(el.at[p, "now_cost"])
        picks.append(Pick(element=p, element_type=int(et[p]), purchase_price=int(ps.purchase[p]), selling_price=selling_price(int(ps.purchase[p]), now),
                          now_cost=now, position=0, multiplier=1, is_captain=p == captain, is_vice_captain=p == vice))
    return SquadState(entry_id=0, team_name="cf", manager_name="", next_event=ps.k, based_on_event=ps.k - 1, picks=picks, bank=ps.bank,
                      bank_replayed=ps.bank, squad_value_sell=0, free_transfers=ps.ft, free_transfers_derived=True, overall_points=0,
                      overall_rank=None, event_points=0, event_rank=None, chips=[], history=[])


def initial_state(season: str, fc: pd.DataFrame, model: str, k: int, horizon: int = 3, secs: int = 30) -> PathState:
    """Optimal from-scratch squad for ``model`` using only information before GW k (no points are scored)."""
    sd = season_data(season)
    snap = sd.snapshot(k)
    el = snap.players.set_index("id")
    proj = _projection_for(fc[fc["season"] == season], k, min(horizon, 39 - k), model, [], el["price"])
    empty = SquadState(entry_id=0, team_name="cf", manager_name="", next_event=k, based_on_event=k - 1, picks=[], bank=1000, bank_replayed=1000,
                       squad_value_sell=1000, free_transfers=0, free_transfers_derived=True, overall_points=0, overall_rank=None,
                       event_points=0, event_rank=None, chips=[], history=[])
    plan = run_solver(proj, empty, snap.bootstrap, horizon=len(proj.gws), label=f"init{k}",
                      overrides={"preseason": True, "secs": secs, "gap": 0.005, "weekly_hit_limit": None})
    squad = plan.first.lineup + plan.first.bench
    purchase = {p: int(el.at[p, "now_cost"]) for p in squad}
    return PathState(k=k, squad=squad, purchase=purchase, bank=int(round(plan.first.itb_after * 10)), ft=1)


def play_week(season: str, fc: pd.DataFrame, ps: PathState, model: str, horizon: int = 3, secs: int = 20, no_transfers: bool = False,
              lineup_model: str | None = None) -> tuple[Week, PathState]:
    """Play one week. ``lineup_model`` (if given and different) re-chooses the XI, bench order and captain for the
    squad produced by ``model``'s transfer decision, so that the transfer decision can be evaluated in isolation."""
    sd = season_data(season)
    k = ps.k
    snap = sd.snapshot(k)
    el = snap.players.set_index("id")
    et = el["element_type"].to_dict()
    f = fc[fc["season"] == season]
    proj = _projection_for(f, k, min(horizon, 39 - k), model, list(ps.purchase), el["price"])
    state = _squad_state(ps, el, el, et)  # selling prices at the deadline use the price listed for GW k
    ov = {"secs": secs, "gap": 0.005, "weekly_hit_limit": 1, **({"num_transfers": 0} if no_transfers else {})}
    plan = run_solver(proj, state, snap.bootstrap, horizon=len(proj.gws), label=f"{model}{k}", overrides=ov)
    gp = plan.first
    squad = gp.lineup + gp.bench
    lineup, bench, captain, vice = gp.lineup, gp.bench, gp.captain, gp.vice_captain
    if lineup_model is not None and lineup_model != model:
        pl = _projection_for(f, k, 1, lineup_model, list(squad), el["price"])
        pl.players["element_type"] = el["element_type"].reindex(pl.players.index)
        lineup, bench, captain, vice, _ = best_xi_for_squad(pl, squad, k)
    purchase = dict(ps.purchase)
    for p in gp.transfers_out:
        purchase.pop(p, None)
    for p in gp.transfers_in:
        purchase[p] = int(el.at[p, "now_cost"])
    a = sd.actual_points()
    a = a[a["event"] == k].set_index("player_id")
    pts, mins = a["points"].to_dict(), a["minutes"].to_dict()
    gross = realised_points(lineup, bench, captain, vice, et, pts, mins)
    week = Week(k=k, net_points=gross - 4 * gp.hits, gross_points=gross, hits=gp.hits, transfers=len(gp.transfers_in), captain_points=pts.get(captain, 0.0))
    ft_next = min(max(ps.ft - len(gp.transfers_in), 0) + 1, 5)
    nps = PathState(k=k + 1, squad=squad, purchase=purchase, bank=int(round(gp.itb_after * 10)), ft=ft_next)
    return week, nps


def reference_path(season: str, fc: pd.DataFrame, model: str, start: int, end: int, horizon: int = 3, secs: int = 20) -> dict[int, PathState]:
    """States (before the week is played) along the path of ``model`` from a from-scratch squad at ``start``."""
    ps = initial_state(season, fc, model, start, horizon, secs=30)
    states = {}
    for k in range(start, end + 1):
        states[k] = ps
        _, ps = play_week(season, fc, ps, model, horizon, secs)
    return states


def branch_value(season: str, fc: pd.DataFrame, ps: PathState, first_model: str, cont_model: str, L: int = 4, horizon: int = 3, secs: int = 20,
                 transfer_only: bool = False) -> dict:
    """Realised net points over L weeks when the first week is played by ``first_model`` and the rest by ``cont_model``."""
    weeks: list[Week] = []
    cur = ps
    for i in range(L):
        if cur.k > 38:
            break
        w, cur = play_week(season, fc, cur, first_model if i == 0 else cont_model, horizon, secs,
                           lineup_model=cont_model if (transfer_only and i == 0) else None)
        weeks.append(w)
    return {"net_points": float(sum(w.net_points for w in weeks)), "weeks": len(weeks), "hits": int(sum(w.hits for w in weeks)),
            "first_week_points": weeks[0].net_points, "first_week_transfers": weeks[0].transfers}


def decision_task(args: tuple) -> list[dict]:
    """One decision point: value of each candidate first-week policy from the same state (parallelisable)."""
    season, fc_path, k, ps, models, cont, L, horizon, secs, transfer_only = args
    fc = pd.read_parquet(fc_path)
    rows = []
    for m in models:
        v = branch_value(season, fc, ps, m, cont, L, horizon, secs, transfer_only)
        rows.append({"season": season, "k": k, "first_policy": m, "continuation": cont, "mode": "transfer_only" if transfer_only else "full_decision", **v})
    return rows
