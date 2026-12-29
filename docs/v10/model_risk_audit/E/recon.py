#!/usr/bin/env python3
"""Workstream E: reconstruct the solver objective of every stored solve from its weeks and the stored forecasts, and re-score under altered heuristic weights.

Read-only on the ledger. Output: CSV/JSON in docs/v10/model_risk_audit/E/.
Objective of one solve (undiscounted 'regular' objective, vendored solver.py lines 846-866):
  J = sum_w [ xp_lineup_w - 4 hits_w + vcw*xP(vice_w) + sum_o bw_o*xP(bench_o,w) + itb*ITB_w - pen*trc_w ] + V(f_last)
with V(s) = cumulative sum of marginal FT values [1.5 (0->1), 2.0, 1.6, 1.3, 1.1] plus V(0)=1.5 (gw_ft_gain telescopes under 'regular').
"""
from __future__ import annotations

import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.home() / "elite-fpl-staging-2/src"))
from elitefpl.decision.evalx import EngineSet  # noqa: E402

OUT = Path.home() / "elite-fpl-staging-2/docs/v10/model_risk_audit/E"
MARG = [1.5, 1.5, 2.0, 1.6, 1.3, 1.1]  # V(0)=1.5 (state-0 offset: constant), then marginals 0->1 .. 4->5
V0 = np.cumsum(MARG)  # V(s), s = 0..5 -> 1.5, 3.0, 5.0, 6.6, 7.9, 9.0
BW = [0.03, 0.21, 0.06, 0.002]
VCW, ITB, PEN, HIT = 0.1, 0.08, 0.2, 4.0


def run_dirs() -> list[Path]:
    L = Path.home() / "elite-fpl-ledger/engine"
    out = sorted(Path(p).parent for p in glob.glob(str(L / "GW*/*/solves.json")))
    return out


def load_es(d: Path) -> EngineSet:
    return EngineSet(pd.read_parquet(d / "engines.parquet"), pd.read_parquet(d / "players.parquet"))


def components(sol: dict, es: EngineSet) -> dict:
    eng = sol.get("engine") or sol["id"].split("|")[0]
    weeks = sol["weeks"]
    pure = vice = bench = itb = trc = 0.0
    fts = []
    for i, w in enumerate(weeks):
        v = es.vec(eng, w["gw"])
        pure += w["xp_lineup"] - HIT * w["hits"]
        vice += float(v.get(w["vice"], 0.0))
        for o, b in enumerate(w["bench_ids"]):
            bench += BW[o] * float(v.get(b, 0.0))
        itb += w["itb_after"]
        chip = str(w.get("chip") or "").upper()
        trc += 0 if chip in ("WC", "FH") else len(w["in"])
        fts.append(int(w["free_transfers"]))
    return {"pure": pure, "vice": vice, "bench": bench, "itb": itb, "trc": trc, "fts": fts, "f_last": fts[-1]}


def main() -> None:
    rows = []
    for d in run_dirs():
        gw = d.parent.name
        rid = d.name
        es = load_es(d)
        sols = json.load(open(d / "solves.json"))
        for s in sols:
            if "objective" not in s or "weeks" not in s:
                continue
            c = components(s, es)
            recon = c["pure"] + VCW * c["vice"] + c["bench"] + ITB * c["itb"] - PEN * c["trc"] + V0[c["f_last"]]
            rows.append({"gw": gw, "run": rid, "id": s["id"], "engine": s["id"].split("|")[0], "tier": s.get("tier"), "kind": (s.get("tags") or {}).get("kind"),
                         "objective": s["objective"], "recon": recon, "err": recon - s["objective"], "gap": s.get("bound_gap_points"), "optimality": s.get("optimality"),
                         "dual": s.get("dual_bound"), **{k: c[k] for k in ("pure", "vice", "bench", "itb", "trc", "f_last")}, "fts": json.dumps(c["fts"]),
                         "first_gw": s["weeks"][0]["gw"], "n_in0": len(s["weeks"][0]["in"]), "hits": sum(w["hits"] for w in s["weeks"]), "chips": "".join(f"{w['chip']}{w['gw']}" for w in s["weeks"] if w.get("chip")),
                         "forced": json.dumps(s.get("forced"))})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "recon_all_solves.csv", index=False)
    print(df.groupby("engine").err.describe())
    print("abs err quantiles", df.err.abs().quantile([0.5, 0.9, 0.99, 1.0]).to_dict())
    print(df.groupby("gw").err.apply(lambda x: x.abs().max()))


if __name__ == "__main__":
    main()
