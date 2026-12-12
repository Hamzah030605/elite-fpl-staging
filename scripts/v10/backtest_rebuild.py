#!/usr/bin/env python3
"""Pre-registered backtest (docs/v10/PREREG_POLICY_BACKTEST.md): does a forecast-favoured rebuild realise its margin? Read-only on the archive; writes data/processed/v10/.

    PYTHONPATH=src .venv/bin/python scripts/v10/backtest_rebuild.py [--workers 4]
"""
from __future__ import annotations

import argparse
import json
import pickle
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.backtest.policy import _projection_for, realised_points
from elitefpl.data.myteam import Pick, SquadState, selling_price
from elitefpl.decision.evalx import best_xi
from elitefpl.experiments.policy_sim import initial_squad, simulate_config
from elitefpl.optimise.solver_adapter import run_solver

SEASONS = ("2024-25", "2025-26")
OUT = config.PROCESSED_DIR / "v10"
H = 5
_G: dict = {}


def fc_frame() -> pd.DataFrame:
    f = pd.read_parquet(config.PROCESSED_DIR / "v2" / "forecasts_s2.parquet", columns=["player_id", "season", "k", "t", "lead", "ensemble", "actual", "element_type", "c_xmins", "price"])
    return f.dropna(subset=["ensemble"])


def states(season: str) -> str:
    """Squads of a weekly one-transfer manager, one state per gameweek."""
    warnings.filterwarnings("ignore")
    fc = fc_frame()
    p = OUT / f"states_{season}.pkl"
    if p.exists():
        return str(p)
    log: list = []
    s0 = initial_squad(season, fc[fc.season == season], "ensemble", 4, horizon=3, secs=60)
    simulate_config(season, fc, "ensemble", s0, start_gw=4, end_gw=34, horizon=3, secs=15, gap=0.01, label=f"s{season}", state_log=log)
    with open(p, "wb") as fh:
        pickle.dump(log, fh)
    return str(p)


def _step(sd, fcs, state, purchase, k, horizon, wildcard=False):
    snap = sd.snapshot(k)
    el = snap.players.set_index("id")
    proj = _projection_for(fcs, k, min(horizon, 39 - k), "ensemble", list(purchase), el["price"])
    ov = {"secs": 30, "gap": 0.005, "weekly_hit_limit": 1, "objective": "regular", "threads": 1}
    if wildcard:
        ov.update(chip_limits={"wc": 1, "bb": 0, "fh": 0, "tc": 0}, forced_chip_gws={"wc": [k], "bb": [], "fh": [], "tc": []}, allowed_chip_gws={"wc": [k]})
    plan = run_solver(proj, state, snap.bootstrap, horizon=len(proj.gws), label=f"{k}", overrides=ov)
    return snap, el, proj, plan


def _advance(sd, state, purchase, plan, snap, el, k):
    gp = plan.first
    squad = gp.lineup + gp.bench
    for p in gp.transfers_out:
        purchase.pop(p, None)
    for p in gp.transfers_in:
        purchase[p] = int(el.at[p, "now_cost"])
    nxt = sd.snapshot(k + 1) if k < 38 else snap
    en = nxt.players.set_index("id")
    et = el["element_type"].to_dict()
    picks = []
    for p in squad:
        now = int(en.at[p, "now_cost"]) if p in en.index else int(el.at[p, "now_cost"])
        picks.append(Pick(element=p, element_type=int(et[p]), purchase_price=purchase.get(p, now), selling_price=selling_price(purchase.get(p, now), now), now_cost=now, position=0, multiplier=1,
                          is_captain=p == gp.captain, is_vice_captain=p == gp.vice_captain))
    used = len(gp.transfers_in)
    wc = str(gp.chip or "").lower() in ("wc", "wildcard")
    ft_next = state.free_transfers if wc else min(max(state.free_transfers - used, 0) + 1, 5)
    return SquadState(entry_id=0, team_name="sim", manager_name="", next_event=k + 1, based_on_event=k, picks=picks, bank=int(round(gp.itb_after * 10)), bank_replayed=int(round(gp.itb_after * 10)),
                      squad_value_sell=0, free_transfers=ft_next, free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0, event_rank=None, chips=[], history=[])


def _branch(sd, fcs, act, state, k, wildcard):
    purchase = {p.element: p.purchase_price for p in state.picks}
    st = state
    realised = 0.0
    first = None
    for j, g in enumerate(range(k, k + H)):
        snap, el, proj, plan = _step(sd, fcs, st, dict(purchase), g, H if j == 0 else 3, wildcard=wildcard and j == 0)
        gp = plan.first
        if j == 0:
            first = {"objective": float(plan.objective), "pure": float(sum(p.xp_lineup - 4 * p.hits for p in plan.plans)), "weeks": [(p.gw, p.lineup + p.bench) for p in plan.plans],
                     "proj": proj, "transfers": len(gp.transfers_in), "hits": gp.hits}
        a = act[act["event"] == g].set_index("player_id")
        et = el["element_type"].to_dict()
        realised += realised_points(gp.lineup, gp.bench, gp.captain, gp.vice_captain, et, a["points"].to_dict(), a["minutes"].to_dict()) - 4 * gp.hits
        st = _advance(sd, st, purchase, plan, snap, el, g)
    return first, realised


