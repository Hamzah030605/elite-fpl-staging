"""Decision-pipeline stages, part B: horizons, robustness, automatic substitutions, late news, the decision rule, live verification (read-only)."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime

import numpy as np

from elitefpl import config
from elitefpl.decision import engines as E
from elitefpl.decision.common import POS, jdump
from elitefpl.decision.evalx import (
    ALL_ENGINES,
    AutoSub,
    EngineSet,
    best_xi,
    horizon_table,
    plan_values,
    squad_diff_sd,
)
from elitefpl.decision.stages_a import Ctx

SOLVER_FT_VALUE, SOLVER_ITB_VALUE = 1.5, 0.08  # the solver's own terminal heuristics (ft_value default; DEFAULT_OPTIONS itb_value): reported, never added to forecast-backed numbers
TIE = 0.30  # objective points: within the solver's stated tolerance and far inside model noise (RMSE 2.7 per player-gameweek)


def horizons(k: int) -> dict[str, int]:
    return {f"GW{k}": k, f"GW{k}-{k + 2}": k + 2, f"GW{k}-{k + 4}": k + 4, f"GW{k}-{k + 9}": k + 9}


def family(pid: str) -> str:
    tail = pid.split("|", 1)[1]
    if tail.startswith("tc15:"):
        return "Triple Captain + " + family("x|" + tail[5:])
    if tail.startswith(("wc:", "fh:")):
        kind, rest = tail.split(":", 1)
        return ("Wildcard" if kind == "wc" else "Free Hit") + f" squad, optimised on {rest}"
    if tail.startswith("best1:"):
        return f"1 transfer (best), optimised on {tail.split(':', 1)[1]}"
    if tail.startswith("best"):
        return {"best0": "roll", "best1": "1 transfer (best)", "best2": "2 transfers (-4)", "best3": "3 transfers (-8)"}[tail]
    if tail.startswith("out:"):
        return "1 transfer (forced out)"
    if tail.startswith("swap:"):
        return "1 transfer (exact swap)"
    if tail.startswith("pair-out"):
        return "2 transfers (-4)"
    if tail.startswith("triple-out"):
        return "3 transfers (-8)"
    if tail.startswith("first:"):
        return {"none": "no chip (H2 best)", "wc": "Wildcard", "tc": "Triple Captain", "bb": "Bench Boost", "fh": "Free Hit"}[tail.split(":")[1]]
    return tail.split(":")[0]


CONSENSUS = {"avg": ["control", "d4"], "cons3": ["control", "d4", "ridge"]}
SQUAD_TIE = 0.5  # score points: squads differing in four to five starters have a one-week SD of 6-9 points and a model RMSE of 2.7 per player-gameweek, so gaps of a few tenths are not resolvable


def generated_by(cid: str) -> list[str]:
    """The engines whose forecasts selected this candidate (optimiser's-curse bookkeeping): a squad's own generating engines flatter it, so single-challenger optima are sensitivity evidence only.
    Ids look like ``control|best0``, ``robust|wc:avg``, ``robust|wc:control+exclude:Hill``, ``robust|best1:cons3``, ``robust|tc15:best1:avg``."""
    head, tail = cid.split("|", 1)
    if head in ("control", "d4"):
        return [head]
    if tail.startswith("tc15:"):
        tail = tail[5:]
    parts = tail.split(":")
    eng = (parts[1] if parts[0] in ("wc", "fh", "best1") and len(parts) > 1 else parts[0]).split("+")[0]
    return list(CONSENSUS.get(eng, [eng]))


def family_tag(cid: str) -> str:
    tail = cid.split("|", 1)[1]
    if tail.startswith("tc15:") or tail == "first:tc":
        return "tc"
    if tail.startswith("wc:") or tail == "first:wc":
        return "wc"
    if tail.startswith("fh:") or tail == "first:fh":
        return "fh"
    return "bb" if tail == "first:bb" else "none"


def collect_plans(actions: dict, eng: str) -> list[dict]:
    out = []
    for r in actions["results"]:
        if "objective" not in r:
            continue
        out.append({"id": r["id"], "solve_engine": eng, "family": family(r["id"]), "label": r["id"].split("|", 1)[1], "objective": r["objective"], "bound_gap_points": r.get("bound_gap_points"),
                    "optimality": r.get("optimality"), "refined": bool(r.get("refined")), "schedule": r["job"].get("forced"), "weeks": r["weeks"]})
    for a, c in actions["chip_first_actions"].items():
        out.append({"id": c["id"], "solve_engine": eng, "family": family(c["id"]), "label": f"first:{a}", "objective": c["objective"], "bound_gap_points": c.get("bound_gap_points"), "optimality": c.get("optimality"),
                    "refined": True, "schedule": c["schedule"], "weeks": c["weeks"]})
    return out


def first_week(p: dict, names: dict) -> dict:
    w = p["weeks"][0]
    return {"chip": (w.get("chip") or None) and str(w["chip"]).upper(), "in": w.get("in_names") or [], "out": w.get("out_names") or [], "hits": w["hits"], "free_transfers": w["free_transfers"],
            "itb_after": w["itb_after"], "captain": names.get(w["captain"]) if isinstance(w["captain"], int) else w["captain"]}


# ---------------------------------------------------------------------------------------------- horizons (forecast-backed) and continuation scenarios
def stage_horizons(ctx: Ctx, out) -> dict:
    """Cumulative expected NET points of every first action over GW k, k..k+2, k..k+4 (the optimised window), k..k+9 (the end-of-window squad held with saved forecasts, no transfers or chips) under
    every engine; the solver objective (with its heuristic terms) and the end state (free transfers, bank) are kept separate. GW k+10..38 has no forecast: only scenarios (differences)."""
    es, k = ctx.engines(), ctx.event
    H = horizons(k)
    boot = E.load_bundle(ctx.bundle)["bootstrap"]
    names = {e["id"]: e["web_name"] for e in boot["elements"]}
    rows = []
    plans_by_id: dict[str, list] = {}
    for eng in ("control", "d4"):
        for p in collect_plans(ctx.upj(f"actions_{eng}"), eng):
            plans_by_id.setdefault(p["id"], []).append(p)
            ends = p["weeks"][-1]
            row = {key: p[key] for key in ("id", "solve_engine", "family", "label", "objective", "bound_gap_points", "optimality", "refined", "schedule")}
            row["first_week"] = first_week(p, names)
            row["end_state"] = {"free_transfers": ends["free_transfers"], "itb_after": ends["itb_after"], "gw": ends["gw"]}
            row["solver_terminal_terms_assumed"] = round(SOLVER_FT_VALUE * ends["free_transfers"] + SOLVER_ITB_VALUE * ends["itb_after"], 2)
            ww = [{"gw": w["gw"], "chip": w.get("chip"), "hits": w["hits"], "xi_ids": w["xi_ids"], "bench_ids": w["bench_ids"]} for w in p["weeks"]]
            row["by_engine"] = {e: horizon_table(ww, es, e, k, H, k + 9) for e in ALL_ENGINES}
            row["squad_gw_k"] = list(p["weeks"][0]["xi_ids"]) + list(p["weeks"][0]["bench_ids"])
            rows.append(row)
    # differences versus the roll of the same solve engine, plus continuation scenarios (persistence of the GW k+5..k+9 per-week difference over GW k+10..38)
    n_tail = 38 - (k + 9)
    for r in rows:
        base = next(x for x in rows if x["solve_engine"] == r["solve_engine"] and x["label"] == "best0")
        r["vs_roll"] = {}
        for e in ALL_ENGINES:
            d = {h: r["by_engine"][e][h]["net"] - base["by_engine"][e][h]["net"] for h in H}
            late = (d[f"GW{k}-{k + 9}"] - d[f"GW{k}-{k + 4}"]) / 5.0
            d[f"scenario_GW{k}-38"] = {f"persist_{int(p * 100)}pct": d[f"GW{k}-{k + 9}"] + p * late * n_tail for p in (0.0, 0.5, 1.0)}
            r["vs_roll"][e] = d
        r["vs_roll_objective"] = r["objective"] - base["objective"]
        # model uncertainty: independent-player normal approximation of the difference to the roll (SD of the sum over the optimised weeks)
        var1 = var5 = 0.0
        pw, bw = next(p for p in plans_by_id[r["id"]])["weeks"], next(p for p in plans_by_id[base["id"]])["weeks"]
        for i, (wa, wb) in enumerate(zip(pw, bw, strict=True)):
            v = squad_diff_sd(best_xi(wa["xi_ids"] + wa["bench_ids"], es.vec("control", wa["gw"]), es.pos)[1], best_xi(wb["xi_ids"] + wb["bench_ids"], es.vec("control", wb["gw"]), es.pos)[1], es.sd(wa["gw"])) ** 2
            var5 += v
            var1 += v if i == 0 else 0.0
        d1, d5 = r["vs_roll"]["control"][f"GW{k}"], r["vs_roll"]["control"][f"GW{k}-{k + 4}"]
        r["uncertainty"] = {"sd_gw_k": var1 ** 0.5, "sd_k_to_k4": var5 ** 0.5, "p_better_gw_k": phi(d1 / (var1 ** 0.5)) if var1 > 0 else None, "p_better_k_to_k4": phi(d5 / (var5 ** 0.5)) if var5 > 0 else None}
    res = {"event": k, "horizons": H, "continuation": {"weeks_without_forecast": n_tail, "assumption": f"difference in per-gameweek expected points of the held squads over GW{k + 5}-{k + 9} persists at 0%, 50% or 100% over GW{k + 10}-38; "
           f"second-half chips are a fresh identical set; no forecasts exist beyond GW{k + 9}"}, "plans": rows,
           "labels": {"forecast_backed": f"GW{k}..GW{k + 4} (optimised plan, saved forecasts) and GW{k + 5}..{k + 9} (squad held)", "scenario": f"GW{k + 10}-38 (persistence assumptions)",
                      "solver_terms": "objective includes bench weights, free-transfer and bank heuristics; terminal terms shown separately"}}
    jdump(res, out / "result.json")
    return res


# ---------------------------------------------------------------------------------------------- robustness (solves + cross evaluation)
def established(bundle: dict, es: EngineSet, k: int, top: int = 8) -> list[int]:
    """Established high performers in the current squad: >=80 expected minutes and a top share of season points among the squad."""
    pl = es.players
    rows = []
    for p in bundle["state"].picks:
        i = p.element
        if float(es.mins("control", k).get(i, 0)) >= 80:
            rows.append((float(pl.loc[i, "total_points"]) if "total_points" in pl.columns else 0.0, i))
    rows.sort(reverse=True)
    return [i for _, i in rows[:top]]


def stage_robust(ctx: Ctx, out) -> dict:
    from elitefpl.decision import solve as S

    es, k, h = ctx.engines(), ctx.event, ctx.params["horizon"]
    bundle = E.load_bundle(ctx.bundle)
    el = {e["id"]: e for e in bundle["bootstrap"]["elements"]}
    h2 = ctx.upj("chipstudy_control", "h2.json")
    s_none = h2["actions"]["none"]["best"]["schedule"]
    jobs = []
    base = {"horizon": h, "secs": 120, "gap": 0.005}
    wc_ok = "wc" in h2["actions"]
    if wc_ok:
        s_wc = h2["actions"]["wc"]["best"]["schedule"]
        for eng in ("avg", "cons3", "struct", "ridge", "d5", "d6"):
            jobs.append({**base, "id": f"robust|wc:{eng}", "engine": eng, "forced": s_wc})
        est = established(bundle, es, k)
        jobs.append({**base, "id": "robust|wc:control+retain-established", "engine": "control", "forced": s_wc, "locked": est})
        ctl_wc = h2["actions"]["wc"]["best"]["weeks"][0]
        incoming = [x for x in ctl_wc["xi_ids"] + ctl_wc["bench_ids"] if x not in {p.element for p in bundle["state"].picks}]
        for i in sorted(incoming, key=lambda i: -float(es.vec("control", k).get(i, 0)))[:3]:
            jobs.append({**base, "id": f"robust|wc:control+exclude:{el[i]['web_name']}", "engine": "control", "forced": s_wc, "banned": [i]})
    for eng in ("avg", "cons3", "struct", "ridge", "d5", "d6"):
        jobs.append({**base, "id": f"robust|best1:{eng}", "engine": eng, "forced": s_none, "num_transfers": 1})
    if "tc" in h2["actions"]:  # the Triple Captain family needs its own consensus candidates (transfers evaluated with the chip played), or the consensus-eligibility rule has nothing to choose from there
        s_tc = h2["actions"]["tc"]["best"]["schedule"]
        for eng in ("avg", "cons3", "struct", "ridge"):
            jobs.append({**base, "id": f"robust|tc15:best1:{eng}", "engine": eng, "forced": s_tc, "num_transfers": 1})
    ctx.log(f"robust: {len(jobs)} solves")
    res = S.run_jobs(jobs, ctx.bundle, ctx.up("engines"), workers=ctx.params.get("workers", 3), log=ctx.log)
    plans = []
    for r in res:
        if "objective" in r:
            plans.append({"id": r["id"], "objective": r["objective"], "bound_gap_points": r.get("bound_gap_points"), "optimality": r.get("optimality"), "job": r["job"], "weeks": r["weeks"]})
    # cross evaluation of every squad found (the GW k squad of each plan) under every engine, k..k+4
    H = horizons(k)
    mat = []
    for p in plans:
        ww = [{"gw": w["gw"], "chip": w.get("chip"), "hits": w["hits"], "xi_ids": w["xi_ids"], "bench_ids": w["bench_ids"]} for w in p["weeks"]]
        row = {"id": p["id"], "objective": p["objective"], "first_week_in": p["weeks"][0]["in_names"], "first_week_out": p["weeks"][0]["out_names"], "chip_gw_k": p["weeks"][0].get("chip"),
               "by_engine": {e: {n: round(v["net"], 2) for n, v in horizon_table(ww, es, e, k, H, k + 9).items()} for e in ALL_ENGINES}}
        mat.append(row)
    # the independently optimised control and D4 first-week actions (roll, best 1-3 transfers, the best exact swaps) and the chip study's plans, for the same matrix
    for eng in ("control", "d4"):
        a = ctx.upj(f"actions_{eng}")
        okr = [r for r in a["results"] if "objective" in r]
        swaps = sorted((r for r in okr if r["id"].split("|", 1)[1].startswith("swap:")), key=lambda r: -r["objective"])[:4]
        for r in [x for x in okr if x["id"].split("|", 1)[1] in ("best0", "best1", "best2", "best3")] + swaps:
            ww = [{"gw": w["gw"], "chip": w.get("chip"), "hits": w["hits"], "xi_ids": w["xi_ids"], "bench_ids": w["bench_ids"]} for w in r["weeks"]]
            mat.append({"id": r["id"], "objective": r["objective"], "first_week_in": r["weeks"][0]["in_names"], "first_week_out": r["weeks"][0]["out_names"], "chip_gw_k": r["weeks"][0].get("chip"),
                        "by_engine": {e: {n: round(v["net"], 2) for n, v in horizon_table(ww, es, e, k, H, k + 9).items()} for e in ALL_ENGINES}})
        for key in ("wc", "none", "tc", "bb"):
            c = a["chip_first_actions"].get(key)
            if not c:
                continue
            ww = [{"gw": w["gw"], "chip": w.get("chip"), "hits": w["hits"], "xi_ids": w["xi_ids"], "bench_ids": w["bench_ids"]} for w in c["weeks"]]
            mat.append({"id": f"{eng}|first:{key}", "objective": c["objective"], "first_week_in": c["weeks"][0]["in_names"], "first_week_out": c["weeks"][0]["out_names"], "chip_gw_k": c["weeks"][0].get("chip"),
                        "by_engine": {e: {n: round(v["net"], 2) for n, v in horizon_table(ww, es, e, k, H, k + 9).items()} for e in ALL_ENGINES}})
    from elitefpl.decision.stages_a import candidate_transfers

    by_eng = {e: [{"move": f"{c['out_name']}>{c['in_name']}", "gain_5w": c["gain_5w"]} for c in candidate_transfers(bundle, es, e, k, h, top=6)] for e in ("control", "d4", "struct", "ridge", "avg", "cons3", "d5", "d6")}
    ranked = sorted(mat, key=lambda r: -r["by_engine"]["control"][f"GW{k}-{k + 4}"])
    result = {"event": k, "established_players": [el[i]["web_name"] for i in established(bundle, es, k)], "solves": res, "matrix": mat, "candidate_transfers_by_engine": by_eng, "ranked_by_control": [r["id"] for r in ranked],
              "note": "gaps of a few tenths of a point over several gameweeks are not resolvable: RMSE 2.7 per player-gameweek, squads differing in four to five starters have a one-week SD of 6-9 points"}
    jdump(result, out / "result.json")
    return result


# ---------------------------------------------------------------------------------------------- automatic substitutions, captaincy, bench
def finalists(ctx: Ctx) -> list[dict]:
    """Every candidate worth scoring with substitutions and late-news tests: the leaders and the named swaps of each control-generated plan family, the independently optimised D4 plans (sensitivity),
    the chip studies' plans and every robustness candidate (squads re-optimised on consensus engines, retain-established and exclusion variants)."""
    out: list[dict] = []
    seen: set[str] = set()

    def add(cid: str, w: dict) -> None:
        if cid in seen:
            return
        seen.add(cid)
        chip = (w.get("chip") or None) and str(w["chip"]).lower()
        out.append({"id": cid, "label": cid.replace("|", ":", 1), "family": family(cid), "ids": sorted(w["xi_ids"] + w["bench_ids"]), "chip": chip if chip in ("tc", "bb") else None, "hits": int(w["hits"]),
                    "in": w.get("in_names") or [], "out": w.get("out_names") or [], "generated_by": generated_by(cid), "family_tag": family_tag(cid)})

    for eng in ("control", "d4"):
        a = ctx.upj(f"actions_{eng}")
        okr = [r for r in a["results"] if "objective" in r]
        for tc in (False, True):
            grp = [r for r in okr if ("|tc15:" in r["id"]) == tc]
            if not grp:
                continue
            top = max(r["objective"] for r in grp)
            for r in grp:
                lab = r["id"].split("|", 1)[1].replace("tc15:", "")
                named = lab.startswith("swap:") and ("Gomez" in lab or "Gross" in lab or "Groß" in lab)
                near = r["objective"] >= top - (1.0 if eng == "control" else 0.3)
                if lab in ("best0", "best1", "best2") and (eng == "control" or lab in ("best0", "best1")) or (eng == "control" and (named or near)) or (eng == "d4" and near):
                    add(r["id"], r["weeks"][0])
        for ch, c in a["chip_first_actions"].items():
            if ch != "none":
                add(c["id"], c["weeks"][0])
    try:
        rb = ctx.upj("robust")
        for r in rb["solves"]:
            if "objective" in r:
                add(r["id"], r["weeks"][0])
    except (KeyError, FileNotFoundError):
        pass
    return out


def stage_autosub(ctx: Ctx, out) -> dict:
    """Substitution-aware first-gameweek expectation of every candidate, with the best XI / bench order / captain / vice for each (corrected GW14 implementation), at the archive no-play rate and
    half of it, under control and D4, plus an expected-minutes shock. Paired draws make differences against the roll comparable."""
    es, k = ctx.engines(), ctx.event
    asub = AutoSub(es, seed=k)
    fin = finalists(ctx)
    raw: dict[tuple, dict] = {}  # one evaluation per distinct (squad, chip); plans sharing both share the result
    rows = []
    for f in fin:
        key = (tuple(f["ids"]), f["chip"])
        if key not in raw:
            by, samp = {}, {}
            for eng in ("control", "d4"):
                for scale in (1.0, 0.5):
                    r = asub.full(f["ids"], eng, k, scale, chip=f["chip"])
                    by[f"{eng}@{scale}"] = {x: r[x] for x in ("autosub_xp", "no_autosub_xp", "gain", "deterministic_xp", "p_all_xi_play", "exp_xi_not_playing", "xi", "bench", "captain", "vice", "formation")}
                    samp[f"{eng}@{scale}"] = r["samples"]
            asub.shift = -10.0  # expected-minutes sensitivity: every player's expected minutes 10 lower (more rotation, earlier substitution)
            r = asub.full(f["ids"], "control", k, 1.0, chip=f["chip"])
            asub.shift = 0.0
            by["control@1.0,minutes-10"] = {"autosub_xp": r["autosub_xp"], "xi": r["xi"], "bench": r["bench"], "captain": r["captain"], "vice": r["vice"]}
            raw[key] = {"by": by, "samples": samp}
        rows.append({**{kk: f[kk] for kk in ("id", "label", "family", "family_tag", "generated_by", "chip", "hits", "in", "out")}, "ids": f["ids"], "key": key})
    base = dict(next(r for r in rows if r["id"] == "control|best0"))
    for r in rows:
        src = raw[r["key"]]
        r["by"] = {}
        for sk, v in src["by"].items():
            r["by"][sk] = {**v, "net_autosub_xp": v["autosub_xp"] - 4 * r["hits"]}
            if sk in src["samples"]:
                d = (src["samples"][sk] - 4 * r["hits"]) - (raw[base["key"]]["samples"][sk] - 4 * base["hits"])
                r["by"][sk].update({"diff_vs_roll": float(d.mean()), "diff_se": float(d.std() / np.sqrt(len(d))), "diff_sd_per_gw": float(d.std())})
        del r["key"]
    res = {"event": k, "method": "calibrated P(plays | expected minutes) by GK/outfield on the archive; points when playing = forecast / P; independent appearances; FPL auto-sub rules; paired draws (6000); "
           "scale 0.5 halves the no-play risk; D4/D5/D6 columns use D4 minutes with the control calibration (less reliable)", "finalists": rows}
    jdump(res, out / "result.json")
    return res


# ---------------------------------------------------------------------------------------------- late team news
def stage_latenews(ctx: Ctx, out) -> dict:
    """Would plausible late news change the action? Each important player is ruled out in turn (forecast zero for the first gameweek, and for the next two when the absence is long): the ranking of the
    eligible candidates of each family on the first three gameweeks, and whether the leader changes."""
    es, k = ctx.engines(), ctx.event
    fin = [f for f in finalists(ctx) if "control" in f["generated_by"]]
    bundle = E.load_bundle(ctx.bundle)
    squad = [p.element for p in bundle["state"].picks]
    targets = set()
    for f in fin:
        for nme in f["in"] or []:
            targets |= {i for i, n in es.name.items() if n == nme and i not in squad}
    vec = es.vec("control", k)
    imp = sorted({i for f in fin for i in best_xi(f["ids"], vec, es.pos)[1]} | targets, key=lambda i: -float(vec.get(i, 0)))[:14]

    class Shocked:
        """The engines with one player's forecast set to zero for the first gameweek and the next two (a long absence), seen through the same plan accounting as the decision."""

        def __init__(self, base, shock, until):
            self.base, self.shock, self.until, self.pos, self.name, self.weeks = base, shock, until, base.pos, base.name, base.weeks

        def vec(self, eng, t):
            v = self.base.vec(eng, t)
            if self.shock is not None and t <= self.until:
                v = v.copy()
                v[self.shock] = 0.0
            return v

    wk_by_id: dict[str, list] = {}
    for eng in ("control", "d4"):
        a = ctx.upj(f"actions_{eng}")
        for r in a["results"]:
            if "objective" in r:
                wk_by_id[r["id"]] = r["weeks"]
        for c in a["chip_first_actions"].values():
            wk_by_id[c["id"]] = c["weeks"]
    for r in ctx.upj("robust")["solves"]:
        if "objective" in r:
            wk_by_id[r["id"]] = r["weeks"]

    def score(f, eng, shock):
        ww = [{"gw": w["gw"], "chip": w.get("chip"), "hits": w["hits"], "xi_ids": w["xi_ids"], "bench_ids": w["bench_ids"]} for w in wk_by_id[f["id"]]]
        return plan_values(ww, Shocked(es, shock, k + 2), eng)["net"]

    hzr = {p["id"]: p for p in ctx.upj("horizons")["plans"]}
    rbs = {r["id"]: r for r in ctx.upj("robust")["solves"] if "objective" in r}

    def term(cid: str) -> float:  # the solver's terminal valuation of the end state (assumption), so the ranking is on the decision's own basis
        if cid in hzr:
            return float(hzr[cid]["solver_terminal_terms_assumed"])
        w = rbs[cid]["weeks"][-1] if cid in rbs else None
        return SOLVER_FT_VALUE * w["free_transfers"] + SOLVER_ITB_VALUE * w["itb_after"] if w else 0.0

    tags = sorted({f["family_tag"] for f in fin})
    rows = []
    for shock in [None, *imp]:
        r = {"shock": None if shock is None else es.name[shock], "ranking": {}}
        for eng in ("control", "d4"):
            r["ranking"][eng] = {}
            for tag in tags:
                sc = sorted(((score(f, eng, shock) + term(f["id"]), f["id"]) for f in fin if f["family_tag"] == tag), reverse=True)
                r["ranking"][eng][tag] = {"top": sc[0][1], "top_value": round(sc[0][0], 2), "second": sc[1][1] if len(sc) > 1 else None, "second_value": round(sc[1][0], 2) if len(sc) > 1 else None}
        rows.append(r)
    # chip-level sensitivity: is the Triple Captain still best played now? Its value is the captain's expected points that week, so compare the first gameweek (with the shocked player out) against the best of the
    # next four gameweeks for the same squad (no shock then: a one-week absence). Playing it now loses if waiting is clearly better.
    tc_rows = []
    roll = next((f for f in finalists(ctx) if f["id"] == "control|best0"), None)
    if roll is not None:
        for shock in [None, *imp]:
            v0 = es.vec("control", k).copy()
            if shock is not None:
                v0[shock] = 0.0
            cap0 = best_xi(roll["ids"], v0, es.pos)[3]
            later = [(float(es.vec("control", g)[best_xi(roll["ids"], es.vec("control", g), es.pos)[3]]), g) for g in range(k + 1, k + 5) if g in es.weeks]
            lv, lg = max(later) if later else (0.0, None)
            tc_rows.append({"shock": None if shock is None else es.name[shock], "captain_now": es.name[cap0], "tc_value_now": float(v0[cap0]), "tc_best_later": lv, "later_gw": lg, "wait_is_better": float(v0[cap0]) < lv - 0.3})
    base = rows[0]["ranking"]
    changes = []
    for r in rows[1:]:
        for tag in tags:
            for eng in ("control", "d4"):
                if r["ranking"][eng][tag]["top"] != base[eng][tag]["top"]:
                    changes.append({"shock": r["shock"], "family": tag, "engine": eng, "baseline_top": base[eng][tag]["top"], "new_top": r["ranking"][eng][tag]["top"]})
    res = {"event": k, "families": tags, "baseline": base, "scenarios": rows, "changes": changes, "tc_timing": tc_rows,
           "tc_flip_conditions": [r["shock"] for r in tc_rows[1:] if r["wait_is_better"]], "note": "eligible candidates only; each candidate's whole optimised plan re-scored with the shocked player's forecast zeroed for the first gameweek and the next two (a long absence), net of hits, plus the solver's terminal terms (assumption): the decision's own basis"}
    jdump(res, out / "result.json")
    return res


# ---------------------------------------------------------------------------------------------- the decision rule
def phi(z: float) -> float:
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def classify(delta: float, gap_a: float | None, gap_b: float | None, p_better: float | None) -> str:
    """Statistically meaningful, marginal, or inside solver uncertainty: a difference smaller than the two solves' proven gaps is solver noise; one below 1 point or with P(better) < 0.9 is marginal."""
    g = (gap_a or 0.0) + (gap_b or 0.0)
    if abs(delta) <= g:
        return "within solver uncertainty"
    if delta >= 1.0 and p_better is not None and p_better >= 0.9:
        return "statistically meaningful"
    return "marginal (not resolvable)"


def stage_decision(ctx: Ctx, out) -> dict:
    """The stated selection rules (all generic; nothing is specific to a week or a squad).

    1. Chip. A chip is recommended only if, under the production (control) engine, its best feasible objective exceeds the upper bound of no chip (the GW14 separation rule). Chips tied with the
       best within TIE objective points are interchangeable for the objective; the one that restructures the squad least is preferred (Triple Captain, Bench Boost, Free Hit, Wildcard). D4 corroborates.
    2. Candidate squads of the chosen family (no chip, TC, BB, WC or FH) come from every generator run: the control-optimal plans, the plans re-optimised on consensus engines (average of control and D4;
       control + D4 + ridge), retain-established and exclusion variants, and the independently optimised D4, structural, ridge, D5 and D6 squads.
    3. Eligibility (optimiser's curse): only squads generated on the incumbent control engine, or on a consensus that includes it, may win; squads optimised on a single challenger or component are scored
       and reported as sensitivity evidence, because they look best on the engine that selected them.
    4. Score = the mean over control, D4, average and consensus of the cumulative net expected points over the optimised window (forecast-backed), plus the solver's terminal valuation of the
       end-of-window free transfers and bank (an assumption inside the production objective, reported separately), with the first gameweek replaced by its substitution-aware value, the
       mean of control and D4 at HALF the archive no-play rate. The archive rate is documented as likely overstated (it includes players whose expected minutes were mis-forecast) and rewards bench depth
       most, so the conservative rate is the reference; the archive rate and the plain forecasts are reported as sensitivities.
    5. Ties: eligible squads within SQUAD_TIE of the best score are not distinguishable. Break them by fewer hits, then (for transfer families) fewer transfers, then the broadest consensus of
       generating engines, then more retained established players, then the score.
    6. XI, bench order, captain and vice maximise the same substitution-aware expectation. Nothing is executed."""
    from importlib.util import module_from_spec, spec_from_file_location

    k = ctx.event
    es = ctx.engines()
    bundle = E.load_bundle(ctx.bundle)
    hz, au, ln = ctx.upj("horizons"), ctx.upj("autosub"), ctx.upj("latenews")
    rb = ctx.upj("robust")
    spec = spec_from_file_location("h2_report", config.PROJECT_ROOT / "scripts" / "v7" / "h2_report.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    h2 = {e: ctx.upj(f"chipstudy_{e}", "h2.json") for e in ("control", "d4")}
    dec = {e: mod.decide(h2[e]) for e in ("control", "d4")}

    def chip_pick(e: str) -> tuple[str | None, list[str]]:
        acts, ub = h2[e]["actions"], dec[e]["ub"]
        sep = [a for a in acts if a != "none" and acts[a]["best_lower_bound"] > ub["none"]]
        if not sep:
            return None, []
        best_lb = max(acts[a]["best_lower_bound"] for a in sep)
        tied = [a for a in sep if acts[a]["best_lower_bound"] >= best_lb - TIE]
        return min(tied, key=["tc", "bb", "fh", "wc"].index), sorted(tied)

    pick_c, tied_c = chip_pick("control")
    pick_d, tied_d = chip_pick("d4")
    use_chip = pick_c
    chip_override = None
    tcw = (ln.get("tc_timing") or [None])[0]
    if use_chip == "tc" and tcw and tcw["wait_is_better"]:  # fresh forecasts say the Triple Captain is worth clearly less now than later (for example the captain is doubtful): withdraw it
        chip_override = {"withdrawn": "tc", "reason": f"Triple Captain now is worth {tcw['tc_value_now']:.2f} (captain {tcw['captain_now']}) against {tcw['tc_best_later']:.2f} in GW{tcw['later_gw']}: wait"}
        use_chip = None
    chip_rec = {e: {"h2_rule_rec": d["rec"], "best": d["best"], "order": d["order"], "margin_over_none": d["margin"], "lead_over_none": d["lead_over_none"],
                    "lb": {a: v["best_lower_bound"] for a, v in h2[e]["actions"].items()}, "ub_with_allowance": d["ub"]} for e, d in dec.items()}
    chip_rec["control"]["chips_separated_from_none_and_tied_with_best"] = tied_c
    chip_rec["d4"]["chips_separated_from_none_and_tied_with_best"] = tied_d
    tag = use_chip or "none"
    key = f"GW{k}-{k + 4}"
    # unified candidate table: plans (horizons) and robustness squads (matrix), with substitution-aware first-week values (autosub)
    hz_rows = {p["id"]: p for p in hz["plans"]}
    mx_rows = {r["id"]: r for r in rb["matrix"]}

    def net(cid: str, e: str, h: str) -> float | None:
        if cid in hz_rows:
            return hz_rows[cid]["by_engine"][e][h]["net"]
        if cid in mx_rows:
            return mx_rows[cid]["by_engine"][e][h]
        return None

    est = set(established(bundle, es, k))
    squad_now = [p.element for p in bundle["state"].picks]
    solve_rows = {r["id"]: r for r in rb["solves"] if "objective" in r}

    def terminal_terms(cid: str) -> float:
        """The solver's own terminal valuation of the end-of-window state (banked free transfers at 1.5 each, bank at 0.08 per 0.1m): an ASSUMPTION inside the production objective, not a forecast."""
        if cid in hz_rows:
            return float(hz_rows[cid]["solver_terminal_terms_assumed"])
        w = solve_rows[cid]["weeks"][-1] if cid in solve_rows else None
        return SOLVER_FT_VALUE * w["free_transfers"] + SOLVER_ITB_VALUE * w["itb_after"] if w else 0.0

    cands = []
    for f in au["finalists"]:
        cid = f["id"]
        m4 = [net(cid, e, key) for e in ("control", "d4", "avg", "cons3")]
        p1 = [net(cid, e, f"GW{k}") for e in ("control", "d4")]
        if None in m4 or None in p1:
            continue
        A_full = float(np.mean([f["by"][s]["net_autosub_xp"] for s in ("control@1.0", "d4@1.0")]))
        A_half = float(np.mean([f["by"][s]["net_autosub_xp"] for s in ("control@0.5", "d4@0.5")]))
        P1, M4 = float(np.mean(p1)), float(np.mean(m4))
        gb = f["generated_by"]
        cands.append({"id": cid, "family": f["family"], "family_tag": f["family_tag"], "generated_by": gb, "eligible": "control" in gb, "hits": f["hits"], "in": f["in"], "out": f["out"], "n_in": len(f["in"]),
                      "terminal_terms_assumed": terminal_terms(cid), "score": M4 + terminal_terms(cid) + (A_half - P1), "score_half_rate": M4 + terminal_terms(cid) + (A_half - P1),
                      "score_archive_rate": M4 + terminal_terms(cid) + (A_full - P1), "score_forecast_only": M4 + (A_half - P1), "score_plain": M4, "plain_mean_window": M4,
                      "autosub_first_week_half_rate": A_half, "autosub_first_week_archive_rate": A_full, "plain_mean_first_week": P1, "substitution_adjustment_half_rate": A_half - P1,
                      "substitution_adjustment_archive_rate": A_full - P1, "retained_established": len(est & set(f["ids"]) & set(squad_now)), "ids": f["ids"], "chip": f["chip"],
                      "objective": (hz_rows.get(cid) or mx_rows.get(cid) or {}).get("objective")})
    uniq: dict[tuple, dict] = {}
    for c in cands:  # the same plan can come from two enumerations (e.g. 'tc15:best0' and the chip study's 'first:tc'): keep one, remember the aliases
        k2 = (tuple(c["ids"]), c["chip"], c["hits"], round(c["score_half_rate"], 6), c["family_tag"])
        if k2 in uniq:
            uniq[k2].setdefault("aliases", []).append(c["id"])
        else:
            uniq[k2] = c
    cands = list(uniq.values())
    pool = [c for c in cands if c["family_tag"] == tag and c["eligible"]]
    if not pool:
        raise RuntimeError(f"no eligible candidate squad for the chosen family '{tag}'")
    rebuild = tag in ("wc", "fh")

    def select(skey: str):
        best = max(c[skey] for c in pool)
        tied = [c for c in pool if c[skey] >= best - SQUAD_TIE]
        tied.sort(key=lambda c: (c["hits"], 0 if rebuild else c["n_in"], -len(c["generated_by"]), -c["retained_established"], -c[skey]))
        return tied[0], tied, best

    pick, ties, best_score = select("score_half_rate")
    # how much does the pick depend on the stated primary reference? (reported, never hidden)
    sens = {}
    for name, skey in (("primary: conservative half no-play rate + solver terminal terms", "score_half_rate"), ("archive no-play rate", "score_archive_rate"), ("forecast-backed only (no solver terminal terms)", "score_forecast_only"),
                       ("plain forecasts, no substitutions, no terminal terms", "score_plain")):
        pk, tl, bs = select(skey)
        sens[name] = {"pick": pk["id"], "n_tied": len(tl), "primary_pick_is_tied_here": pick["id"] in [c["id"] for c in tl], "primary_pick_gap": bs - pick[skey]}
    for c in cands:
        c["tied_with_best"] = c in ties
        c["picked"] = c["id"] == pick["id"]
    squad15 = list(pick["ids"])
    in_ids = [i for i in squad15 if i not in squad_now]
    out_ids = [i for i in squad_now if i not in squad15]
    # team sheet: the substitution-aware setup (xi, bench order, captain, vice) that is best on average across control/D4 at both no-play rates
    asub = AutoSub(es, seed=k)
    chip_play = use_chip if use_chip in ("tc", "bb") else None
    settings = [("control", 1.0), ("d4", 1.0), ("control", 0.5), ("d4", 0.5)]
    setups = {}
    for eng, sc in settings:
        b, _, _ = asub.best_setup(squad15, eng, k, sc, chip=chip_play)
        setups[(tuple(b[1]), tuple(b[2]), b[3], b[4])] = b[5]
    scored = []
    for (xi, bench, cap, vice), form in setups.items():
        vals = []
        for eng, sc in settings:
            P, cond = asub.prep(squad15, eng, k, sc)
            vals.append(asub.evaluate(list(xi), list(bench), cap, vice, P, cond, chip=chip_play)[0])
        scored.append((float(np.mean(vals)), vals, xi, bench, cap, vice, form))
    scored.sort(key=lambda z: -z[0])
    m, vals, xi, bench, cap, vice, form = scored[0]
    nm = es.name
    deadline = json.loads((ctx.rec / "record.json").read_text())["deadline"]
    mu = es.vec("control", k)
    _, xi_p, form_p, cap_p, vice_p = best_xi(squad15, mu, es.pos)
    rest_p = [i for i in squad15 if i not in xi_p]
    gk2_p = next(i for i in rest_p if es.pos[i] == 1)
    bench_p = [gk2_p, *sorted((i for i in rest_p if es.pos[i] != 1), key=lambda i: -float(mu.get(i, 0.0)))]
    vals_p = [asub.evaluate(list(xi_p), bench_p, cap_p, vice_p, *asub.prep(squad15, e, k, s), chip=chip_play)[0] for e, s in settings]
    plain_setup = {"mean": float(np.mean(vals_p)), "xi": [nm[i] for i in xi_p], "bench": [nm[i] for i in bench_p], "captain": nm[cap_p], "vice": nm[vice_p], "formation": list(form_p), "difference_chosen_minus_plain": m - float(np.mean(vals_p))}
    final = {"action_id": pick["id"], "plain_forecast_setup": plain_setup, "pick_aliases": pick.get("aliases", []), "family": pick["family"], "chip": use_chip, "in_ids": in_ids, "out_ids": out_ids, "in": [nm[i] for i in in_ids], "out": [nm[i] for i in out_ids], "hits": int(pick["hits"]),
             "squad15": squad15, "xi": [int(i) for i in xi], "bench": [int(i) for i in bench], "captain": int(cap), "vice": int(vice), "formation": list(form), "xi_names": [nm[i] for i in xi],
             "bench_names": [nm[i] for i in bench], "captain_name": nm[cap], "vice_name": nm[vice], "autosub_xp_by_setting": dict(zip([f"{e}@{s}" for e, s in settings], vals, strict=True)), "autosub_mean": m,
             "deadline": deadline, "alternative_setups": [{"mean": s[0], "xi": [nm[i] for i in s[2]], "bench": [nm[i] for i in s[3]], "captain": nm[s[4]], "vice": nm[s[5]]} for s in scored[1:4]]}
    first_key = use_chip or "none"
    sched = {e: (h2[e]["actions"][first_key]["best"]["schedule"]) for e in ("control", "d4")}
    # statistical status of the main comparisons
    others = sorted((c for c in pool if c["id"] != pick["id"]), key=lambda c: -c["score"])
    runner = others[0] if others else None
    marg = h2["control"]["actions"][use_chip]["best_lower_bound"] - dec["control"]["ub"]["none"] if use_chip else None
    lb_gain = h2["control"]["actions"][use_chip]["best_lower_bound"] - h2["control"]["actions"]["none"]["best_lower_bound"] if use_chip else None
    chip_gap = (h2["control"]["actions"][use_chip]["best"].get("bound_gap_points") or 0.0) + (h2["control"]["actions"]["none"]["best"].get("bound_gap_points") or 0.0) if use_chip else None
    agree = pick_d == pick_c or (pick_d is not None and use_chip is not None and use_chip in tied_d)
    if use_chip:
        conf = (f"{use_chip.upper()} is separated from no chip under control by +{marg:.2f} objective points (the two solves' proven gaps sum to {chip_gap:.2f}); chips tied with the best within {TIE}: "
                f"{', '.join(c.upper() for c in tied_c)}; D4 {'agrees' if agree else 'does NOT agree'} (D4 picks {pick_d.upper() if pick_d else 'no chip'})")
        level = ("low: a marginal edge inside the noise, a toss-up with no chip" if marg < 1.0 else "moderate") if agree else "low: D4 disagrees"
    elif chip_override:
        conf = f"{chip_override['reason']}; the chip study alone would still pick TC (D4 picks {pick_d.upper() if pick_d else 'no chip'})"
        level = "low: the chip decision flipped on fresh information"
    else:
        conf = f"no chip is separated from no chip's own upper bound under control; D4 {'also finds none' if pick_d is None else 'picks ' + pick_d.upper()}"
        level = "moderate" if pick_d is None else "low: D4 picks a chip"
    conf += f". Squad level: {len(ties)} eligible candidate(s) of the '{tag}' family are within {SQUAD_TIE} score points of the best and are statistically tied"
    # the three kinds of uncertainty, kept apart: solver (proven optimality gaps), forecasting (outcome noise of the forecasts), and statistical ties between candidates
    ledger = {"solver": {"summary": "the proven MILP optimality gaps of the solves compared; a difference smaller than their sum is not resolved by the solver", "chip_margin_over_no_chip_upper_bound": marg,
                         "chip_gap_sum": chip_gap if use_chip else None, "chip_advantage_within_solver_uncertainty": bool(use_chip and abs(marg) <= chip_gap)},
              "forecasting": {"summary": "outcome noise of the forecasts themselves (RMSE 2.7 per player-gameweek); a forecast advantage this small is far below the noise of one gameweek"},
              "ties": {"summary": "eligible candidates of the chosen family within the tie tolerance of the best score cannot be told apart; chips whose best objective lies within the tolerance of the best chip are interchangeable for the objective",
                       "n_tied": len(ties), "tied": [c["id"] for c in ties], "chips_tied_with_the_best_under_control": tied_c, "chips_tied_with_the_best_under_d4": tied_d}}
    if use_chip == "tc" and tcw:
        capi = int(cap)
        sd_n, sd_l = float(es.sd(k).get(capi, 2.0)), float(es.sd(int(tcw["later_gw"])).get(capi, 2.0))
        sd_d = float(np.hypot(sd_n, sd_l))
        pb = phi(lb_gain / sd_d) if sd_d > 0 else None
        ledger["forecasting"].update({"tc_advantage_expected_points": lb_gain, "sd_of_realised_difference_now_vs_later": sd_d, "p_playing_now_realises_more_than_waiting": pb,
                                      "status": classify(lb_gain, chip_gap, 0.0, pb)})
    if chip_override:
        ledger["forecasting"]["chip_override"] = chip_override
    res = {"event": k, "chip": use_chip, "chip_override": chip_override, "uncertainty_ledger": ledger, "chip_rule": chip_rec, "family_tag": tag, "rules": stage_decision.__doc__, "selection": {"pool_size": len(pool), "best_score": best_score, "tie_tolerance": SQUAD_TIE, "reference": "conservative half no-play rate",
           "sensitivity_to_reference": sens, "tied": [c["id"] for c in ties], "picked": pick["id"], "runner_up": None if runner is None else {"id": runner["id"], "score": runner["score"], "gap": best_score - runner["score"]}},
           "candidates": sorted(cands, key=lambda c: (c["family_tag"], -c["score"])), "final": final, "remaining_chip_schedule": sched,
           "late_news_changes": [c for c in ln["changes"] if c["family"] == tag][:10], "chip_margin_over_none": marg, "tc_flip_conditions": ln.get("tc_flip_conditions", []), "tc_timing": ln.get("tc_timing", []),
           "confidence": {"level": level, "basis": conf}}
    jdump(res, out / "result.json")
    return res


def squad_sd(es: EngineSet, k: int, a: list[int], b: set[int]) -> float | None:
    if not b:
        return None
    return squad_diff_sd(best_xi(a, es.vec("control", k), es.pos)[1], best_xi(sorted(b), es.vec("control", k), es.pos)[1], es.sd(k))


# ---------------------------------------------------------------------------------------------- live verification
def stage_verify(ctx: Ctx, out, final: dict) -> dict:
    """Live official-data verification of the final action: squad unchanged, selling/buying prices, bank, free transfers, club and position limits, availability, chip window, deadline."""
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.myteam import load_squad_state

    client = FPLClient()
    boot = client.bootstrap(force=True)
    state = load_squad_state(config.MANAGER_ID, client, boot, force=True)
    el = {e["id"]: e for e in boot["elements"]}
    tm = {t["id"]: t["short_name"] for t in boot["teams"]}
    nxt = next(e for e in boot["events"] if e.get("is_next"))
    cur = {p.element: p for p in state.picks}
    ins, outs = final["in_ids"], final["out_ids"]
    bank = state.bank
    checks = []

    def chk(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    chk("squad currently has 15 players", len(cur) == 15)
    chk("every player to sell is in the squad", all(i in cur for i in outs))
    proceeds = sum(cur[i].selling_price for i in outs)
    cost = sum(el[i]["now_cost"] for i in ins)
    chk("affordable at selling prices", bank + proceeds - cost >= 0, f"bank {bank / 10:.1f} + sell {proceeds / 10:.1f} - buy {cost / 10:.1f} = {(bank + proceeds - cost) / 10:.1f}")
    after = [i for i in cur if i not in outs] + list(ins)
    from collections import Counter

    pos = Counter(el[i]["element_type"] for i in after)
    club = Counter(el[i]["team"] for i in after)
    chk("squad shape 2 GK / 5 DEF / 5 MID / 3 FWD", dict(pos) == {1: 2, 2: 5, 3: 5, 4: 3}, str({POS[a]: b for a, b in pos.items()}))
    chk("at most three players per club", max(club.values()) <= 3, str({tm[a]: b for a, b in club.items() if b >= 3}))
    chk("incoming players available", all(el[i]["status"] == "a" and el[i]["chance_of_playing_next_round"] in (None, 100) for i in ins), str([(el[i]["web_name"], el[i]["status"], el[i]["chance_of_playing_next_round"]) for i in ins]))
    flagged = [(el[i]["web_name"], el[i]["status"], el[i]["chance_of_playing_next_round"], el[i]["news"][:50]) for i in after if el[i]["status"] != "a" or el[i]["chance_of_playing_next_round"] not in (None, 100)]
    chk("no player in the final squad is flagged", not flagged, str(flagged))
    ft = state.free_transfers
    free_week = final.get("chip") in ("wc", "fh")  # a Wildcard or Free Hit week has unlimited free transfers and no hits
    hits = 0 if free_week else max(0, len(ins) - ft)
    chk("hit count equals the plan", hits == final["hits"], f"{len(ins)} transfer(s), {ft} free transfer(s) -> {hits} hit(s)")
    if final.get("chip"):
        nm = {"tc": "3xc", "bb": "bboost", "wc": "wildcard", "fh": "freehit"}[final["chip"]]
        now_av = [c for c in state.chips if c.name == nm and c.available_now]  # each chip exists once per half-season set; only the current set can be available
        chk(f"chip {final['chip']} available now", bool(now_av), f"window GW{now_av[0].start_event}-GW{now_av[0].stop_event}" if now_av else "not available")
    import pandas as pd

    chk("deadline unchanged", pd.Timestamp(nxt["deadline_time"]) == pd.Timestamp(final["deadline"]), f"live {nxt['deadline_time']} vs frozen {final['deadline']}")
    chk("official bank equals the replayed bank", state.bank == state.bank_replayed, f"{state.bank / 10:.1f} vs {state.bank_replayed / 10:.1f}")
    # pre-deadline verification of the people the decision depends on: captain, vice-captain and the whole squad, from the live official data and the frozen forecasts' expected minutes
    es, k = ctx.engines(), ctx.event
    mc, md = es.mins("control", k), es.mins("d4", k)

    def prow(i: int) -> dict:
        e = el[i]
        return {"name": e["web_name"], "club": tm[e["team"]], "status": e["status"], "chance": e["chance_of_playing_next_round"], "news": (e["news"] or "")[:90], "now_cost": e["now_cost"] / 10,
                "owned_pct": e["selected_by_percent"], "xmins_control": round(float(mc.get(i, 0.0)), 1), "xmins_d4": round(float(md.get(i, mc.get(i, 0.0))), 1)}

    cap_row, vice_row = prow(final["captain"]), prow(final["vice"])
    chk("captain available (status a, no news flag)", cap_row["status"] == "a" and cap_row["chance"] in (None, 100), f"{cap_row['name']}: status {cap_row['status']}, chance {cap_row['chance']}, news '{cap_row['news']}'")
    chk("captain expected minutes at least 60 (control and D4)", min(cap_row["xmins_control"], cap_row["xmins_d4"]) >= 60, f"{cap_row['xmins_control']} / {cap_row['xmins_d4']}")
    chk("vice-captain available", vice_row["status"] == "a" and vice_row["chance"] in (None, 100), f"{vice_row['name']}: {vice_row['status']}/{vice_row['chance']}")
    try:
        from elitefpl.decision.common import frozen_cache_dir

        fb = json.loads((frozen_cache_dir(ctx.event, ctx.stamp) / "bootstrap-static.json").read_text())["data"]
        fel = {e["id"]: e for e in fb["elements"]}
        price_changes = [{"name": el[i]["web_name"], "frozen": fel[i]["now_cost"] / 10, "live": el[i]["now_cost"] / 10} for i in sorted(set(after) | {final["captain"], final["vice"]}) if i in fel and fel[i]["now_cost"] != el[i]["now_cost"]]
    except (OSError, KeyError, ValueError):
        price_changes = None  # the frozen cache is pruned after three days; the evidence archive holds a copy
    chk("no price change among squad players since the freeze", price_changes == [] or price_changes is None, str(price_changes))
    chips_rem = [{"chip": c.label, "window": [c.start_event, c.stop_event]} for c in state.chips if c.available_now]
    res = {"checked_at": datetime.now(UTC).isoformat(), "captain_check": cap_row, "vice_check": vice_row, "squad_news": [prow(i) for i in sorted(after)], "price_changes_since_freeze": price_changes,
           "chips_remaining": chips_rem, "checks": checks, "all_ok": all(c["ok"] for c in checks), "bank_after": (bank + proceeds - cost) / 10, "free_transfers_after": ft if free_week else max(1, min(5, ft - len(ins) + 1)),
           "deadline": nxt["deadline_time"], "note": "selling prices are derived (the public API cannot show them); purchase prices come from the official transfer history"}
    jdump(res, out / "verify.json")
    return res
