"""Decision-pipeline stages, part A: frozen set, official state validation, engines, H2 chip study, first-action enumeration (read-only)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from elitefpl import config
from elitefpl.decision import engines as E
from elitefpl.decision.common import POS, archive_frozen_cache, code_fingerprint, frozen_cache_dir, jdump, power_state
from elitefpl.decision.evalx import EngineSet, best_xi


@dataclass
class Ctx:
    """Everything a stage needs to know about this run (all paths are absolute)."""

    event: int
    rec: Path  # the shadow record whose frozen information every stage uses
    fhash: str
    run_dir: Path
    stage_dirs: dict = field(default_factory=dict)  # stage name -> sealed stage directory (upstream results)
    workdir: Path | None = None
    bundle: Path | None = None
    params: dict = field(default_factory=dict)
    log: object = print

    @property
    def stamp(self) -> str:
        return self.rec.name

    def up(self, stage: str) -> Path:
        return self.stage_dirs[stage]

    def upj(self, stage: str, name: str = "result.json") -> dict:
        return json.loads((self.up(stage) / name).read_text())

    def engines(self) -> EngineSet:
        f, p = E.load(self.up("engines"))
        return EngineSet(f, p)


# ---------------------------------------------------------------------------------------------- frozen set
def stage_frozen(ctx: Ctx, out: Path) -> dict:
    rec = json.loads((ctx.rec / "record.json").read_text())
    arch = archive_frozen_cache(ctx.event, ctx.stamp, out)
    res = {"event": ctx.event, "shadow_stamp": ctx.stamp, "frozen_at": rec.get("frozen_at"), "deadline": rec.get("deadline"), "frozen_hash": ctx.fhash, "identical_information": rec.get("identical_information"),
           "sides": {k: {x: v.get(x) for x in ("returncode", "seconds", "valid", "validity_note")} for k, v in rec.get("sides", {}).items()}, "frozen_cache_archive": arch,
           "code": code_fingerprint(), "power_at_start": dict(zip(("battery_pct", "on_mains"), power_state(), strict=True))}
    cands = sorted((ctx.rec.parents[2] / "candidates" / f"GW{ctx.event}").glob("2*/manifest.json")) if (ctx.rec.parents[2] / "candidates").exists() else []
    res["candidate_archives"] = [c.parent.name for c in cands]
    jdump(res, out / "result.json")
    return res


# ---------------------------------------------------------------------------------------------- official state validation (live)
def stage_state(ctx: Ctx, out: Path) -> dict:
    """Validate the starting state against CURRENT official public FPL data (selling prices are derived: the public API cannot show them) and diff it against the frozen set."""
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.myteam import load_squad_state, selling_price

    client = FPLClient()
    boot = client.bootstrap(force=True)
    fixtures = client.fixtures(force=True)
    state = load_squad_state(config.MANAGER_ID, client, boot, force=True)
    el = {e["id"]: e for e in boot["elements"]}
    tm = {t["id"]: t["short_name"] for t in boot["teams"]}
    nxt = next(e for e in boot["events"] if e.get("is_next"))
    k = int(nxt["id"])
    squad = []
    for p in sorted(state.picks, key=lambda p: (p.element_type, p.element)):
        e = el[p.element]
        squad.append({"id": p.element, "name": e["web_name"], "club": tm[e["team"]], "pos": POS[p.element_type], "purchase": p.purchase_price / 10, "now": p.now_cost / 10, "selling": p.selling_price / 10,
                      "rule_selling": selling_price(p.purchase_price, p.now_cost) / 10, "status": e["status"], "chance": e["chance_of_playing_next_round"], "news": e["news"], "owned_pct": e["selected_by_percent"]})
    hist = client.entry_history(config.MANAGER_ID)
    chips = [{"chip": c.label, "name": c.name, "available_now": c.available_now, "window": [c.start_event, c.stop_event], "used_event": c.used_event} for c in state.chips]
    expiry = {}
    for c in chips:
        if c["available_now"]:
            ev = next((e for e in boot["events"] if e["id"] == c["window"][1]), None)
            expiry[c["name"]] = {"last_event": c["window"][1], "deadline": ev["deadline_time"] if ev else None}
    # fixtures for the squad's clubs, next five gameweeks
    fx = pd.DataFrame(fixtures)
    fx = fx[fx["event"].between(k, k + 4)] if "event" in fx else fx
    rows = []
    for tid in sorted({el[p.element]["team"] for p in state.picks}):
        mine = fx[(fx.team_h == tid) | (fx.team_a == tid)]
        rows.append({"club": tm[tid], "fixtures": {int(g): [(tm[r.team_a] + " (H)") if r.team_h == tid else (tm[r.team_h] + " (A)") for r in grp.itertuples()] for g, grp in mine.groupby("event")}})
    # difference live vs frozen
    frozen_boot = json.loads((frozen_cache_dir(ctx.event, ctx.stamp) / "bootstrap-static.json").read_text())["data"]
    fel = {e["id"]: e for e in frozen_boot["elements"]}
    diffs = []
    for i, e in el.items():
        f = fel.get(i)
        if not f:
            continue
        ch = {}
        for key in ("now_cost", "status", "chance_of_playing_next_round", "news"):
            if e.get(key) != f.get(key):
                ch[key] = {"frozen": f.get(key), "live": e.get(key)}
        if ch:
            diffs.append({"id": i, "name": e["web_name"], "owned_pct": e["selected_by_percent"], "in_squad": i in {p.element for p in state.picks}, **ch})
    nxt_frozen = next(e for e in frozen_boot["events"] if e.get("is_next"))
    res = {"checked_at": datetime.now(UTC).isoformat(), "next_event": k, "deadline": nxt["deadline_time"], "deadline_matches_frozen": nxt["deadline_time"] == nxt_frozen["deadline_time"],
           "bank": state.bank / 10, "bank_replayed": state.bank_replayed / 10, "squad_value_sell_plus_bank": state.squad_value_sell / 10, "free_transfers": state.free_transfers, "free_transfers_derived": state.free_transfers_derived,
           "warnings": state.warnings, "chips": chips, "chip_expiry": expiry, "chips_used": hist.get("chips", []), "squad": squad,
           "squad_selling_total": round(sum(s["selling"] for s in squad), 1), "squad_now_total": round(sum(s["now"] for s in squad), 1),
           "selling_rule_mismatches": [s["name"] for s in squad if abs(s["selling"] - s["rule_selling"]) > 1e-9],
           "flagged_squad": [s for s in squad if s["status"] != "a" or (s["chance"] not in (None, 100)) or s["news"]],
           "flagged_notable_non_squad": [{"name": e["web_name"], "club": tm[e["team"]], "status": e["status"], "chance": e["chance_of_playing_next_round"], "news": e["news"][:80], "owned_pct": e["selected_by_percent"]}
                                         for e in sorted(el.values(), key=lambda e: -float(e["selected_by_percent"])) if float(e["selected_by_percent"]) >= 8.0 and (e["status"] != "a" or e["news"]) and e["id"] not in {p.element for p in state.picks}][:12],
           "fixtures_squad_clubs": rows, "events_with_blank_or_double": _blank_double(fixtures, boot, k), "changes_since_freeze": diffs, "n_changes_since_freeze": len(diffs),
           "price_changes_since_freeze": [d for d in diffs if "now_cost" in d], "squad_changes_since_freeze": [d for d in diffs if d["in_squad"]],
           "official_history_tail": [(r["event"], r["points"], r["event_transfers"], r["event_transfers_cost"], r["value"], r["bank"]) for r in hist["current"][-3:]]}
    jdump(res, out / "result.json")
    return res


def _blank_double(fixtures: list[dict], boot: dict, k: int) -> dict:
    fx = pd.DataFrame(fixtures)
    out = {}
    if fx.empty:
        return out
    for g in range(k, k + 10):
        sub = fx[fx.event == g]
        cnt = pd.concat([sub.team_h, sub.team_a]).value_counts()
        n_teams = len(boot["teams"])
        dbl, blank = sorted(int(t) for t in cnt[cnt > 1].index), n_teams - len(cnt)
        if dbl or blank:
            out[int(g)] = {"double_teams": dbl, "blank_teams": blank}
    return out


# ---------------------------------------------------------------------------------------------- engines (frozen environment)
def stage_engines(ctx: Ctx, out: Path) -> dict:
    cdirs = sorted((ctx.rec.parents[2] / "candidates" / f"GW{ctx.event}").glob("2*"))
    meta = E.build(out, shadow_rec=ctx.rec, candidates_dir=cdirs[-1] if cdirs else None, bundle_path=ctx.bundle)
    jdump(meta, out / "result.json")
    return meta


# ---------------------------------------------------------------------------------------------- H2 chip study (the GW14 script, unchanged)
def chip_horizon(state_chips: list[dict], k: int) -> int:
    """GW k to the earliest expiry of an available chip (the first-half chips expire at the GW19 deadline); at most six gameweeks, as the GW14 study."""
    stops = [c["window"][1] for c in state_chips if c["available_now"]]
    return max(1, min(6, min(stops) - k + 1)) if stops else 1


def stage_chipstudy(ctx: Ctx, out: Path, engine: str) -> dict:
    h = ctx.params["horizon"]
    env = {**os.environ, "ELITEFPL_DATA_DIR": str(ctx.workdir), "PYTHONWARNINGS": "ignore"}
    cmd = [sys.executable, str(config.PROJECT_ROOT / "scripts" / "v7" / "h2_chip_first_action.py"), "--actions", "none,wc,fh,tc,bb", "--horizon", str(h), "--workers", str(ctx.params.get("workers", 3)),
           "--top", "25", "--frozen", "--engine", engine, "--tag", f"gw{ctx.event}_{engine}_{ctx.stamp[:13]}"]
    log = out / "h2.log"
    with open(log, "w") as fh:
        r = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env, cwd=str(config.PROJECT_ROOT), check=False)  # noqa: S603
    txt = log.read_text()
    wrote = [ln.split("wrote ", 1)[1].strip() for ln in txt.splitlines() if ln.startswith("wrote ")]
    if r.returncode != 0 or not wrote:
        raise RuntimeError(f"H2 chip study ({engine}) failed (exit {r.returncode}); see {log}")
    res = json.loads(Path(wrote[0]).read_text())
    jdump(res, out / "h2.json")
    summ = {"engine": engine, "source_file": wrote[0], "horizon": h, "weeks": res["weeks"], "chips_available": res["chips_available"], "wall_seconds": res["wall_seconds"], "base_objective": res["single"]["base_objective"],
            "actions": {a: {k: v[k] for k in ("best_lower_bound", "upper_bound_of_solved_set", "upper_bound_with_screening_allowance", "n_solved", "n_refined", "completions_total", "screened_top")} | {"best_schedule": v["best"]["schedule"],
                        "best_gap_points": v["best"].get("bound_gap_points"), "best_optimality": v["best"].get("optimality")} for a, v in res["actions"].items()},
            "separation_LB_minus_UB_solved_set": res["separation_LB_minus_UB_solved_set"]}
    jdump(summ, out / "result.json")
    return summ


# ---------------------------------------------------------------------------------------------- first-action enumeration
def candidate_transfers(bundle: dict, es: EngineSet, eng: str, k: int, horizon: int, top: int = 10) -> list[dict]:
    """Credible single transfers by the five-week gain of the best XI (deterministic, saved forecasts): same position, affordable at selling price plus bank, club limit, available."""
    state, boot = bundle["state"], bundle["bootstrap"]
    el = {e["id"]: e for e in boot["elements"]}
    squad = [p.element for p in state.picks]
    sell = {p.element: p.selling_price for p in state.picks}
    gws = [g for g in range(k, k + horizon) if g in es.weeks]
    vecs = {g: es.vec(eng, g) for g in gws}

    def val(ids):
        return sum(best_xi(ids, vecs[g], es.pos)[0] for g in gws)

    base = val(squad)
    teams = {}
    for i in squad:
        teams[el[i]["team"]] = teams.get(el[i]["team"], 0) + 1
    pool = [i for i, e in el.items() if e["status"] == "a" and i not in squad and float(es.mins(eng, k).get(i, 0)) >= 30]
    rows = []
    for out_id in squad:
        for in_id in pool:
            if el[in_id]["element_type"] != el[out_id]["element_type"] or el[in_id]["now_cost"] > sell[out_id] + state.bank:
                continue
            if el[in_id]["team"] != el[out_id]["team"] and teams.get(el[in_id]["team"], 0) >= 3:
                continue
            new = [x for x in squad if x != out_id] + [in_id]
            rows.append((val(new) - base, out_id, in_id))
    rows.sort(reverse=True)
    return [{"out": o, "in": i, "gain_5w": round(g, 3), "out_name": el[o]["web_name"], "in_name": el[i]["web_name"]} for g, o, i in rows[:top]]


def standard_pipeline_transfers(rec: Path) -> list[tuple[int, int]]:
    """(out, in) of every single-transfer first week among the standard pipeline's plans (production, staging control, D4 challenger): the credible alternatives the weekly plans themselves propose."""
    pairs: list[tuple[int, int]] = []
    for side in ("production", "staging"):
        p = rec / side / "summary.json"
        if not p.exists():
            continue
        s = json.loads(p.read_text())
        plans = list(s.get("plans", {}).values()) + list((s.get("challenger") or {}).get("plans", {}).values())
        for pl in plans:
            g = pl["gw_plans"][0]
            if len(g.get("transfers_in", [])) == 1 and len(g.get("transfers_out", [])) == 1:
                pr = (int(g["transfers_out"][0]), int(g["transfers_in"][0]))
                if pr not in pairs:
                    pairs.append(pr)
    return pairs


