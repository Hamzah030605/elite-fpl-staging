"""Automatic-substitution-aware expected GW14 points from SAVED forecasts only (no projection, no simulator): P(plays) is calibrated from expected minutes on the archive;
points when playing = forecast / P(plays) (capped for rarely-used players); independent appearances; FPL auto-sub rules (GK1<->GK2; outfield bench in priority order, formation >=3 DEF, >=2 MID, >=1 FWD); captain->vice if the captain does not play."""
import glob, itertools, json, os
import numpy as np, pandas as pd
T = os.path.expanduser("~/elite-fpl-ledger-gw14-tonight/")
pl = pd.read_parquet(T + "predeadline/GW14/last_good/production/players.parquet").set_index("id"); pos = pl["element_type"].to_dict(); nm = pl["web_name"].to_dict()
pr = pd.read_parquet(T + "predeadline/GW14/last_good/production/projections.parquet").set_index("player_id")
arch = pd.read_parquet(sorted(glob.glob(T + "candidates/GW14/*/forecasts.parquet"))[-1]); f0 = arch[arch.lead == 0].set_index("player_id")
ctrl = pr["14_Pts"].astype(float).fillna(0).clip(lower=0); mins = pr["14_xMins"].astype(float).fillna(0)
d4 = ctrl.copy(); c = pr.index.intersection(f0.index); d4.loc[c] = f0.loc[c, "ens_D4_stacked"].astype(float); mins4 = mins.copy(); mins4.loc[c] = f0.loc[c, "d_emin"].astype(float)
ENG = {"control": (ctrl, mins), "D4": (d4, mins4), "avg": ((ctrl + d4) / 2, (mins + mins4) / 2)}
# calibration: P(any minutes | expected minutes) by position class (GK vs outfield) on 3 seasons of lead-0 history
s = pd.read_parquet("data/processed/v2/stage2_frame.parquet", columns=["k", "t", "c_xmins", "actual_minutes", "element_type"]); s = s[(s.k == s.t) & (s.k >= 6) & s.c_xmins.notna() & s.actual_minutes.notna()].copy()
edges = [0, 2, 5, 10, 20, 30, 40, 50, 60, 70, 75, 80, 85, 200]; s["b"] = pd.cut(s.c_xmins, edges, include_lowest=True); s["gk"] = s.element_type == 1
CAL = {g: s[s.gk == g].groupby("b", observed=True).agg(x=("c_xmins", "mean"), p=("actual_minutes", lambda v: (v > 0).mean()), n=("c_xmins", "size")) for g in (True, False)}
for g, c_ in CAL.items(): print("GK" if g else "outfield", "P(plays | expected minutes):", {round(a, 0): round(b, 3) for a, b in zip(c_.x, c_.p)})
SENS = float(os.environ.get("DNP_SCALE", "1.0"))  # 1.0 = archive calibration; 0.5 = halve the chance of not playing
def pplay(m, gk):
    c_ = CAL[bool(gk)]; p = float(np.interp(m, c_.x.values, np.maximum.accumulate(c_.p.values))); return 1 - (1 - p) * SENS
FORM = [(d, m, f) for d in (3, 4, 5) for m in (2, 3, 4, 5) for f in (1, 2, 3) if d + m + f == 10]
rng = np.random.default_rng(14); U = {i: rng.random(6000) for i in pr.index}  # common random numbers across squads and engines
def prep(ids, eng):
    mu, mn = ENG[eng]; P = {i: pplay(mn[i], pos[i] == 1) for i in ids}; cond = {i: (min(mu[i] / max(P[i], 1e-6), 3.5) if P[i] < 0.3 else mu[i] / P[i]) for i in ids}; return P, cond
def evaluate(xi, bench, cap, vice, P, cond, N=6000):
    """xi: 11 ids (xi[0] GK); bench: [GK2, o1, o2, o3] in priority order. Returns (mean points with auto-subs, mean without, P(all XI play), mean # XI not playing)."""
    plays = {i: U[i][:N] < P[i] for i in set(xi) | set(bench)}
    tot = np.zeros(N); tot0 = np.zeros(N); allp = np.ones(N, bool); nbad = np.zeros(N)
    # vectorised over scenarios with python loops over the (small) player sets: the substitution logic below runs per scenario
    out = np.zeros(N)
    for n in range(N):
        cur = list(xi); pl_ = {i: plays[i][n] for i in plays}
        # GK
        if not pl_[cur[0]] and pl_[bench[0]]: cur[0] = bench[0]
        d = sum(1 for i in cur if pos[i] == 2); m = sum(1 for i in cur if pos[i] == 3); f = sum(1 for i in cur if pos[i] == 4)
        for b in bench[1:]:
            if not pl_[b]: continue
            for j in range(1, 11):
                i = cur[j]
                if pl_[i]: continue
                nd, nmid, nf = d - (pos[i] == 2) + (pos[b] == 2), m - (pos[i] == 3) + (pos[b] == 3), f - (pos[i] == 4) + (pos[b] == 4)
                if nd >= 3 and nmid >= 2 and nf >= 1: cur[j] = b; d, m, f = nd, nmid, nf; break
        v = sum(cond[i] for i in cur if pl_[i]); c_ = cap if pl_[cap] else (vice if pl_[vice] else None)
        if c_ is not None and c_ in cur: v += cond[c_]
        out[n] = v; tot0[n] = sum(cond[i] for i in xi if pl_[i]) + (cond[cap] if pl_[cap] else 0)
        allp[n] = all(pl_[i] for i in xi); nbad[n] = sum(1 for i in xi if not pl_[i])
    return out.mean(), tot0.mean(), allp.mean(), nbad.mean(), out
