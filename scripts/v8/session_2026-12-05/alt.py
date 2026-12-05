"""GW14 alternative Free Hit squads on SAVED forecasts + live prices (read-only; no pipeline, no projections, no account calls beyond the public read endpoints)."""
import glob, itertools, json, os, types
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
el = {e["id"]: e for e in boot["elements"]}; nm = lambda i: el[i]["web_name"]
sell = {p.element: p.selling_price / 10 for p in state.picks}; budget = state.squad_value_sell / 10
cost = lambda ids: sum(sell[i] if i in sell else el[i]["now_cost"] / 10 for i in ids)
cur = [p.element for p in state.picks]
idx = pr.index
ctrl = pr["14_Pts"].astype(float).fillna(0).clip(lower=0); ridge = pr["14_Pts_ridge"].astype(float).fillna(ctrl).clip(lower=0); struct = pr["14_Pts_struct"].astype(float).fillna(ctrl).clip(lower=0)
d4 = ctrl.copy(); common = idx.intersection(f0.index); d4.loc[common] = f0.loc[common, "ens_D4_stacked"].astype(float)
mins = pr["14_xMins"].astype(float); mins_d4 = mins.copy(); mins_d4.loc[common] = f0.loc[common, "d_emin"].astype(float); sd = pr["14_SD"].astype(float)
ENG = {"control": ctrl, "D4": d4, "avg(ctrl,D4)": (ctrl + d4) / 2, "cons3(ctrl,D4,ridge)": (ctrl + d4 + ridge) / 3, "structural": struct, "ridge": ridge}
pos = {i: el[i]["element_type"] for i in idx}
def make(vec, mn=None):
    d = pd.DataFrame(index=idx); d["price"] = [el[i]["now_cost"] / 10 for i in idx]; d["element_type"] = [pos[i] for i in idx]
    d["14_Pts"] = vec.fillna(0).clip(lower=0); d["14_xMins"] = (mins if mn is None else mn)
    return types.SimpleNamespace(players=d, detail=pd.DataFrame(columns=["fixture", "event", "team", "opp", "is_home"]), gws=[14])
CH = ("wc", "fh", "tc", "bb")
def solve(vec, locked=(), banned=(), chip="fh", mn=None, secs=60):
    ov = {"objective": "regular", "secs": secs, "gap": 0.0001, **REBUILD_POOL, "chip_limits": {c: (1 if (c == chip) else 0) for c in CH},
          "forced_chip_gws": {c: ([14] if c == chip else []) for c in CH}, "allowed_chip_gws": {"fh": [14] if chip == "fh" else [-1], "wc": [-1], "tc": [-1], "bb": [-1]}, "booked_transfers": []}
    if chip is None: ov["chip_limits"] = {c: 0 for c in CH}; ov["forced_chip_gws"] = {c: [] for c in CH}; ov["allowed_chip_gws"] = {c: [-1] for c in CH}
    if locked: ov["locked_next_gw"] = list(locked)
    if banned: ov["banned_next_gw"] = list(banned)
    r = run_solver(make(vec, mn), state, boot, horizon=1, label="alt", overrides=ov); p = r.plans[0]
    return r, p
FORM = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]
def best_xi(ids, vec):
    """Best legal XI + doubled captain from a 15-man squad under a forecast vector (the XI is chosen by that engine, as a manager choosing after the fact would)."""
    by = {t: sorted([i for i in ids if pos[i] == t], key=lambda i: -vec[i]) for t in (1, 2, 3, 4)}
    best = (-1, None, None)
    for d, m, f in FORM:
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]
        if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f: continue
        v = sum(vec[i] for i in xi) + max(vec[i] for i in xi)
        if v > best[0]: best = (v, xi, (d, m, f))
    return best
def squad_row(label, ids, extra=None):
    row = {"label": label, "ids": [int(i) for i in ids], "names": [nm(i) for i in ids], "cost": round(cost(ids), 1), "slack": round(budget - cost(ids), 1)}
    for en, vec in ENG.items():
        v, xi, f = best_xi(ids, vec); row[f"xp_{en}"] = round(float(v), 2)
        if en == "control": row["xi_control"] = [nm(i) for i in xi]; row["formation"] = f; row["bench_xp_control"] = round(float(sum(vec[i] for i in ids if i not in xi)), 2); row["xi_mean_xmins"] = round(float(np.mean([mins[i] for i in xi])), 1); row["xi_min_xmins"] = round(float(min(mins[i] for i in xi)), 0); row["xi_ids"] = [int(i) for i in xi]
    if extra: row.update(extra)
    return row
