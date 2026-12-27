"""E: rotation stress (every player's expected minutes -10) and unexpected-absence stress, substitution-aware, per plan and for the Bench Boost week."""
import sys, json
ARGS = sys.argv[1:]
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import autoplan as AP
_W = {}
def _init(fdir):
    from elitefpl.engine.evaluate import load_engines
    from elitefpl.decision.evalx import AutoSub
    es = load_engines(Path(fdir)); _W["a"] = AutoSub(es, seed=17, n=1500)
def _one(job):
    ids, chip, eng, scale, t, shift = job
    a = _W["a"]; a.shift = float(shift)
    try: r = a.full(list(ids), eng, t, scale, chip=chip)
    finally: a.shift = 0.0
    return job, r["autosub_xp"]
if __name__ == "__main__":
    import strat as ST
    from common import *
    T = ST.table()
    IDS = {"A WC now": "avg|WC17-BB19", "B 2T Fernandes+WC18": "avg|WC18-BB19|N2", "C BB now+1T": "control|WC18-BB17|N1", "D BB now+2T": "control|WC18-BB17|N2", "E 1T": "d4|WC18-BB19|N1", "F roll": "d4|WC18-BB19|N0", "G roll WC19/BB18": "control|WC19-BB18|N0", "H WC17+BB18": "control|WC17-BB18",
           "J WC19/BB17 roll": "control|WC19-BB17|N0", "J2 WC19/BB17 +2T": "control|WC19-BB17|N2"}
    jobs = []; plans = {}
    for n, i in IDS.items():
        r = T[T.id == i]
        if not len(r): continue
        plans[n] = r.iloc[0]
        for k in r.iloc[0].plan:
            if k["gw"] > 21: continue
            chip = (k["chip"] or "").lower(); chip = chip if chip in ("bb", "tc") else None
            for sh in (0, -10):
                for s in (1.0,):
                    jobs.append((tuple(sorted(k["xi_ids"] + k["bench_ids"])), chip, "control", s, k["gw"], sh))
    jobs = list(dict.fromkeys(jobs)); print(len(jobs), "evaluations", flush=True)
    with ProcessPoolExecutor(max_workers=3, initializer=_init, initargs=(str(AP.SPD / "rebuild" / "forecasts"),)) as ex:
        res = dict(ex.map(_one, jobs, chunksize=4))
    print("SUBSTITUTION-AWARE expected points GW17-21 (control engine, archive no-play rate): normal vs rotation stress (every player's expected minutes -10)")
    print(f"{'plan':22s}{'normal':>9s}{'stress -10 min':>16s}{'change':>9s}{'  | BB week net value normal / stress'}")
    base = None
    for n, r in plans.items():
        tot = {0: 0, -10: 0}
        for k in r.plan:
            if k["gw"] > 21: continue
            chip = (k["chip"] or "").lower(); chip = chip if chip in ("bb", "tc") else None
            for sh in (0, -10): tot[sh] += res[(tuple(sorted(k["xi_ids"] + k["bench_ids"])), chip, "control", 1.0, k["gw"], sh)] - 4 * k["hits"]
        if base is None: base = tot
        print(f"{n:22s}{tot[0]:9.2f}{tot[-10]:16.2f}{tot[-10] - tot[0]:+9.2f}   vs A: normal {tot[0] - base[0]:+.2f} stress {tot[-10] - base[-10]:+.2f}")
