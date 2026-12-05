import json, sys
sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np, autosub as a
J = json.load(open("docs/v8/stage8/gw14_alt_squads.json")); S = {x["label"].split(":")[0]: x for x in J["squads"] if "error" not in x}
out = {}
for lab, key in (("no chip, no transfer (roll the free transfer)", "CUR"), ("no chip, best normal move (control) Van Hecke->Hill", "N-ctrl"), ("FH squad V", "S-cons3")):
    ids = S[key]["ids"]; row = {}
    for scale in (1.0, 0.5):
        a.SENS = scale
        for eng in ("control", "D4"):
            best, P, cond = a.best_setup(ids, eng); r = a.evaluate(best[1], best[2], best[3], best[4], P, cond, N=6000); row[f"{eng}@{scale}"] = (round(r[0], 2), round(r[0] - r[1], 2))
    out[lab] = row; print(lab, "| (auto-sub-aware xP, of which auto-sub gain):", row, flush=True)
json.dump(out, open("docs/v8/stage8/gw14_autosub_chip_compare.json", "w"), indent=1)