def decide(args) -> dict:
    season, k, state = args
    warnings.filterwarnings("ignore")
    t0 = time.time()
    fc = fc_frame()
    fcs = fc[fc.season == season]
    sd = SeasonData(season)
    act = sd.actual_points()
    lim, lim_real = _branch(sd, fcs, act, state, k, wildcard=False)
    reb, reb_real = _branch(sd, fcs, act, state, k, wildcard=True)
    # G: chip-neutral forecast gain of the rebuild squads over keeping today's squad
    proj = reb["proj"]
    pos = sd.snapshot(k).players.set_index("id")["element_type"].to_dict()
    cur = [p.element for p in state.picks]
    G = 0.0
    for g, ids in reb["weeks"]:
        v = proj.players[f"{g}_Pts"]
        G += best_xi(ids, v, pos)[0] - best_xi(cur, v.reindex(v.index.union(cur)).fillna(0.0), pos)[0]
    return {"season": season, "k": k, "margin_obj": reb["objective"] - lim["objective"], "margin_pure": reb["pure"] - lim["pure"], "G": G, "realised_diff": reb_real - lim_real,
            "realised_rebuild": reb_real, "realised_limited": lim_real, "transfers_rebuild": reb["transfers"], "seconds": time.time() - t0}


def fresh_state(args) -> tuple:
    """EXPLORATORY (not pre-registered): a squad optimised from scratch last week, then advanced one week - small rebuild margins, the situation the threshold is about."""
    season, k = args
    warnings.filterwarnings("ignore")
    fc = fc_frame()
    fcs = fc[fc.season == season]
    sd = SeasonData(season)
    squad = initial_squad(season, fcs, "ensemble", k - 1, horizon=5, secs=60)
    snap = sd.snapshot(k - 1)
    el = snap.players.set_index("id")
    purchase = {p: int(el.at[p, "now_cost"]) for p in squad}
    st = SquadState(entry_id=0, team_name="sim", manager_name="", next_event=k - 1, based_on_event=k - 2,
                    picks=[Pick(element=p, element_type=int(el.at[p, "element_type"]), purchase_price=purchase[p], selling_price=purchase[p], now_cost=purchase[p], position=0, multiplier=1,
                                is_captain=False, is_vice_captain=False) for p in squad], bank=1000 - sum(purchase.values()), bank_replayed=1000 - sum(purchase.values()), squad_value_sell=0,
                    free_transfers=1, free_transfers_derived=True, overall_points=0, overall_rank=None, event_points=0, event_rank=None, chips=[], history=[])
    snap2, el2, proj, plan = _step(sd, fcs, st, dict(purchase), k - 1, 3)
    return season, k, _advance(sd, st, purchase, plan, snap2, el2, k - 1)


