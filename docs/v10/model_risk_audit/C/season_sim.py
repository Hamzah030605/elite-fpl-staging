"""Sequential season simulation (Section 9): identical start squad (exact optimum of 5-week forecast at GW8, budget 100), chronological, same information cutoffs.
Each week k=8..33: policy chooses the number of changes T via the exact MILP on 5-week forecasts F(k..k+4) (pool = whole universe; budget = squad value+bank at current prices:
selling price = current price (profit-halving rule ignored)); weekly points = XI chosen by F0 with captain (max F0) doubled, realised A0 (no autosubs/bench: XI-only accounting, same for all policies);
hits 4 points beyond free transfers; FT: +1 per week, cap 5; players absent from the universe at k are kept with F=A=0 (conservative) and can be sold. No chips.
Policies: hold | one_per_week (best single change every week) | threshold4 (one change only if predicted 5wk gain>=4) | engine_like (T in 0..4 maximising predicted 5wk net + 1.5 per banked FT) | min_change (smallest T within 90% of best predicted net)."""
import sys, pickle, time
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from clib import *
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/C")
D = pickle.load(open(SC / "D.pkl", "rb"))
K0, K1 = 8, 33
def F5(d): return d[[f"F{h}" for h in range(5)]].sum(axis=1)
def week_points(d, squad):
    F0 = d.F0; xi = xi_members(d, squad, F0)
    cap = max(xi, key=lambda i: F0[i])
    return d.A0[xi].sum() + d.A0[cap], F0[xi].sum() + F0[cap]
def run(s, policy):
    state = {}
    d = D[(s, K0)]
    sq, _ = solve_squad(d, F5(d))
    bank = 100.0 - d.loc[sq, "price"].sum(); ft = 1; meta = {i: d.loc[i, ["pos", "team", "price"]] for i in sq}
    rows = []
    for k in range(K0, K1 + 1):
        d = D[(s, k)].copy()
        miss = [i for i in sq if i not in d.index]
        if miss:
            add = pd.DataFrame({"pos": [meta[i]["pos"] for i in miss], "price": [meta[i]["price"] for i in miss], "own": 0.0, "xm": 0.0, **{f"F{h}": 0.0 for h in range(5)}, **{f"A{h}": 0.0 for h in range(5)}, "team": [meta[i]["team"] for i in miss]}, index=miss)
            d = pd.concat([d, add])
        for i in sq: meta[i] = d.loc[i, ["pos", "team", "price"]]
        value = d.loc[sq, "price"].sum(); B = value + bank
        sc = F5(d); xi0 = xi_members(d, sq, sc); base = sc.loc[xi0].sum()
        opts = {0: (sq, 0.0, 0)}
        for T in (1, 2, 3, 4):
            if policy in ("hold",): break
            if policy in ("one_per_week", "threshold4") and T > 1: break
            r = solve_squad(d, sc, start=sq, T=T, budget=B)
            if r is None: continue
            new, xi = r; nin = len(set(new) - set(sq))
            opts[T] = (new, sc.loc[xi].sum() - base, nin)
        def net(T):
            new, g, nin = opts[T]; hits = max(0, nin - ft); ft_left = min(5, max(ft - nin, 0) + 1)
            return g - 4 * hits + (1.5 * ft_left if policy in ("engine_like", "min_change") else 0.0)
        if policy == "hold": Tc = 0
        elif policy == "one_per_week": Tc = 1 if 1 in opts and opts[1][1] > 0 else 0
        elif policy == "threshold4": Tc = 1 if 1 in opts and opts[1][1] >= 4 else 0
        elif policy == "engine_like": Tc = max(opts, key=net)
        else:
            mx = max(net(T) for T in opts); base_net = net(0)
            Tc = 0 if mx - base_net <= 0 else min((T for T in opts if net(T) - base_net >= 0.9 * (mx - base_net)))
        new, g, nin = opts[Tc]
        hits = max(0, nin - ft)
        sold = set(sq) - set(new); bought = set(new) - set(sq)
        bank = B - d.loc[new, "price"].sum()
        ft = min(5, max(ft - nin, 0) + 1)
        sq = new
        for i in bought: meta[i] = d.loc[i, ["pos", "team", "price"]]
        pts, exp = week_points(d, sq)
        rows.append(dict(season=s, k=k, policy=policy, nin=nin, hits=hits, pts=pts, exp=exp, net=pts - 4 * hits, pred_gain=g))
    return rows
if __name__ == "__main__":
    t0 = time.time(); allr = []
    for pol in ("hold", "one_per_week", "threshold4", "engine_like", "min_change"):
        for s in ("2023-24", "2024-25", "2025-26"):
            allr += run(s, pol)
        print(pol, time.time() - t0, flush=True)
    R = pd.DataFrame(allr); R.to_csv("season_sim.csv", index=False)
    rng = np.random.default_rng(1)
    out = ["SEASON SIMULATION (identical start squad per season = exact optimum of 5-week forecast at GW8; GW8-33 = 26 weeks; XI-only accounting; no chips)", "policy        season    total net pts (after hits)  transfers  hits  mean exp/wk  mean real/wk"]
    for pol in ("hold", "one_per_week", "threshold4", "engine_like", "min_change"):
        for s in ("2023-24", "2024-25", "2025-26"):
            x = R[(R.policy == pol) & (R.season == s)]
            out.append(f"{pol:13s} {s}  {x.net.sum():8.1f}                  {x.nin.sum():4d}      {x.hits.sum():4d}   {x.exp.mean():6.2f}      {x.pts.mean():6.2f}")
    out.append("\nPAIRED weekly net-points differences vs hold (mean per week; 95% CI by bootstrap over (season,week) blocks; 78 weeks):")
    H = R[R.policy == "hold"].set_index(["season", "k"]).net
    for pol in ("one_per_week", "threshold4", "engine_like", "min_change"):
        x = R[R.policy == pol].set_index(["season", "k"]).net - H
        v = [x.iloc[rng.integers(0, len(x), len(x))].mean() for _ in range(3000)]
        per = {s: x.xs(s, level=0).mean() for s in ("2023-24", "2024-25", "2025-26")}
        out.append(f"  {pol:13s} {x.mean():+.2f} [{np.percentile(v,2.5):+.2f},{np.percentile(v,97.5):+.2f}] pts/week; by season " + ", ".join(f"{k_} {v_:+.2f}" for k_, v_ in per.items()))
    out.append("\nPAIRED engine_like vs one_per_week and vs threshold4:")
    for a, b in (("engine_like", "one_per_week"), ("engine_like", "threshold4"), ("min_change", "engine_like"), ("threshold4", "one_per_week")):
        x = R[R.policy == a].set_index(["season", "k"]).net - R[R.policy == b].set_index(["season", "k"]).net
        v = [x.iloc[rng.integers(0, len(x), len(x))].mean() for _ in range(3000)]
        out.append(f"  {a} - {b}: {x.mean():+.2f} [{np.percentile(v,2.5):+.2f},{np.percentile(v,97.5):+.2f}] pts/week; by season " + ", ".join(f"{s} {x.xs(s, level=0).mean():+.2f}" for s in ("2023-24", "2024-25", "2025-26")))
    out.append("\nPredicted vs realised weekly gain of the chosen plan (engine_like): mean predicted 5-week gain at decision " + f"{R[R.policy=='engine_like'].pred_gain.mean():+.2f}")
    Path("season_sim.txt").write_text("\n".join(out)); print("\n".join(out))
