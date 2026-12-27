import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm/tools")
from pmlib import *
import cands, pickle, pandas as pd, numpy as np, itertools
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 80); pd.set_option("display.max_rows", 400)
orig = list(squad)
# ---------- fast pre-deadline value of a squad (control xP, best XI + captain per week)
W5 = list(range(17, 22)); XP = {i: np.array([xv("control", i, t) for t in W5]) for i in el if (i, 17) in xm}
FORMS = [(d, m, f) for d, m, f in itertools.product((3, 4, 5), (2, 3, 4, 5), (1, 2, 3)) if d + m + f == 10]
def best_xi_week(sq, w):
    by = {k: sorted((XP[i][w] for i in sq if el[i]["element_type"] == k), reverse=True) for k in (1, 2, 3, 4)}
    cs = {k: np.concatenate([[0], np.cumsum(v)]) for k, v in by.items()}; best = 0
    for d, m, f in FORMS:
        if len(by[2]) < d or len(by[3]) < m or len(by[4]) < f: continue
        v = cs[1][1] + cs[2][d] + cs[3][m] + cs[4][f]; best = max(best, v)
    return best + max(v for k in by for v in by[k][:1])  # captain = best single (approximation: best of XI = best overall)
def held5(sq): return sum(best_xi_week(sq, w) for w in range(5))
def gw17(sq): return best_xi_week(sq, 0)
# ---------- exhaustive 1- and 2-transfer strategies from the original squad (pre-deadline, no chip)
avail = lambda i: el[i]["status"] == "a" or (el[i]["status"] == "d" and (el[i].get("chance_of_playing_next_round") or 0) >= 75)
pool_ids = [i for i in el if (i, 17) in xm and avail(i) and i not in orig]
top = {k: sorted([i for i in pool_ids if el[i]["element_type"] == k], key=lambda i: -XP[i].sum())[:35] for k in (1, 2, 3, 4)}
cnt = lambda sq: Counter(el[i]["team"] for i in sq)
def feasible(newsq, outs, ins):
    return len(set(newsq)) == 15 and all(c <= 3 for c in cnt(newsq).values()) and BANK + sum(sell[o] for o in outs) >= sum(el[i]["now_cost"] for i in ins)
res1, res2 = [], []
for o in orig:
    for i in top[el[o]["element_type"]]:
        ns = [x for x in orig if x != o] + [i]
        if feasible(ns, [o], [i]): res1.append((held5(ns), gw17(ns), [o], [i], ns))
allin = [i for k in top for i in top[k]]
for o1, o2 in itertools.combinations(orig, 2):
    p1, p2 = el[o1]["element_type"], el[o2]["element_type"]
    for i1 in top[p1]:
        for i2 in top[p2]:
            if i1 == i2 or (p1 == p2 and i1 > i2): continue
            ns = [x for x in orig if x not in (o1, o2)] + [i1, i2]
            if feasible(ns, [o1, o2], [i1, i2]): res2.append((held5(ns), gw17(ns), [o1, o2], [i1, i2], ns))
print("1-transfer legal moves", len(res1), "| 2-transfer legal moves", len(res2), "| roll: held5 %.2f gw17 %.2f" % (held5(orig), gw17(orig)))
res1.sort(key=lambda r: -r[0]); res2.sort(key=lambda r: -r[0])
lead = []
for lab, R_, key in (("1T top5y", res1, 0), ("2T top5y", res2, 0)):
    for r in R_[:6]: lead.append((f"{lab}", r))
for lab, R_ in (("1T topGW17", sorted(res1, key=lambda r: -r[1])), ("2T topGW17", sorted(res2, key=lambda r: -r[1]))):
    for r in R_[:4]: lead.append((lab, r))
