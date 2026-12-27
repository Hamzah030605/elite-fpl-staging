"""E/J: substitution-aware weekly values for every plan week (engine's calibrated AutoSub), so Bench Boost is credited only for what it adds beyond normal automatic substitutions.
Result cache: autoplan_cache.json  key = ids|chip|engine|scale|week"""
import sys, json, os, hashlib
ARGS = sys.argv[1:]
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
SPD = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b")
CACHE = SPD / "autoplan_cache.json"
_W = {}
def _init(fdir):
    from elitefpl.engine.evaluate import load_engines
    from elitefpl.decision.evalx import AutoSub
    es = load_engines(Path(fdir)); _W["es"] = es; _W["a"] = AutoSub(es, seed=17, n=1500)
def _one(job):
    ids, chip, eng, scale, t = job
    r = _W["a"].full(list(ids), eng, t, scale, chip=chip)
    return job, {"autosub_xp": r["autosub_xp"], "no_autosub_xp": r["no_autosub_xp"], "xi": r["xi"], "bench": r["bench"], "captain": r["captain"], "vice": r["vice"]}
def key(job): return json.dumps([list(job[0]), job[1], job[2], job[3], job[4]])
def run(jobs, fdir=SPD / "rebuild" / "forecasts", workers=3):
    cache = json.load(open(CACHE)) if CACHE.exists() else {}
    todo = [j for j in jobs if key(j) not in cache]
    if todo:
        with ProcessPoolExecutor(max_workers=workers, initializer=_init, initargs=(str(fdir),)) as ex:
            for j, res in ex.map(_one, todo, chunksize=2): cache[key(j)] = res
        json.dump(cache, open(CACHE, "w"))
    return {tuple([key(j)]): cache[key(j)] for j in jobs}, cache
def plan_jobs(plan_w, engines=("control", "d4"), scales=(1.0, 0.5), weeks=range(17, 22)):
    jobs = []
    for k in plan_w:
        if k["gw"] not in weeks: continue
        ids = tuple(sorted(k["xi_ids"] + k["bench_ids"])); chip = (k["chip"] or "").lower(); chip = chip if chip in ("bb", "tc") else None
        for e in engines:
            for s in scales: jobs.append((ids, chip, e, s, k["gw"]))
    return jobs
if __name__ == "__main__":
    import strat as ST
    from common import *
    T = ST.table(); wanted = ARGS or ["avg|WC17-BB19", "control|WC17-BB19", "avg|WC18-BB19|N2", "control|WC18-BB19|CH2", "control|WC18-BB17|N1", "control|WC18-BB17|N2", "control|WC18-BB17|CH2",
                                                "d4|WC18-BB19|N1", "d4|WC18-BB19|N0", "control|WC19-BB18|N0", "control|WC17-BB18", "control|WC18-BB17|N0", "avg|WC17-BB19|keepHill"]
    jobs = []
    for i in wanted:
        r = T[T.id == i]
        if len(r): jobs += plan_jobs(r.iloc[0].plan)
    print(len(jobs), "substitution-aware evaluations", flush=True)
    _, cache = run(jobs)
    print("done", len(cache))
