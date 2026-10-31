"""Season simulation: run the real optimiser week by week on point-in-time projections.

Each policy starts from its own optimal £100m squad at ``start_gw`` and then, every
gameweek, re-solves a ``horizon``-GW plan from its current state (squad, purchase
prices, bank, free transfers), applies only the first week's decisions and scores
the *realised* points: captain x2 (vice if the captain did not play), automatic
substitutions in bench order subject to formation rules, and -4 per hit. Policies
differ only in the projections fed to the identical optimiser. Chips are not used
(identical for all policies), which keeps the comparison about forecast quality.
"""

from __future__ import annotations

import json
import logging
import time
from collections import Counter
from types import SimpleNamespace

import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.data.myteam import Pick, SquadState, selling_price
from elitefpl.optimise.solver_adapter import run_solver

log = logging.getLogger(__name__)
BT_DIR = config.PROCESSED_DIR / "backtest"
MIN_PLAY = {1: 1, 2: 3, 3: 2, 4: 1}
MAX_PLAY = {1: 1, 2: 5, 3: 5, 4: 3}


def _projection_for(fc: pd.DataFrame, k: int, horizon: int, model: str, universe: list[int],
                    prices: pd.Series) -> SimpleNamespace:
    sub = fc[(fc["k"] == k) & (fc["t"] < k + horizon)]
    gws = sorted(sub["t"].unique())
    ids = sorted((set(universe) | set(sub["player_id"])) & set(prices.index))
    w = pd.DataFrame(index=pd.Index(ids, name="player_id"))
    w["price"] = prices.reindex(w.index)
    for g in gws:
        s = sub[sub["t"] == g].set_index("player_id")
        w[f"{g}_Pts"] = s[model].reindex(w.index).fillna(0.0).clip(lower=0)
        w[f"{g}_xMins"] = s["c_xmins"].reindex(w.index).fillna(0.0)
    detail = pd.DataFrame(columns=["fixture", "event", "team", "opp", "is_home"])
    return SimpleNamespace(players=w, detail=detail, gws=gws)


def realised_points(lineup: list[int], bench: list[int], captain: int, vice: int, et: dict[int, int],
                    pts: dict[int, float], mins: dict[int, float], bench_boost: bool = False,
                    captain_multiplier: int = 2) -> float:
    """FPL scoring of one gameweek: auto-subs, vice-captain fallback, Bench Boost and Triple Captain
    (if the captain does not play, the vice-captain receives the captain's multiplier)."""
    if bench_boost:
        played = lambda p: mins.get(p, 0) > 0  # noqa: E731
        everyone = list(lineup) + list(bench)
        cap = captain if played(captain) else (vice if played(vice) else None)
        return sum(pts.get(p, 0.0) for p in everyone) + ((captain_multiplier - 1) * pts.get(cap, 0.0) if cap else 0.0)
    xi = list(lineup)
    played = lambda p: mins.get(p, 0) > 0  # noqa: E731
    # FPL order: each bench player in turn replaces the first non-playing starter it legally can.
    for b in bench:
        if not played(b):
            continue
        for i, s in enumerate(xi):
            if played(s) or (et[s] == 1) != (et[b] == 1):
                continue
            trial = xi[:i] + [b] + xi[i + 1:]
            cnt = Counter(et[p] for p in trial)
            if all(MIN_PLAY[t] <= cnt.get(t, 0) <= MAX_PLAY[t] for t in (1, 2, 3, 4)):
                xi = trial
                break
    total = sum(pts.get(p, 0.0) for p in xi)
    cap = captain if played(captain) else (vice if played(vice) else None)
    if cap is not None and cap in xi:
        total += (captain_multiplier - 1) * pts.get(cap, 0.0)
    return total


