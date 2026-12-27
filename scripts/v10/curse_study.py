#!/usr/bin/env python3
"""Part D: the optimiser's curse. (1) What the GW17 -4.57 was. (2) How reliable are forecast gains from optimiser-style selections, by rank and by number of changes, on three seasons of walk-forward forecasts.
(3) Does repeated searching amplify noise? (4) Out-of-sample comparison of the existing policy with a curse-adjusted challenger (ratio estimated leave-one-season-out, as pre-registered). Nothing here uses GW17.

Setup: at each decision gameweek k (8..33) and for random plausible squads, candidate swaps are same-position, budget-neutral (+0.5 bank) replacements ranked by 5-week forecast gain (ensemble forecasts of the weeks k..k+4, all known at the
deadline of k); realised gain = actual points of the weeks k..k+4. Hits cost 4 beyond the one free transfer. Intervals are bootstrap over (season, gameweek), the real unit of independence.
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path.home() / "elite-fpl-staging-2/data"
SEASONS = ["2023-24", "2024-25", "2025-26"]
rng = np.random.default_rng(17)
MAXJ, NSQ = 8, 40


def load():
    f = pd.read_parquet(ROOT / "processed/backtest/forecasts_all.parquet")
    f["fc"] = f.ensemble.fillna(f.structural).fillna(0.0)
    rows = []
    for s in SEASONS:
        g = pd.read_csv(ROOT / f"raw/vaastav/{s}/merged_gw.csv", encoding="utf-8", on_bad_lines="skip", low_memory=False)
        g["GW"] = g["GW"].astype(int)
        a = g.groupby(["element", "GW"]).agg(pts=("total_points", "sum")).reset_index().rename(columns={"element": "player_id", "GW": "t"})
        a["season"] = s
        rows.append(a)
    return f, pd.concat(rows)


def decisions(f, O):
    """Per (season, k): player table with 5-week forecast, 5-week actual, price, position, team proxy."""
    out = {}
    for s in SEASONS:
        fs = f[f.season == s]
        pts = O[O.season == s].set_index(["player_id", "t"]).pts
        for k in range(8, 34):
            w = fs[(fs.k == k) & (fs.lead <= 4)]
            if w.lead.nunique() < 5:
                continue
            base = fs[(fs.k == k) & (fs.lead == 0)].drop_duplicates("player_id").set_index("player_id")
            fc5 = w.groupby("player_id").fc.sum()
            act5 = pd.Series({p: sum(pts.get((p, t), 0.0) for t in range(k, k + 5)) for p in base.index})
            d = pd.DataFrame({"fc5": fc5.reindex(base.index), "act5": act5, "price": base.price, "pos": base.element_type, "xm": base.c_xmins}).dropna()
            out[(s, k)] = d[d.xm >= 30]
    return out


def squads_and_swaps(d):
    res = []
    pool = {k: d[d.pos == k].sort_values("fc5", ascending=False) for k in (1, 2, 3, 4)}
    cand = {k: v.iloc[: max(8, int(len(v) * 0.6))] for k, v in pool.items()}
    for _ in range(NSQ):
        for _try in range(100):
            ids = [*rng.choice(cand[1].index, 2, replace=False), *rng.choice(cand[2].index, 5, replace=False), *rng.choice(cand[3].index, 5, replace=False), *rng.choice(cand[4].index, 3, replace=False)]
            if d.loc[ids, "price"].sum() <= 100.0:
                break
        else:
            continue
        sq = d.loc[ids].sort_values("fc5", ascending=False)
        xi = sq.iloc[:11]  # approximates the XI: the eleven highest 5-week forecasts
        swaps = []
        for o, ro in xi.iterrows():
            c = pool[int(ro.pos)]
            c = c[(~c.index.isin(ids)) & (c.price <= ro.price + 0.5)]
            if len(c):
                i = c.index[0]
                swaps.append((float(c.loc[i, "fc5"] - ro.fc5), float(c.loc[i, "act5"] - ro.act5), o, i))
        swaps.sort(key=lambda x: -x[0])
        used_o, used_i, chosen = set(), set(), []
        for g_, r_, o, i in swaps:
            if o in used_o or i in used_i or g_ <= 0:
                continue
            chosen.append((g_, r_)); used_o.add(o); used_i.add(i)
            if len(chosen) == MAXJ:
                break
        if chosen:
            res.append((np.array([c[0] for c in chosen] + [0.0] * (MAXJ - len(chosen))), np.array([c[1] for c in chosen] + [0.0] * (MAXJ - len(chosen))), swaps))
    return res


def main():
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    log = []
    P = lambda *s: (print(*s, flush=True), log.append(" ".join(str(x) for x in s)))  # noqa: E731
    f, O = load()
    D = decisions(f, O)
    P(f"decision gameweeks: {len(D)} (3 seasons x GW8-33); {NSQ} random plausible squads each")
    G, R, KEY = [], [], []
    ALLSW = {}
    for key, d in D.items():
        for g, r, sw in squads_and_swaps(d):
            G.append(g); R.append(r); KEY.append(key)
        ALLSW[key] = None
    G, R, KEY = np.array(G), np.array(R), pd.Series([f"{a}|{b}" for a, b in KEY]); season = pd.Series([k.split("|")[0] for k in KEY])
    P(f"squad-decisions: {len(G)}; mean forecast gain of the best swap {G[:, 0].mean():.2f}, realised {R[:, 0].mean():.2f}")
    cl = KEY.values
    def boot(fn, B=400):
        ks = np.unique(cl); vals = []
        for _ in range(B):
            pick = rng.choice(ks, len(ks)); idx = np.concatenate([np.where(cl == k)[0] for k in pick]); vals.append(fn(idx))
        return np.percentile(vals, [2.5, 97.5])
    P("\n(2) RELIABILITY OF FORECAST GAIN BY RANK OF THE SWAP (realised / forecast, ratio of sums) and CUMULATIVE BY NUMBER OF CHANGES")
    for m in range(MAXJ):
        ci = boot(lambda ix: R[ix, m].sum() / G[ix, m].sum())
        cum = lambda ix, m=m: R[ix, : m + 1].sum() / G[ix, : m + 1].sum()
        cci = boot(cum)
        P(f"  swap #{m + 1}: forecast {G[:, m].mean():.2f}, realised {R[:, m].mean():.2f}, ratio {R[:, m].sum() / G[:, m].sum():.2f} [{ci[0]:.2f}, {ci[1]:.2f}]  | first {m + 1} changes together: ratio {cum(np.arange(len(G))):.2f} [{cci[0]:.2f}, {cci[1]:.2f}]")
    P("\n(1b) the engine's pre-registered ratio, estimated leave-one-season-out from the same swaps (top two swaps):")
    r_loso = {}
    for s in SEASONS:
        m_ = (season != s).values
        r_loso[s] = float(np.clip(R[m_, :2].sum() / G[m_, :2].sum(), 0, 1))
        w = (season == s).values
        P(f"  left out {s}: r = {r_loso[s]:.3f}; in {s} itself the top-two ratio is {R[w, :2].sum() / G[w, :2].sum():.3f}")
    # (3) search amplification
    P("\n(3) DOES REPEATED SEARCHING AMPLIFY NOISE? choose the best of N random 2-swap plans by forecast; compare its realised advantage over the average plan with its forecast advantage")
    amp = {}
    for N in (1, 2, 5, 20, 100):
        fa, ra = [], []
        for key, d in list(D.items())[::2]:
            for g, r, sw in squads_and_swaps(d)[:8]:
                if len(sw) < 6:
                    continue
                plans = [(sw[a][0] + sw[b][0], sw[a][1] + sw[b][1]) for a in range(len(sw)) for b in range(a + 1, len(sw)) if sw[a][2] != sw[b][2] and sw[a][3] != sw[b][3]]
                if len(plans) < 5:
                    continue
                arr = np.array(plans); mean_f, mean_r = arr[:, 0].mean(), arr[:, 1].mean()
                idx = rng.choice(len(arr), min(N, len(arr)), replace=False); best = arr[idx][np.argmax(arr[idx, 0])]
                fa.append(best[0] - mean_f); ra.append(best[1] - mean_r)
        fa, ra = np.array(fa), np.array(ra); amp[N] = (fa.mean(), ra.mean(), ra.sum() / fa.sum() if fa.sum() > 0 else float("nan"))
        P(f"  N={N:3d} plans searched: selected plan's forecast advantage over the average plan {fa.mean():+.2f}, realised {ra.mean():+.2f}, realisation ratio {amp[N][2]:.2f} (n={len(fa)})")
    # (4) policy comparison, out of sample
    P("\n(4) POLICY COMPARISON, realised 5-week net points (1 free transfer, 4-point hits): incumbent (forecast gain taken at face value) vs curse-adjusted challenger (gain x r, r left-one-season-out) vs always roll vs always two changes")
    jj = np.arange(MAXJ + 1)
    def net(j, g, r):  # realised net of choosing j swaps
        return (r[:j].sum() if j else 0.0) - 4 * max(0, j - 1)
    res = {"incumbent": [], "challenger": [], "roll": [], "two changes": [], "oracle (hindsight)": []}
    for idx in range(len(G)):
        s = season.iloc[idx]; r_ = r_loso[s]
        inc = max(jj, key=lambda j: (G[idx, :j].sum() if j else 0.0) - 4 * max(0, j - 1))
        ch = max(jj, key=lambda j: r_ * (G[idx, :j].sum() if j else 0.0) - 4 * max(0, j - 1))
        res["incumbent"].append(net(inc, G[idx], R[idx])); res["challenger"].append(net(ch, G[idx], R[idx])); res["roll"].append(0.0); res["two changes"].append(net(2, G[idx], R[idx]))
        res["oracle (hindsight)"].append(max(net(j, G[idx], R[idx]) for j in jj))
        res.setdefault("_j_inc", []).append(inc); res.setdefault("_j_ch", []).append(ch)
    Rs = {k: np.array(v) for k, v in res.items()}
    P(f"  mean transfers chosen: incumbent {Rs['_j_inc'].mean():.2f}, challenger {Rs['_j_ch'].mean():.2f}")
    for k in ("incumbent", "challenger", "roll", "two changes", "oracle (hindsight)"):
        P(f"  {k:20s} mean realised net points {Rs[k].mean():+.3f}")
    d = Rs["challenger"] - Rs["incumbent"]
    ci = boot(lambda ix: d[ix].mean())
    bys = {s: d[(season == s).values].mean() for s in SEASONS}
    P(f"  challenger - incumbent: {d.mean():+.3f} [{ci[0]:+.3f}, {ci[1]:+.3f}] (95%, over season-gameweeks); by season {({k: round(v, 3) for k, v in bys.items()})}; differs in {(Rs['_j_inc'] != Rs['_j_ch']).mean():.1%} of decisions; where it differs: {d[Rs['_j_inc'] != Rs['_j_ch']].mean():+.3f}")
    d2 = Rs["incumbent"] - Rs["roll"]; ci2 = boot(lambda ix: d2[ix].mean()); P(f"  incumbent - roll: {d2.mean():+.3f} [{ci2[0]:+.3f}, {ci2[1]:+.3f}]")
    (out / "curse_study.txt").write_text("\n".join(log))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
