"""Final squad-selection investigation. Squads are the FIRST-WEEK Wildcard squads; every squad is evaluated STATIC (held, XI/captain re-chosen weekly, Bench Boost in GW19, no later transfers) so squads are compared on identical terms."""
import sys, os, json, pickle
ARGS = sys.argv[1:]
SPD = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/"
sys.argv = [sys.argv[0]] + [SPD + f for f in ("res_batch1.json", "res_batch2.json", "res_batch4.json", "res_batch7.json", "res_batch8.json", "res_batch9.json", "res_batch10.json", "res_batch11.json") if os.path.exists(SPD + f)]
sys.path.insert(0, SPD + "tools")
import schedlib as S, pw
from common import *
from elitefpl.decision.evalx import week_value
es = S.es
by = {x["id"]: x for x in S.SOLVES if "weeks" in x}
M3 = ["control", "struct", "ridge"]; D45 = ["d4", "d5", "a1"]
F = pid("B.Fernandes")

def best_of(ids):
    c = [by[i] for i in ids if i in by]
    return max(c, key=lambda x: S.pure(x["weeks"], models_for(17, 21), list(R(17, 21)))["net"]) if c else None
DEF = {  # name: candidate plan ids (best by 6-model pure plan value is chosen)
    "S1 recommended (published)": ["avg|WC17-BB19"],
    "S2 keep Gabriel": [f"{e}|WC17-BB19|keepGabriel" for e in ("control", "d4", "avg")],
    "S3 keep Hill": [f"{e}|WC17-BB19|keepHill" for e in ("control", "d4", "avg")],
    "S4 keep both (solver sells Wirtz)": [f"{e}|WC17-BB19|lockGH" for e in ("control", "d4", "avg")],
    "S5 keep both, Wirtz sold (explicit)": [f"{e}|WC17-BB19|lockGH_banWirtz" for e in ("control", "d4", "avg")],
    "S6 keep both AND Wirtz": [f"{e}|WC17-BB19|lockGHW" for e in ("control", "d4", "avg")],
    "S7 exclude Fernandes": [f"{e}|WC17-BB19|noFernandes" for e in ("control", "d4", "avg")],
    "S8 seven-transfer Wildcard": [f"{e}|WC17-BB19|WCn7" for e in ("control", "d4", "avg")],
    "S9 control-built (fallback)": ["control|WC17-BB19"],
    "S10 heuristics removed": ["control|WC17-BB19|PURE"],
    "S11 optimised to GW26 (control, horizon 10)": ["control|WC17-BB19|T10base", "control|WC17-BB19|H10base"],
    "S12 published 9 moves, then optimised to GW26": ["control|WC17-BB19|T10A_booked", "control|WC17-BB19|H10A_booked"],
    "S13 equal-weight independent units, horizon 5": ["control|WC17-BB19|units4H5"],
    "S14 equal-weight independent units, horizon 10": ["control|WC17-BB19|units4H10"],
}
SQ = {}
for n, cands in DEF.items():
    x = best_of(cands)
    if x is None: continue
    w0 = x["weeks"][0]; SQ[n] = dict(plan=x, ids=tuple(sorted(w0["xi_ids"] + w0["bench_ids"])), ins=w0["in_names"], outs=w0["out_names"], bank=w0["itb_after"], ft=(x["weeks"][1]["free_transfers"] if len(x["weeks"]) > 1 else None), pid=x["id"])
# drop exact duplicates of a squad (keep the first name, note the others)
seen = {}; dup = {}
for n in list(SQ):
    k = SQ[n]["ids"]
    if k in seen: dup.setdefault(seen[k], []).append(n); del SQ[n]
    else: seen[k] = n

def jobs_for(ids):
    j = []
    for t in range(17, 27):
        chip = "bb" if t == 19 else None
        for e in M3:
            for s in (1.0, 0.5): j.append((ids, chip, e, s, t, 0, 0.0))
    for t in range(17, 22):
        chip = "bb" if t == 19 else None
        for e, ss in (("d4", (1.0, 0.5)), ("d5", (1.0,)), ("a1", (1.0,))):
            for s in ss: j.append((ids, chip, e, s, t, 0, 0.0))
        j.append((ids, chip, "control", 2.0, t, 0, 0.0)); j.append((ids, chip, "control", 1.0, t, -10, 0.0))
    for e in M3 + ["d4"]:
        for s in (1.0, 0.5): j.append((ids, None, e, s, 19, 0, 0.0))
    if F in ids:
        for c in (0.025, 0.05, 0.10, 0.15, 0.20):
            for t in range(17, 27): j.append((ids, "bb" if t == 19 else None, "control", 1.0, t, 0, c))
    return j
def static_pure(ids, model, ts, cut=0.0):
    tot = 0.0
    for t in ts:
        v = es.vec(model, t)
        if cut and F in v.index: v = v.copy(); v[F] *= (1 - cut)
        tot += week_value(list(ids), v, es.pos, "bb" if t == 19 else None)
    return tot
def xi_pure(ids, model, ts):
    return sum(week_value(list(ids), es.vec(model, t), es.pos, None) for t in ts)

