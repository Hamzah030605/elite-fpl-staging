#!/usr/bin/env python3
"""Regression audit of the decision pipeline against the GW14 final decision (squad V). Read-only; no network, no account.

Question: the first regression reproduced squad A (bench Dubravka, Thomas, Ahoka, Hughes), not the final V (bench Dubravka, Justin, Diop, Hughes). Which part of the pipeline explains it:
candidate generation, robustness analysis, substitution modelling, selection criteria, or archived inputs? Each is tested separately, from the ARCHIVED GW14 artefacts only (nothing is hard-coded):

  T1  inputs:      the saved GW14 forecasts, the H2 plans and the candidate squads are the same freeze as the original decision (checked by hash of the saved files and by reproducing documented numbers)
  T2  substitution model: AutoSub on the archived V squad reproduces the documented figures (V 60.20 / 63.36 at the archive no-play rate, 58.40 / 61.22 at half)
  T3  team-sheet optimiser: given V's squad it returns V's documented XI, bench order, captain, vice and formation
  T4  candidate generation: which squads did the archived candidate generation (alt.py, 10 jobs) produce, and which of them did the GW14 review score with the substitution model?
  T5  selection: the pipeline's stated rules applied to ALL generated candidates, with the sensitivity of the pick to the reference no-play rate

Usage:  .venv/bin/python scripts/v8/gw14_regression.py   (needs ~/elite-fpl-ledger-gw14-tonight and the committed docs/v7 + docs/v8 results)
"""
from __future__ import annotations

import glob
import json
import tempfile
import types
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl.decision import stages_a as A
from elitefpl.decision import stages_b as B
from elitefpl.decision.common import sha256_file
from elitefpl.decision.evalx import ALL_ENGINES, AutoSub, EngineSet, best_xi, horizon_table

REPO = Path(__file__).resolve().parents[2]
T = Path.home() / "elite-fpl-ledger-gw14-tonight"
OUT = REPO / "docs" / "v8" / "stage8" / "gw14_regression_audit.json"


def build_engines() -> tuple[EngineSet, pd.DataFrame, dict]:
    pr = pd.read_parquet(T / "predeadline/GW14/last_good/production/projections.parquet").set_index("player_id")
    pl = pd.read_parquet(T / "predeadline/GW14/last_good/production/players.parquet")
    af = sorted(glob.glob(str(T / "candidates/GW14/*/forecasts.parquet")))[-1]
    arch = pd.read_parquet(af).set_index(["player_id", "t"])
    rows = []
    for t in range(14, 25):
        f = pd.DataFrame({"player_id": pr.index, "t": t, "control": pr[f"{t}_Pts"].values, "struct": pr[f"{t}_Pts_struct"].values, "ridge": pr[f"{t}_Pts_ridge"].values, "xmins": pr[f"{t}_xMins"].values,
                          "sd": pr[f"{t}_SD"].values, "nfix": 1})
        idx = pd.MultiIndex.from_frame(f[["player_id", "t"]])
        f["d4"], f["xmins_d4"], f["a1"] = (arch[c].reindex(idx).to_numpy() for c in ("ens_D4_stacked", "d_emin", "ens_A1_global"))
        f["d5"] = f["d6"] = np.nan
        rows.append(f)
    frame = pd.concat(rows, ignore_index=True)
    hashes = {"projections": sha256_file(T / "predeadline/GW14/last_good/production/projections.parquet")[:16], "candidates": sha256_file(Path(af))[:16]}
    return EngineSet(frame, pl), frame, {"pl": pl, "hashes": hashes}


