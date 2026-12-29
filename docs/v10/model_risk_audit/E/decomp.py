#!/usr/bin/env python3
"""For every stored run: decompose the objective lead of the chosen chip family's best plan over each other family's best plan into pure points and each heuristic term."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import grid as G
import recon as RC
V = np.cumsum([1.5, 1.5, 2.0, 1.6, 1.3, 1.1])
rows = []
for d in RC.run_dirs():
    r = G.load_run(d)
    fam = G.families_theta(r, G.DEF)
    base = G.chip_decision(r, G.DEF)
    a = base["action"]
    ch = fam[a]["best"]["c"]
    for b, f in fam.items():
        if b == a:
            continue
        o = f["best"]["c"]
        dd = {k: ch[k] - o[k] for k in ("pure", "bench")}
        dd["vice"] = 0.1 * (ch["vice"] - o["vice"]); dd["itb"] = 0.08 * (ch["itb"] - o["itb"]); dd["pen"] = -0.2 * (ch["trc"] - o["trc"])
        dd["ft"] = V[ch["f_last"]] - V[o["f_last"]]
        obj = sum(dd.values())
        heur = obj - dd["pure"]
        rows.append({"gw": r["gw"], "run": r["run"], "chosen": a, "chosen_plan": ch["id"], "other": b, "other_plan": o["id"], "obj_lead": round(obj, 3), "pure": round(dd["pure"], 3), "heur": round(heur, 3),
                     "ft": round(dd["ft"], 3), "bench": round(dd["bench"], 3), "vice": round(dd["vice"], 3), "itb": round(dd["itb"], 3), "pen": round(dd["pen"], 3), "f_last": f"{ch['f_last']} vs {o['f_last']}",
                     "pure_sign_agrees": (dd["pure"] > 0) == (obj > 0), "ft_share_of_lead": round(dd["ft"] / obj, 2) if abs(obj) > 1e-9 else None})
df = pd.DataFrame(rows)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 200)
print(df.drop(columns=["chosen_plan", "other_plan"]).to_string(index=False))
df.to_csv(Path(__file__).resolve().parent / "table_objective_lead_decomposition.csv", index=False)
