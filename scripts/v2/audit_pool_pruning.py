"""Does pruning the player pool (production default) cost objective value versus optimising over every player?

Production prunes candidates (``_player_pool``): drop players below an expected-minutes floor and below the 30th
percentile of value-per-price unless they are owned or in the top 5% of expected points. This audit solves identical
problems twice - pruned (production) and unrestricted - and reports the objective gap and whether the first-week
decision changes. Problems: (a) today's live squad at horizons 1/3/5/8; (b) three historical from-scratch squad builds
(point-in-time projections from the backtest archive), where cheap enablers matter most.
"""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from elitefpl import config
from elitefpl.backtest.history import SeasonData
from elitefpl.backtest.policy import _projection_for
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import fetch_snapshot
from elitefpl.data.myteam import SquadState, load_squad_state
from elitefpl.models.learned import apply_ensemble
from elitefpl.models.xp import project
from elitefpl.optimise.solver_adapter import DEFAULT_OPTIONS, _player_pool, run_solver

FULL = {"ev_per_price_cutoff": 0, "keep_top_ev_percent": 100, "xmin_lb": -1}
G: dict = {}


def live_setup():
    snap = fetch_snapshot(FPLClient())
    state = load_squad_state(config.MANAGER_ID, bootstrap=snap.bootstrap)
    proj = apply_ensemble(project(snap, horizon=11), snap)
    G.update(snap=snap, state=state, proj=proj)


def hist_setup(season: str, k: int):
    fc = pd.read_parquet(config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet")
    f = fc[fc["season"] == season]
    sd = SeasonData(season)
    snap = sd.snapshot(k)
    el = snap.players.set_index("id")
    proj = _projection_for(f, k, 3, "ensemble", [], el["price"])
    empty = SquadState(entry_id=0, team_name="x", manager_name="", next_event=k, based_on_event=k - 1, picks=[], bank=1000, bank_replayed=1000,
                       squad_value_sell=1000, free_transfers=0, free_transfers_derived=True, overall_points=0, overall_rank=None,
                       event_points=0, event_rank=None, chips=[], history=[])
    return proj, empty, snap.bootstrap


def job(a):
    kind, arg, restricted = a
    secs = 150
    try:
        if kind == "live":
            if not G:
                live_setup()
            h = arg
            ov = {"secs": secs, "gap": 0.001, **({} if restricted else FULL)}
            r = run_solver(G["proj"], G["state"], G["snap"].bootstrap, horizon=h, label=f"live{h}", overrides=ov)
            pool = len(_player_pool(G["proj"], G["state"], G["proj"].gws[:h], {**DEFAULT_OPTIONS, **({} if restricted else FULL)}))
        else:
            season, k = arg
            proj, empty, boot = hist_setup(season, k)
            ov = {"secs": secs, "gap": 0.001, "preseason": True, "weekly_hit_limit": None, **({} if restricted else FULL)}
            r = run_solver(proj, empty, boot, horizon=len(proj.gws), label=f"{season}-{k}", overrides=ov)
            pool = len(proj.players)
        first = sorted(r.first.lineup + r.first.bench) if kind != "live" else (sorted(r.first.transfers_in), sorted(r.first.transfers_out))
        return {"kind": kind, "arg": str(arg), "restricted": restricted, "objective": r.objective, "pool_size": pool, "solve_s": round(r.solve_seconds, 1), "first": first}
    except Exception as e:  # noqa: BLE001
        return {"kind": kind, "arg": str(arg), "restricted": restricted, "error": f"{type(e).__name__}: {e}"}


def main() -> int:
    probs = [("live", h) for h in (1, 3, 5, 8)] + [("hist", ("2025-26", 5)), ("hist", ("2025-26", 15)), ("hist", ("2025-26", 25))]
    jobs = [(k, a, r) for k, a in probs for r in (True, False)]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(job, jobs))
    rows = []
    for k, a in probs:
        p = next(x for x in res if x["kind"] == k and x["arg"] == str(a) and x["restricted"])
        f = next(x for x in res if x["kind"] == k and x["arg"] == str(a) and not x["restricted"])
        if "error" in p or "error" in f:
            rows.append({"problem": f"{k} {a}", "pruned": p.get("error", "ok"), "full": f.get("error", "ok")})
            continue
        rows.append({"problem": f"{k} {a}", "pool_pruned": p["pool_size"], "pool_full": f["pool_size"], "obj_pruned": round(p["objective"], 3),
                     "obj_full": round(f["objective"], 3), "gap_full_minus_pruned": round(f["objective"] - p["objective"], 3),
                     "same_first_decision": p["first"] == f["first"], "solve_s_pruned": p["solve_s"], "solve_s_full": f["solve_s"]})
    out = {"seconds": round(time.time() - t0), "rows": rows}
    Path(config.PROJECT_ROOT, "docs", "v2", "pool_pruning_audit.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
