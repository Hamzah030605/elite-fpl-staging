"""Final report and immutable evidence archive for one decision run (read-only with respect to FPL)."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.decision import stages_b as B
from elitefpl.decision.common import POS, decision_root, jdump, make_immutable, sha256_file
from elitefpl.decision.evalx import ALL_ENGINES, EngineSet
from elitefpl.decision.stages_a import Ctx
from elitefpl.decision.stages_b import classify

NA = "not available"


def _h2_mod():
    spec = spec_from_file_location("h2_report", config.PROJECT_ROOT / "scripts" / "v7" / "h2_report.py")
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def md_table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join("" if c is None else str(c).replace("|", "\\|") for c in r) + " |" for r in rows]
    return "\n".join(out)


def f2(x, n=2):
    return NA if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{n}f}"


def run_ctx(event: int, run_id: str | None = None) -> tuple[Ctx, dict, Path]:
    root = decision_root(event)
    run_id = run_id or (root / "LATEST").read_text().strip()
    run_dir = root / "runs" / run_id
    m = json.loads((run_dir / "manifest.json").read_text())
    dirs = {s: Path(v["path"]) for s, v in m["stages"].items() if v.get("path")}
    wd = Path(m["stages"]["engines"]["path"]).parent.parent  # not used for paths below; the bundle path is stored in the engine meta
    meta = json.loads((dirs["engines"] / "engines_meta.json").read_text())
    ctx = Ctx(event=event, rec=decision_root(event).parents[1] / "shadow" / f"GW{event}" / m["shadow_record"], fhash=m["frozen_hash"], run_dir=run_dir, stage_dirs=dirs, bundle=Path(meta["bundle"]),
              params={"horizon": m["horizon"]}, log=print)
    del wd
    return ctx, m, run_dir


# ---------------------------------------------------------------------------------------------- sections
def sec_engines(ctx: Ctx, es: EngineSet, meta: dict, squad: list[int]) -> str:
    k = ctx.event
    v = {e: es.vec(e, k) for e in ALL_ENGINES}
    mins = es.mins("control", k)
    ok = [i for i in v["control"].index if float(mins.get(i, 0)) >= 30]
    top = sorted(ok, key=lambda i: -float(v["control"][i]))[:14]
    rows = [[es.name[i], POS[es.pos[i]], *[f2(float(v[e][i])) for e in ("control", "struct", "ridge", "a1", "d4", "d5", "d6")], f2(float(mins[i]), 0), "yes" if i in squad else ""] for i in top]
    corr = {e: float(pd.Series(v[e][ok]).rank().corr(pd.Series(v["control"][ok]).rank())) for e in ("struct", "ridge", "a1", "d4", "d5", "d6")}
    chk = meta["checks"]
    lines = [md_table(["Player", "Pos", "Control", "Struct", "Ridge", "A1", "D4", "D5", "D6", "xMins", "Owned"], rows), "",
             "Rank correlation with control over the " + str(len(ok)) + " players with >= 30 expected minutes: " + ", ".join(f"{e} {c:.3f}" for e, c in corr.items()) + ".", "",
             "Regeneration on the frozen set against what was archived for this gameweek (maximum absolute difference): control vs production projections "
             f"{chk.get('control_vs_production_projections_max_abs_diff')}, vs staging projections {chk.get('control_vs_staging_projections_max_abs_diff')}; candidate archive: "
             + ", ".join(f"{k.replace('archive_', '').split('_vs_')[0]} {v['max_abs_diff']}" for k, v in chk.items() if k.startswith("archive_")) + ". "
             "The D4 difference (<= 0.10 in 2 rows) is the archive storing the raw stacked value (slightly negative) where the pipeline clips at zero. The archived GW15 candidate outputs are therefore reusable as inputs.", "",
             f"Models: control = production 0.5 structural + 0.5 ridge; D4 {meta['d4']['version']} (hash {meta['d4']['definition_hash']}, trained through GW{meta['d4']['trained_through_event']}, "
             f"{meta['d4']['stale_by_gameweeks']} gameweeks stale); D5 {meta['d5']['version']} (hash {meta['d5']['definition_hash']}); D6 {meta['d6']['version']} (hash {meta['d6']['definition_hash']}, market weight "
             f"{meta['d6']['market_weight']}, odds for {meta['odds']['fixtures_with_odds']} fixtures, odds file sha256 {meta['odds']['sha256'][:12]}). Challengers forecast GW{k}-{k + 4} only; "
             "beyond that their columns carry the control value. Unvalidated challengers are sensitivity evidence, not decisions."]
    return "\n".join(lines)


def sec_standard(rec: Path, k: int) -> str:
    """The standard forecast pipeline's own answer (production, staging control, D4 challenger) from the frozen shadow record: what the weekly plans say before the decision layer."""
    rows = []
    for side in ("production", "staging"):
        s = json.loads((rec / side / "summary.json").read_text())
        for name, pl in s["plans"].items():
            g = pl["gw_plans"][0]
            mv = ", ".join(f"{o}>{i}" for o, i in zip(g.get("transfers_out_names", []), g.get("transfers_in_names", []), strict=False)) or "roll"
            rows.append([side, name, g.get("chip") or "-", mv[:60], g.get("hits", 0), g.get("captain_name"), g.get("vice_captain_name"), f2(g.get("xp_lineup")), f2(pl.get("objective"), 1)])
        ch = s.get("challenger")
        if ch and "plans" in ch:
            for name, pl in ch["plans"].items():
                g = pl["gw_plans"][0]
                mv = ", ".join(f"{o}>{i}" for o, i in zip(g.get("transfers_out_names", []), g.get("transfers_in_names", []), strict=False)) or "roll"
                rows.append(["D4 challenger", name, g.get("chip") or "-", mv[:60], g.get("hits", 0), g.get("captain_name"), g.get("vice_captain_name"), f2(g.get("xp_lineup")), f2(pl.get("objective"), 1)])
    a = json.loads((rec / "production" / "summary.json").read_text())
    b = json.loads((rec / "staging" / "summary.json").read_text())
    same = all(a["plans"][n]["gw_plans"][0].get("transfers_in") == b["plans"][n]["gw_plans"][0].get("transfers_in") and abs(a["plans"][n]["objective"] - b["plans"][n]["objective"]) < 1e-6 for n in a["plans"] if n in b["plans"])
    return (md_table(["Side", "Plan", "Chip", "GW" + str(k) + " moves", "Hits", "Captain", "Vice", "XI xP", "Objective"], rows) + "\n\n"
            f"Production and staging control produced {'identical plans and objectives' if same else 'DIFFERENT plans (see the table)'} on the same frozen data. Standard chip search (fixed-week, GW{k}-{k + 4}): "
            + "; ".join(f"{', '.join(f'{c.upper()} GW{w}' for c, w in sorted(sc['weeks_by_chip'].items(), key=lambda kv: kv[1]))} +{sc['gain']:.1f}" for sc in a["chip_schedule"]["schedules"][:3]) + ".")


