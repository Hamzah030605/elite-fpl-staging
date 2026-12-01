"""Season-long policy simulation with configurable planning horizon, discount, free-transfer valuation and terminal squad value.

A re-implementation of ``backtest.policy.simulate`` (same state transitions: prices, selling prices, free-transfer accrual, hits, exact
automatic substitutions) with (i) solver overrides, (ii) a fixed common initial squad so that configurations differ only in how they
trade afterwards, (iii) an optional terminal valuation of the squad that is left at the end of the planning horizon, and (iv) a log of
every transfer so churn (a player bought and sold again within three weeks) can be measured.
Forecasts come from the walk-forward archive (``forecasts_v2.parquet``: lead 0-4 for three seasons), so horizons beyond five weeks are not
available; the terminal window must fit inside the five forecast weeks.
"""

from __future__ import annotations

import pandas as pd

from elitefpl.backtest.history import SeasonData
from elitefpl.backtest.policy import _projection_for, realised_points
from elitefpl.data.myteam import Pick, SquadState, selling_price
from elitefpl.optimise.solver_adapter import SolverError, run_solver

TERMINAL_SQUAD_SHARE = 0.75  # about 11 of 15 squad places count towards the points of a gameweek


def terminal_values(fc: pd.DataFrame, k: int, horizon: int, model: str, lam: float, m: int) -> dict[int, float]:
    """Value of holding each player after the explicit horizon: lam x squad-share x his expected points in the next m forecast weeks."""
    if lam <= 0 or m <= 0:
        return {}
    sub = fc[(fc["k"] == k) & (fc["t"] >= k + horizon) & (fc["t"] < k + horizon + m)]
    tv = sub.groupby("player_id")[model].sum()
    return {int(p): float(lam * TERMINAL_SQUAD_SHARE * v) for p, v in tv.items() if v > 0}


def _empty(k: int) -> SquadState:
    return SquadState(entry_id=0, team_name="sim", manager_name="", next_event=k, based_on_event=k - 1, picks=[], bank=1000, bank_replayed=1000, squad_value_sell=1000,
                      free_transfers=0, free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0, event_rank=None, chips=[], history=[])


def initial_squad(season: str, fc: pd.DataFrame, model: str, start_gw: int, horizon: int = 3, secs: int = 60) -> list[int]:
    sd = SeasonData(season)
    snap = sd.snapshot(start_gw)
    el = snap.players.set_index("id")
    proj = _projection_for(fc, start_gw, min(horizon, 39 - start_gw), model, [], el["price"])
    plan = run_solver(proj, _empty(start_gw), snap.bootstrap, horizon=len(proj.gws), label="init", overrides={"preseason": True, "secs": secs, "gap": 0.005, "weekly_hit_limit": None})
    return plan.first.lineup + plan.first.bench


