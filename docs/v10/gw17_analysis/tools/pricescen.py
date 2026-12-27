"""I: price and bank stress tests. Makes a private copy of the forecast bundle with shocked prices / bank and re-solves the Wildcard (and fallbacks)."""
import sys, shutil, pickle, dataclasses, json
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
def shocked_dir(name, dnow=None, dbank=0):
    """dnow: {player_id: change in now_cost (tenths of £m)}; own players' selling prices follow FPL's rule; dbank: change in the bank (tenths)."""
    src = SP / "rebuild" / "forecasts"; dst = SP / "scen" / name / "forecasts"
    if dst.exists(): shutil.rmtree(dst.parent)
    shutil.copytree(src, dst)
    b = pickle.load(open(dst / "bundle.pkl", "rb")); el = {e["id"]: e for e in b["bootstrap"]["elements"]}
    for pid_, d in (dnow or {}).items():
        el[pid_]["now_cost"] += d
    st = b["state"]; newp = []
    for p in st.picks:
        now = el[p.element]["now_cost"]; sell = now if now <= p.purchase_price else p.purchase_price + (now - p.purchase_price) // 2
        newp.append(dataclasses.replace(p, now_cost=now, selling_price=sell))
    st.picks = newp; st.bank += dbank
    try: st.squad_value_sell = sum(p.selling_price for p in newp) + st.bank
    except Exception: pass
    pickle.dump(b, open(dst / "bundle.pkl", "wb"))
    return SP / "scen" / name
if __name__ == "__main__":
    from common import pid
    P = {n: pid(n) for n in ["B.Fernandes", "Muharemović", "Hume", "Trafford", "Tzolakis", "Silva", "Groß", "Delap", "Jacquet", "Diop", "Gibbs-White", "Evanilson", "Tavernier", "Gabriel", "Hill", "Haaland"]}
    SC = {"fernandes+1": {P["B.Fernandes"]: 1}, "fernandes+2": {P["B.Fernandes"]: 2}, "muharemovic+1": {P["Muharemović"]: 1}, "fern+muh+1": {P["B.Fernandes"]: 1, P["Muharemović"]: 1},
          "four_at_risk+1": {P[n]: 1 for n in ("B.Fernandes", "Hume", "Trafford", "Tzolakis")}, "own_fall4": {P[n]: -1 for n in ("Diop", "Gibbs-White", "Evanilson", "Tavernier")},
          "worst": {**{P[n]: 1 for n in ("B.Fernandes", "Hume", "Trafford", "Tzolakis", "Muharemović")}, **{P[n]: -1 for n in ("Diop", "Gibbs-White", "Evanilson", "Tavernier")}},
          "bank-0.2": ({}, -2), "bank+0.2": ({}, 2), "bank+0.5": ({}, 5), "bank+1.0": ({}, 10)}
    out = []
    for name, spec in SC.items():
        dnow, dbank = (spec if isinstance(spec, tuple) else (spec, 0))
        d = shocked_dir(name, dnow, dbank)
        jobs = []
        for eng in ("control", "d4", "avg"):
            for f in ({"wc": 17, "bb": 19}, {"wc": 18, "bb": 19}):
                jobs.append({"id": f"{eng}|{sid(f)}|{name}", "engine": eng, "forced": f, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "tags": {"scen": name}})
        out += run_jobs(jobs, str(d / "res.json"), base=d, cache=SP / "scen" / "cache", workers=6)
    json.dump(out, open(SP / "res_batch6.json", "w"))