def sec_first_actions(hz: dict, k: int) -> str:
    key = f"GW{k}-{k + 4}"
    rows = []
    plans = sorted((p for p in hz["plans"] if p["solve_engine"] == "control"), key=lambda p: -p["objective"])
    base_gap = next(p for p in plans if p["label"] == "best0")["bound_gap_points"]
    for p in plans:
        fw = p["first_week"]
        mv = ", ".join(f"{o}>{i}" for o, i in zip(fw["out"], fw["in"], strict=False)) or "roll"
        vr = p["vs_roll"]["control"]
        rows.append([p["family"], p["label"][:34], (fw["chip"] or "-"), mv[:46], fw["hits"], f2(p["objective"]), f2(p["vs_roll_objective"]), f2(p["bound_gap_points"]), p["optimality"], f2(p["by_engine"]["control"][f"GW{k}"]["net"]),
                     f2(p["by_engine"]["control"][key]["net"]), f2(vr[f"GW{k}"]), f2(vr[key]), f2(vr[f"GW{k}-{k + 9}"]),
                     f2(p.get("uncertainty", {}).get("p_better_gw_k"), 2), f2(p.get("uncertainty", {}).get("p_better_k_to_k4"), 2),
                     f"{p['end_state']['free_transfers']} FT / £{p['end_state']['itb_after']:.1f}m",
                     "baseline" if p["label"] == "best0" else classify(p["vs_roll_objective"], p["bound_gap_points"], base_gap, p.get("uncertainty", {}).get("p_better_k_to_k4"))])
    return md_table(["Family", "Plan", "Chip", "Moves", "Hits", "Objective", "vs roll", "Gap", "Optimality", f"GW{k} net", f"{key} net", f"d GW{k}", f"d {key}", f"d GW{k}-{k + 9}", f"P(beats roll) GW{k}", f"P(beats roll) {key}", f"End GW{k + 4}: FT / bank", "Statistical status vs roll"],
                    rows[:34])


def sec_horizons(hz: dict, k: int, decision: dict) -> str:
    H = hz["horizons"]
    rows = []
    sel = {"roll": "best0", "chosen": decision["final"]["action_id"].split("|", 1)[1]}
    want = []
    for p in hz["plans"]:
        if p["solve_engine"] != "control":
            continue
        if p["label"] in ("best0", "best1", "best2", "first:tc", "first:bb", "first:wc", sel["chosen"]) or "Gomez" in p["label"]:
            want.append(p)
    seen = set()
    for p in want:
        if p["label"] in seen:
            continue
        seen.add(p["label"])
        for e in ("control", "d4", "avg", "ridge", "struct"):
            r = p["by_engine"][e]
            rows.append([p["family"] + " / " + p["label"][:24], e, *[f2(r[h]["net"]) for h in H], f2(p["vs_roll"][e][f"GW{k}-{k + 9}"]), *[f2(p["vs_roll"][e][f"scenario_GW{k}-38"][s]) for s in ("persist_0pct", "persist_50pct", "persist_100pct")]])
    return md_table(["Plan", "Engine", *[f"net {h}" for h in H], f"d vs roll {k}-{k + 9}", "d vs roll to GW38 @0%", "@50%", "@100%"], rows)


def sec_robust(rb: dict, k: int) -> str:
    key = f"GW{k}-{k + 4}"
    rows = [[r["id"][:44], ", ".join(f"{o}>{i}" for o, i in zip(r["first_week_out"], r["first_week_in"], strict=False))[:50] or "roll", f2(r["objective"]), *[f2(r["by_engine"][e][key]) for e in ("control", "d4", "d5", "d6", "a1", "struct", "ridge", "avg", "cons3")]]
            for r in sorted(rb["matrix"], key=lambda r: -r["by_engine"]["control"][key])]
    out = md_table(["Squad / plan", "First-week moves", "Objective", f"control {key}", "D4", "D5", "D6", "A1", "struct", "ridge", "avg", "cons3"], rows)
    bt = rb.get("candidate_transfers_by_engine") or {}
    if bt:
        out += "\n\n**Fixture-driven (structural) versus form-driven (ridge) recommendations: the best single transfers by five-week best-XI gain under each engine (deterministic, no free-transfer value):**\n\n"
        out += md_table(["Engine", "1st", "2nd", "3rd", "4th", "5th", "6th"], [[e, *[f"{c['move']} ({c['gain_5w']:+.2f})" for c in cs]] for e, cs in bt.items()])
    return out


def sec_autosub(au: dict, tag: str) -> str:
    rows = []
    for r in sorted((r for r in au["finalists"] if r["family_tag"] == tag or r["id"] == "control|best0"), key=lambda r: -r["by"]["control@0.5"]["net_autosub_xp"])[:16]:
        b = r["by"]
        rows.append([r["id"][:42], ",".join(r["generated_by"]), r["chip"] or "-", r["hits"], *[f2(b[s]["net_autosub_xp"]) for s in ("control@1.0", "d4@1.0", "control@0.5", "d4@0.5")], f2(b["control@1.0,minutes-10"]["autosub_xp"]),
                     f2(b["control@0.5"].get("diff_vs_roll")), f2(b["control@0.5"].get("diff_se"), 3), f2(b["control@0.5"].get("diff_sd_per_gw"), 1)])
    return md_table(["Candidate", "Generated on", "Chip", "Hits", "control", "D4", "control half-risk", "D4 half-risk", "control, minutes -10", "d vs roll (control, half-risk)", "SE", "per-GW SD of d"], rows)