def best_setup(ids, eng):
    mu, mn = ENG[eng]; P, cond = prep(ids, eng); by = {t: sorted([i for i in ids if pos[i] == t], key=lambda i: -mu[i]) for t in (1, 2, 3, 4)}; cands = []
    for d, m, f in FORM:
        if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f: continue
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]; cands.append((sum(mu[i] for i in xi) + max(mu[i] for i in xi), xi))
    cands.sort(key=lambda t: -t[0]); best = None
    for _, xi in cands[:3]:
        rest = [i for i in ids if i not in xi]; gk2 = [i for i in rest if pos[i] == 1][0]; outf = [i for i in rest if pos[i] != 1]
        order = sorted(xi[1:], key=lambda i: -mu[i]); cap, vice = order[0], order[1]
        for perm in itertools.permutations(outf):
            r = evaluate(xi, [gk2] + list(perm), cap, vice, P, cond, N=1500)
            if best is None or r[0] > best[0]: best = (r[0], xi, [gk2] + list(perm), cap, vice)
    return best, P, cond
if __name__ == "__main__":
    J = json.load(open("docs/v8/stage8/gw14_alt_squads.json")); S = {x["label"].split(":")[0]: x for x in J["squads"] if "error" not in x}
    squads = {"A (original FH squad)": S["A"]["ids"], "G (combined avg model; retains Gibbs-White)": S["S-avg"]["ids"], "V (three-model consensus; retains Verbruggen)": S["S-cons3"]["ids"], "S-D4 (D4 optimum)": S["S-D4"]["ids"], "R4 (retain De Cuyper+Tavernier+Evanilson+Verbruggen)": S["R4-ctrl"]["ids"]}
    res = {}
    for eng in ENG:
        print(f"\n=== engine {eng}")
        for lab, ids in squads.items():
            best, P, cond = best_setup(ids, eng); r = evaluate(best[1], best[2], best[3], best[4], P, cond, N=6000)
            plain = ENG[eng][0]; det = sum(plain[i] for i in best[1]) + plain[best[3]]
            res.setdefault(lab, {})[eng] = {"autosub_xp": float(r[0]), "no_autosub_xp": float(r[1]), "autosub_gain": float(r[0] - r[1]), "deterministic_xp": float(det), "p_all_xi_play": float(r[2]), "exp_xi_not_playing": float(r[3]), "xi": [nm[i] for i in best[1]], "bench": [nm[i] for i in best[2]], "captain": nm[best[3]], "vice": nm[best[4]], "samples": r[4]}
            print(f"{lab:56s} auto-sub-aware {r[0]:6.2f} | without subs {r[1]:6.2f} | gain {r[0]-r[1]:+.2f} | deterministic {det:6.2f} | P(all 11 play) {r[2]:.2f} | E[XI not playing] {r[3]:.2f} | bench {[nm[i] for i in best[2]]} C {nm[best[3]]} VC {nm[best[4]]}", flush=True)
    base = "A (original FH squad)"; print("\nPaired differences vs A (auto-sub-aware; same random draws), mean [SE]:")
    for lab in squads:
        if lab == base: continue
        for eng in ENG:
            dlt = res[lab][eng]["samples"] - res[base][eng]["samples"]; res[lab][eng]["diff_vs_A"] = float(dlt.mean()); res[lab][eng]["diff_se"] = float(dlt.std() / np.sqrt(len(dlt)))
            print(f"  {lab[:58]:58s} {eng:8s} {dlt.mean():+.2f} [{dlt.std()/np.sqrt(len(dlt)):.2f}]  (per-GW SD of the difference {dlt.std():.1f})")
    json.dump({l: {e: {k: v for k, v in d.items() if k != "samples"} for e, d in r.items()} for l, r in res.items()}, open(f"docs/v8/stage8/gw14_autosub_squads_dnp{SENS}.json", "w"), indent=1)