# ---------- named explicit squads (built from the transfer lists of the final investigation)
def mk(ins, outs): return [i for i in orig if i not in [pid(n) for n in outs]] + [pid(n) for n in ins]
NAMED = {
 "S9 (submitted)": (["Trafford","Muharemović","Silva","Hume","O'Nien","Groß","B.Fernandes","N.Jackson"], ["Verbruggen","Hill","Gabriel","Diop","Thomas","Tavernier","Gibbs-White","Evanilson"]),
 "S1 (engine mechanical)": (["Trafford","Tzolakis","Silva","Muharemović","Jacquet","Hume","B.Fernandes","Groß","Delap"], ["Verbruggen","Kinsky","Gabriel","Hill","Thomas","Diop","Gibbs-White","Tavernier","Evanilson"]),
 "H5 keep Hill": (["Trafford","Silva","Groß","B.Fernandes","Tzolakis","Muharemović","Thomas-Asante","O'Nien"], ["Kinsky","Verbruggen","Diop","Thomas","Gabriel","Tavernier","Gibbs-White","Evanilson"]),
 "W5 seven-transfer": (["Trafford","Silva","Groß","B.Fernandes","Muharemović","Hume","Thomas-Asante"], ["Verbruggen","Diop","Thomas","Gabriel","Tavernier","Gibbs-White","Evanilson"]),
 "G5 keep Gabriel": (["Tzolakis","Silva","Groß","B.Fernandes","Hume","Thomas-Asante","O'Nien"], ["Verbruggen","Diop","Thomas","Hill","Tavernier","Gibbs-White","Evanilson"]),
 "N5 no Fernandes": (["Trafford","Silva","Groß","Tzolakis","N.Jackson","Bogle","Hume"], ["Kinsky","Verbruggen","Diop","Thomas","Hill","Tavernier","Evanilson"]),
 "S13 Petrovic variant": (["Trafford","Muharemović","Silva","Hume","O'Nien","Groß","B.Fernandes","N.Jackson","Petrović"], ["Verbruggen","Hill","Gabriel","Diop","Thomas","Tavernier","Gibbs-White","Evanilson","Kinsky"]),
 "Original squad, no transfers": ([], []),
}
rows = []
def record(label, kind, sq, chip, hits, xi=None, bench=None, cap=None, vice=None, note=""):
    chip = (chip or "").lower() or None
    xi_c, bench_c, cap_c, vice_c, pre_c = pre_xi(sq)                          # control-protocol XI (pre-deadline control)
    for proto, (xi_, bn_, c_, v_) in (("control-XI", (xi_c, bench_c, cap_c, vice_c)), ("plan-XI", (xi, bench, cap, vice))):
        if xi_ is None: continue
        if chip == "bb": xi_, bn_ = (list(xi_) + list(bn_))[:11], (list(xi_) + list(bn_))[11:]
        so_far = score(xi_, bn_, c_, v_, chip, hits)[0]; proj = score(xi_, bn_, c_, v_, chip, hits, val=proj_pts)[0]
        pre = sum(xp_c(i) for i in (xi_ + bn_ if chip == "bb" else xi_)) + xp_c(c_) - 4 * hits
        hb = hindsight_best(sq, val=proj_pts) if chip != "bb" else None
        rows.append(dict(label=label, kind=kind, proto=proto, chip=chip or "-", hits=hits, n_tr=len(set(sq) - set(orig)), xp_pre=pre, so_far=so_far, proj=proj, hind=(hb[0] - 4 * hits if hb else sum(proj_pts(i) for i in sq) + max(proj_pts(i) for i in sq) - 4 * hits),
                         ins=",".join(nm(i) for i in sq if i not in orig), outs=",".join(nm(i) for i in orig if i not in sq), cap=nm(c_), note=note))
for n, (ins, outs) in NAMED.items():
    sq = mk(ins, outs); assert len(set(sq)) == 15, n
    ok = legal(sq, [pid(o) for o in outs], [pid(i) for i in ins]); 
    record(n, "named", sq, "wc" if n != "Original squad, no transfers" else None, 0, note=("legal" if ok else "ILLEGAL-check"))
for lab, r in lead:
    sq = r[4]; nt = len(r[2]); hits = max(0, nt - FT) * 4
    record(f"{lab}: {','.join(nm(i) for i in r[3])}<-{','.join(nm(i) for i in r[2])}", "enum-1/2T", sq, None, hits, note=f"held5 {r[0]:.1f}")
for a in cands.plan_actions():
    record(a["ids"][0] + (f" (+{len(a['ids'])-1})" if len(a["ids"]) > 1 else ""), "engine-plan", a["sq"], (a["chip"] or "").lower() or None, a["hits"], a["xi"][:11] if a["chip"] != "BB" else a["xi"][:11], a["bench"] if a["chip"] != "BB" else a["xi"][11:], a["cap"], a["vice"])
D = pd.DataFrame(rows); D.to_csv(PM + "/out/gw17_candidates_scored.csv", index=False)
print(len(D), "scored rows;", D[D.proto == "control-XI"].shape[0], "distinct control-protocol rows")
P = D[D.proto == "control-XI"].copy()
print("\nNAMED SQUADS (control-XI protocol; pending players projected at pre-deadline control xP)")
print(P[P.kind == "named"][["label", "chip", "n_tr", "xp_pre", "so_far", "proj", "hind", "cap", "note"]].round(1).sort_values("proj", ascending=False).to_string(index=False))
