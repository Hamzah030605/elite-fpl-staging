"""Force Isak into the GW14 Free Hit squad, using the SAVED forecasts of tonight's run (no pipeline, no projection): control = the production ensemble in
projections.parquet, D4 = the archived D4 stack for the 373 players it covers (control elsewhere, as the pipeline's challenger projection does). Live prices and budget."""
import glob, json, os, types
import numpy as np, pandas as pd
from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.myteam import load_squad_state
from elitefpl.optimise.chips import REBUILD_POOL
from elitefpl.optimise.solver_adapter import run_solver
T = os.path.expanduser("~/elite-fpl-ledger-gw14-tonight/")
pr = pd.read_parquet(T + "predeadline/GW14/last_good/production/projections.parquet").set_index("player_id")
arch = pd.read_parquet(sorted(glob.glob(T + "candidates/GW14/*/forecasts.parquet"))[-1]); f0 = arch[arch.lead == 0].set_index("player_id")
client = FPLClient(); boot = client.bootstrap(force=True); state = load_squad_state(config.MANAGER_ID, client, boot, force=True)
el = {e["id"]: e for e in boot["elements"]}; nm = lambda i: el[i]["web_name"]; tm = {t["id"]: t["short_name"] for t in boot["teams"]}
ISAK = 379
def make(engine):
    d = pd.DataFrame(index=pr.index)
    d["price"] = [el[i]["now_cost"] / 10 for i in d.index]; d["element_type"] = [el[i]["element_type"] for i in d.index]
    d["14_Pts"] = pr["14_Pts"].astype(float); d["14_xMins"] = pr["14_xMins"].astype(float)
    if engine == "avg":  # the combined evidence: equal weight on the production ensemble and D4 (control where D4 has no forecast)
        d4 = d["14_Pts"].copy(); common = d.index.intersection(f0.index); d4.loc[common] = f0.loc[common, "ens_D4_stacked"].astype(float)
        d["14_Pts"] = (d["14_Pts"] + d4) / 2
    if engine == "D4":
        common = d.index.intersection(f0.index)
        d.loc[common, "14_Pts"] = f0.loc[common, "ens_D4_stacked"].astype(float)
        d.loc[common, "14_xMins"] = f0.loc[common, "d_emin"].astype(float)
    d["14_Pts"] = d["14_Pts"].fillna(0.0).clip(lower=0)
    return types.SimpleNamespace(players=d, detail=pd.DataFrame(columns=["fixture", "event", "team", "opp", "is_home"]), gws=[14])
CH = ("wc", "fh", "tc", "bb"); sell = {p.element: p.selling_price / 10 for p in state.picks}; budget = state.squad_value_sell / 10
cost = lambda ids: sum(sell[i] if i in sell else el[i]["now_cost"] / 10 for i in ids)
def fh(proj, locked=()):
    ov = {"objective": "regular", "secs": 90, "gap": 0.0001, **REBUILD_POOL, "chip_limits": {c: (1 if c == "fh" else 0) for c in CH}, "forced_chip_gws": {c: ([14] if c == "fh" else []) for c in CH},
          "allowed_chip_gws": {"fh": [14], "wc": [-1], "tc": [-1], "bb": [-1]}, "booked_transfers": []}
    if locked: ov["locked_next_gw"] = list(locked)
    r = run_solver(proj, state, boot, horizon=1, label="fh", overrides=ov); return r, r.plans[0]
out = {}
for eng in ("avg",):
    proj = make(eng)
    for lab, lk in (("optimum", ()), ("Isak forced in", (ISAK,)), ):
        r, p = fh(proj, lk); ids = list(p.lineup) + list(p.bench)
        out[(eng, lab)] = dict(ids=ids, xi=[nm(i) for i in p.lineup], bench=[nm(i) for i in p.bench], C=nm(p.captain), VC=nm(p.vice_captain), xp=float(p.xp_lineup), cost=round(cost(ids), 1), gap=r.diagnostics.get("bound_gap_points"))
        print(eng, lab, out[(eng, lab)], flush=True)
        if lab == "Isak forced in, Jackson banned": pass
# every squad scored under both engines' forecasts (XI points plus the captain's doubling, bench ignored)
def score(ids_xi, cap, eng):
    d = make(eng).players; return float(sum(d.at[i, "14_Pts"] for i in ids_xi) + d.at[cap, "14_Pts"])
print("\nBudget", budget, "| budget used by each squad and its expected GW14 points under control / D4 forecasts:")
res = {}
for k_, v in out.items():
    p_ids = v["ids"]; xi = p_ids[:11]; cap = [i for i in p_ids if nm(i) == v["C"]][0]
    res[k_] = (score(xi, cap, "control"), score(xi, cap, "D4"))
    print(f"  {k_[0]:8s} {k_[1]:15s} cost {v['cost']:5.1f} slack {budget - v['cost']:4.1f}  control {res[k_][0]:.2f}  D4 {res[k_][1]:.2f}  | Isak in squad: {ISAK in p_ids} | in XI: {ISAK in xi}")
json.dump({"budget": budget, "squads": {f"{a}|{b}": {**v, "ids": [int(i) for i in v["ids"]], "control_xp": res[(a, b)][0], "d4_xp": res[(a, b)][1]} for (a, b), v in out.items()}}, open("docs/v8/stage8/gw14_isak_forced_avg.json", "w"), indent=1, default=float)