def simulate(season: str, model: str, fc: pd.DataFrame, start_gw: int = 3, end_gw: int = 38, horizon: int = 3,
             no_transfers: bool = False) -> pd.DataFrame:
    sd = SeasonData(season)
    act = sd.actual_points()
    rows = []
    state = None
    purchase: dict[int, int] = {}
    for k in range(start_gw, end_gw + 1):
        snap = sd.snapshot(k)
        el = snap.players.set_index("id")
        boot = snap.bootstrap
        universe = list(purchase)
        proj = _projection_for(fc, k, min(horizon, 39 - k), model, universe, el["price"])
        if not proj.gws:
            break
        if state is None:  # initial squad from scratch with £100m
            empty = SquadState(entry_id=0, team_name="sim", manager_name="", next_event=k, based_on_event=k - 1, picks=[],
                               bank=1000, bank_replayed=1000, squad_value_sell=1000, free_transfers=0,
                               free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0,
                               event_rank=None, chips=[], history=[])
            plan = run_solver(proj, empty, boot, horizon=len(proj.gws), label="init",
                              overrides={"preseason": True, "secs": 60, "gap": 0.005, "weekly_hit_limit": None})
            ft_next = 1
        else:
            plan = run_solver(proj, state, boot, horizon=len(proj.gws), label=f"{model}{k}",
                              overrides={"secs": 30, "gap": 0.005, "weekly_hit_limit": 1,
                                         **({"num_transfers": 0} if no_transfers else {})})
            ft_next = None
        gp = plan.first
        squad = gp.lineup + gp.bench
        for p in gp.transfers_in:
            purchase[p] = int(el.at[p, "now_cost"])
        for p in gp.transfers_out:
            purchase.pop(p, None)
        if state is None:
            purchase = {p: int(el.at[p, "now_cost"]) for p in squad}
        et = el["element_type"].to_dict()
        a = act[act["event"] == k].set_index("player_id")
        pts = a["points"].to_dict()
        mins = a["minutes"].to_dict()
        gw_pts = realised_points(gp.lineup, gp.bench, gp.captain, gp.vice_captain, et, pts, mins) - 4 * gp.hits
        bank = int(round(gp.itb_after * 10))
        # next state: prices move, FTs accrue (+1, cap 5)
        nxt = sd.snapshot(k + 1) if k < 38 else snap
        el_next = nxt.players.set_index("id")
        picks = []
        for p in squad:
            now = int(el_next.at[p, "now_cost"]) if p in el_next.index else int(el.at[p, "now_cost"])
            picks.append(Pick(element=p, element_type=int(et[p]), purchase_price=purchase[p],
                              selling_price=selling_price(purchase[p], now), now_cost=now, position=0, multiplier=1,
                              is_captain=p == gp.captain, is_vice_captain=p == gp.vice_captain))
        if ft_next is None:
            used = len(gp.transfers_in)
            ft_next = min(max(state.free_transfers - used, 0) + 1, 5)
        state = SquadState(entry_id=0, team_name="sim", manager_name="", next_event=k + 1, based_on_event=k, picks=picks,
                           bank=bank, bank_replayed=bank, squad_value_sell=0, free_transfers=ft_next,
                           free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0,
                           event_rank=None, chips=[], history=[])
        rows.append({"season": season, "policy": model + ("_no_transfers" if no_transfers else ""), "gw": k,
                     "points": gw_pts, "hits": gp.hits, "transfers": len(gp.transfers_in),
                     "captain_pts": pts.get(gp.captain, 0.0), "xp_plan": gp.xp_lineup})
    return pd.DataFrame(rows)


def main(seasons=("2024-25", "2025-26"), horizon: int = 3, starts=(3, 10, 17, 24)) -> int:
    """Simulate every policy from several start GWs per season (more independent paths), then compare
    policies on identical weeks (paired differences)."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    t0 = time.time()
    fc = pd.read_parquet(BT_DIR / "forecasts_all.parquet")
    out = []
    for s in seasons:
        f = fc[fc["season"] == s]
        for start in starts:
            for model in ("ensemble", "structural", "ppg"):
                r = simulate(s, model, f, start_gw=start, horizon=horizon)
                r["start"] = start
                out.append(r)
            r = simulate(s, "ensemble", f, start_gw=start, horizon=horizon, no_transfers=True)
            r["start"] = start
            out.append(r)
            log.info("%s start GW%d done (%.0fs)", s, start, time.time() - t0)
    res = pd.concat(out, ignore_index=True)
    res.to_parquet(BT_DIR / "policy.parquet")
    summary = res.groupby(["season", "start", "policy"]).agg(gameweeks=("gw", "size"), total_points=("points", "sum"),
                                                             points_per_gw=("points", "mean"), hits=("hits", "sum"),
                                                             transfers=("transfers", "sum")).reset_index()
    piv = res.pivot_table(index=["season", "start", "gw"], columns="policy", values="points")
    paths = piv.groupby(level=["season", "start"]).mean()
    paired = {f"ensemble_minus_{c}": float((piv["ensemble"] - piv[c]).mean()) for c in piv.columns if c != "ensemble"}
    path_wins = {c: int((paths["ensemble"] > paths[c]).sum()) for c in paths.columns if c != "ensemble"}
    mpath = BT_DIR / "metrics.json"
    metrics = json.loads(mpath.read_text()) if mpath.exists() else {}
    metrics["policy"] = summary.round(2).to_dict(orient="records")
    metrics["policy_paired"] = {"mean_points_per_gw_difference": {k: round(v, 3) for k, v in paired.items()},
                                "paths": int(len(paths)), "paths_where_ensemble_scored_more": path_wins}
    metrics["notes"] = [n for n in metrics.get("notes", []) if not n.startswith("Policy simulation")] + [
        f"Policy simulation: identical MILP ({horizon}-GW horizon, no chips) re-solved every GW from start GWs "
        f"{list(starts)} of each season; only the projections differ. Realised points include auto-subs, "
        "vice-captain fallback and -4 per hit. Single-season paths are highly path-dependent; read the paired "
        "per-GW differences, not one season's total."]
    mpath.write_text(json.dumps(metrics, indent=2, default=float))
    print(summary.round(1).to_string())
    print("paired mean points/GW difference:", {k: round(v, 2) for k, v in paired.items()})
    print("paths where ensemble scored more:", path_wins, "of", len(paths))
    print(f"policy simulation finished in {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
