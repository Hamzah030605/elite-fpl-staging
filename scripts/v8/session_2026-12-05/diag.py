import json, glob
import numpy as np
from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import fetch_snapshot
from elitefpl.experiments import xi_opt
from elitefpl.models.learned import apply_ensemble
from elitefpl.models.simulate_events import simulate_fixture
from elitefpl.models.xp import project
client = FPLClient(); snap = fetch_snapshot(client, force=True)
proj = apply_ensemble(project(snap, horizon=3), snap)
el = {e["id"]: e for e in snap.bootstrap["elements"]}; nm = lambda i: el[i]["web_name"]; k = int(snap.next_event["id"])
w = json.load(open(sorted(glob.glob("docs/v7/stage7/h2_2*_final.json"))[-1]))["actions"]["fh"]["best"]["weeks"][0]
ids = w["xi_ids"] + w["bench_ids"]
det = proj.detail[proj.detail["event"] == k]
rng = np.random.default_rng(5); N = 3000; scen = {}
for fx, g in det.groupby("fixture"):
    if not set(g["player_id"]) & set(ids): continue
    for pid, (pts, mins, gl, a) in simulate_fixture(g, snap.scoring, N, rng).items(): scen[pid] = (pts, mins)
print("player, ensemble xp, simulated mean points, share with minutes>0, mean minutes")
for i in ids: print(f"  {nm(i):14s} xp {float(proj.players.at[i, f'{k}_Pts']):5.2f}  sim {scen[i][0].mean():5.2f}  played {np.mean(scen[i][1] > 0):.2f}  mins {scen[i][1].mean():5.1f}")
et = np.array([el[i]["element_type"] for i in ids]); Y = np.stack([scen[i][0] for i in ids], 1); P = np.stack([scen[i][1] > 0 for i in ids], 1); xp = np.array([float(proj.players.at[i, f"{k}_Pts"]) for i in ids])
sol = xi_opt.realised(Y, P, et, tuple(range(11)), tuple(range(11, 15)), ids.index(w["captain_id"]), ids.index(w["vice_id"])).mean()
print("solver XI, captain Haaland:", round(float(sol), 2))
xi, bench, cap, vice, val = xi_opt.optimise(Y, P, et, xp)
print("optimiser:", round(float(val), 2), [nm(ids[j]) for j in xi], [nm(ids[j]) for j in bench], nm(ids[cap]), nm(ids[vice]))
# does the optimiser's result equal its own re-evaluation?
print("re-evaluated:", round(float(xi_opt.realised(Y, P, et, xi, bench, cap, vice).mean()), 2))
