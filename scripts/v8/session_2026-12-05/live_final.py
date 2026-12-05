"""GW14 Free Hit squad: retain Tavernier instead of selecting Ahoka? Existing machinery only: the FH single-gameweek solve (locked / banned players), the existing
exact-substitution optimiser (experiments/xi_opt) on the existing event simulator. Frozen data of tonight's run. Read-only."""
import copy, json, os, sys, time
import numpy as np, pandas as pd
from pathlib import Path
from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import fetch_snapshot
from elitefpl.data.myteam import load_squad_state
from elitefpl.experiments import xi_opt
from elitefpl.models.learned import apply_ensemble
from elitefpl.models.simulate_events import simulate_fixture
from elitefpl.models.xp import project
from elitefpl.optimise.chips import REBUILD_POOL
from elitefpl.optimise.solver_adapter import run_solver
from elitefpl.pipeline import live_market

client = FPLClient()
snap = fetch_snapshot(client, force=True)
state = load_squad_state(config.MANAGER_ID, client, snap.bootstrap, force=True)
market, _ = live_market(snap)
proj = apply_ensemble(project(snap, horizon=3, market=market), snap)
el = {e["id"]: e for e in snap.bootstrap["elements"]}
nm = lambda i: el[i]["web_name"]
ID = {e["web_name"]: i for i, e in el.items()}
TAV, AHO = ID["Tavernier"], ID["Ahoka"]
k = int(snap.next_event["id"])
CH = ("wc", "fh", "tc", "bb")

import dataclasses
A_NAMES = ["Trafford","Dubravka","Justin","Silva","Hill","Gabriel","Thomas","Wirtz","Barnes","B.Fernandes","Ahoka","Hughes","N.Jackson","Calvert-Lewin","Haaland"]
import glob as _g
_w = json.load(open(sorted(_g.glob("docs/v7/stage7/h2_2*_final.json"))[-1]))["actions"]["fh"]["best"]["weeks"][0]
A_IDS = list(_w["xi_ids"]) + list(_w["bench_ids"])  # ids, not names: several surnames are shared by two players
def fh_solve(locked=(), banned=(), st=None):
    ov = {"objective": "regular", "secs": 90, "gap": 0.0001, **REBUILD_POOL, "chip_limits": {c: (1 if c == "fh" else 0) for c in CH},
          "forced_chip_gws": {c: ([k] if c == "fh" else []) for c in CH}, "allowed_chip_gws": {"fh": [k], "wc": [-1], "tc": [-1], "bb": [-1]}, "booked_transfers": []}
    if locked: ov["locked_next_gw"] = list(locked)
    if banned: ov["banned_next_gw"] = list(banned)
    r = run_solver(proj, st or state, snap.bootstrap, horizon=1, label="fh1", overrides=ov)
    p = r.plans[0]
    return r, p

sell = {p.element: p.selling_price / 10 for p in state.picks}
budget = state.squad_value_sell / 10
def cost(ids):  # retained players count at their selling price, new players at the current price
    return sum(sell[i] if i in sell else el[i]["now_cost"] / 10 for i in ids)