def main():
    jobs = []
    for n, d in SQ.items(): jobs += jobs_for(d["ids"])
    print(len(SQ), "squads,", len(set(jobs)), "evaluations", flush=True)
    cache = pw.run(jobs, workers=3)
    V = lambda ids, chip, e, s, t, sh=0, c=0.0: pw.val(cache, ids, chip, e, s, t, sh, c)
    def sub(ids, models, ts, scales=(1.0, 0.5), chipat=19, cut=0.0, shift=0):
        out = []
        for m in models:
            ss = scales if m not in ("d5", "a1") else (1.0,)
            out.append(np.mean([sum(V(ids, "bb" if t == chipat else None, m, s, t, shift, cut) for t in ts) for s in ss]))
        return float(np.mean(out))
    res = {}
    print("=" * 140, "\nT1. EXACT SQUADS, TRANSFERS AND BANK (Wildcard in GW17; every squad is 15 players, 2/5/5/3, max 3 per club, bank >= 0)")
    for n, d in SQ.items():
        ids = d["ids"]; buys = sum(el[i]["now_cost"] for i in ids if i not in squad); sold = sum(sell[i] for i in squad if i not in ids); cost = buys
        legalflag = len(ids) == 15 and max(Counter(el[i]["team"] for i in ids).values()) <= 3 and [Counter(el[i]["element_type"] for i in ids)[k] for k in (1, 2, 3, 4)] == [2, 5, 5, 3]
        total = BANK + sold; bank = (total - buys) / 10
        res[n] = dict(bank=bank, legal=legalflag and bank >= -1e-9)
        w0 = d["plan"]["weeks"][0]
        print(f"{n}  [{d['pid']}]" + (f"  (also: {dup[n]})" if n in dup else ""))
        print(f"    {len(d['ins'])} transfers in: {', '.join(d['ins'])}  | out: {', '.join(d['outs'])}")
        print(f"    squad: GK {N([i for i in ids if el[i]['element_type'] == 1])} DEF {N([i for i in ids if el[i]['element_type'] == 2])} MID {N([i for i in ids if el[i]['element_type'] == 3])} FWD {N([i for i in ids if el[i]['element_type'] == 4])}")
        print(f"    buys £{buys / 10:.1f}m from £{total / 10:.1f}m (bank £{BANK / 10:.1f}m + sales £{sold / 10:.1f}m); bank after £{bank:.1f}m (solver {d['bank']:.1f}); legal={res[n]['legal']}; Fernandes in squad: {F in ids}; FT next week {d['ft']}")
    print("\n" + "=" * 140, "\nT2. STATIC EXPECTED POINTS (squad held, Bench Boost GW19, XI/captain re-chosen weekly). pure = no substitution credit; sub = calibrated autosubstitutions (control+struct+ridge, no-play rate 1.0 and 0.5, mean). 17-26 uses only control/struct/ridge. Also 17-21 pure uses the 6 native models.")
    print(f"{'squad':46s}{'pure17':>8s}{'17-19':>8s}{'17-21':>8s}{'17-26':>8s} |{'sub17':>7s}{'17-19':>8s}{'17-21':>8s}{'17-26':>8s} | netBB19 (r1/r.5) | XI-only GW20-26 pure | sub GW20-26")
    for n, d in SQ.items():
        ids = d["ids"]; m6 = models_for(17, 21)
        p = {h: (np.mean([static_pure(ids, m, list(R(17, h))) for m in (m6 if h <= 21 else M3)])) for h in (17, 19, 21, 26)}
        s = {h: sub(ids, M3, list(R(17, h))) for h in (17, 19, 21, 26)}
        nb = {sc: np.mean([V(ids, "bb", m, sc, 19) - V(ids, None, m, sc, 19) for m in M3]) for sc in (1.0, 0.5)}
        xi_after = np.mean([xi_pure(ids, m, list(R(20, 26))) for m in M3]); sub_after = sub(ids, M3, list(R(20, 26)), chipat=19)
        res[n].update(p=p, s=s, nb=nb, xi_after=xi_after, sub_after=sub_after)
        print(f"{n:46s}{p[17]:8.2f}{p[19]:8.2f}{p[21]:8.2f}{p[26]:8.2f} |{s[17]:7.2f}{s[19]:8.2f}{s[21]:8.2f}{s[26]:8.2f} | {nb[1.0]:5.2f}/{nb[0.5]:5.2f}       | {xi_after:10.2f}           | {sub_after:8.2f}")
    print("\n" + "=" * 140, "\nT3. PER MODEL, SUBSTITUTION-AWARE GW17-21 (squad held, BB19). Independent evidence units: struct, ridge, D4/D5 (one cluster: corr 0.98 of departures), A1. control = 0.5 struct + 0.5 ridge (shown, not counted). d6 is a copy of control after GW17 and is excluded.")
    print(f"{'squad':46s}{'control':>9s}{'struct':>8s}{'ridge':>8s}{'d4':>8s}{'d5':>8s}{'a1':>8s} | {'D4/D5':>7s}  units won (of 4: struct, ridge, D4/D5, A1)")
    permodel = {}
    for n, d in SQ.items():
        ids = d["ids"]; v = {m: sub(ids, [m], list(R(17, 21))) for m in M3 + D45}; v["d45"] = (v["d4"] + v["d5"]) / 2; permodel[n] = v
        print(f"{n:46s}{v['control']:9.2f}{v['struct']:8.2f}{v['ridge']:8.2f}{v['d4']:8.2f}{v['d5']:8.2f}{v['a1']:8.2f} | {v['d45']:7.2f}")
    units = ["struct", "ridge", "d45", "a1"]
    for u in units:
        top = max(permodel, key=lambda k: permodel[k][u]); print(f"   best squad under {u}: {top} ({permodel[top][u]:.2f}); published is {permodel['S1 recommended (published)'][u] - permodel[top][u]:+.2f} from it")
    pickle.dump((res, permodel), open(SPD + "final_squads_res.pkl", "wb"))
    return SQ, cache, res, permodel
if __name__ == "__main__":
    main()
