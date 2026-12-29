#!/usr/bin/env python3
"""Workstream E: RE-SOLVE frozen decisions under altered heuristic weights (scratch only; frozen caches are copied; nothing touches the live ledger).

Builds the solver inputs from a run's archived engines.parquet / players.parquet / frozen cache, with the production solver options of engine/solver.py::_options, and solves the
stored chip schedules with (a) the production weights (validation: must reproduce the stored objective) and (b) altered weights.
Usage: resolve.py <GWxx> <run_dir_name> <theta_name> [workers]
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/E")
os.environ["ELITEFPL_LEDGER_DIR"] = str(SCR / "ledger")  # scratch, never the live ledger
os.environ["ELITEFPL_ENGINE_HOME"] = str(SCR / "engine_home")
os.environ["PYTHONWARNINGS"] = "ignore"
sys.path.insert(0, str(Path.home() / "elite-fpl-staging-2/src"))

LIVE = Path.home() / "elite-fpl-ledger/engine"
THETAS = {
    "default": {},
    "pure": {"ft_value": 0.0, "ft_value_list": {"2": 0, "3": 0, "4": 0, "5": 0}, "bench_weights": {"0": 0, "1": 0, "2": 0, "3": 0}, "vcap_weight": 0.0, "ft_use_penalty": 0.0, "itb_value": 0.0},
    "noFT": {"ft_value": 0.0, "ft_value_list": {"2": 0, "3": 0, "4": 0, "5": 0}},
    "FTx2": {"ft_value": 3.0, "ft_value_list": {"2": 4, "3": 3.2, "4": 2.6, "5": 2.2}},
    "bench2": {"bench_weights": {"0": 0.06, "1": 0.42, "2": 0.12, "3": 0.004}},
}
_W: dict = {}


def prep(gw: str, run: str):
    import pandas as pd

    from elitefpl import config
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.myteam import load_squad_state
    from elitefpl.models.xp import Projection

    src = LIVE / gw / run
    dst = SCR / "frozen" / f"{gw}_{run}"
    if not (dst / "_done").exists():
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(src / "frozen", dst)
        for p in dst.glob("*.json"):
            p.chmod(0o600)
        (dst / "_done").write_text("1")
    client = FPLClient(cache_dir=dst, offline=True)
    boot = client.bootstrap()
    state = load_squad_state(config.MANAGER_ID, client, bootstrap=boot, force=False)
    eng = pd.read_parquet(src / "engines.parquet")
    gws = sorted(int(t) for t in eng.t.unique())[:5]
    price = {e["id"]: e["now_cost"] / 10 for e in boot["elements"]}
    projs = {}
    for name, col, mcol in (("control", "control", "xmins"), ("d4", "d4", "xmins_d4")):
        w = pd.DataFrame(index=sorted(price))
        for t in gws:
            g = eng[eng.t == t].set_index("player_id")
            w[f"{t}_Pts"] = g[col].astype(float).fillna(g["control"].astype(float)).reindex(w.index).fillna(0.0).clip(lower=0.0)
            w[f"{t}_xMins"] = g[mcol].astype(float).fillna(g["xmins"].astype(float)).reindex(w.index).fillna(0.0)
        w["price"] = pd.Series(price)
        detail = pd.DataFrame({"is_home": [], "fixture": [], "event": [], "team": [], "opp": []})
        projs[name] = Projection(gws=gws, players=w, detail=detail, team_model=None, params=None)
    return boot, state, projs, gws


def _init(gw, run):
    _W["boot"], _W["state"], _W["projs"], _W["gws"] = prep(gw, run)


def solve_one(job: dict) -> dict:
    from elitefpl.optimise.chips import CHIP_KEYS, REBUILD_POOL, available_chip_windows
    from elitefpl.optimise.solver_adapter import run_solver

    boot, state, projs, gws = _W["boot"], _W["state"], _W["projs"], _W["gws"]
    forced = job["forced"]
    win = available_chip_windows(state)
    ov = {"objective": "regular", "secs": job["secs"], "gap": job["gap"], **REBUILD_POOL, "threads": 1,
          "chip_limits": {c: (1 if c in forced else 0) for c in CHIP_KEYS}, "forced_chip_gws": {c: ([forced[c]] if c in forced else []) for c in CHIP_KEYS},
          "allowed_chip_gws": {c: [g for g in gws if win[c][0] <= g <= win[c][1]] for c in forced}}
    ov.update(job["theta"])
    t0 = time.time()
    try:
        r = run_solver(projs[job.get("engine", "control")], state, boot, horizon=5, label=job["id"], overrides=ov)
    except Exception as err:  # noqa: BLE001
        return {"id": job["id"], "error": f"{type(err).__name__}: {err}"}
    d = r.diagnostics
    weeks = [{"gw": p.gw, "chip": p.chip, "hits": int(p.hits), "free_transfers": int(p.free_transfers), "itb_after": float(p.itb_after), "xp_lineup": float(p.xp_lineup), "captain": int(p.captain), "vice": int(p.vice_captain),
              "in": [int(x) for x in p.transfers_in], "out": [int(x) for x in p.transfers_out], "xi_ids": [int(x) for x in p.lineup], "bench_ids": [int(x) for x in p.bench]} for p in r.plans]
    pure = sum(w["xp_lineup"] - 4 * w["hits"] for w in weeks)
    return {"id": job["id"], "theta": job["theta_name"], "objective": float(r.objective), "pure": pure, "bound_gap_points": d.get("bound_gap_points"), "mip_gap": d.get("mip_gap"), "optimality": r.optimality,
            "secs": round(time.time() - t0, 1), "weeks": weeks}


def schedules_for(gw: str, run: str) -> list[dict]:
    sols = json.load(open(LIVE / gw / run / "solves.json"))
    seen, out = set(), []
    for s in sols:
        if s["id"].startswith("control|") and (s.get("tags") or {}).get("kind") == "schedule" and s["id"] not in seen:
            seen.add(s["id"])
            out.append({"id": s["id"], "forced": s["forced"], "stored": s["objective"]})
    return out


def main() -> None:
    gw, run, theta_name = sys.argv[1], sys.argv[2], sys.argv[3]
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    th = THETAS[theta_name]
    prep(gw, run)  # copy the frozen cache once, before any worker starts
    only = set(sys.argv[5].split(",")) if len(sys.argv) > 5 else None
    jobs = [{"id": s["id"], "forced": s["forced"], "theta": th, "theta_name": theta_name, "secs": 150, "gap": 0.002} for s in schedules_for(gw, run) if only is None or s["id"].split("|")[1] in only]
    stored = {s["id"]: s["stored"] for s in schedules_for(gw, run)}
    res = []
    with ProcessPoolExecutor(max_workers=workers, initializer=_init, initargs=(gw, run)) as ex:
        for r in ex.map(solve_one, jobs):
            r["stored_default_objective"] = stored.get(r["id"])
            res.append(r)
            print(r["id"], theta_name, round(r.get("objective", float("nan")), 3), "pure", round(r.get("pure", float("nan")), 3), "stored", stored.get(r["id"]), r.get("optimality"), r.get("secs"), flush=True)
    out = Path(__file__).resolve().parent / "resolve_results"
    out.mkdir(exist_ok=True)
    (out / f"{gw}_{run}_{theta_name}.json").write_text(json.dumps(res))


if __name__ == "__main__":
    main()