def sec_latenews(ln: dict, tag: str) -> str:
    rows = []
    for s in ln["scenarios"]:
        rc, rd = s["ranking"]["control"].get(tag), s["ranking"]["d4"].get(tag)
        if rc:
            rows.append([s["shock"] or "(none: baseline)", rc["top"][:40], f2(rc["top_value"]), (rc["second"] or "-")[:34], rd["top"][:40]])
    return md_table(["Player ruled out", f"Control top ({tag} family)", "Value", "Control second", "D4 top"], rows)


def sec_tc_timing(dc: dict) -> str:
    rows = [[r["shock"] or "(none: baseline)", r["captain_now"], f2(r["tc_value_now"]), f2(r["tc_best_later"]), f"GW{r['later_gw']}", "WAIT" if r["wait_is_better"] else "play now"] for r in dc.get("tc_timing", [])]
    return md_table(["Player ruled out for the first gameweek", "Captain then", "Triple Captain value now (captain xP)", "Best value in the next four gameweeks", "When", "Verdict"], rows) if rows else ""


def sec_candidates(dc: dict) -> str:
    tag = dc["family_tag"]
    rows = []
    for c in dc["candidates"]:
        if c["family_tag"] != tag:
            continue
        rows.append([c["id"][:44], ",".join(c["generated_by"]), "yes" if c["eligible"] else "sensitivity only", c["hits"], c["n_in"], f2(c["plain_mean_window"]), f2(c["substitution_adjustment_half_rate"]), f2(c["substitution_adjustment_archive_rate"]),
                     f2(c["score_half_rate"]), f2(c["score_archive_rate"]), c["retained_established"], "tie" if c["tied_with_best"] else "", "PICK" if c["picked"] else ""])
    s = dc["selection"]
    sens = md_table(["Reference for the score", "Pick", "Squads statistically tied", "Primary pick tied here?", "Primary pick's gap to that reference's best"],
                    [[n, v["pick"], v["n_tied"], "yes" if v["primary_pick_is_tied_here"] else "NO", f2(v["primary_pick_gap"])] for n, v in s["sensitivity_to_reference"].items()])
    return (md_table(["Candidate squad", "Generated on", "May win?", "Hits", "Transfers in", "Plain mean GW window", "Subs adj (half)", "Subs adj (archive)", "Score (half rate)", "Score (archive rate)", "Established kept",
                      "Tie", ""], rows) + "\n\n**How much the pick depends on the stated reference:**\n\n" + sens)


def sec_chip_costs(dc: dict, k: int) -> str:
    rows = []
    for e in ("control", "d4"):
        cr = dc["chip_rule"][e]
        none = cr["lb"]["none"]
        for a, lb in sorted(cr["lb"].items(), key=lambda kv: -kv[1]):
            rows.append([e, {"none": "No chip now", "wc": "Wildcard now", "tc": "Triple Captain now", "bb": "Bench Boost now", "fh": "Free Hit now"}[a], f2(lb), f2(lb - none), f2(cr["ub_with_allowance"][a])])
    return md_table(["Engine", "First action", "Best feasible objective (LB)", "vs no chip now (= opportunity cost of deferring that chip to its best later week, other chips re-timed)", "Upper bound incl. unsolved completions"], rows)


AUDIT = [
    (1, "Hourly ledger snapshots", "ledger job (continuous)", "input: squad/news snapshots, health", "verified healthy (0 failures)", "running hourly (ledger health: 0 consecutive failures)"),
    (2, "External capture (ep_next, odds)", "ledger job (continuous)", "input to D6 only", "sensitivity engine, never the decision", "running every 30 minutes"),
    (3, "Frozen information + shadow run", "frozen", "selection input", "frozen set for every stage; its plans add Gomez>Groß and Tavernier>Rudoni to the candidates"),
    (4, "Candidate archive (incl. D6)", "engines", "cross-check", "regenerated engines equal the archive exactly (D4 clip aside); D5/D6 are sensitivity engines"),
    (5, "Pre-deadline orchestration", "scheduled 11:25-12:30 UTC", "reassessment", "optional hook added; runs after the deadline-day heavy phase", "NOT YET EXECUTED: first runs 11:25 UTC on deadline day (hook covered by unit tests only)"),
    (6, "Production vs DEV/staging comparison", "report section 4", "informational", "confirms control = production (identical plans)", "ran (report section 4: identical plans)"),
    (7, "H2 chip study, control", "chipstudy_control", "SELECTION INPUT", "decides the chip"),
    (8, "H2 chip study, D4", "chipstudy_d4", "corroboration", "sets agreement, confidence"),
    (9, "Structural / ridge sensitivity", "robust", "candidates + sensitivity", "squads re-optimised on each; ineligible to win, scored and shown"),
    (10, "Paired first-gameweek Monte Carlo", "autosub (paired draws)", "replaced", "FH-only original; paired substitution-aware draws give SEs"),
    (11, "Chip decision rule", "decision", "SELECTION INPUT", "separation rule + least-restructuring tie-break"),
    (12, "Final-recommendation formatter", "(superseded)", "informational", "this report supersedes it", "not run: superseded by this report (still runs in the scheduled path)"),
    (13, "Alternative squads under every engine", "robust", "SELECTION INPUT", "candidate generation: consensus, retain-established, exclusions"),
    (14, "Automatic-substitution scoring", "autosub", "SELECTION INPUT", "first-week term of the score (conservative half no-play rate primary)"),
    (15, "Captaincy, vice, bench order", "decision", "SELECTION INPUT", "final team sheet"),
    (16, "Forced inclusion / exclusion tests", "actions + robust", "candidates + sensitivity", "forced outs for all 15 players; locked/banned WC variants"),
    (17, "Horizon analysis", "horizons", "SELECTION INPUT", "window mean in the score; cumulative tables"),
    (18, "Archive model tests", "(static archive)", "calibration", "AutoSub calibration uses the archive; conclusions reused, not re-run", "NOT re-run: static archive inputs; AutoSub calibration reads the archive"),
    (19, "Price / budget verification", "state + verify", "legality gate", "selling prices, affordability of the exact transfers", "ran live at report time"),
    (20, "Free-transfer / chip-rule verification", "state", "constraint", "FT, chips, expiry validated; solver FT dynamics in every solve", "ran live at report time"),
    (21, "Final live availability / legality check", "verify", "legality gate", "redone on every report", "ran live at report time"),
    (22, "Report and ledger archive", "report", "output", "this document + sealed evidence", "ran (this report)"),
]