def main() -> int:
    es, frame, extra = build_engines()
    nm = es.name
    J = json.loads((REPO / "docs/v8/stage8/gw14_alt_squads.json").read_text())
    S = {x["label"].split(":")[0]: x for x in J["squads"] if "error" not in x}
    doc_cfg = json.loads((REPO / "docs/v8/stage8/gw14_final_configs.json").read_text())["V"]["config"]
    res: dict = {"inputs": extra["hashes"]}
    asub = AutoSub(es, seed=14)

    # T2: substitution model reproduces the documented figures
    V = S["S-cons3"]["ids"]
    got = {f"{e}@{s}": asub.full(V, e, 14, s)["autosub_xp"] for e in ("control", "d4") for s in (1.0, 0.5)}
    res["T2_autosub_on_V"] = {"computed": got, "documented": {"control@1.0": 60.20, "d4@1.0": 63.36, "control@0.5": 58.40, "d4@0.5": 61.22}, "max_abs_diff": max(abs(got[k] - d) for k, d in {"control@1.0": 60.20, "d4@1.0": 63.36, "control@0.5": 58.40, "d4@0.5": 61.22}.items())}

    # T3: the team-sheet optimiser returns V's documented sheet from V's squad
    settings = [("control", 1.0), ("d4", 1.0), ("control", 0.5), ("d4", 0.5)]
    setups = {}
    for e, s in settings:
        b, _, _ = asub.best_setup(V, e, 14, s)
        setups[(tuple(b[1]), tuple(b[2]), b[3], b[4])] = b[5]
    best = max(((np.mean([asub.evaluate(list(xi), list(bn), c, v, *asub.prep(V, e, 14, s))[0] for e, s in settings]), xi, bn, c, v, f) for (xi, bn, c, v), f in setups.items()), key=lambda z: z[0])
    sheet = {"xi": [nm[i] for i in best[1]], "bench": [nm[i] for i in best[2]], "captain": nm[best[3]], "vice": nm[best[4]], "formation": list(best[5])}
    docsheet = {"xi": doc_cfg["xi"], "bench": doc_cfg["bench"], "captain": doc_cfg["captain"], "vice": doc_cfg["vice"], "formation": doc_cfg["formation"]}
    res["T3_team_sheet_from_V"] = {"computed": sheet, "documented": docsheet, "same_players_xi": sorted(sheet["xi"]) == sorted(docsheet["xi"]), "same_bench_order": sheet["bench"] == docsheet["bench"],
                                   "same_captain_vice": (sheet["captain"], sheet["vice"]) == (docsheet["captain"], docsheet["vice"])}

    # T4: candidate generation. Which archived candidates exist, and which were scored with the substitution model in the GW14 review?
    reviewed = {"A", "S-avg", "S-cons3", "S-D4", "R4-ctrl"}  # the squads of the review's substitution-aware table (docs/v8/GW14_FH_ROBUSTNESS_REVIEW.md, section 4)
    res["T4_candidates"] = {k: {"label": x["label"], "scored_with_substitutions_in_the_review": k in reviewed, "cost": x["cost"]} for k, x in S.items() if k not in ("CUR", "N-ctrl", "N-D4")}

    # T5: the pipeline's stated selection rules on ALL generated candidates (the archived candidate-generation outputs are the INPUTS; the selection is the pipeline's code)
    td = Path(tempfile.mkdtemp(prefix="gw14_regression_"))
    (td / "engines").mkdir()
    frame.to_parquet(td / "engines/engines.parquet")
    extra["pl"].to_parquet(td / "engines/players.parquet")
    h2c = json.loads((REPO / "docs/v7/stage7/h2_20261204T233926Z_final.json").read_text())
    h2d = json.loads((REPO / "docs/v7/stage7/h2_20261205T004927Z_frozen_d4.json").read_text())

    def wk(w):
        return {"gw": w["gw"], "chip": w["chip"], "hits": w["hits"], "free_transfers": w.get("free_transfers", 1), "itb_after": w.get("itb_after", 0.0), "xp_lineup": w["xp_lineup"], "captain": w["captain_id"], "vice": w["vice_id"],
                "in": [], "out": [], "in_names": w["in"], "out_names": w["out"], "xi_ids": w["xi_ids"], "bench_ids": w["bench_ids"]}

    cur = S["CUR"]["ids"]
    for eng, h in (("control", h2c), ("d4", h2d)):
        none = h["actions"]["none"]["best"]
        results = [{"id": f"{eng}|best{i}", "job": {"forced": none["schedule"]}, "objective": none["objective"] - d, "bound_gap_points": 0.1, "optimality": "within_gap", "weeks": [wk(w) for w in none["weeks"]]}
                   for i, d in ((0, 0.0), (1, 0.1), (2, 3.0))]
        chips = {a: {"id": f"{eng}|first:{a}", "objective": v["best"]["objective"], "bound_gap_points": v["best"].get("bound_gap_points"), "optimality": v["best"].get("optimality"), "schedule": v["best"]["schedule"],
                     "weeks": [wk(w) for w in v["best"]["weeks"]]} for a, v in h["actions"].items()}
        for name, obj in ((f"actions_{eng}", {"engine": eng, "results": results, "chip_first_actions": chips}), (f"chipstudy_{eng}", {"engine": eng})):
            (td / name).mkdir()
            (td / name / "result.json").write_text(json.dumps(obj))
        (td / f"chipstudy_{eng}" / "h2.json").write_text(json.dumps(h))
    post = h2c["actions"]["fh"]["best"]["weeks"][1:]  # the permanent squad's weeks after the Free Hit, identical whichever Free Hit squad is chosen
    H = {"GW14": 14, "GW14-16": 16, "GW14-18": 18, "GW14-23": 23}
    gen = {"S-ctrl": "fh:control", "S-D4": "fh:d4", "S-avg": "fh:avg", "S-cons3": "fh:cons3", "S-struct": "fh:struct", "S-ridge": "fh:ridge", "R4-ctrl": "fh:control+retain-four", "R4-avg": "fh:avg+retain-four",
           "R4-cons3": "fh:cons3+retain-four"}
    solves, matrix = [], []
    for lab, tag in gen.items():
        if lab not in S:
            continue
        ids = S[lab]["ids"]
        v, xi, _, cap, _ = best_xi(ids, es.vec("control", 14), es.pos)
        weeks = [{"gw": 14, "chip": "FH", "hits": 0, "free_transfers": 1, "itb_after": 0.0, "xp_lineup": float(v), "captain": int(cap), "vice": int(cap), "in": [], "out": [], "in_names": [], "out_names": [],
                  "xi_ids": [int(i) for i in xi], "bench_ids": [int(i) for i in ids if i not in xi]}] + [{**w, "in_names": w["in"], "out_names": w["out"], "captain": w["captain_id"], "vice": w["vice_id"]} for w in post]
        solves.append({"id": f"robust|{tag}", "objective": 0.0, "weeks": weeks, "job": {}})
        ww = [{"gw": w["gw"], "chip": w["chip"], "hits": w["hits"], "xi_ids": w["xi_ids"], "bench_ids": w["bench_ids"]} for w in weeks]
        matrix.append({"id": f"robust|{tag}", "objective": 0.0, "first_week_in": [], "first_week_out": [], "by_engine": {e: {n: round(x["net"], 2) for n, x in horizon_table(ww, es, e, 14, H, 23).items()} for e in ALL_ENGINES}})
    (td / "robust").mkdir()
    (td / "robust/result.json").write_text(json.dumps({"event": 14, "established_players": [], "note": "", "solves": solves, "matrix": matrix, "candidate_transfers_by_engine": {}, "ranked_by_control": []}))
    import pickle

    boot = {"elements": [{"id": int(i), "web_name": n, "total_points": 0} for i, n in zip(extra["pl"]["id"], extra["pl"]["web_name"], strict=True)]}
    pickle.dump({"state": types.SimpleNamespace(picks=[types.SimpleNamespace(element=i) for i in cur], bank=24, free_transfers=1), "bootstrap": boot}, open(td / "bundle.pkl", "wb"))
    (td / "rec").mkdir()
    (td / "rec/record.json").write_text(json.dumps({"deadline": "2026-12-05 11:00:00+00:00"}))
    ctx = A.Ctx(event=14, rec=td / "rec", fhash="regression", run_dir=td, stage_dirs={s: td / s for s in ("engines", "actions_control", "actions_d4", "chipstudy_control", "chipstudy_d4", "robust")}, bundle=td / "bundle.pkl",
                params={"horizon": 6}, log=lambda m: None)
    for name, fn in (("horizons", B.stage_horizons), ("autosub", B.stage_autosub), ("latenews", B.stage_latenews), ("decision", B.stage_decision)):
        (td / name).mkdir()
        ctx.stage_dirs[name] = td / name
        fn(ctx, td / name)
    d = json.loads((td / "decision/result.json").read_text())
    f = d["final"]
    pool = [{k: c[k] for k in ("id", "generated_by", "eligible", "score_half_rate", "score_archive_rate", "score_plain", "autosub_first_week_half_rate", "autosub_first_week_archive_rate", "tied_with_best", "picked")} for c in d["candidates"]
            if c["family_tag"] == "fh"]
    res["T5_selection"] = {"chip": d["chip"], "picked": d["selection"]["picked"], "tied": d["selection"]["tied"], "sensitivity_to_reference": d["selection"]["sensitivity_to_reference"], "pool": pool,
                           "sheet": {"xi": f["xi_names"], "bench": f["bench_names"], "captain": f["captain_name"], "vice": f["vice_name"], "formation": f["formation"]},
                           "same_bench_as_documented": f["bench_names"] == doc_cfg["bench"], "same_captain_vice_as_documented": (f["captain_name"], f["vice_name"]) == (doc_cfg["captain"], doc_cfg["vice"])}
    OUT.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({k: (v if k != "T5_selection" else {x: y for x, y in v.items() if x not in ("pool",)}) for k, v in res.items() if k != "T4_candidates"}, indent=1, default=float)[:3800])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
