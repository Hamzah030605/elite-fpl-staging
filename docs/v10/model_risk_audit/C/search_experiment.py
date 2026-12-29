"""Section 3 / 9 experiment: realised vs predicted gain of transfer decisions as a function of candidate-pool size N,
number of changes T and selection score (raw forecast / LOSO-calibrated shrinkage / mean-variance), exact HiGHS MILP.
Strict chronology: forecasts of week k only; calibration/variance models for season s are fitted on the OTHER two seasons
(leave-one-season-out, never on the evaluated season). Start squads: R = random plausible 15 (price-weighted, 98-100m,
<=3 per club), L = 'lagged-optimal' (MILP optimum of the 5-week forecast at k-4, held to k). Budget = squad value + bank at k
(selling price = current price: an approximation, price-change asymmetry ignored).
Usage: search_experiment.py OUTDIR"""
from __future__ import annotations
import sys, pickle, time
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).parent))
from clib import *

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/C")
D = pickle.load(open(SC / "D.pkl", "rb"))
HS = {1: ["F0"], 3: ["F0", "F1", "F2"], 5: ["F0", "F1", "F2", "F3", "F4"]}
AS = {1: ["A0"], 3: ["A0", "A1", "A2"], 5: ["A0", "A1", "A2", "A3", "A4"]}
TGRID = [1, 2, 3, 4, 5, 15]
POOLK = {"N16": 4, "N40": 10, "N100": 25, "Nall": None}


def Fh(d, H): return d[HS[H]].sum(axis=1)
def Ah(d, H): return d[AS[H]].sum(axis=1)


_CAL = {}
def calib_models(excl_season):
    if excl_season in _CAL: return _CAL[excl_season]
    _CAL[excl_season] = _calib(excl_season)
    return _CAL[excl_season]


def _calib(excl_season):
    """LOSO: per (pos,H): OLS A_H ~ F_H and quadratic variance of the residual."""
    m = {}
    for H in (1, 3, 5):
        rows = []
        for (s, k), d in D.items():
            if s == excl_season: continue
            if k + H - 1 > 38 or k + 4 > 38: continue
            rows.append(pd.DataFrame({"pos": d.pos, "F": Fh(d, H), "A": Ah(d, H)}))
        r = pd.concat(rows)
        for p in (1, 2, 3, 4):
            q = r[r.pos == p]
            b, a = np.polyfit(q.F, q.A, 1)
            res2 = (q.A - (a + b * q.F)) ** 2
            c2, c1, c0 = np.polyfit(q.F, res2, 2)
            m[(p, H)] = (a, b, (c2, c1, c0))
    return m


def start_R(d, rng):
    pr = (d.price / 5.0) ** 2 * (d.xm > 40)
    for _ in range(3000):
        ids = []
        for p in (1, 2, 3, 4):
            g = d[(d.pos == p) & (d.xm > 40)] if p != 1 else d[d.pos == 1]
            w = ((g.price / 5.0) ** 2).values; w = w / w.sum()
            ids += list(rng.choice(g.index, QUOTA[p], replace=False, p=w))
        v = d.loc[ids, "price"].sum()
        if 98.0 <= v <= 100.0 and d.loc[ids].groupby("team").size().max() <= 3:
            return ids, 100.0
    return None, None


def start_L(s, k):
    d0, d = D.get((s, k - 4)), D[(s, k)]
    if d0 is None: return None, None
    sc = Fh(d0, 5)
    r = solve_squad(d0, sc, pool=set(d0.index) & set(d.index))
    if r is None: return None, None
    ids = r[0]
    if any(i not in d.index for i in ids): return None, None
    return ids, 100.0 - d0.loc[ids, "price"].sum() + d.loc[ids, "price"].sum()


def pool_for(d, H, ksz):
    if ksz is None: return None
    S = Fh(d, H); P = set()
    for p in (1, 2, 3, 4):
        P |= set(S[d.pos == p].sort_values(ascending=False).index[:ksz])
    return P


def run_decision(args):
    s, k, typ, idx, seed = args
    rng = np.random.default_rng(seed)
    d = D[(s, k)]
    if typ == "R": start, B = start_R(d, rng)
    else: start, B = start_L(s, k)
    if start is None: return []
    cal = calib_models(s)
    recs = []
    def score_for(variant, H):
        F = Fh(d, H)
        if variant == "raw": return F
        out = F.copy()
        for p in (1, 2, 3, 4):
            m = d.pos == p
            a, b, (c2, c1, c0) = cal[(p, H)]
            if variant == "shrink": out[m] = a + b * F[m]
            else:
                g = float(variant.split("mv")[1])
                var = np.clip(c2 * F[m] ** 2 + c1 * F[m] + c0, 1.0, None)
                out[m] = F[m] - g * var
        return out
    def evaluate(squad_xi, H):
        F, A = Fh(d, H), Ah(d, H)
        return F.loc[squad_xi].sum(), A.loc[squad_xi].sum()
    configs = []
    for pk in POOLK: configs.append(("raw", 5, pk))
    configs += [("raw", 3, "Nall"), ("raw", 1, "Nall"), ("shrink", 5, "Nall"), ("mv0.01", 5, "Nall"), ("mv0.03", 5, "Nall")]
    for variant, H, pk in configs:
        sc = score_for(variant, H)
        P = pool_for(d, H, POOLK[pk])
        xi0 = xi_members(d, start, sc)
        bp, br = evaluate(xi0, H)
        recs.append(dict(season=s, k=k, typ=typ, idx=idx, variant=variant, H=H, pool=pk, T=0, nin=0, base_pred=bp, base_real=br, pred=bp, real=br, sel=sc.loc[xi0].sum(), t_solve=0.0))
        for T in TGRID:
            t0 = time.time()
            r = solve_squad(d, sc, start=start, T=T, budget=B, pool=P)
            if r is None: continue
            sq, xi = r
            pr, re_ = evaluate(xi, H)
            recs.append(dict(season=s, k=k, typ=typ, idx=idx, variant=variant, H=H, pool=pk, T=T, nin=len(set(sq) - set(start)), base_pred=bp, base_real=br, pred=pr, real=re_, sel=sc.loc[xi].sum(), t_solve=time.time() - t0,
                             sold_n_hit=0))
    return recs


if __name__ == "__main__":
    t0 = time.time()
    jobs = []
    for (s, k) in sorted(D):
        if k < 12 or k > 34: continue
        for i in range(1): jobs.append((s, k, "R", i, (int(s[:4]) * 1000 + k * 10 + i)))
        jobs.append((s, k, "L", 0, 0))
    print(len(jobs), "decisions", flush=True)
    res = []
    with Pool(1) as pool:
        for n, r in enumerate(pool.imap_unordered(run_decision, jobs, chunksize=2)):
            res += r
            if n % 20 == 0:
                print(n, time.time() - t0, flush=True)
                pd.DataFrame(res).to_parquet(SC / "search_results_partial.parquet")
    df = pd.DataFrame(res)
    df.to_parquet(SC / "search_results.parquet")
    print("done", len(df), time.time() - t0)
