"""Substitution-aware weekly values for any squad under any model/no-play-rate/minutes-shock/Fernandes-cut/chip (engine's calibrated AutoSub). Cached on disk."""
import sys, json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
SPD = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b")
CACHE = SPD / "pw_cache.json"
FERN = 426
_W = {}
def _init(fdir):
    from elitefpl.engine.evaluate import load_engines
    from elitefpl.decision.evalx import AutoSub
    es = load_engines(Path(fdir)); orig = es.vec
    def vec(eng, t):
        v = orig(eng, t); c = _W.get("cut", 0.0)
        if c and FERN in v.index:
            v = v.copy(); v[FERN] = v[FERN] * (1.0 - c)
        return v
    es.vec = vec; _W["es"] = es; _W["a"] = AutoSub(es, seed=17, n=1500)
def _one(job):
    ids, chip, eng, scale, t, shift, cut = job
    a = _W["a"]; a.shift = float(shift); _W["cut"] = float(cut)
    try: r = a.full(list(ids), eng, t, scale, chip=chip)
    finally: a.shift = 0.0; _W["cut"] = 0.0
    return job, r["autosub_xp"]
def key(j): return json.dumps([list(j[0]), j[1], j[2], j[3], j[4], j[5], j[6]])
def run(jobs, workers=3, fdir=SPD / "rebuild" / "forecasts"):
    cache = json.load(open(CACHE)) if CACHE.exists() else {}
    todo = [j for j in dict.fromkeys(jobs) if key(j) not in cache]
    if todo:
        with ProcessPoolExecutor(max_workers=workers, initializer=_init, initargs=(str(fdir),)) as ex:
            for j, v in ex.map(_one, todo, chunksize=4): cache[key(j)] = v
        json.dump(cache, open(CACHE, "w"))
    return cache
def val(cache, ids, chip, eng, scale, t, shift=0, cut=0.0):
    return cache[key((tuple(sorted(ids)), chip, eng, scale, t, shift, cut))]
