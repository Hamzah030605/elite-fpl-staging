"""G: paired Monte Carlo of complete chip schedules. UNCALIBRATED (illustrative): gamma points, shared team-week shocks, absence from expected minutes.
Usage: mc.py  (strategies are defined in strategies.py -> dict name -> list of plan weeks)"""
import sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from common import *

TYPE_SD = {1: 2.0, 2: 3.0, 3: 3.3, 4: 3.6}
def simulate(strats, ts, model_mode="control", absence=1.0, ns=3000, seed=17, team_sd=0.30, verbose=True):
    """strats: {name: [week dict with gw, chip, hits, xi_ids, bench_ids]}; squads beyond a plan's last week are held. Returns {name: array (ns, len(ts))} of net points per week."""
    rng = np.random.default_rng(seed)
    squads = {}
    for n, w in strats.items():
        last = None; per = {}
        for k in w:
            ids = k["xi_ids"] + k["bench_ids"]
            if (k.get("chip") or "").upper() != "FH": last = ids
            per[k["gw"]] = (ids, (k.get("chip") or "").upper() == "BB", k["hits"])
        lastgw = max(per)
        for t in ts:
            if t not in per: per[t] = (last, False, 0)
        squads[n] = per
    allp = sorted({i for per in squads.values() for ids, _, _ in per.values() for i in ids})
    tm = {el[i]["team"] for i in allp}
    tw = {(a, t): np.exp(rng.normal(-team_sd ** 2 / 2, team_sd, ns)) for a in tm for t in ts}
    # which model is "the truth" in each simulation (same for every strategy: paired)
    if model_mode == "control": mdl = {t: np.array(["control"] * ns) for t in ts}
    else:
        pick = rng.random(ns)
        mdl = {}
        for t in ts:
            ms = models_for(17, t) if t <= 21 else models_for(17, t)
            if t > 21: ms = [m for m in ENG if t in cover[m]]
            mdl[t] = np.array(ms)[(pick * len(ms)).astype(int) % len(ms)]
    pts, play = {}, {}
    for i in allp:
        sd = TYPE_SD[el[i]["element_type"]]
        for t in ts:
            q = min(0.8, max(0.02, 1 - xm[(i, t)] / 85) * absence); ch = el[i]["chance_of_playing_next_round"]
            if t == 17 and ch is not None and ch < 100: q = max(q, 1 - ch / 100)
            mu = np.array([xv(m, i, t) for m in mdl[t]]) if model_mode != "control" else np.full(ns, xv("control", i, t))
            m_ = np.maximum(mu / (1 - q), 1e-6); kk = np.maximum(0.05, (m_ / sd) ** 2)
            pts[(i, t)] = rng.gamma(kk, m_ / kk) * tw[(el[i]["team"], t)]; play[(i, t)] = rng.random(ns) > q
    out = {n: np.zeros((ns, len(ts))) for n in strats}
    for n, per in squads.items():
        for j, t in enumerate(ts):
            ids, isbb, hits = per[t]
            _, xi, bench, p = xi_of(ids, "control", t)
            gkb = [i for i in bench if el[i]["element_type"] == 1]; outf = sorted([i for i in bench if el[i]["element_type"] != 1], key=lambda i: -p[i])
            order = sorted(xi, key=lambda i: -p[i]); cap, vice = order[0], order[1]
            for s in range(ns):
                if isbb: used = [i for i in ids if play[(i, t)][s]]
                else:
                    used = [i for i in xi if play[(i, t)][s]]
                    for i in [x for x in xi if not play[(x, t)][s]]:
                        if el[i]["element_type"] == 1:
                            if gkb and play[(gkb[0], t)][s]: used.append(gkb[0])
                        else:
                            for b in outf:
                                if b in used or not play[(b, t)][s]: continue
                                c = Counter(el[x]["element_type"] for x in used + [b] if el[x]["element_type"] != 1)
                                if c[2] >= 3 and c[3] >= 2 and c[4] >= 1: used.append(b); break
                cc = cap if play[(cap, t)][s] else (vice if play[(vice, t)][s] else None)
                out[n][s, j] = sum(pts[(i, t)][s] for i in used) + (pts[(cc, t)][s] if cc is not None else 0) - 4 * hits
    return out

def report(out, ts, ref, horizons, title):
    print(f"\n--- {title} ---")
    for hname, (a, b) in horizons.items():
        cols = [j for j, t in enumerate(ts) if a <= t <= b]
        tot = {n: o[:, cols].sum(axis=1) for n, o in out.items()}
        best = np.max(np.vstack(list(tot.values())), axis=0); r = tot[ref]
        print(f"  {hname}: strategy | mean | diff vs {ref}: mean, sd, P(better), p5, p95 | expected regret | p10 total | P(within 5 of best)")
        for n, t in sorted(tot.items(), key=lambda kv: -kv[1].mean()):
            d = t - r
            print(f"     {n:44s}{t.mean():8.2f} | {d.mean():+6.2f} {d.std():5.2f} {np.mean(d > 0):.2f} {np.percentile(d, 5):+6.1f} {np.percentile(d, 95):+6.1f} | {(best - t).mean():5.2f} | {np.percentile(t, 10):7.1f} | {np.mean(best - t <= 5):.2f}")
