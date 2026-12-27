import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import pandas as pd, numpy as np
M = pd.read_parquet(PM + "/out/wf_struct_gw3_16.parquet"); M = M[(M.xmins >= 30) & (M.event >= 6)]
rng = np.random.default_rng(11)
D = pd.read_parquet(PM + "/out/struct_detail_gw17.parquet").set_index("player_id")
def sims(sq, N=20000):
    xi, bench, c, v, _ = pre_xi(sq)  # control-protocol XI/captain chosen pre-deadline
    ps = {}
    for i in sq:
        d = M[(M.element_type == el[i]["element_type"]) & ((M.xp - D.loc[i].xp).abs() < 0.35)].pts.to_numpy(); ps[i] = rng.choice(d, N)
    realised = sum(ps[i] for i in xi) + ps[c]            # chosen XI, no autosub credit (pure)
    forms = [(d_, m_, f_) for d_ in (3, 4, 5) for m_ in (2, 3, 4, 5) for f_ in (1, 2, 3) if d_ + m_ + f_ == 10]
    best = np.zeros(N)
    for k in range(N):
        by = {t: sorted((ps[i][k] for i in sq if el[i]["element_type"] == t), reverse=True) for t in (1, 2, 3, 4)}
        bb = 0
        for d_, m_, f_ in forms:
            if len(by[2]) < d_ or len(by[3]) < m_ or len(by[4]) < f_: continue
            bb = max(bb, by[1][0] + sum(by[2][:d_]) + sum(by[3][:m_]) + sum(by[4][:f_]))
        best[k] = bb + max(max(v_[:1]) for v_ in by.values())
    return realised, best, best - realised
names = ["Trafford","Kinsky","Silva","De Cuyper","Muharemović","Hume","O'Nien","B.Fernandes","Barnes","Wirtz","Groß","Gomez","Haaland","Calvert-Lewin","N.Jackson"]
S9 = [pid(n) for n in names]
for lab, sq in (("S9 (submitted)", S9), ("unchanged squad", list(squad))):
    r, b, g = sims(sq, 6000)
    obs = hindsight_best(sq, val=proj_pts)[0] - score(*pre_xi(sq)[:4], None, 0, val=proj_pts)[0]
    print(f"{lab}: simulated hindsight regret (best XI+captain in hindsight minus pre-deadline XI): mean {g.mean():.1f}, sd {g.std():.1f}, 5-95% [{np.percentile(g,5):.1f}, {np.percentile(g,95):.1f}]; observed (pending at forecast) {obs:.1f}  -> P(sim >= obs) = {(g >= obs).mean():.3f}")
