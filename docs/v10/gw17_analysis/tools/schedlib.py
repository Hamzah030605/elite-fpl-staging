"""E/F/J: every chip schedule, every generating engine, identical horizons, native model coverage only. Usage: sched.py [res_json ...]"""
import sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from common import *
from elitefpl.decision import engines as DE
from elitefpl.decision.evalx import EngineSet, week_value, best_xi
FD = SPR / "rebuild" / "forecasts"
es = EngineSet(*DE.load(FD))
SOLVES = load_solves(*(sys.argv[1:] or [SPR / "res_batch1.json"]))
sq_now = list(squad)

def best_of(sid_):
    rows = [x for x in SOLVES if x["id"] == sid_]
    return max(rows, key=lambda x: (x["objective"])) if rows else None

PERT = {}   # {player_id: {gw: multiplier}} applied to every model's forecast (sensitivity tests)
def vecp(model, t):
    v = es.vec(model, t)
    if PERT:
        v = v.copy()
        for p, d in PERT.items():
            if t in d and p in v.index: v[p] = v[p] * d[t]
    return v
def weekly(plan_w, model, ts, hold_from=None):
    """Per-week net expected points of a plan under one model, the XI/captain re-chosen by that model; beyond the plan's last week the last permanent squad is held."""
    per = {}; last_ids = None
    for w in plan_w:
        ids = w["xi_ids"] + w["bench_ids"]; last_ids = ids if (w.get("chip") or "").upper() != "FH" else last_ids
        if w["gw"] in ts:
            chip = (w.get("chip") or "").lower() or None
            per[w["gw"]] = dict(xi=week_value(ids, vecp(model, w["gw"]), es.pos, None), total=week_value(ids, vecp(model, w["gw"]), es.pos, chip if chip == "bb" else None), hits=w["hits"], chip=chip)
    lastgw = max(w["gw"] for w in plan_w)
    for t in ts:
        if t > lastgw:
            v = week_value(last_ids, vecp(model, t), es.pos, None); per[t] = dict(xi=v, total=v, hits=0, chip=None)
    return per

def pure(plan_w, models, ts):
    """mean over models of the cumulative net points (hits charged, Bench Boost bench included) and its parts"""
    out = dict(net=0.0, xi=0.0, bb=0.0, hits=0.0)
    for m in models:
        per = weekly(plan_w, m, ts)
        out["net"] += sum(p["total"] - 4 * p["hits"] for p in per.values()) / len(models)
        out["xi"] += sum(p["xi"] for p in per.values()) / len(models)
        out["bb"] += sum(p["total"] - p["xi"] for p in per.values()) / len(models)
        out["hits"] += sum(4 * p["hits"] for p in per.values()) / len(models)
    return out

HZ = [("GW17", 17, 17), ("GW17-18", 17, 18), ("GW17-19", 17, 19), ("GW17-21", 17, 21), ("GW17-26", 17, 26)]
def hz_vals(plan_w):
    res = {}
    for name, a, b in HZ:
        ms = models_for(a, b); r = pure(plan_w, ms, list(R(a, b))); r["models"] = len(ms); res[name] = r
    return res

def first_week(w0):
    ch = (w0["chip"] or "none").upper()
    return f"{ch:4s} in {','.join(w0['in_names']) or '-'} out {','.join(w0['out_names']) or '-'} hits {w0['hits']}"

if __name__ == "__main__":
    ENGS = ["control", "d4", "avg", "cons3", "struct", "ridge"]
    SCH = ["WC17-BB18", "WC17-BB19", "WC18-BB17", "WC18-BB19", "WC19-BB17", "WC19-BB18", "BB17", "BB18", "BB19"]
    print("=" * 130, "\nT1. SOLVER OBJECTIVE (heuristic utility included) by generating engine x chip schedule; solved on the full pool, gap <= ~0.15 points\n")
    print(f"{'schedule':11s}" + "".join(f"{e:>9s}" for e in ENGS))
    for s in SCH:
        print(f"{s:11s}" + "".join(f"{(best_of(f'{e}|{s}') or {'objective': float('nan')})['objective']:9.2f}" for e in ENGS))
    print("\nlegal placements: WC in {17,18,19} x BB in {17,18,19}, different weeks = 6 two-chip schedules; Bench Boost must be used by GW19 (use-or-lose); the Wildcard may be left unused (3 more schedules, BB only).\n")
    print("=" * 130, "\nT2. EVERY SCHEDULE, EVERY GENERATING ENGINE: pure expected net points of the plan's squads, the same 6 models (native GW17-21) / 3 models (GW17-26) judging every plan; Bench Boost bench included, hits charged")
    print("columns: GW17 (7 models) | GW17-19 | GW17-21 (6 models) | GW17-26 (control/struct/ridge, squad held after GW21)\n")
    rows = []
    for s in SCH:
        for e in ENGS:
            x = best_of(f"{e}|{s}")
            if not x: continue
            h = hz_vals(x["weeks"]); rows.append(dict(sched=s, eng=e, obj=x["objective"], g17=h["GW17"]["net"], g1719=h["GW17-19"]["net"], g1721=h["GW17-21"]["net"], g1726=h["GW17-26"]["net"], first=first_week(x["weeks"][0]), plan=x["weeks"]))
    T = pd.DataFrame(rows)
    pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
    T["rank1721"] = T.groupby("sched")["g1721"].rank(ascending=False)
    print(T.sort_values("g1721", ascending=False)[["sched", "eng", "obj", "g17", "g1719", "g1721", "g1726", "first"]].head(40).to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    best_by_sched = T.loc[T.groupby("sched")["g1721"].idxmax()].sort_values("g1721", ascending=False)
    print("\nBest plan per schedule by the 6-model GW17-21 mean (whichever engine generated it):")
    print(best_by_sched[["sched", "eng", "g17", "g1719", "g1721", "g1726", "first"]].to_string(index=False, float_format=lambda v: f"{v:.2f}"))
    T.drop(columns=["plan"]).to_csv(SPR / "sched_T2.csv", index=False)
    import pickle; pickle.dump(T, open(SPR / "sched_T2.pkl", "wb"))