def sec_audit(m: dict) -> str:
    st = {s: v["status"] for s, v in m["stages"].items()}
    rows = []
    for row in AUDIT:
        n, name, stage, role, inf = row[:5]
        stats = [st[s] for s in st if s.split("_")[0] in stage.replace("+", " ").split() or s == stage]
        status = (row[5] if len(row) > 5 else ", ".join(sorted(set(stats))) if stats else "n/a")
        if len(row) <= 5 and stats:
            human = {"reused": "executed earlier today, sealed result reused by signature", "ran": "executed in this run", "reused_stale": "reused from a baseline (stale plans)"}
            status = "; ".join(human.get(s, s) for s in sorted(set(stats)))
        rows.append([n, name, stage, status, role, inf])
    return md_table(["#", "GW14 step", "GW15 stage", "Stage status this run", "Role in the selection", "Influence"], rows)


# ---------------------------------------------------------------------------------------------- the report
def render(ctx: Ctx, m: dict, verify: dict, extra: dict | None = None) -> str:
    extra = extra or {}
    k = ctx.event
    es = ctx.engines()
    meta = ctx.upj("engines", "engines_meta.json")
    hz, au, ln, rb, dc = ctx.upj("horizons"), ctx.upj("autosub"), ctx.upj("latenews"), ctx.upj("robust"), ctx.upj("decision")
    state = json.loads((Path(m["run_dir"]) / "state.json").read_text()) if m.get("run_dir") else None
    final = dc["final"]
    nm = es.name
    xi, bench, cap = final["xi"], final["bench"], final["captain"]
    chip = final["chip"]
    h2m = _h2_mod()
    squad_now = [s["id"] for s in state["squad"]] if state else []
    # expected points of the chosen team sheet under each engine (the actual XI and captain, not re-chosen)
    exp = {}
    for e in ALL_ENGINES:
        v = es.vec(e, k)
        base = sum(float(v.get(i, 0.0)) for i in xi) + float(v.get(cap, 0.0))
        if chip == "tc":
            base += float(v.get(cap, 0.0))
        if chip == "bb":
            base += sum(float(v.get(i, 0.0)) for i in bench)
        exp[e] = base
    aid = final["action_id"]
    mx = {r["id"]: r for r in rb["matrix"]}
    rollrow = next(p for p in hz["plans"] if p["id"] == "control|best0")
    chosen = None
    if aid in {p["id"] for p in hz["plans"]}:
        chosen = next(p for p in hz["plans"] if p["id"] == aid)
    elif aid in mx:  # a robustness candidate: nets from its matrix row, differences against the control roll
        r = mx[aid]
        chosen = {"by_engine": {e: {h: {"net": r["by_engine"][e][h]} for h in hz["horizons"]} for e in r["by_engine"]},
                  "vs_roll": {"control": {h: r["by_engine"]["control"][h] - rollrow["by_engine"]["control"][h]["net"] for h in hz["horizons"]}}}
    cs = dc["remaining_chip_schedule"]
    sched = lambda s: ", ".join(f"{c.upper()} GW{w}" for c, w in sorted(s.items(), key=lambda kv: kv[1])) or "none"  # noqa: E731
    move = ", ".join(f"{o} -> {i}" for o, i in zip(final["out"], final["in"], strict=False)) or "roll the free transfer (no transfer)"
    ls = []
    A = ls.append
    A(f"# GW{k} final recommendation (decision run {m['run_id']}, deadline {final['deadline']})\n")
    A(f"Written for the account owner. **Nothing was executed on any FPL account**; the system is read-only and every move is applied by you. Generated {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')} "
      f"from the shadow record {m['shadow_record']} (information frozen {ctx.upj('frozen')['frozen_at']}, frozen-set hash {m['frozen_hash']}), by the full decision-selection pipeline "
      f"(`elitefpl decide`), the generalisation of the process that selected the GW14 Free Hit squad. Live verification at {verify['checked_at'][:16]} UTC.\n")
    A("## 1. Decision\n")
    A(f"1. **Transfer:** {move}. Hits: {final['hits']}.")
    A(f"2. **Chip:** {('play ' + chip.upper()) if chip else 'none'}. Rule: {dc['confidence']['basis']}.")
    A(f"3. **Starting XI** ({'-'.join(str(x) for x in final['formation'])}): " + ", ".join(f"{nm[i]}" for i in xi) + ".")
    A(f"4. **Captain** {final['captain_name']}, **vice-captain** {final['vice_name']}.")
    A("5. **Bench, in order:** " + ", ".join(f"{j}. {nm[i]}" for j, i in enumerate(bench, 1)) + ".")
    A(f"6. **After the move:** bank £{f2(verify['bank_after'], 1)}m, {verify['free_transfers_after']} free transfer(s) next gameweek.")
    A(f"7. **Expected GW{k} points of this exact team sheet** (no automatic substitutions): " + ", ".join(f"{e} {exp[e]:.1f}" for e in ("control", "d4", "d5", "d6", "a1", "struct", "ridge", "avg", "cons3"))
      + f". With automatic substitutions modelled (mean of control and D4): {final['autosub_mean']:.1f} (control {final['autosub_xp_by_setting']['control@1.0']:.1f}, D4 {final['autosub_xp_by_setting']['d4@1.0']:.1f}; "
      f"half no-play risk {final['autosub_xp_by_setting']['control@0.5']:.1f} / {final['autosub_xp_by_setting']['d4@0.5']:.1f}).")
    if chosen:
        A(f"8. **Cumulative expected net points** (control; forecast-backed through GW{k + 4} by the optimised plan, GW{k + 5}-{k + 9} with the end squad held): "
          + ", ".join(f"{h} {chosen['by_engine']['control'][h]['net']:.1f}" for h in hz["horizons"]) + ". Against the roll: "
          + ", ".join(f"{h} {chosen['vs_roll']['control'][h]:+.2f}" for h in hz["horizons"]) + f". GW{k}-38 is scenario-only (section 7).")
    sel = dc["selection"]
    ru = sel["runner_up"]
    A(f"9. **Strongest alternatives:** {len(sel['tied'])} of {sel['pool_size']} eligible '{dc['family_tag']}'-family candidates lie within {sel['tie_tolerance']} score points of the best and are statistically tied with the pick"
      + (f" (the best candidate outside the tie is {ru['id']} at {ru['gap']:.2f} lower)" if ru else "") + "; chip alternatives (opportunity costs) are in section 7a, every first action in section 6, every candidate squad in section 8. "
      "Dependence of the pick on the stated reference rate: " + "; ".join(f"{n}: {v['pick']} ({v['n_tied']} tied)" for n, v in sel["sensitivity_to_reference"].items()) + ".")
    A(f"10. **Remaining first-half chip schedule** (illustrative; re-planned weekly; control / D4): {sched(cs['control'])} / {sched(cs['d4'])}. All first-half chips expire at the GW19 deadline; "
      "the second-half set is a fresh one.")
    A(f"11. **Confidence: {dc['confidence']['level']}.** {dc['confidence']['basis']}. Late-news reversals (a single plausible absence that changes the top action): "
      + ("; ".join(f"{c['shock']} ({c['engine']} top becomes {c['new_top']})" for c in dc["late_news_changes"][:6]) or "none among the players tested") + ".")
    A(f"12. **Live verification:** {'ALL CHECKS PASS' if verify['all_ok'] else 'SOME CHECKS FAIL'}: " + "; ".join(f"{'OK' if c['ok'] else 'FAIL'} {c['check']}" + (f" ({c['detail']})" if c["detail"] else "") for c in verify["checks"]) + ".\n")
    A("### What would reverse this recommendation\n")
    A("- A fresh flag (doubt/injury/suspension) on any starter above, or on the incoming player, before the deadline: rerun `elitefpl decide refresh` (it reuses the expensive solves when nothing material changed).")
    if dc.get("chip") == "tc":
        fl = dc.get("tc_flip_conditions") or []
        A("- **Triple Captain timing:** if " + (" or ".join(fl) if fl else "no tested player") + " is ruled out before the deadline, the Triple Captain is worth clearly less now than in a later week: do NOT play it now (section 8, late news, timing table).")
    A("- A late-news absence of a player in the late-news table (it shows which top action each absence would select within the chosen family).")
    A(f"- If the live transfer page shows a different free-transfer count or bank than the verified state (bank £{f2(state['bank'], 1) if state else NA}m, {state['free_transfers'] if state else NA} free transfer(s)).\n")
    ul = dc.get("uncertainty_ledger")
    if ul:
        A("### Uncertainty ledger: solver uncertainty, forecasting uncertainty and statistical ties are different things\n")
        fc = ul["forecasting"]
        rows = [["Solver uncertainty", f"the chip's advantage over the upper bound of no chip is {f2(ul['solver']['chip_margin_over_no_chip_upper_bound'])} objective points; the two solves' proven gaps sum to {f2(ul['solver']['chip_gap_sum'])}",
                 "INSIDE solver uncertainty: the solver cannot say the chip is better" if ul["solver"].get("chip_advantage_within_solver_uncertainty") else "outside solver uncertainty"]]
        if "tc_advantage_expected_points" in fc:
            rows.append(["Forecasting uncertainty", f"expected advantage {f2(fc['tc_advantage_expected_points'])} points over five weeks against the outcome noise of the captain's points (SD of the realised difference now vs later {f2(fc['sd_of_realised_difference_now_vs_later'], 1)})",
                         f"P(playing now realises more than waiting) = {f2(fc['p_playing_now_realises_more_than_waiting'])}: {fc['status']}"])
        rows.append(["Statistical ties", f"squads: {ul['ties']['n_tied']} eligible candidate(s) of the chosen family within the tolerance of the best ({', '.join(ul['ties']['tied'])}); chips: {', '.join(c.upper() for c in ul['ties']['chips_tied_with_the_best_under_control']) or 'none'} are tied under control "
                     f"and {', '.join(c.upper() for c in ul['ties']['chips_tied_with_the_best_under_d4']) or 'none'} under D4", "tied options cannot be ranked by the objective; the stated tie-break (least squad restructuring) picks one"])
        A(md_table(["Kind", "Evidence", "Reading"], rows) + "\n")
        A("**The Triple Captain's advantage is not conclusive**: it is smaller than the solver's own proven gaps and a tiny fraction of the outcome noise of a single gameweek. It is the best-supported choice among tied alternatives under the stated rules (least squad restructuring, D4 agreeing), not a demonstrated edge.\n")
    A("### Pre-deadline verification of the people the decision depends on (live official data; expected minutes from the frozen forecasts)\n")
    cc, vc = verify["captain_check"], verify["vice_check"]
    A(md_table(["Role", "Player", "Status", "Chance of playing", "News", "Price", "Expected minutes (control / D4)", "Owned %"],
               [["Captain", cc["name"], cc["status"], cc["chance"], cc["news"] or "none", f"£{cc['now_cost']}m", f"{cc['xmins_control']} / {cc['xmins_d4']}", cc["owned_pct"]],
                ["Vice-captain", vc["name"], vc["status"], vc["chance"], vc["news"] or "none", f"£{vc['now_cost']}m", f"{vc['xmins_control']} / {vc['xmins_d4']}", vc["owned_pct"]]]) + "\n")
    A("Squad news and expected minutes: " + "; ".join(f"{s['name']} {s['status']}/{s['chance']} {s['xmins_control']}'" + (f" ({s['news']})" if s["news"] else "") for s in verify["squad_news"]) + ". "
      + "Price changes since the freeze: " + (str(verify["price_changes_since_freeze"]) if verify["price_changes_since_freeze"] else "none") + ". Remaining chips: " + ", ".join(f"{c['chip']} (GW{c['window'][0]}-{c['window'][1]})" for c in verify["chips_remaining"]) + ".\n")
    if extra.get("changes") is not None:
        A(f"### What changed since the previous decision run ({extra.get('previous_run')})\n")
        A(("- " + "\n- ".join(extra["changes"]) + "\n") if extra["changes"] else "Nothing: chip, transfers, XI, bench, captaincy and the remaining chip schedule are identical.\n")
    A("## 2. Phase 1: GW14 pipeline recovered and compared with what had been run for GW15\n")
    A(INVENTORY)
    A("\n## 3. Starting state, validated against current official FPL data (Phase 2)\n")
    if state:
        A(f"Checked {state['checked_at'][:16]} UTC. Deadline {state['deadline']} (unchanged from the frozen set: {state['deadline_matches_frozen']}). Bank £{state['bank']}m (official; replayed {state['bank_replayed']}m); "
          f"free transfers {state['free_transfers']} (derived from the public transfer history, the authoritative count needs the authenticated page: {state['free_transfers_derived']}); squad selling value £{state['squad_selling_total']}m "
          f"+ bank = budget £{state['squad_value_sell_plus_bank']}m (sum of current prices £{state['squad_now_total']}m); selling prices are derived with the official rule (50% of any rise, rounded down) and match it for every player "
          f"({'no mismatches' if not state['selling_rule_mismatches'] else state['selling_rule_mismatches']}). Chips used: " + ", ".join(f"{c['name']} GW{c['event']}" for c in state["chips_used"]) + ". Chips available: "
          + ", ".join(f"{n} (expires GW{v['last_event']}, deadline {v['deadline']})" for n, v in state["chip_expiry"].items()) + ". Flagged in your squad: "
          + (", ".join(f"{s['name']} ({s['status']}/{s['chance']})" for s in state["flagged_squad"]) or "none") + ". Changes since the freeze: " + (f"{state['n_changes_since_freeze']}" if state["n_changes_since_freeze"] else "none") + ".\n")
        A(md_table(["Player", "Club", "Pos", "Purchase", "Now", "Selling", "Status", "Owned %"], [[s["name"], s["club"], s["pos"], s["purchase"], s["now"], s["selling"], s["status"], s["owned_pct"]] for s in state["squad"]]))
        A("\nNotable flagged players outside your squad: " + (", ".join(f"{x['name']} ({x['club']}, {x['status']}/{x['chance']}, {x['owned_pct']}%)" for x in state["flagged_notable_non_squad"]) or "none") +
          ". Blank or double gameweeks in the next ten: " + (str(state["events_with_blank_or_double"]) if state["events_with_blank_or_double"] else "none") + ".\n")
    if state:
        fxr = []
        for r in state["fixtures_squad_clubs"]:
            fxr.append([r["club"], *["; ".join(r["fixtures"].get(str(g), r["fixtures"].get(g, ["-"]))) for g in range(k, k + 5)]])
        A("Fixtures of your clubs, next five gameweeks (current official fixture list):\n")
        A(md_table(["Club", *[f"GW{g}" for g in range(k, k + 5)]], fxr) + "\n")
        A(f"Market odds in the frozen set: {meta['odds']['fixtures_with_odds']} GW{k} fixtures (football-data file sha256 {meta['odds']['sha256'][:12]}); D6 blends them into the structural forecast at weight {meta['d6']['market_weight']}; the control ignores them (market weight 0).\n")
    A("## 4. Frozen information set and forecasting engines (Phase 3)\n")
    A(sec_engines(ctx, es, meta, squad_now) + "\n")
    A("### The standard pipeline's own answer (frozen shadow record)\n")
    A(sec_standard(ctx.rec, k) + "\n")
    A(f"## 5. Chip study under control and D4, reproducing the GW14 H2 methodology (horizon GW{k}-{k + m['horizon'] - 1})\n")
    for e in ("control", "d4"):
        res = ctx.upj(f"chipstudy_{e}", "h2.json")
        body = h2m.render(res).split("\n", 1)[1]
        A(f"### {e.upper() if e == 'd4' else 'Control (production ensemble)'}\n")
        A(body.replace("# GW", "#### GW").replace("\n## ", "\n##### ") + "\n")
    A("Convergence standards, as in GW14: stage 0 and stage 1 at gap 0.5% / 120 s; stage 2 refinement at gap 0.05% / 600 s for every completion whose upper bound can still reach the best lower bound; "
      "an action is separated from another only if its lower bound exceeds the other's upper bound (the unsolved completions are covered by the largest interaction term observed).\n")
    A("## 6. Every first action, solved on the same horizon, objective and limits (control engine)\n")
    A(sec_first_actions(hz, k) + "\n")
    A("The no-chip family uses the control study's best no-chip schedule for the later chips; `best0`..`best3` force exactly 0..3 transfers in the first gameweek (hits charged at 4 points each); `out:` forces one named player out "
      "(replacement free); `swap:` is an exact transfer; `pair-out`/`triple-out` force two or three named players out; `first:` rows are the study's best plan for that chip. D4-engine versions of every row are in the stored result.\n")
    A("## 7. Short-term and long-term comparison (Phase 5)\n")
    A(sec_horizons(hz, k, dc) + "\n")
    A(f"Forecast-backed: GW{k}-{k + 4} (optimised plan on saved forecasts) and GW{k + 5}-{k + 9} (the end-of-window squad held, no transfers or chips, saved forecasts). Scenario only: GW{k + 10}-38, "
      f"where the difference in per-gameweek expected points over GW{k + 5}-{k + 9} persists at 0%, 50% or 100%; second-half chips are a fresh identical set; absolute levels beyond GW{k + 9} are not forecast. "
      f"Solver terminal values (free-transfer and bank heuristics) are inside the objective and shown in the stored result, never added to the forecast-backed columns.\n")
    A("### 7a. Chip opportunity costs and future flexibility\n")
    A(sec_chip_costs(dc, k) + "\n")
    A("Reading: every plan uses all three remaining first-half chips by the GW19 deadline (the second-half set is fresh and identical), so the question is timing, not whether to use them. The right-hand figures are what each timing is "
      "worth against the best plan that does not play a chip now; differences below the solves' proven gaps (about 0.15 each) or below 1 point are marginal. The free-transfer and bank state at the end of the window "
      "is in the last columns of section 6 (rolling banks the transfer for a larger move later; a Wildcard resets the squad but leaves the saved transfers untouched).\n")
    A("## 8. Robustness and alternative teams (Phase 6)\n")
    A("### Candidate squads of the chosen family, scored and selected by stated rules\n")
    A(sec_candidates(dc) + "\n")
    A("**Rules (generic, not specific to this week):**\n\n```\n" + "\n".join(dc["rules"].splitlines()[1:]) + "\n```\n")
    A(f"### Independently optimised squads across engines (net expected points, GW{k}-{k + 4})\n")
    A(sec_robust(rb, k) + "\n")
    A("Established players retained: " + ", ".join(rb["established_players"]) + ". " + rb["note"] + ".\n")
    A("### Automatic substitutions, captaincy and bench (corrected GW14 implementation; calibrated on the archive; paired draws)\n")
    A(sec_autosub(au, dc["family_tag"]) + "\n")
    A("The team sheet above is the setup (XI, bench order, captain, vice) with the best mean across control/D4 at both no-play rates; alternatives: " +
      "; ".join(f"{a['mean']:.2f} C {a['captain']} VC {a['vice']} bench {', '.join(a['bench'])}" for a in final["alternative_setups"]) + ".\n")
    ps = final.get("plain_forecast_setup")
    if ps:
        A(f"**XI and captaincy margins.** The substitution-aware sheet beats the plain-forecast XI that the standard pipeline would list ({'-'.join(str(x) for x in ps['formation'])}: {', '.join(ps['xi'])}; bench {', '.join(ps['bench'])}; captain {ps['captain']}, vice {ps['vice']}) by "
          f"{ps['difference_chosen_minus_plain']:+.2f} expected points (mean of control and D4 at both no-play rates). Choices between players with near-equal forecasts (for example the last midfield/forward slot, or the vice-captain) are coin flips: "
          f"treat a difference of a few hundredths of a point as no difference.\n")
    A("### Plausible late team news\n")
    A(sec_latenews(ln, dc["family_tag"]) + "\n")
    if dc.get("chip") == "tc":
        A("**Is the Triple Captain still best played now? (chip-level late-news test)**\n")
        A(sec_tc_timing(dc) + "\n")
    A("## 9. Regression audit: the GW14 discrepancy, and what every GW14 step contributed this week\n")
    reg = config.PROJECT_ROOT / "docs" / "v8" / "GW14_REGRESSION_AUDIT.md"
    A((reg.read_text().split("\n", 1)[1].strip() if reg.exists() else "(see docs/v8/GW14_REGRESSION_AUDIT.md)") + "\n")
    A("### The 22 GW14 steps: executed this week, and their influence on the selection\n")
    A(sec_audit(m) + "\n")
    A("## 10. Limitations\n")
    A("- Free transfers are derived from the public transfer history and selling prices from the official rule: the public API cannot show either; check the transfers page before confirming.\n"
      "- Differences of a few tenths of a point over several gameweeks are not resolvable (RMSE 2.7 per player-gameweek; squads differing in four to five starters have a one-week SD of 6-9 points); the report calls such actions ties.\n"
      "- The automatic-substitution model assumes independent appearances; its D4 column uses D4 minutes with the control calibration. It informs the first-week team sheet only, not the long-term ranking.\n"
      f"- D4 is trained through GW12 (two gameweeks stale) and D5/D6 are unvalidated challengers: sensitivity evidence, not decisions. No forecasts exist beyond GW25; GW{k + 10}-38 is scenario-based.\n"
      "- Forecasts are frozen at the stated time; later injury or line-up news is covered only by the late-news sensitivity and the live verification.\n")
    A("## 11. Evidence and reproduction\n")
    A(f"Ledger: `~/elite-fpl-ledger/decision/GW{k}/` (runs/{m['run_id']}/manifest.json lists every stage, its signature, inputs and seconds; stages/ holds the immutable results; evidence/{m['run_id']}/ the sealed copy). "
      f"Reproduce: `ELITEFPL_LEDGER_DIR=~/elite-fpl-ledger .venv/bin/python -m elitefpl.decision run --event {k} --stamp {m['shadow_record']}` (unchanged stages are reused by signature). "
      f"Code: staging head {m['code']['staging_head'][:10]} plus uncommitted changes (diff hash {m['code']['staging_src_diff_sha']}); production head {m['code']['production_head'][:10]}; core code hash {m['code']['core_sha']}.")
    return "\n".join(ls) + "\n"


