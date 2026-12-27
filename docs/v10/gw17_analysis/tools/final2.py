"""T4 rotation/minutes, T5 Fernandes cuts, T6 suspension, T7 minimax regret, over the squads of final_squads.py"""
import sys, itertools
ARGS = sys.argv[1:]
import final_squads as FS
from common import *
import pw
from elitefpl.decision.evalx import week_value
SQ = FS.SQ; es = FS.es; F = FS.F; M3 = FS.M3
def main():
    jobs = []
    for n, d in SQ.items(): jobs += FS.jobs_for(d["ids"])
    cache = pw.run(jobs, workers=3)
    V = lambda ids, chip, e, s, t, sh=0, c=0.0: pw.val(cache, ids, chip, e, s, t, sh, c)
    sub = lambda ids, models, ts, **k: FS.sub.__wrapped__(ids, models, ts, **k) if hasattr(FS.sub, "__wrapped__") else None
    def S_(ids, models, ts, scales=(1.0, 0.5), cut=0.0, shift=0):
        out = []
        for m in models:
            ss = scales if m not in ("d5", "a1") else (1.0,)
            out.append(np.mean([sum(V(ids, "bb" if t == 19 else None, m, s, t, shift, cut) for t in ts) for s in ss]))
        return float(np.mean(out))
    # ---- T4 minutes and rotation
    print("=" * 140, "\nT4. EXPECTED MINUTES AND ROTATION EXPOSURE (GW17 XI by control; rotation stress = every expected minute -10; absences x2 = no-play risk doubled; substitution-aware control, GW17-21, BB19)")
    print(f"{'squad':46s}{'XI mean xmins':>14s}{'XI <75':>8s}{'xP at risk':>11s}{'bench xmins':>12s}{'sub17-21':>9s}{'stress-10':>10s}{'abs x2':>8s}")
    T4 = {}
    for n, d in SQ.items():
        ids = list(d["ids"]); _, xi, bench, p = xi_of(ids, "control", 17)
        xmin = {i: xm[(i, 17)] for i in ids}; risk = sum(p[i] * max(0, 85 - xmin[i]) / 85 for i in xi)
        base = S_(ids, ["control"], list(R(17, 21)), scales=(1.0,)); st = S_(ids, ["control"], list(R(17, 21)), scales=(1.0,), shift=-10)
        a2 = S_(ids, ["control"], list(R(17, 21)), scales=(2.0,))
        T4[n] = (base, st - base, a2 - base)
        print(f"{n:46s}{np.mean([xmin[i] for i in xi]):14.1f}{sum(xmin[i] < 75 for i in xi):8d}{risk:11.2f}{np.mean([xmin[i] for i in bench]):12.1f}{base:9.2f}{st - base:+10.2f}{a2 - base:+8.2f}")
    # ---- T5 Fernandes cuts
    cuts = (0.0, 0.025, 0.05, 0.10, 0.15, 0.20)
    print("\n" + "=" * 140, "\nT5. FERNANDES FORECAST CUT (all weeks): substitution-aware control, GW17-26, squad held, BB19; and pure static control 17-26. Regret = best squad in that scenario minus this squad.")
    tab = {}
    for n, d in SQ.items():
        ids = list(d["ids"]); tab[n] = [S_(ids, ["control"], list(R(17, 26)), scales=(1.0,), cut=c if F in ids else 0.0) for c in cuts]
    print(f"{'squad':46s}" + "".join(f"{('cut ' + str(int(c * 1000) / 10) + '%'):>10s}" for c in cuts) + "   | max regret across cuts | mean regret")
    best = [max(tab[n][j] for n in tab) for j in range(len(cuts))]
    for n in tab:
        reg = [best[j] - tab[n][j] for j in range(len(cuts))]
        print(f"{n:46s}" + "".join(f"{v:10.2f}" for v in tab[n]) + f"   | {max(reg):6.2f}               | {np.mean(reg):6.2f}")
    print("   (squads without Fernandes are unaffected by definition; a squad that holds him loses value 1:1 with his share of the squad's points)")
    # ---- T6 suspension
    print("\n" + "=" * 140, "\nT6. SUSPENSION RISK. Rule (secondary sources: Fantasy Football Hub; Fantasy Football Scout GW17 page; Vavel): five yellow cards within a club's first 19 league matches = one-match ban; the FA table that fixes the exact boundary is an image I could not read, so both a 3-match window (matches 17,18,19; ban GW18,19,20) and a 2-match window (17,18; ban GW18,19) are shown. Delap's own record is consistent: 5th yellow in GW13, 0 minutes in GW14.")
    import prof as PF
    def yrate(i):
        h = [x for x in PF.summ(i).get("history", []) if x["minutes"] > 0]; apps = len(h); y = sum(x["yellow_cards"] for x in h)
        return y, apps, (y / apps if apps else 0.0), (y + 12 * 0.13) / (apps + 12)
    def ban_dist(y, p, nmatch):
        """P(banned in GW18+k) for k=0..nmatch-1 for a player on y yellows needing 5-y more; each match independent with card probability p"""
        need = 5 - y; out = [0.0] * nmatch
        if need <= 0: return out
        for seq in itertools.product((0, 1), repeat=nmatch):
            pr = np.prod([p if s else 1 - p for s in seq]); c = 0
            for m, s in enumerate(seq):
                c += s
                if c == need: out[m] += pr; break
        return out
    watch = sorted({i for d in SQ.values() for i in d["ids"] if el[i]["yellow_cards"] >= 3})
    print(f"{'player':13s}{'yellows':>8s}{'apps':>6s}{'raw p/match':>12s}{'shrunk p':>9s}{'P(ban) 3-match window raw/shrunk':>34s}{'2-match':>14s}")
    for i in watch:
        y, apps, pr_, ps = yrate(i); b3r = sum(ban_dist(el[i]["yellow_cards"], pr_, 3)); b3s = sum(ban_dist(el[i]["yellow_cards"], ps, 3)); b2r = sum(ban_dist(el[i]["yellow_cards"], pr_, 2)); b2s = sum(ban_dist(el[i]["yellow_cards"], ps, 2))
        print(f"{nm(i):13s}{el[i]['yellow_cards']:8d}{apps:6d}{pr_:12.3f}{ps:9.3f}{b3r:20.2f} /{b3s:5.2f}{b2r:8.2f} /{b2s:5.2f}")
    print(f"\n{'squad':46s}{'on 4 yellows':>30s}{'E[missed starts] 3m raw/shrunk':>32s}{'E[pts lost] 3m raw/shrunk':>27s}{'2m shrunk':>10s}{'P(>=1 of the 4-yellow players banned) shrunk':>46s}")
    SUS = {}
    for n, d in SQ.items():
        ids = list(d["ids"]); four = [i for i in ids if el[i]["yellow_cards"] == 4]; res = {}
        for lab, nmatch in (("3", 3), ("2", 2)):
            for rl, idx in (("raw", 2), ("shrunk", 3)):
                el_missed = 0.0; el_pts = 0.0; pnone = 1.0
                for i in ids:
                    y = el[i]["yellow_cards"]
                    if y < 3: continue
                    pr_ = yrate(i)[idx]; bd = ban_dist(y, pr_, nmatch)
                    if y == 4: pnone *= (1 - sum(bd))
                    for k, pb in enumerate(bd):
                        t = 18 + k
                        v = es.vec("control", t); chip = "bb" if t == 19 else None
                        full = week_value(ids, v, es.pos, chip); v2 = v.copy(); v2[i] = 0.0; lost = full - week_value(ids, v2, es.pos, chip)
                        el_missed += pb; el_pts += pb * lost
                res[(lab, rl)] = (el_missed, el_pts, 1 - pnone)
        SUS[n] = res
        print(f"{n:46s}{','.join(nm(i) for i in four)[:29]:>30s}{res[('3', 'raw')][0]:14.2f} /{res[('3', 'shrunk')][0]:5.2f}{res[('3', 'raw')][1]:15.2f} /{res[('3', 'shrunk')][1]:5.2f}{res[('2', 'shrunk')][1]:10.2f}{res[('3', 'shrunk')][2]:46.2f}")
    # ---- T7 minimax regret
    print("\n" + "=" * 140, "\nT7. MINIMAX REGRET across scenarios (substitution-aware, squad held, BB19). Scenarios: 4 independent forecast units on GW17-21 (struct, ridge, D4/D5, A1); GW17-26 under struct and ridge; rotation stress; doubled absences; Fernandes cut 5/10/20%; and the suspension expectation (3-match window, shrunk rate) subtracted.")
    names = list(SQ); cols = {}
    for u, ms in (("struct21", ["struct"]), ("ridge21", ["ridge"]), ("d45_21", ["d4", "d5"]), ("a1_21", ["a1"])):
        cols[u] = {n: S_(list(SQ[n]["ids"]), ms, list(R(17, 21))) for n in names}
    for u, m in (("struct26", "struct"), ("ridge26", "ridge")): cols[u] = {n: S_(list(SQ[n]["ids"]), [m], list(R(17, 26))) for n in names}
    cols["rot-10"] = {n: S_(list(SQ[n]["ids"]), ["control"], list(R(17, 21)), scales=(1.0,), shift=-10) for n in names}
    cols["abs x2"] = {n: S_(list(SQ[n]["ids"]), ["control"], list(R(17, 21)), scales=(2.0,)) for n in names}
    for c in (0.05, 0.10, 0.20): cols[f"F-{int(c * 100)}%"] = {n: S_(list(SQ[n]["ids"]), ["control"], list(R(17, 26)), scales=(1.0,), cut=(c if F in SQ[n]["ids"] else 0.0)) for n in names}
    base26 = {n: S_(list(SQ[n]["ids"]), ["control"], list(R(17, 26)), scales=(1.0,)) for n in names}
    cols["suspension"] = {n: base26[n] - SUS[n][("3", "shrunk")][1] for n in names}
    cn = list(cols); best = {c: max(cols[c].values()) for c in cn}
    print(f"{'squad':46s}" + "".join(f"{c:>10s}" for c in cn) + f"{'MAX regret':>12s}{'MEAN regret':>13s}{'central (mean of cols)':>24s}")
    out = {}
    for n in names:
        reg = [best[c] - cols[c][n] for c in cn]; cen = np.mean([cols[c][n] for c in cn]); out[n] = (max(reg), np.mean(reg), cen)
        print(f"{n:46s}" + "".join(f"{r:10.2f}" for r in reg) + f"{max(reg):12.2f}{np.mean(reg):13.2f}{cen:24.2f}")
    mm = min(out, key=lambda n: out[n][0]); cen = max(out, key=lambda n: out[n][2]); mean_ = min(out, key=lambda n: out[n][1])
    print(f"\n   minimax-regret squad: {mm} (max regret {out[mm][0]:.2f}); lowest mean regret: {mean_}; highest central value: {cen}")
    print(f"   published squad S1: max regret {out['S1 recommended (published)'][0]:.2f}, mean regret {out['S1 recommended (published)'][1]:.2f}")
    import pickle; pickle.dump(dict(cols=cols, out=out, SUS=SUS, T4=T4, tab=tab), open(FS.SPD + "final2_res.pkl", "wb"))
if __name__ == "__main__":
    main()