def stage_actions(ctx: Ctx, out: Path, engine: str) -> dict:
    """Every credible legal first action under one engine and the best chip-schedule completion of the no-chip family: roll, best k transfers (k = 0..3, hits charged), forced single
    outs, named and top-ranked exact transfers (including Gomez to Groß), then the chip first actions from the H2 study. All solves share the study's horizon, objective and limits."""
    from elitefpl.decision import solve as S

    k, h = ctx.event, ctx.params["horizon"]
    h2 = ctx.upj(f"chipstudy_{engine}", "h2.json")
    bundle = E.load_bundle(ctx.bundle)
    es = ctx.engines()
    state, boot = bundle["state"], bundle["bootstrap"]
    el = {e["id"]: e for e in boot["elements"]}
    sched = {c: w for c, w in h2["actions"]["none"]["best"]["schedule"].items()}
    sched_tc = dict(h2["actions"]["tc"]["best"]["schedule"]) if "tc" in h2["actions"] else None  # the Triple Captain family: transfers evaluated with the TC played in the first gameweek
    squad = [p.element for p in state.picks]
    cand = {}
    for eng in ("control", "d4"):
        for c in candidate_transfers(bundle, es, eng, k, h, top=8):
            cand[(c["out"], c["in"])] = c
    for o, n in standard_pipeline_transfers(ctx.rec):
        if o in squad and n in el:
            cand.setdefault((o, n), {"out": o, "in": n, "out_name": el[o]["web_name"], "in_name": el[n]["web_name"], "gain_5w": None, "named": True, "source": "standard pipeline plan"})
    named = [(n_out, n_in) for n_out, n_in in ctx.params.get("named_transfers", [])]
    ids_by_name = {}
    for i, e in el.items():
        ids_by_name.setdefault(e["web_name"], []).append(i)
    for a, b in named:
        for o in [i for i in ids_by_name.get(a, []) if i in squad][:1]:
            for n in sorted(ids_by_name.get(b, []), key=lambda i: -float(el[i]["selected_by_percent"]))[:1]:
                cand.setdefault((o, n), {"out": o, "in": n, "out_name": el[o]["web_name"], "in_name": el[n]["web_name"], "gain_5w": None, "named": True})
    base = {"engine": engine, "forced": sched, "horizon": h, "secs": 120, "gap": 0.005}
    jobs = []
    for kk in range(0, 4):
        jobs.append({**base, "id": f"{engine}|best{kk}", "num_transfers": kk, "weekly_hit_limit": max(1, kk - 1)})
    for i in squad:
        jobs.append({**base, "id": f"{engine}|out:{el[i]['web_name']}", "num_transfers": 1, "booked": [{"transfer_out": i}]})
    for (o, n), c in cand.items():
        jobs.append({**base, "id": f"{engine}|swap:{c['out_name']}>{c['in_name']}", "num_transfers": 1, "booked": [{"transfer_out": o, "transfer_in": n}]})
    top_outs = [c["out"] for c in sorted(cand.values(), key=lambda c: -(c["gain_5w"] or 0))][:6]
    seen = []
    for a in top_outs:
        if a not in seen:
            seen.append(a)
    for x in range(len(seen)):
        for y in range(x + 1, min(len(seen), 5)):
            jobs.append({**base, "id": f"{engine}|pair-out:{el[seen[x]]['web_name']}+{el[seen[y]]['web_name']}", "num_transfers": 2, "booked": [{"transfer_out": seen[x]}, {"transfer_out": seen[y]}]})
    jobs += [{**base, "id": f"{engine}|triple-out:" + "+".join(el[i]["web_name"] for i in seen[:3]), "num_transfers": 3, "weekly_hit_limit": 2, "booked": [{"transfer_out": i} for i in seen[:3]]}] if len(seen) >= 3 else []
    if sched_tc:
        tcb = {**base, "forced": sched_tc}
        ranked = sorted(cand.values(), key=lambda c: -(c["gain_5w"] or 0))[:4]
        for kk in range(0, 4):
            jobs.append({**tcb, "id": f"{engine}|tc15:best{kk}", "num_transfers": kk, "weekly_hit_limit": max(1, kk - 1)})
        for c in [c for c in cand.values() if c.get("named")] + [c for c in ranked if not c.get("named")]:
            jobs.append({**tcb, "id": f"{engine}|tc15:swap:{c['out_name']}>{c['in_name']}", "num_transfers": 1, "booked": [{"transfer_out": c["out"], "transfer_in": c["in"]}]})
    ctx.log(f"actions[{engine}]: {len(jobs)} solves, no-chip schedule {sched}, TC family schedule {sched_tc}")
    res = S.run_jobs(jobs, ctx.bundle, ctx.up("engines"), workers=ctx.params.get("workers", 3), log=ctx.log)
    ok = [r for r in res if "objective" in r]
    refine = []
    for tc_family in (False, True):  # refine each family against its own best (a family leading by a few tenths would otherwise starve the other of refinement)
        grp = [r for r in ok if ("|tc15:" in r["id"]) == tc_family]
        if grp:
            lbf = max(r["objective"] for r in grp)
            refine += [r for r in grp if r["objective"] + (r.get("bound_gap_points") or 0.0) >= lbf - 0.25][:6]
    if refine:
        rj = [{**r["job"], "id": r["id"], "secs": 600, "gap": 0.0005} for r in refine]
        r2 = {r["id"]: r for r in S.run_jobs(rj, ctx.bundle, ctx.up("engines"), workers=2, log=ctx.log) if "objective" in r}
        for r in res:
            if r["id"] in r2:
                r.update({**r2[r["id"]], "refined": True})
    chips = {}
    for a, v in h2["actions"].items():
        b = v["best"]
        chips[a] = {"id": f"{engine}|first:{a}", "objective": b["objective"], "bound_gap_points": b.get("bound_gap_points"), "optimality": b.get("optimality"), "weeks": [
            {"gw": w["gw"], "chip": w["chip"], "hits": w["hits"], "free_transfers": w["free_transfers"], "itb_after": w["itb_after"], "xp_lineup": w["xp_lineup"], "captain": w["captain_id"], "vice": w["vice_id"],
             "in_names": w["in"], "out_names": w["out"], "xi_ids": w["xi_ids"], "bench_ids": w["bench_ids"]} for w in b["weeks"]], "schedule": b["schedule"], "source": "h2"}
    roll = next(r for r in res if r["id"].endswith("|best0"))
    check = {"roll_objective": roll.get("objective"), "h2_none_best": h2["actions"]["none"]["best_lower_bound"], "difference": (roll.get("objective") or 0) - h2["actions"]["none"]["best_lower_bound"]}
    result = {"engine": engine, "schedule_used": sched, "candidate_transfers": list(cand.values()), "results": res, "chip_first_actions": chips, "consistency_with_h2": check, "n_solves": len(res), "n_failed": len(res) - len(ok)}
    jdump(result, out / "result.json")
    return result
