#!/usr/bin/env python3
"""GW19 exhaustive Bench Boost strategy solves (scratch only: the live ledger is never used or written; adapted from the audit's re-solve harness docs/v10/model_risk_audit/E/resolve.py, which reproduces stored objectives exactly).

Every strategy forces the Bench Boost in the expiring week and solves the unrestricted player pool (no pruning) with exactly k transfers (k = 0..3 with three free transfers: no hit; k = 4: one 4-point hit, reported separately).
Player-focused strategies: N neither Palmer nor Joao Pedro; P Palmer only; J Pedro only; B both; F the free optimum (nobody forced or banned). Fernandes variants: keep (locked), sell (forced out), free. Pedro variants: replaces Jackson, replaces Calvert-Lewin, free.

    PYTHONPATH=src python scripts/v11/gw19_bb_solve.py <run_dir> <out_json> [workers]
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s11/gw19")
os.environ["ELITEFPL_LEDGER_DIR"] = str(SCR / "ledger")
os.environ["ELITEFPL_ENGINE_HOME"] = str(SCR / "engine_home")
os.environ["PYTHONWARNINGS"] = "ignore"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
PAL, PED, FER, JAC, CL = 154, 165, 426, 166, 346  # Cole Palmer, Joao Pedro, Bruno Fernandes, Nicolas Jackson, Calvert-Lewin
_W: dict = {}


def prep(run: Path):
    import pandas as pd

    from elitefpl import config
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.myteam import load_squad_state
    from elitefpl.models.xp import Projection

    dst = SCR / "frozen" / run.name
    if not (dst / "_done").exists():
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(run / "frozen", dst)
        for p in dst.glob("*.json"):
            p.chmod(0o600)
        (dst / "_done").write_text("1")
    client = FPLClient(cache_dir=dst, offline=True)
    boot = client.bootstrap()
    state = load_squad_state(config.MANAGER_ID, client, bootstrap=boot, force=False)
    eng = pd.read_parquet(run / "engines.parquet")
    gws = sorted(int(t) for t in eng.t.unique())[:5]
    price = {e["id"]: e["now_cost"] / 10 for e in boot["elements"]}
    w = pd.DataFrame(index=sorted(price))
    for t in gws:
        g = eng[eng.t == t].set_index("player_id")
        w[f"{t}_Pts"] = g["control"].astype(float).reindex(w.index).fillna(0.0).clip(lower=0.0)
        w[f"{t}_xMins"] = g["xmins"].astype(float).reindex(w.index).fillna(0.0)
    w["price"] = pd.Series(price)
    detail = pd.DataFrame({"is_home": [], "fixture": [], "event": [], "team": [], "opp": []})
    return boot, state, Projection(gws=gws, players=w, detail=detail, team_model=None, params=None), gws


def _init(run):
    _W["boot"], _W["state"], _W["proj"], _W["gws"] = prep(Path(run))


def solve_one(job: dict) -> dict:
    from elitefpl.optimise.chips import CHIP_KEYS, REBUILD_POOL, available_chip_windows
    from elitefpl.optimise.solver_adapter import run_solver

    boot, state, proj, gws = _W["boot"], _W["state"], _W["proj"], _W["gws"]
    win = available_chip_windows(state)
    forced = {"bb": gws[0]}
    ov = {"objective": "regular", "secs": job.get("secs", 150), "gap": job.get("gap", 0.002), **REBUILD_POOL, "threads": 1,
          "chip_limits": {c: (1 if c in forced else 0) for c in CHIP_KEYS}, "forced_chip_gws": {c: ([forced[c]] if c in forced else []) for c in CHIP_KEYS},
          "allowed_chip_gws": {c: [g for g in gws if win[c][0] <= g <= win[c][1]] for c in forced}, "num_transfers": job["k"], "weekly_hit_limit": job["hl"],
          "booked_transfers": [{"gw": gws[0], **b} for b in job.get("booked", [])]}
    for key in ("banned", "locked"):
        if job.get(key):
            ov[key] = job[key]
    t0 = time.time()
    try:
        r = run_solver(proj, state, boot, horizon=job.get("h", 5), label=job["id"], overrides=ov)
    except Exception as err:  # noqa: BLE001
        return {"id": job["id"], "meta": job["meta"], "error": f"{type(err).__name__}: {err}"}
    d = r.diagnostics
    weeks = [{"gw": p.gw, "chip": p.chip, "hits": int(p.hits), "free_transfers": int(p.free_transfers), "itb_after": float(p.itb_after), "xp_lineup": float(p.xp_lineup), "captain": int(p.captain), "vice": int(p.vice_captain),
              "in": [int(x) for x in p.transfers_in], "out": [int(x) for x in p.transfers_out], "xi_ids": [int(x) for x in p.lineup], "bench_ids": [int(x) for x in p.bench]} for p in r.plans]
    return {"id": job["id"], "meta": job["meta"], "objective": float(r.objective), "pure": sum(w["xp_lineup"] - 4 * w["hits"] for w in weeks), "bound_gap_points": d.get("bound_gap_points"), "optimality": r.optimality,
            "secs": round(time.time() - t0, 1), "weeks": weeks}


def jobs() -> list[dict]:
    out = []

    def add(group, variant, k, **kw):
        hl = 1 if k >= 4 else 0
        out.append({"id": f"{group}|{variant}|k{k}", "meta": {"group": group, "variant": variant, "k": k}, "k": k, "hl": hl, **kw})

    for k in (0, 1, 2, 3, 4):
        add("F", "free", k)
        add("N", "neither", k, banned=[PAL, PED])
    for k in (1, 2, 3, 4):
        add("P", "free", k, booked=[{"transfer_in": PAL}], banned=[PED])
        add("P", "keep Fernandes", k, booked=[{"transfer_in": PAL}], banned=[PED], locked=[FER])
        add("P", "sell Fernandes", k, booked=[{"transfer_in": PAL, "transfer_out": FER}], banned=[PED])
        add("J", "free", k, booked=[{"transfer_in": PED}], banned=[PAL])
        add("J", "for Jackson", k, booked=[{"transfer_in": PED, "transfer_out": JAC}], banned=[PAL], locked=[CL])
        add("J", "for Calvert-Lewin", k, booked=[{"transfer_in": PED, "transfer_out": CL}], banned=[PAL], locked=[JAC])
    for k in (2, 3, 4):
        add("B", "free", k, booked=[{"transfer_in": PAL}, {"transfer_in": PED}])
        add("B", "keep Fernandes", k, booked=[{"transfer_in": PAL}, {"transfer_in": PED}], locked=[FER])
        add("B", "sell Fernandes", k, booked=[{"transfer_in": PAL, "transfer_out": FER}, {"transfer_in": PED}])
    return out


def jobs_h1() -> list[dict]:
    """GW19-only objective (horizon 1): the right target if the fresh second-half Wildcard is played at GW20 and later gameweeks do not depend on this week's squad."""
    out = []
    for k in (0, 1, 2, 3, 4):
        hl = 1 if k >= 4 else 0
        for g, v, kw in (("F", "free", {}), ("N", "neither", {"banned": [PAL, PED]})):
            out.append({"id": f"H1:{g}|{v}|k{k}", "meta": {"group": "H1" + g, "variant": v, "k": k}, "k": k, "hl": hl, "h": 1, **kw})
        if k >= 1:
            out.append({"id": f"H1:P|free|k{k}", "meta": {"group": "H1P", "variant": "free", "k": k}, "k": k, "hl": hl, "h": 1, "booked": [{"transfer_in": PAL}], "banned": [PED]})
            out.append({"id": f"H1:J|free|k{k}", "meta": {"group": "H1J", "variant": "free", "k": k}, "k": k, "hl": hl, "h": 1, "booked": [{"transfer_in": PED}], "banned": [PAL]})
        if k >= 2:
            out.append({"id": f"H1:B|free|k{k}", "meta": {"group": "H1B", "variant": "free", "k": k}, "k": k, "hl": hl, "h": 1, "booked": [{"transfer_in": PAL}, {"transfer_in": PED}]})
    return out


def main() -> None:
    run, outp = Path(sys.argv[1]), Path(sys.argv[2])
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 3
    prep(run)
    js = jobs_h1() if (len(sys.argv) > 4 and sys.argv[4] == "h1") else jobs()
    res = []
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers, initializer=_init, initargs=(str(run),)) as ex:
        for r in ex.map(solve_one, js):
            res.append(r)
            print(f"{len(res):2d}/{len(js)} {r['id']:36s} obj {r.get('objective', float('nan')):8.3f} pure {r.get('pure', float('nan')):8.3f} {r.get('optimality', r.get('error', ''))} {r.get('secs', '')}s [{time.time() - t0:.0f}s]", flush=True)
            outp.write_text(json.dumps(res))


if __name__ == "__main__":
    main()
