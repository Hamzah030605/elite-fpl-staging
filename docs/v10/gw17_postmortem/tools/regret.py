import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np, itertools
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import lil_matrix
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 60)
SD = pd.read_parquet(PM + "/out/struct_detail_gw17.parquet").set_index("player_id").xp_var
var = lambda i: float(SD.get(i, 4.0))
orig = list(squad)
def mk(ins, outs): return [i for i in orig if i not in [pid(n) for n in outs]] + [pid(n) for n in ins]
S9 = mk(["Trafford","Muharemović","Silva","Hume","O'Nien","Groß","B.Fernandes","N.Jackson"], ["Verbruggen","Hill","Gabriel","Diop","Thomas","Tavernier","Gibbs-White","Evanilson"])
def weights(sq, chip=None):
    """player -> multiplier under the pre-deadline control XI/captain (BB: all 15)"""
    xi, bench, c, v, _ = pre_xi(sq); w = {i: 1 for i in (xi + bench if chip == "bb" else xi)}; w[c] += 1; return w
def pair(label, sqA, sqB, chipA=None, chipB=None):
    wA, wB = weights(sqA, chipA), weights(sqB, chipB); ids = set(wA) | set(wB)
    fin = [i for i in ids if state(i) == "done"]; pend = [i for i in ids if state(i) != "done"]
    d = {i: wB.get(i, 0) - wA.get(i, 0) for i in ids}
    e = sum(d[i] * xp_c(i) for i in fin); r = sum(d[i] * raw_pts(i) for i in fin); sd = np.sqrt(sum(d[i] ** 2 * var(i) for i in fin))
    ep = sum(d[i] * xp_c(i) for i in pend)
    return dict(alt=label, exp_diff_fin=e, real_diff_fin=r, sd=sd, z=(r - e) / sd if sd else np.nan, pending_exp_diff=ep, pending=",".join(nm(i) for i in pend if d[i]), top=[(nm(i), d[i], int(raw_pts(i))) for i in sorted(fin, key=lambda i: -abs(d[i] * (raw_pts(i) - xp_c(i))))[:4] if d[i]])
D = pd.read_csv(PM + "/out/gw17_candidates_scored.csv"); P = D[D.proto == "control-XI"]
def squad_of(label):
    r = P[P.label == label].iloc[0]; ins = [pid(n) for n in r.ins.split(",")] if isinstance(r.ins, str) else []; outs = [pid(n) for n in r.outs.split(",")] if isinstance(r.outs, str) else []
    return [i for i in orig if i not in outs] + ins
rows = []
for lab in ["Original squad, no transfers", "G5 keep Gabriel", "H5 keep Hill", "W5 seven-transfer", "N5 no Fernandes", "S1 (engine mechanical)", "S13 Petrovic variant"]:
    rows.append(pair(lab, S9, squad_of(lab), "wc", None if lab.startswith("Original") else "wc"))
# BB now: best pre-deadline BB plan by xP and by engine's own recommended BB plan
bbs = P[P.chip == "bb"].sort_values("xp_pre", ascending=False)
for k in range(2):
    r = bbs.iloc[k]; sq = [i for i in orig if i not in [pid(n) for n in str(r.outs).split(",")] if str(r.outs) != "nan"] + ([pid(n) for n in r.ins.split(",")] if isinstance(r.ins, str) else [])
    rows.append(pair("BB-now: " + r.label, S9, sq, "wc", "bb"))
nc = P[(P.chip == "-") & (P.kind != "named")].sort_values("xp_pre", ascending=False)
for k in range(3):
    r = nc.iloc[k]; sq = [i for i in orig if i not in [pid(n) for n in str(r.outs).split(",")] if str(r.outs) != "nan"] + ([pid(n) for n in r.ins.split(",")] if isinstance(r.ins, str) else [])
    rows.append(pair("no-chip: " + r.label, S9, sq, "wc", None))
R = pd.DataFrame(rows); print("PAIRED COMPARISON vs SUBMITTED S9 (+ = alternative better). Finished fixtures only; pending players listed separately")
print(R[["alt", "exp_diff_fin", "real_diff_fin", "sd", "z", "pending_exp_diff", "pending"]].round(2).to_string(index=False)); R.to_csv(PM + "/out/paired_vs_s9.csv", index=False)
print("\nwhere the gap vs the unchanged squad came from (player, multiplier diff = alt - S9, GW17 points):")
print(R.iloc[0].top)
# ------------- HYPOTHETICAL hindsight-optimal Wildcard squad (provisional projected points) --- ILP
ids = [i for i in el if (i, 17) in xm and state(i) != "none"]; n = len(ids); idx = {i: k for k, i in enumerate(ids)}
val = np.array([proj_pts(i) for i in ids]); cost = np.array([el[i]["now_cost"] for i in ids]); et = np.array([el[i]["element_type"] for i in ids]); tm = np.array([el[i]["team"] for i in ids])
budget = BANK + sum(sell[i] for i in orig)
def solve(allowed=None, label=""):
    nv = 3 * n; c = -np.concatenate([np.zeros(n), val, val]); A = []; lo = []; hi = []
    def add(row, l, h): A.append(row); lo.append(l); hi.append(h)
    M_ = lil_matrix((0, nv)); rows_ = []
    def r(): return np.zeros(nv)
    row = r(); row[:n] = cost; add(row, 0, budget)
    for k, q in ((1, 2), (2, 5), (3, 5), (4, 3)):
        row = r(); row[:n][et == k] = 1; add(row, q, q)
        row = r(); row[n:2 * n][et == k] = 1; lo_, hi_ = {1: (1, 1), 2: (3, 5), 3: (2, 5), 4: (1, 3)}[k]; add(row, lo_, hi_)
    row = r(); row[n:2 * n] = 1; add(row, 11, 11); row = r(); row[2 * n:] = 1; add(row, 1, 1)
    for t in set(tm):
        row = r(); row[:n][tm == t] = 1; add(row, 0, 3)
    for k in range(n):
        row = r(); row[n + k] = 1; row[k] = -1; add(row, -1, 0); row = r(); row[2 * n + k] = 1; row[n + k] = -1; add(row, -1, 0)
    if allowed is not None:  # restrict to squads within `allowed` number of changes from original
        row = r(); 
        for i in orig: row[idx[i]] = 1
        add(row, 15 - allowed, 15)
    res = milp(c, constraints=LinearConstraint(np.array(A), lo, hi), integrality=np.ones(nv), bounds=Bounds(0, 1))
    x = res.x[:n] > .5; sq = [ids[k] for k in range(n) if x[k]]; return -res.fun, sq
v, sq = solve(); xi = [i for i in sq if True]; print(f"\nHYPOTHETICAL hindsight-optimal Wildcard squad (perfect information, includes pending-at-forecast): {v:.1f}  [{', '.join(nm(i) for i in sq)}]")
for k in (1, 2):
    v, sq = solve(allowed=k); print(f"HYPOTHETICAL hindsight-optimal {k}-transfer squad: {v:.1f} ins {[nm(i) for i in sq if i not in orig]} outs {[nm(i) for i in orig if i not in sq]}")
print(f"hindsight-optimal XI/captain of the unchanged squad: {hindsight_best(orig, val=proj_pts)[0]:.1f}")