A = [385, 332, 566, 60, 4, 366, 453, 426, 166, 346, 411, 497, 173, 613, 212]  # tonight's recommended squad (ids from the H2 control Free Hit plan)
D4H2 = [385, 566, 334, 60, 53, 366, 453, 426, 346, 166, 411, 57, 445, 539, 212]  # the frozen-D4 Free Hit squad (H2)
RET4 = [115, 68, 79, 109]  # De Cuyper, Tavernier, Evanilson, Verbruggen
rows = [squad_row("A: recommended (control-optimal, H2)", A), squad_row("D4-H2: frozen-D4 optimum (H2, prices as frozen)", D4H2), squad_row("CUR: current 15 as-is (no chip, no transfer)", cur)]
for k, ids in ((rows[0]["label"], A), (rows[1]["label"], D4H2)): print(k, "cost", round(cost(ids), 1), "of", budget, flush=True)
unrel = [i for i in idx if 8 < mins[i] < 70]  # 'unreliable minutes': expected to play some but not nailed; true bench fodder (xMins<=8) is allowed
print("reliability ban list size", len(unrel), flush=True)
JOBS = [("S-ctrl: optimum, control", ENG["control"], (), ()), ("S-D4: optimum, D4", ENG["D4"], (), ()), ("S-avg: optimum, avg(ctrl,D4)", ENG["avg(ctrl,D4)"], (), ()), ("S-cons3: optimum, cons3(ctrl,D4,ridge)", ENG["cons3(ctrl,D4,ridge)"], (), ()),
        ("S-struct: optimum, structural only", ENG["structural"], (), ()), ("S-ridge: optimum, ridge (form) only", ENG["ridge"], (), ()),
        ("R4-ctrl: retain De Cuyper+Tavernier+Evanilson+Verbruggen, control", ENG["control"], RET4, ()), ("R4-avg: same, avg(ctrl,D4)", ENG["avg(ctrl,D4)"], RET4, ()), ("R4-cons3: same, cons3", ENG["cons3(ctrl,D4,ridge)"], RET4, ()),
        ("BAL: balanced = cons3 with minutes-reliability filter (xMins 8-70 banned)", ENG["cons3(ctrl,D4,ridge)"], (), unrel)]
for lab, vec, lk, bn in JOBS:
    try:
        r, p = solve(vec, lk, bn); ids = list(p.lineup) + list(p.bench)
        rows.append(squad_row(lab, ids, {"solver_gap": r.diagnostics.get("bound_gap_points"), "solver_xp_lineup": float(p.xp_lineup)})); print(lab, "| cost", rows[-1]["cost"], "| xp ctrl", rows[-1]["xp_control"], "D4", rows[-1]["xp_D4"], flush=True)
    except Exception as e:
        print(lab, "FAILED", type(e).__name__, str(e)[:150], flush=True); rows.append({"label": lab, "error": str(e)[:200]})
# no chip: best normal GW14 move (myopic one-week horizon; hits allowed by the objective)
for lab, vec in (("N-ctrl: no chip, best normal GW14 move, control (1 week horizon)", ENG["control"]), ("N-D4: no chip, best normal GW14 move, D4 (1 week horizon)", ENG["D4"])):
    try:
        ov = {"objective": "regular", "secs": 60, "gap": 0.0001, "chip_limits": {c: 0 for c in CH}, "forced_chip_gws": {c: [] for c in CH}, "allowed_chip_gws": {c: [-1] for c in CH}, "booked_transfers": []}
        r = run_solver(make(vec), state, boot, horizon=1, label="n", overrides=ov); p = r.plans[0]; ids = list(p.lineup) + list(p.bench)
        rows.append(squad_row(lab, ids, {"transfers_in": [nm(i) for i in ids if i not in cur], "transfers_out": [nm(i) for i in cur if i not in ids], "hits": getattr(p, "hits", None)})); print(lab, "| in", rows[-1]["transfers_in"], "out", rows[-1]["transfers_out"], "| xp ctrl", rows[-1]["xp_control"], "D4", rows[-1]["xp_D4"], flush=True)
    except Exception as e: print(lab, "FAILED", type(e).__name__, str(e)[:150], flush=True)
json.dump({"budget": budget, "n_unreliable_banned": len(unrel), "engines": list(ENG), "squads": rows}, open("docs/v8/stage8/gw14_alt_squads.json", "w"), indent=1, default=float)
print("saved")