def curse_ratio(fc: pd.DataFrame, seasons: list[str]) -> float:
    g = fc[fc.season.isin(seasons)].dropna(subset=["actual"]).groupby(["season", "k", "element_type", "player_id"]).agg(n=("lead", "size"), f=("ensemble", "sum"), a=("actual", "sum"), price=("price", "first")).reset_index()
    x0 = fc[fc.lead == 0][["season", "k", "player_id", "c_xmins"]]
    g = g.merge(x0, on=["season", "k", "player_id"])
    g = g[(g.n == 5) & (g.c_xmins >= 60)].copy()
    g["band"] = (g.price // 1.0).astype(int)
    df, da = 0.0, 0.0
    for _, d in g.groupby(["season", "k", "element_type", "band"]):
        if len(d) < 8:
            continue
        d = d.sort_values("f", ascending=False)
        sel, base = d.iloc[:2], d.iloc[2:8]
        df += sel.f.mean() - base.f.mean()
        da += sel.a.mean() - base.a.mean()
    return float(da / df)


def analyse(rows: list[dict]) -> dict:
    d = pd.DataFrame(rows)
    fc = fc_frame()
    r = {s: float(np.clip(curse_ratio(fc, [x for x in ("2023-24", "2024-25", "2025-26") if x != s]), 0, 1)) for s in SEASONS}
    d["r"] = d.season.map(r)
    d["adj"] = d.margin_pure - (1 - d.r) * d.G.clip(lower=0)
    d["incumbent"] = d.margin_obj > 0.3
    d["v2"] = d.incumbent & (d.adj > 0)
    dis = d[d.incumbent & ~d.v2].sort_values(["season", "k"])
    rng = np.random.default_rng(10)
    boot = []
    if len(dis):
        blocks = [g.realised_diff.to_numpy() for _, g in dis.groupby([dis.season, (dis.k // 5)])]
        for _ in range(5000):
            pick = rng.integers(0, len(blocks), len(blocks))
            boot.append(np.concatenate([blocks[i] for i in pick]).mean())
    per_season = {s: (float(g.realised_diff.mean()), int(len(g))) for s, g in dis.groupby("season")}
    ub90 = float(np.quantile(boot, 0.90)) if boot else None
    promote = bool(len(dis) and dis.realised_diff.mean() < 0 and ub90 is not None and ub90 < 0 and len(per_season) == 2 and all(v[0] < 0 for v in per_season.values()))
    bins = pd.cut(d.margin_obj, [-1e9, 0.3, 1.0, 3.0, 1e9], labels=["<=0.3", "0.3-1", "1-3", ">3"])
    by_bin = {str(b): {"n": int(len(g)), "mean_forecast_margin": float(g.margin_pure.mean()), "mean_realised": float(g.realised_diff.mean()), "se": float(g.realised_diff.std(ddof=1) / np.sqrt(len(g))) if len(g) > 1 else None}
              for b, g in d.groupby(bins, observed=False) if len(g)}
    slope = float(np.polyfit(d.margin_pure, d.realised_diff, 1)[0])
    out = {"n_decisions": int(len(d)), "curse_ratio_loso": r, "incumbent_rebuild_rate": float(d.incumbent.mean()), "v2_rebuild_rate": float(d.v2.mean()), "disagreement_n": int(len(dis)),
           "disagreement_mean_realised_rebuild_minus_limited": float(dis.realised_diff.mean()) if len(dis) else None, "disagreement_boot_q90": ub90, "per_season_disagreement": per_season,
           "promote_v2": promote, "by_margin_bin": by_bin, "slope_realised_on_forecast_margin": slope, "mean_realised_all": float(d.realised_diff.mean())}
    d.drop(columns=[c for c in ["proj"] if c in d]).to_csv(OUT / "rebuild_decisions.csv", index=False)
    (OUT / "rebuild_backtest.json").write_text(json.dumps(out, indent=1))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--fresh", action="store_true", help="exploratory variant with fresh squads (small margins); no promotion decision")
    a = ap.parse_args()
    global OUT
    if a.fresh:
        OUT = OUT / "exploratory_fresh"
        OUT.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        with ProcessPoolExecutor(max_workers=a.workers) as ex:
            jobs = list(ex.map(fresh_state, [(s_, k) for s_ in SEASONS for k in range(6, 34)]))
        print("fresh states built", round(time.time() - t0), "s", flush=True)
        rows = []
        with ProcessPoolExecutor(max_workers=a.workers) as ex:
            for i, f in enumerate(as_completed([ex.submit(decide, j) for j in jobs]), 1):
                try:
                    rows.append(f.result())
                except Exception as err:  # noqa: BLE001
                    print("decision failed:", type(err).__name__, str(err)[:200], flush=True)
                if i % 8 == 0:
                    json.dump(rows, open(OUT / "rebuild_rows.partial.json", "w"))
                    print(f"{i}/{len(jobs)} decisions, {round(time.time() - t0)} s", flush=True)
        json.dump(rows, open(OUT / "rebuild_rows.partial.json", "w"))
        res = analyse(rows)
        res["exploratory"] = True
        res["promote_v2"] = False
        (OUT / "rebuild_backtest.json").write_text(json.dumps(res, indent=1))
        print(json.dumps(res, indent=1), flush=True)
        return
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=2) as ex:
        paths = list(ex.map(states, SEASONS))
    print("states built", round(time.time() - t0), "s", flush=True)
    jobs = []
    for season, p in zip(SEASONS, paths, strict=True):
        with open(p, "rb") as fh:
            log = pickle.load(fh)
        jobs += [(season, x["k"], x["state"]) for x in log if 6 <= x["k"] <= 33]
    rows = []
    with ProcessPoolExecutor(max_workers=a.workers) as ex:
        futs = [ex.submit(decide, j) for j in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            try:
                rows.append(f.result())
            except Exception as err:  # noqa: BLE001 - reported
                print("decision failed:", type(err).__name__, str(err)[:200], flush=True)
            if i % 6 == 0:
                json.dump(rows, open(OUT / "rebuild_rows.partial.json", "w"))
                print(f"{i}/{len(jobs)} decisions, {round(time.time() - t0)} s", flush=True)
    json.dump(rows, open(OUT / "rebuild_rows.partial.json", "w"))
    print(json.dumps(analyse(rows), indent=1), flush=True)


if __name__ == "__main__":
    main()