def simulate_config(season: str, fc: pd.DataFrame, model: str, squad0: list[int], start_gw: int = 3, end_gw: int = 38, horizon: int = 3, overrides: dict | None = None,
                    terminal_lambda: float = 0.0, terminal_weeks: int = 0, secs: int = 15, gap: float = 0.01, label: str = "", state_log: list | None = None) -> pd.DataFrame:
    sd = SeasonData(season)
    act = sd.actual_points()
    fcs = fc[fc["season"] == season]
    rows = []
    state = None
    purchase: dict[int, int] = {}
    for k in range(start_gw, end_gw + 1):
        snap = sd.snapshot(k)
        el = snap.players.set_index("id")
        et = el["element_type"].to_dict()
        if state is None:
            purchase = {p: int(el.at[p, "now_cost"]) for p in squad0}
            picks = [Pick(element=p, element_type=int(et[p]), purchase_price=purchase[p], selling_price=purchase[p], now_cost=purchase[p], position=0, multiplier=1,
                          is_captain=False, is_vice_captain=False) for p in squad0]
            state = SquadState(entry_id=0, team_name="sim", manager_name="", next_event=k, based_on_event=k - 1, picks=picks, bank=1000 - sum(purchase.values()), bank_replayed=1000 - sum(purchase.values()), squad_value_sell=0, free_transfers=1,
                               free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0, event_rank=None, chips=[], history=[])
        proj = _projection_for(fcs, k, min(horizon, 39 - k), model, list(purchase), el["price"])
        if not proj.gws:
            break
        if state_log is not None:
            state_log.append({"k": k, "state": state})
        ov = {"secs": secs, "gap": gap, "weekly_hit_limit": 1, **(overrides or {})}
        if terminal_lambda > 0:
            ov["terminal_value"] = terminal_values(fcs, k, len(proj.gws), model, terminal_lambda, terminal_weeks)
        failure = ""
        try:
            plan = run_solver(proj, state, snap.bootstrap, horizon=len(proj.gws), label=f"{label}{k}", overrides=ov)
        except SolverError:  # the time-limited MILP found nothing: retry with four times the time, then fall back to making no transfer
            failure = "retry"
            try:
                plan = run_solver(proj, state, snap.bootstrap, horizon=len(proj.gws), label=f"{label}{k}r", overrides={**ov, "secs": secs * 4})
            except SolverError:
                failure = "no_transfer_fallback"
                plan = run_solver(proj, state, snap.bootstrap, horizon=len(proj.gws), label=f"{label}{k}f", overrides={**ov, "secs": secs * 4, "num_transfers": 0})
        gp = plan.first
        squad = gp.lineup + gp.bench
        for p in gp.transfers_out:
            purchase.pop(p, None)
        for p in gp.transfers_in:
            purchase[p] = int(el.at[p, "now_cost"])
        a = act[act["event"] == k].set_index("player_id")
        pts, mins = a["points"].to_dict(), a["minutes"].to_dict()
        gross = realised_points(gp.lineup, gp.bench, gp.captain, gp.vice_captain, et, pts, mins)
        nxt = sd.snapshot(k + 1) if k < 38 else snap
        el_next = nxt.players.set_index("id")
        picks = []
        for p in squad:
            now = int(el_next.at[p, "now_cost"]) if p in el_next.index else int(el.at[p, "now_cost"])
            picks.append(Pick(element=p, element_type=int(et[p]), purchase_price=purchase[p], selling_price=selling_price(purchase[p], now), now_cost=now, position=0, multiplier=1,
                              is_captain=p == gp.captain, is_vice_captain=p == gp.vice_captain))
        used = len(gp.transfers_in)
        ft_next = min(max(state.free_transfers - used, 0) + 1, 5)
        state = SquadState(entry_id=0, team_name="sim", manager_name="", next_event=k + 1, based_on_event=k, picks=picks, bank=int(round(gp.itb_after * 10)), bank_replayed=int(round(gp.itb_after * 10)),
                           squad_value_sell=0, free_transfers=ft_next, free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0, event_rank=None, chips=[], history=[])
        rows.append({"season": season, "config": label, "gw": k, "gross": gross, "points": gross - 4 * gp.hits, "hits": gp.hits, "transfers": used, "ft_after": ft_next,
                     "captain_pts": pts.get(gp.captain, 0.0), "xp_plan": gp.xp_lineup, "ins": list(gp.transfers_in), "outs": list(gp.transfers_out), "solve_s": plan.solve_seconds, "solve_failure": failure})
    return pd.DataFrame(rows)


def churn(df: pd.DataFrame, window: int = 3) -> float:
    """Share of bought players sold again within ``window`` gameweeks."""
    bought = [(r.gw, p) for r in df.itertuples() for p in r.ins]
    if not bought:
        return 0.0
    sold = [(r.gw, p) for r in df.itertuples() for p in r.outs]
    n = sum(1 for g, p in bought if any(p == q and g < h <= g + window for h, q in sold))
    return n / len(bought)