print("A names", [el[i]["web_name"] for i in A_IDS]); print("A live cost", round(cost(A_IDS),1), "budget", budget, "retained selling:", {nm(i): sell[i] for i in A_IDS if i in sell}, "new at now_cost:", {nm(i): el[i]["now_cost"]/10 for i in A_IDS if i not in sell}, flush=True)
variants = {"L: live optimum": fh_solve(), "L1: live optimum, 0.1m price buffer": fh_solve(st=dataclasses.replace(state, bank=state.bank - 1, squad_value_sell=state.squad_value_sell - 1)), "T: Tavernier forced in, live": fh_solve(locked=[TAV])}
rows = {}
variants["A: the 23:26-freeze squad, re-priced live (fixed)"] = (None, None)
for lab, (r, p) in variants.items():
    if r is None:
        ids = list(A_IDS)
        rows[lab] = {"ids": ids, "xi": None, "bench": None, "captain": None, "vice": None, "solver_xp_lineup": None, "objective": None, "gap": None, "cost": round(cost(ids), 1), "budget": budget, "slack": round(budget - cost(ids), 1),
                     "has_tavernier": TAV in ids, "has_ahoka": AHO in ids, "positions": {t: sum(1 for i in ids if el[i]["element_type"] == t) for t in (1, 2, 3, 4)}, "max_club": max(pd.Series([el[i]["team"] for i in ids]).value_counts())}
        print(lab, {x: rows[lab][x] for x in ("cost", "slack", "positions", "max_club")}, flush=True)
        continue
    ids = list(p.lineup) + list(p.bench)
    rows[lab] = {"ids": ids, "xi": [nm(i) for i in p.lineup], "bench": [nm(i) for i in p.bench], "captain": nm(p.captain), "vice": nm(p.vice_captain), "solver_xp_lineup": float(p.xp_lineup),
                 "objective": float(r.objective), "gap": r.diagnostics.get("bound_gap_points"), "cost": round(cost(ids), 1), "budget": budget, "slack": round(budget - cost(ids), 1),
                 "has_tavernier": TAV in ids, "has_ahoka": AHO in ids, "positions": {t: sum(1 for i in ids if el[i]["element_type"] == t) for t in (1, 2, 3, 4)},
                 "max_club": max(pd.Series([el[i]["team"] for i in ids]).value_counts())}
    print(lab, {x: rows[lab][x] for x in ("xi", "bench", "captain", "vice", "solver_xp_lineup", "cost", "slack", "has_tavernier", "has_ahoka", "max_club")}, flush=True)
# exact automatic-substitution evaluation of each squad (best XI, bench order, captain under the exact rules), same scenarios for all squads
union = sorted({i for v in rows.values() for i in v["ids"]})
det = proj.detail[proj.detail["event"] == k]
rng = np.random.default_rng(2026)
N = 4000
scen = {}
for fx, g in det.groupby("fixture"):
    if not set(g["player_id"]) & set(union):
        continue
    for pid, (pts, mins, gl, a) in simulate_fixture(g, snap.scoring, N, rng).items():
        scen[pid] = (pts, mins > 0)
ens = {i: float(proj.players.at[i, f"{k}_Pts"]) for i in union}
out = {}
for calib in (False, True):
    res = {}
    for lab, v in rows.items():
        ids = v["ids"]
        et = np.array([el[i]["element_type"] for i in ids])
        Y = np.stack([scen[i][0] * ((ens[i] / max(scen[i][0].mean(), 1e-9)) if calib else 1.0) for i in ids], axis=1)
        P = np.stack([scen[i][1] for i in ids], axis=1)
        xp = np.array([ens[i] for i in ids])
        xi, bench, cap, vice, val = xi_opt.optimise(Y, P, et, xp)
        res[lab] = {"expected_realised_points": float(val), "xi": [nm(ids[j]) for j in xi], "bench": [nm(ids[j]) for j in bench], "captain": nm(ids[cap]), "vice": nm(ids[vice])}
        # the same squad with the solver's own XI/bench/captain, scored with the exact rules
        if variants[lab][1] is not None:
            sx = [ids.index(i) for i in variants[lab][1].lineup]; sb = [ids.index(i) for i in variants[lab][1].bench]
            r2 = xi_opt.realised(Y, P, et, tuple(sx), tuple(sb), ids.index(variants[lab][1].captain), ids.index(variants[lab][1].vice_captain))
            res[lab]["solver_choice_realised"] = float(r2.mean())
        else:
            res[lab]["solver_choice_realised"] = None
        res[lab]["solver_choice_paired_sd_vs_A"] = None
    out["ensemble-calibrated" if calib else "structural simulation"] = res
    print("\n", "ensemble-calibrated means" if calib else "structural simulation", {l: (round(v["expected_realised_points"], 2), None if v["solver_choice_realised"] is None else round(v["solver_choice_realised"], 2)) for l, v in res.items()}, flush=True)
    for l, v in res.items():
        print("   ", l, "->", v["xi"], v["bench"], "C", v["captain"], "VC", v["vice"], flush=True)
json.dump({"squads": {l: {k2: v2 for k2, v2 in v.items() if k2 != "ids"} for l, v in rows.items()}, "exact_substitution_evaluation": out, "scenarios": N,
           "tavernier": {"id": TAV, "selling": sell.get(TAV), "now": el[TAV]["now_cost"] / 10}, "ahoka": {"id": AHO, "now": el[AHO]["now_cost"] / 10}}, open("docs/v8/stage8/gw14_live_final_squads.json", "w"), indent=1, default=float)
print("done")
