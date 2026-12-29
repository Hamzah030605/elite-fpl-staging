#!/usr/bin/env python3
"""What is the first-week 'substitution-aware' credit (a_half - P1) in score_candidate made of? Re-computes it for two GW18 final candidates (control engine, scale 0.5) and splits it."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path.home() / "elite-fpl-staging-2/src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from elitefpl.decision.evalx import AutoSub, week_value
import recon as RC, grid as G
d = [x for x in RC.run_dirs() if x.name == "20261229T161704Z-86991"][0]
r = G.load_run(d); es = r["es"]
for sid in ["control|moves0:none", "control|BB19"]:
    s = next(c for c in r["solves"] if c["id"] == sid and c["tier"] == "full")
    w0 = s["weeks"][0]; ids = w0["xi_ids"] + w0["bench_ids"]
    chip = (w0.get("chip") or "").lower() or None
    a = AutoSub(es, seed=es.weeks[0], n=1000)
    for eng in ("control",):
        for scale in (0.5, 1.0):
            res = a.full(ids, eng, es.weeks[0], scale, chip=chip if chip in ("bb", "tc") else None)
            plain = week_value(ids, es.vec(eng, w0["gw"]), es.pos, chip)
            print(sid, eng, "scale", scale, "autosub_xp %.3f no_autosub_xp %.3f deterministic(best setup) %.3f plain best-XI %.3f  => credit a-P1 = %.3f ; sub gain = %.3f ; P(all XI play) %.3f" % (
                res["autosub_xp"], res["no_autosub_xp"], res["deterministic_xp"], plain, res["autosub_xp"] - plain, res["gain"], res["p_all_xi_play"]))
    # expected-points identity check: sum of mu over XI + captain vs plain
    v = es.vec("control", w0["gw"])
    print("   bench xP (GK,1,2,3):", [round(float(v.get(b, 0)), 2) for b in w0["bench_ids"]], " solver bench-weight credit this week:", round(sum(w * float(v.get(b, 0)) for w, b in zip(G.RC.BW, w0["bench_ids"])), 3))
