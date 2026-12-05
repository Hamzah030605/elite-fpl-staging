import itertools, json, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np
import autosub as a
J = json.load(open("docs/v8/stage8/gw14_alt_squads.json")); S = {x["label"].split(":")[0]: x for x in J["squads"] if "error" not in x}
SQ = {"A": S["A"]["ids"], "G": S["S-avg"]["ids"], "V": S["S-cons3"]["ids"]}
mu_avg = a.ENG["avg"][0]
def configs(ids):
    by = {t: sorted([i for i in ids if a.pos[i] == t], key=lambda i: -mu_avg[i]) for t in (1, 2, 3, 4)}; out = []
    for d, m, f in a.FORM:
        if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f: continue
        xi = by[1][:1] + by[2][:d] + by[3][:m] + by[4][:f]; rest = [i for i in ids if i not in xi]; gk2 = [i for i in rest if a.pos[i] == 1][0]; outf = [i for i in rest if a.pos[i] != 1]
        order = sorted(xi[1:], key=lambda i: -mu_avg[i])
        for perm in itertools.permutations(outf): out.append(((d, m, f), xi, [gk2] + list(perm), order[0], order[1]))
    return out
def val(cfg, eng, scale, N=4000):
    a.SENS = scale; P, cond = a.prep(cfg[1] + cfg[2], eng); return a.evaluate(cfg[1], cfg[2], cfg[3], cfg[4], P, cond, N=N)[4]
res = {}
for lab, ids in SQ.items():
    cf = configs(ids); sc = []
    for c in cf:
        # prefilter on deterministic avg XI score to keep it fast: top formations only
        det = sum(mu_avg[i] for i in c[1]) + mu_avg[c[3]]; sc.append((det, c))
    sc.sort(key=lambda t: -t[0]); top_forms = []; 
    for det, c in sc:
        if c[0] not in top_forms: top_forms.append(c[0])
        if len(top_forms) == 3: break
    pool = [c for det, c in sc if c[0] in top_forms]
    rows = []
    for c in pool:
        v = [val(c, e, s).mean() for e, s in (("control", 1.0), ("D4", 1.0), ("control", 0.5), ("D4", 0.5))]; rows.append((np.mean(v[:2]), v, c))
    rows.sort(key=lambda t: -t[0]); res[lab] = rows
    print(f"\n{lab}: best configurations by mean(control, D4) auto-sub-aware xP at archive DNP rates | [control, D4, control@half-risk, D4@half-risk]")
    for m_, v, c in rows[:3]:
        print(f"  {m_:6.2f} {[round(x, 2) for x in v]} formation {c[0]} XI {[a.nm[i] for i in c[1]]} bench {[a.nm[i] for i in c[2]]} C {a.nm[c[3]]} VC {a.nm[c[4]]}")
# captain test on the best config of each squad
print("\nCaptain test (best XI/bench per squad): auto-sub-aware xP with each captain, paired draws")
for lab, rows in res.items():
    c = rows[0][2]; xi = c[1]; cands = sorted(xi[1:], key=lambda i: -mu_avg[i])[:3]
    for cap, vc in ((cands[0], cands[1]), (cands[1], cands[0])):
        v = [val((c[0], c[1], c[2], cap, vc), e, s).mean() for e, s in (("control", 1.0), ("D4", 1.0), ("avg", 1.0))]; print(f"  {lab}: C {a.nm[cap]:12s} VC {a.nm[vc]:12s} control {v[0]:.2f}  D4 {v[1]:.2f}  avg {v[2]:.2f}")
json.dump({l: {"config": {"formation": r[0][2][0], "xi": [a.nm[i] for i in r[0][2][1]], "xi_ids": [int(i) for i in r[0][2][1]], "bench": [a.nm[i] for i in r[0][2][2]], "bench_ids": [int(i) for i in r[0][2][2]], "captain": a.nm[r[0][2][3]], "vice": a.nm[r[0][2][4]]}, "values": r[0][1]} for l, r in res.items()}, open("docs/v8/stage8/gw14_final_configs.json", "w"), indent=1)
