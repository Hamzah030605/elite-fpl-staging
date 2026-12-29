#!/usr/bin/env python3
"""Workstream E: how often does the recommended strategy change when the hand-set heuristic weights change?

Stored plans are re-scored (NOT re-optimised) under altered weights, using the exact reconstruction of the solver objective (recon.py, max |err| 5e-5).
A plan optimal under the default weights is only a lower bound on what a re-solve under the new weights would find, so a flip found here is real
(the alternative plan is at least that good under the new weights) while 'no flip' is inconclusive about the re-optimised answer.

Chip rule  : engine/plan.py chip_pick on families rebuilt from re-scored control schedule solves (UB carried as LB + original gap; approximation stated).
Squad rule : engine/plan.py select_squad on re-scored candidates (score = window_mean + FT*f_last + ITB*itb_last + autosub adjustment; adjustment is backed out from the stored score).
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path.home() / "elite-fpl-staging-2/src"))
from elitefpl.decision.evalx import EngineSet, plan_values  # noqa: E402
from elitefpl.engine import plan as P  # noqa: E402
from elitefpl.engine.evaluate import SCORE_ENGINES  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recon as RC  # noqa: E402

OUT = RC.OUT
SHAPES = {"solver": [1.5, 2.0, 1.6, 1.3, 1.1], "linear": [1.5] * 5, "S31": [1.5, 2.63, 1.34, 0.85, 1.05]}  # S31: Stage 3 S3.1 median estimates of the marginal value of the 2nd..5th banked transfer
DEF = dict(ftscale=1.0, shape="solver", term=5, itb=0.08, bench=1.0, vice=0.1, pen=0.2)


def ftv(theta: dict, fts: list[int]) -> float:
    j = min(theta["term"], len(fts)) - 1
    f = fts[j]
    return theta["ftscale"] * float(sum(SHAPES[theta["shape"]][:f]))


def J(theta: dict, c: dict) -> float:
    return c["pure"] + theta["vice"] * c["vice"] + theta["bench"] * c["bench"] + theta["itb"] * c["itb"] - theta["pen"] * c["trc"] + ftv(theta, c["fts"])


def first_action(forced: dict, g0: int) -> str:
    return next((c for c in P.CHIPS if (forced or {}).get(c) == g0), "none")


def load_run(d: Path) -> dict:
    es = RC.load_es(d)
    sols = json.load(open(d / "solves.json"))
    rec = json.load(open(d / "recommendation.json"))
    rows = []
    for s in sols:
        if "objective" not in s or "weeks" not in s:
            continue
        c = RC.components(s, es)
        c.update(id=s["id"], engine=s["id"].split("|")[0], tier=s.get("tier"), kind=(s.get("tags") or {}).get("kind"), obj=s["objective"], forced=s.get("forced") or {}, g0=s["weeks"][0]["gw"],
                 gap=max(0.0, (P.upper(s) - s["objective"]) if s.get("objective") is not None else 0.0), weeks=s["weeks"], itb_last=s["weeks"][-1]["itb_after"], n_in0=len(s["weeks"][0]["in"]),
                 hits0=s["weeks"][0]["hits"])
        rows.append(c)
    return {"dir": d, "gw": d.parent.name, "run": d.name, "es": es, "rec": rec, "solves": rows}


def families_theta(run: dict, theta: dict, engine: str = "control") -> dict:
    """merge_best + families of engine/plan.py on re-scored solves: LB = best plan over tiers; UB = the full-tier bound (re-scored plan + its original gap), never below LB."""
    byid: dict = {}
    for c in run["solves"]:
        if c["engine"] != engine or c["kind"] != "schedule":
            continue
        byid.setdefault(c["id"], []).append((c["tier"], J(theta, c), c["gap"], c))
    fam: dict = {}
    for rid, rows in byid.items():
        lb = max(r[1] for r in rows)
        best = max(rows, key=lambda r: r[1])
        fulls = [r for r in rows if r[0] == "full"]
        ub_full = max(r[1] + r[2] for r in fulls) if fulls else None
        ub_scr = min(r[1] + r[2] for r in rows if r[0] != "full") if any(r[0] != "full" for r in rows) else None
        if fulls and ub_scr is not None:
            ub = ub_full  # a full-pool bound replaces the screen's
        else:
            ub = ub_full if ub_full is not None else ub_scr
        ub = max(ub, lb)
        c = best[3]
        a = first_action(c["forced"], c["g0"])
        fam.setdefault(a, []).append({"id": rid, "LB": lb, "UB": ub, "tier": "full" if fulls else "screen", "forced": c["forced"], "c": c})
    out = {}
    for a, rows in fam.items():
        full = [x for x in rows if x["tier"] == "full"] or rows
        b = max(full, key=lambda x: x["LB"])
        out[a] = {"best": b, "LB": b["LB"], "UB": max(x["UB"] for x in full), "n": len(rows)}
    return out


def chip_decision(run: dict, theta: dict) -> dict:
    fam = families_theta(run, theta)
    if "none" not in fam:
        return {"action": None}
    action, tied, margins = P.chip_pick(fam)
    argmax = max(fam, key=lambda a: fam[a]["LB"])
    return {"action": action, "tied": tied, "argmax": argmax, "best_id": fam[action]["best"]["id"], "LB": {a: round(f["LB"], 3) for a, f in fam.items()}, "margins": margins,
            "none_best_id": fam["none"]["best"]["id"]}


def label_to_solve(run: dict, label: str) -> dict | None:
    rec = run["rec"]
    ids = {c["id"]: c for c in run["solves"]}
    # full-tier entry preferred
    full = {}
    for c in run["solves"]:
        if c["tier"] == "full" or c["id"] not in full:
            full[c["id"]] = c
    if ":best " in label:
        eng, fam = label.split(":best ")
        f = rec["families"].get(eng, {}).get(fam)
        if f is None:
            return None
        return full.get(f"{eng}|{f['schedule']}")
    return full.get(label)


def candidates(run: dict) -> list[dict]:
    es: EngineSet = run["es"]
    out = []
    for rc in run["rec"]["candidates"]:
        s = label_to_solve(run, rc["label"])
        if s is None:
            continue
        pv = [plan_values(s["weeks"], es, e)["net"] for e in SCORE_ENGINES]
        wm = float(np.mean(pv))
        f_last = s["fts"][-1]
        term0 = 1.5 * f_last + 0.08 * s["itb_last"]
        adj = rc["score"] - wm - term0
        match = abs(s["pure"] - rc["pure"]) < 5e-3
        out.append({"label": rc["label"], "family": rc["family"], "eligible": rc["eligible"], "gens": rc["gens"], "stored_score": rc["score"], "wm": wm, "f_last": f_last, "itb_last": s["itb_last"],
                    "adj": adj, "hits": s["hits0"], "n_in": s["n_in0"], "in": tuple(rc["in"]), "pure": s["pure"], "match": match, "retained": 0})
    return out


def squad_decision(cands: list[dict], action: str, ft_scale: float, itb: float, kappa: float, tie: float) -> dict | None:
    pool = [dict(c, score=c["wm"] + 1.5 * ft_scale * c["f_last"] + itb * c["itb_last"] + kappa * c["adj"]) for c in cands if c["eligible"] and c["family"] == action]
    if not pool:
        return None
    best = max(c["score"] for c in pool)
    tied = [c for c in pool if c["score"] >= best - tie]
    rebuild = action in ("wc", "fh")
    tied.sort(key=lambda c: (c["hits"], 0 if rebuild else c["n_in"], -len(c["gens"]), -c["retained"], -c["score"]))
    t = tied[0]
    return {"label": t["label"], "in": t["in"], "n_tied": len(tied), "score": t["score"]}


def main() -> None:
    runs = [load_run(d) for d in RC.run_dirs()]
    summ = []
    # ------------------------------------------------------------ baseline check
    for r in runs:
        base = chip_decision(r, DEF)
        r["base"] = base
        actual = r["rec"]["action"]["family"]
        print(r["gw"], r["run"], "baseline action", base["action"], "actual", actual, "LB", base["LB"], "argmax", base["argmax"])
    # ------------------------------------------------------------ parameter scans (one at a time) + all-off + factorial
    scans = {"ftscale": [0.0, 0.5, 1.0, 2.0], "shape": list(SHAPES), "term": [5, 4, 3, 2], "itb": [0.0, 0.08, 0.3], "bench": [0.0, 1.0, 2.0], "vice": [0.0, 0.1, 0.2], "pen": [0.0, 0.2, 0.4]}
    rows = []
    for r in runs:
        b = r["base"]
        for name, vals in scans.items():
            for v in vals:
                th = dict(DEF, **{name: v})
                d = chip_decision(r, th)
                rows.append({"gw": r["gw"], "run": r["run"], "param": name, "value": v, "action": d["action"], "base_action": b["action"], "flip": d["action"] != b["action"], "argmax": d["argmax"],
                             "argmax_flip": d["argmax"] != b["argmax"], "best_id": d["best_id"], "plan_flip": d["best_id"] != b["best_id"], "LB": json.dumps(d["LB"])})
        th0 = dict(ftscale=0.0, shape="solver", term=5, itb=0.0, bench=0.0, vice=0.0, pen=0.0)
        d = chip_decision(r, th0)
        rows.append({"gw": r["gw"], "run": r["run"], "param": "ALL_HEURISTICS_OFF(pure points)", "value": 0, "action": d["action"], "base_action": b["action"], "flip": d["action"] != b["action"], "argmax": d["argmax"],
                     "argmax_flip": d["argmax"] != b["argmax"], "best_id": d["best_id"], "plan_flip": d["best_id"] != b["best_id"], "LB": json.dumps(d["LB"])})
    sc = pd.DataFrame(rows)
    sc.to_csv(OUT / "chip_rule_scans.csv", index=False)
    # factorial
    grid = list(itertools.product([0.0, 0.5, 1.0, 2.0], list(SHAPES), [5, 3], [0.0, 0.08, 0.3], [0.0, 1.0, 2.0], [0.0, 0.1, 0.2], [0.0, 0.2, 0.4]))
    frows = []
    for r in runs:
        b = r["base"]
        for (c, sh, tm, itb, bn, vc, pn) in grid:
            th = dict(ftscale=c, shape=sh, term=tm, itb=itb, bench=bn, vice=vc, pen=pn)
            d = chip_decision(r, th)
            frows.append({"gw": r["gw"], "run": r["run"], "flip": d["action"] != b["action"], "argmax_flip": d["argmax"] != b["argmax"], "plan_flip": d["best_id"] != b["best_id"], **{k: v for k, v in th.items()}})
    fd = pd.DataFrame(frows)
    fd.to_csv(OUT / "chip_rule_factorial.csv.gz", index=False)
    print("factorial combos", len(grid))
    print(fd.groupby(["gw", "run"])[["flip", "argmax_flip", "plan_flip"]].mean().round(3))
    print(fd.groupby("gw")[["flip", "argmax_flip", "plan_flip"]].mean().round(3))
    # marginal effect of each weight on the flip share (factorial)
    me = []
    for p in ["ftscale", "shape", "term", "itb", "bench", "vice", "pen"]:
        g = fd.groupby(["gw", p]).flip.mean().unstack(p)
        me.append((p, g.round(3)))
        print(p); print(g.round(3))
    # ------------------------------------------------------------ squad rule
    sq = []
    for r in runs:
        cands = candidates(r)
        r["cands"] = cands
        print(r["gw"], r["run"], "cands matched", sum(c["match"] for c in cands), "/", len(cands), "adj range", round(min(c["adj"] for c in cands), 3), round(max(c["adj"] for c in cands), 3))
        base_action = r["base"]["action"]
        bsq = squad_decision(cands, base_action, 1.0, 0.08, 1.0, 0.5)
        actual_in = [x["out"] + ">" + x["in"] for x in []]
        for ft, itb, kappa, tie in itertools.product([0.0, 0.5, 1.0, 2.0], [0.0, 0.08, 0.3], [0.0, 1.0], [0.0, 0.25, 0.5, 1.0]):
            for act_mode in ("fixed", "theta"):
                if act_mode == "fixed":
                    action = base_action
                else:
                    th = dict(DEF, ftscale=ft, itb=itb)
                    action = chip_decision(r, th)["action"]
                d = squad_decision(cands, action, ft, itb, kappa, tie)
                sq.append({"gw": r["gw"], "run": r["run"], "ft": ft, "itb": itb, "kappa": kappa, "tie": tie, "act_mode": act_mode, "action": action, "base_action": base_action,
                           "pick": d["label"] if d else None, "pick_in": json.dumps(d["in"]) if d else None, "base_pick": bsq["label"] if bsq else None, "base_in": json.dumps(bsq["in"]) if bsq else None,
                           "flip_pick": (d is None) or (bsq is None) or (d["in"] != bsq["in"]) or action != base_action, "n_tied": d["n_tied"] if d else None})
    sqd = pd.DataFrame(sq)
    sqd.to_csv(OUT / "squad_rule_grid.csv.gz", index=False)
    print(sqd.groupby(["gw", "run", "act_mode"]).flip_pick.mean().round(3))
    pd.DataFrame([{"gw": r["gw"], "run": r["run"], **c} for r in runs for c in r["cands"]]).to_csv(OUT / "candidates_rescored.csv", index=False)
    sc.to_pickle(OUT / "_sc.pkl")


if __name__ == "__main__":
    main()