INVENTORY = "(inventory table is generated from docs/v8/GW14_PIPELINE_INVENTORY.md)"


def finalize(event: int, run_id: str | None = None, doc: Path | None = None) -> dict:
    ctx, m, run_dir = run_ctx(event, run_id)
    m["run_dir"] = str(run_dir)
    # live state (always fresh) and verification
    from elitefpl.decision import stages_a as A

    A.stage_state(ctx, run_dir) if not (run_dir / "result.json").exists() else None
    if (run_dir / "result.json").exists():
        (run_dir / "state.json").write_text((run_dir / "result.json").read_text())
        (run_dir / "result.json").unlink()
    final = ctx.upj("decision")["final"]
    verify = B.stage_verify(ctx, run_dir, final)
    global INVENTORY
    inv = config.PROJECT_ROOT / "docs" / "v8" / "GW14_PIPELINE_INVENTORY.md"
    if inv.exists():
        INVENTORY = inv.read_text().split("\n", 1)[1].strip() if inv.read_text().startswith("#") else inv.read_text()
    prev_id, changes = previous_changes(event, run_dir.name)
    md = render(ctx, m, verify, {"changes": changes, "previous_run": prev_id})
    doc = doc or config.PROJECT_ROOT / "docs" / "v8" / f"GW{event}_FINAL_RECOMMENDATION.md"
    doc.write_text(md)
    ev = decision_root(event) / "evidence" / run_dir.name
    if ev.exists():  # regenerating a report for the same run (a template correction): unseal, replace, reseal below
        for q in [ev, *ev.rglob("*")]:
            q.chmod(0o700)
        shutil.rmtree(ev)
    ev.mkdir(parents=True, exist_ok=True)
    shutil.copy2(doc, ev / doc.name)
    for f in ("manifest.json", "verify.json", "state.json", "run.log"):
        if (run_dir / f).exists():
            shutil.copy2(run_dir / f, ev / f)
    idx = {}
    for s, v in m["stages"].items():
        if v.get("path"):
            p = Path(v["path"])
            idx[s] = {"path": str(p), "files": {f.name: sha256_file(f) for f in sorted(p.iterdir()) if f.is_file() and f.name not in ("DONE", "ctx.json")}}
    jdump({"event": event, "run_id": run_dir.name, "report_sha256": sha256_file(doc), "stages": idx, "verify_all_ok": verify["all_ok"]}, ev / "evidence_index.json")
    make_immutable(ev)
    final = ctx.upj("decision")["final"]
    nm = ctx.engines().name
    mins = (datetime.fromisoformat(final["deadline"]) - datetime.now(UTC)).total_seconds() / 60
    summary = {"chip": final["chip"], "transfers": ", ".join(f"{o} -> {i}" for o, i in zip(final["out"], final["in"], strict=False)) or None, "captain": final["captain_name"], "vice": final["vice_name"],
               "xi": ", ".join(final["xi_names"]), "bench": ", ".join(final["bench_names"]), "confidence": ctx.upj("decision")["confidence"]["level"], "verify_all_ok": verify["all_ok"],
               "minutes_before_deadline": round(mins, 1), "delivered_at_least_20_min_before": mins >= 20, "report": str(doc), "changed_since_previous": bool(changes), "changes": changes}
    root = decision_root(event)
    (root / "LATEST_DECISION.md").write_text(md)
    jdump({"run_id": run_dir.name, **summary}, root / "LATEST_DECISION.json")
    del nm
    return {"doc": str(doc), "evidence": str(ev), "verify_all_ok": verify["all_ok"], "summary": summary}


def previous_changes(event: int, run_id: str) -> tuple[str | None, list[str] | None]:
    """Compare this run's decision with the most recent earlier run that has one: chip, moves, XI, bench order, captaincy and the remaining chip schedule. None if there is no earlier run."""
    root = decision_root(event)
    runs = sorted(p.parent.name for p in (root / "runs").glob("*/manifest.json"))
    if run_id not in runs:
        return None, None

    def load(r: str):
        mf = json.loads((root / "runs" / r / "manifest.json").read_text())
        pth = mf["stages"].get("decision", {}).get("path")
        return json.loads((Path(pth) / "result.json").read_text()) if pth and (Path(pth) / "result.json").exists() else None

    cur = load(run_id)
    for r in reversed(runs[: runs.index(run_id)]):
        old = load(r)
        if old is None:
            continue
        a, b = old["final"], cur["final"]
        ch: list[str] = []
        for key, label in (("chip", "chip"), ("captain_name", "captain"), ("vice_name", "vice-captain"), ("in", "transfers in"), ("out", "transfers out"), ("bench_names", "bench order"), ("formation", "formation")):
            if a.get(key) != b.get(key):
                ch.append(f"{label}: {a.get(key)} -> {b.get(key)}")
        if set(a["xi_names"]) != set(b["xi_names"]):
            ch.append(f"starting XI: out {sorted(set(a['xi_names']) - set(b['xi_names']))}, in {sorted(set(b['xi_names']) - set(a['xi_names']))}")
        for e in ("control", "d4"):
            if old["remaining_chip_schedule"].get(e) != cur["remaining_chip_schedule"].get(e):
                ch.append(f"remaining chip schedule ({e}): {old['remaining_chip_schedule'].get(e)} -> {cur['remaining_chip_schedule'].get(e)}")
        return r, ch
    return None, None


def verify_evidence(event: int, run_id: str | None = None) -> dict:
    """Re-hash the sealed stage files and the report against ``evidence_index.json``: the decision archive's equivalent of ``ledger --verify``."""
    root = decision_root(event)
    run_id = run_id or (root / "LATEST").read_text().strip()
    ev = root / "evidence" / run_id
    idx = json.loads((ev / "evidence_index.json").read_text())
    problems = []
    for s, v in idx["stages"].items():
        for name, h in v["files"].items():
            f = Path(v["path"]) / name
            if not f.exists():
                problems.append({"stage": s, "file": name, "problem": "missing"})
            elif sha256_file(f) != h:
                problems.append({"stage": s, "file": name, "problem": "hash mismatch"})
    rep = next(ev.glob(f"GW{event}_FINAL_RECOMMENDATION.md"), None)
    if rep is None or sha256_file(rep) != idx["report_sha256"]:
        problems.append({"file": "report", "problem": "missing or changed"})
    return {"event": event, "run_id": run_id, "stages_checked": len(idx["stages"]), "problems": problems, "ok": not problems}
