#!/usr/bin/env python3
"""The final pre-deadline recommendation, assembled from what the pre-deadline pipeline already produced (read-only; recomputes nothing, changes nothing, executes nothing).

    ELITEFPL_LEDGER_DIR=~/elite-fpl-ledger .venv/bin/python scripts/v7/final_recommendation.py [event]    (default: the next event in the ledger health file)

Reads ledger/predeadline/GW<k>/{state.json, last_good/production/summary.json + projections.parquet, last_good/staging/summary.json} and, if present, the newest H2 chip-study file in
docs/v7/stage7/. Writes ledger/predeadline/GW<k>/FINAL_RECOMMENDATION.md (and a time-stamped copy in final_history/) and prints it. States, in order: transfer, chip, captain and vice,
starting XI, exact bench order, transfer deductions, expected points, strongest alternative, solver gap, remaining chip schedule through GW19, data freshness, and whether the chip study
materially changed the recommendation. If the pipeline failed it reports the last validated fallback and its timestamp instead. A field that is not available is shown as "not available",
never inferred.
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import sys
from pathlib import Path

import pandas as pd

LEDGER = Path(os.environ.get("ELITEFPL_LEDGER_DIR", Path.home() / "elite-fpl-ledger"))
H2_DIR = Path(os.environ.get("ELITEFPL_H2_DIR") or Path(__file__).resolve().parents[2] / "docs" / "v7" / "stage7")
POS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
NA = "not available"


def load_json(p: Path):
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return None


def _mod():
    spec = importlib.util.spec_from_file_location("h2_report", Path(__file__).with_name("h2_report.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def find_tagged(tag: str):
    import re

    files = sorted(f for f in H2_DIR.glob(f"h2_2*_{tag}.json") if re.match(rf"h2_\d{{8}}T\d{{6}}Z_{tag}\.json$", f.name))
    return (json.loads(files[-1].read_text()), files[-1].name) if files else (None, None)


def h2_decision():
    import re

    files = sorted(f for f in H2_DIR.glob("h2_2*.json") if re.match(r"h2_\d{8}T\d{6}Z\.json$", f.name))  # the evening study (no tag)
    if not files:
        return None, None
    spec = importlib.util.spec_from_file_location("h2_report", Path(__file__).with_name("h2_report.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = json.loads(files[-1].read_text())
    return mod, (res, mod.decide(res), files[-1].name)


def week_lines(w: dict, ptype: dict, label: str) -> list[str]:
    pos = lambda i: POS.get(ptype.get(i, 0), "?")  # noqa: E731
    by = sorted(zip(w["xi_ids"], w["xi"], strict=True), key=lambda z: (ptype.get(z[0], 9), z[1]))
    xi = ", ".join(f"{pos(i)} {n}{' (C)' if i == w['captain_id'] else ' (VC)' if i == w.get('vice_id') else ''}" for i, n in by)
    cnt = {k2: sum(1 for i in w["xi_ids"] if ptype.get(i) == k2) for k2 in (2, 3, 4)}
    xi += f" (formation {cnt[2]}-{cnt[3]}-{cnt[4]})"
    bench = "; ".join(f"{n + 1}. {nm} ({pos(i)})" for n, (i, nm) in enumerate(zip(w["bench_ids"], w["bench"], strict=True)))
    return [f"**{label}**", "", f"* Starting XI: {xi}", f"* Bench, in order: {bench}", f"* Captain {w['captain']}, vice-captain {w.get('vice') or 'not available'}",
            "* Transfers: " + (f"{', '.join(w['out']) or '-'} out, {', '.join(w['in']) or '-'} in" if w["in"] else "none (the free transfer rolls)" if w["chip"] != "FH" else "free in a Free Hit week; the permanent squad reverts afterwards"),
            f"* Hits: {w['hits']} ({4 * w['hits']} points); expected points this gameweek {w['xp_lineup']:.2f}" if w.get("xp_lineup") is not None else f"* Hits: {w['hits']}", ""]


def fh_vs_none_block(ptype: dict, proj: pd.DataFrame, k: int, state: dict, prod: dict) -> tuple[list[str], dict | None]:
    fin, fn = find_tagged("final")
    if not fin or not {"none", "fh"} <= set(fin["actions"]):
        return ["## 3b. Free Hit versus no chip on identical fresh inputs", "", "**Not available:** the morning study did not run or did not finish; the evening study (previous section) stands, with its older data.", ""], None
    mod = _mod()
    ub, imax = mod.effective_bounds(fin)
    A = fin["actions"]
    fh, no = A["fh"], A["none"]
    diff = fh["best_lower_bound"] - no["best_lower_bound"]
    sel = "fh" if diff > 0 else "none"
    other = "none" if sel == "fh" else "fh"
    overlap = A[sel]["best_lower_bound"] <= ub[other]
    L = ["## 3b. Free Hit versus no chip on identical fresh inputs", "", f"Study `{fn}` run from one snapshot of FPL data taken at {fin['stamp']} UTC (the same inputs for both options; the pre-deadline pipeline froze its own inputs later). Horizon GW{fin['weeks'][0]} to GW{fin['weeks'][-1]}; "
         f"free transfers {fin['free_transfers']}, bank £{fin['bank'] / 10:.1f}m.", "", "| | Free Hit in GW14 | No chip in GW14 |", "|---|---|---|",
         f"| Cumulative expected points GW14-19 (solver objective, best feasible) | **{fh['best_lower_bound']:.2f}** | **{no['best_lower_bound']:.2f}** |",
         f"| Upper bound (solved set / including unsolved completions) | {fh['upper_bound_of_solved_set']:.2f} / {ub['fh']:.2f} | {no['upper_bound_of_solved_set']:.2f} / {ub['none']:.2f} |",
         f"| Optimality gap of the best schedule (objective points) | {fh['best'].get('bound_gap_points', float('nan')):.2f} | {no['best'].get('bound_gap_points', float('nan')):.2f} |",
         f"| Expected points GW14 | {fh['best']['weeks'][0]['xp_lineup']:.2f} | {no['best']['weeks'][0]['xp_lineup']:.2f} |" if fh['best']['weeks'][0].get('xp_lineup') is not None else "| Expected points GW14 | not available | not available |",
         "| Remaining chip schedule | " + ", ".join(f"{c.upper()} GW{w}" for c, w in sorted(fh['best']['schedule'].items(), key=lambda kv: kv[1])) + " | " + ", ".join(f"{c.upper()} GW{w}" for c, w in sorted(no['best']['schedule'].items(), key=lambda kv: kv[1])) + " |",
         "", f"**Difference (Free Hit minus no chip): {diff:+.2f} expected points over six gameweeks.** Solved-set separation {fh['best_lower_bound'] - no['upper_bound_of_solved_set']:+.2f}; against the conservative bound (unsolved completions allowed, interaction term up to {imax:.2f}) {fh['best_lower_bound'] - ub['none']:+.2f}.", ""]
    for lab, act in (("Option A: Free Hit in GW14 (complete temporary 15-player squad)", fh), ("Option B: no chip in GW14", no)):
        L += week_lines(act["best"]["weeks"][0], ptype, lab)
        cum = [f"GW{w['gw']} {w['xp_lineup']:.1f}" for w in act["best"]["weeks"] if w.get("xp_lineup") is not None]
        L += ["* Expected points by gameweek: " + (", ".join(cum) if cum else "not available"), ""]
    sens = []
    for tag, lab in (("sens_struct", "structural model only"), ("sens_ridge", "ridge form model only")):
        s, sfn = find_tagged(tag)
        if s and {"none", "fh"} <= set(s["actions"]):
            sens.append((lab, s["actions"]["fh"]["best_lower_bound"] - s["actions"]["none"]["best_lower_bound"]))
    L += ["**Sensitivity to the player forecasts** (same study, different forecast engines; Free Hit minus no chip):", "", f"* production ensemble: {diff:+.2f}"] + [f"* {lab}: {d:+.2f}" for lab, d in sens]
    if not any(lab.startswith("ridge") for lab, _ in sens):
        L.append("* ridge form model only: not available in this report (that run did not complete).")
    signs = {d > 0 for _, d in [("c", diff), *sens]}
    L += [f"* Sign {'agrees across all engines' if len(signs) == 1 else 'DOES NOT agree across engines: the preference depends on the forecast engine'}.", ""]
    pr = fin.get("paired_first_gameweek")
    d_ens = p_norm = None
    if pr and "p_fh_ahead" in pr:
        w0f, w0n = fh["best"]["weeks"][0], no["best"]["weeks"][0]
        if w0f.get("xp_lineup") is not None and w0n.get("xp_lineup") is not None and pr["mc_sd_of_difference"] > 0:
            from math import erf, sqrt

            d_ens = w0f["xp_lineup"] - w0n["xp_lineup"]
            p_norm = 0.5 * (1 + erf(d_ens / pr["mc_sd_of_difference"] / sqrt(2)))
        L += [f"**Paired simulation of GW14 only** (existing Monte Carlo with shared team goals-against, 20,000 draws, static elevens with the captain doubled, automatic substitutions ignored): the structural-model mean difference is {pr['mc_mean_fh_minus_none']:+.2f} points; "
              f"standard deviation of the difference {pr['mc_sd_of_difference']:.1f}; Free Hit scores more in {100 * pr['p_fh_ahead']:.0f}% of draws; 5th/50th/95th percentile {pr['quantiles_5_50_95'][0]:+.1f} / {pr['quantiles_5_50_95'][1]:+.1f} / {pr['quantiles_5_50_95'][2]:+.1f}. "
              + (f"The simulation uses the structural model, whose mean gap can differ from the production ensemble's ({d_ens:+.2f} expected points for this gameweek in the study's objective); **a normal approximation using the ensemble's gap and the structural simulation's spread (not a directly calibrated ensemble probability) puts the chance that Free Hit scores more at about {100 * p_norm:.0f}%.** " if d_ens is not None else "")
              + "**A paired simulation of the cumulative difference through GW19 is not supported by the existing infrastructure** (the season simulator does not model chips), so the six-gameweek comparison above is expected-value only.", ""]
    else:
        L += ["**Paired simulation:** not available in this run.", ""]
    tie = abs(diff) < 1.0 or overlap
    # staleness: do the pipeline's later (frozen, validated) forecasts still agree with the study's GW14 numbers?
    stale: list[str] = []
    rf = state.get("refresh") or {}
    if rf.get("status") and rf["status"] != "no_material_change":
        stale.append(f"the final refresh reported '{rf['status']}' (material changes: {rf.get('material_changes')})")
    col = f"{k}_Pts"
    if col in proj.columns:
        def xi_xp(w):
            return float(sum(proj.at[i, col] for i in w["xi_ids"] if i in proj.index) + (proj.at[w["captain_id"], col] if w["captain_id"] in proj.index else 0.0))

        wf0, wn0 = fh["best"]["weeks"][0], no["best"]["weeks"][0]
        pf, pn = xi_xp(wf0), xi_xp(wn0)
        if wf0.get("xp_lineup") is not None and wn0.get("xp_lineup") is not None:
            if abs(pf - wf0["xp_lineup"]) > 0.5 or abs(pn - wn0["xp_lineup"]) > 0.5:
                stale.append(f"GW{k} expected points of the studied lineups moved by more than 0.5 under the pipeline's later forecasts (Free Hit {wf0['xp_lineup']:.1f} to {pf:.1f}; no chip {wn0['xp_lineup']:.1f} to {pn:.1f})")
            if (pf - pn > 0) != (wf0["xp_lineup"] - wn0["xp_lineup"] > 0):
                stale.append("the sign of the GW14 gap between the options flips under the pipeline's later forecasts")
        flagged = [f"{proj.at[i, 'web_name']} ({proj.at[i, 'status']}, {proj.at[i, 'chance_of_playing_next_round']})" for w in (wf0, wn0) for i in w["xi_ids"]
                   if i in proj.index and (proj.at[i, "status"] != "a" or (pd.notna(proj.at[i, "chance_of_playing_next_round"]) and proj.at[i, "chance_of_playing_next_round"] < 100))]
        if flagged:
            stale.append("a player in a studied lineup is flagged in the pipeline's data: " + ", ".join(sorted(set(flagged))))
    # cross-check on the pipeline's own frozen forecasts: the best joint chip schedules it solved, by what they do in GW14
    sch = ((prod.get("chip_schedule") or {}).get("schedules")) or []
    fh14 = [s for s in sch if s["weeks_by_chip"].get("fh") == 14]
    no14 = [s for s in sch if 14 not in s["weeks_by_chip"].values()]
    cross = None
    if fh14 and no14:
        cross = max(s["objective"] for s in fh14) - max(s["objective"] for s in no14)
    L += ["### Staleness check against the pipeline's later forecasts", ""]
    if stale:
        L += ["**STALE: the morning comparison no longer matches the pipeline's later data.** Reasons: " + "; ".join(stale) + ".", "",
              "Treat the morning study as indicative only; the pipeline's own validated chip schedule below (its frozen, fresher forecasts) is the primary basis."]
    else:
        L += [f"Not stale on these checks: the pipeline's later forecasts reproduce the study's GW{k} expected points for both lineups within 0.5, the sign of the gap agrees, no studied lineup player is flagged, and the final refresh "
              f"reported {rf.get('status', 'no refresh yet (this file may be assembled before the final refresh at about 10:35 UTC)')}. This tests GW{k} only: the cumulative GW14-19 objective cannot be recomputed without re-running the study."]
    L += ["", "**Cross-check on the pipeline's frozen forecasts (its joint chip-schedule search over GW14-19, 0.5% solver gap, ten best schedules listed):** " + (
        f"best schedule with a Free Hit in GW14 minus best with no chip in GW14 = {cross:+.2f} expected points." if cross is not None else
        "not available (the ten best schedules do not contain both a Free Hit-in-GW14 and a no-chip-in-GW14 schedule).") + "", ""]
    sel_final = sel if not stale else ("fh" if (cross is not None and cross > 0) else "none")
    basis = f"the chip study of {fin['stamp']} UTC (cumulative expected net points through GW19)" if not stale else "the pipeline's frozen chip-schedule search (the morning study is flagged stale)"
    L += [f"### Selected action: **{'Free Hit' if sel_final == 'fh' else 'No chip'} in GW14** (basis: {basis})", "",
          f"On the study's inputs the Free Hit leads no chip by {diff:+.2f} expected points over six gameweeks (about {0.3 * abs(diff):.1f} to {0.7 * abs(diff):.1f} realised at the Stage 3 discount) against a gameweek outcome standard deviation of 14 to 26 points. "
          + ("**This difference is practically insignificant" + (" and the bounds overlap: the mathematical evidence cannot distinguish the two options." if overlap else "; the solver separates them only marginally.") + "**" if tie else "The difference exceeds one expected point and is separated beyond the bounds.")
          + " The recommendation rests on cumulative expected net points through GW19, not on the GW14 simulation. The Wildcard is not evaluated here (not preferred: irreversible, unresolved bound).", "",
          "**Methodological qualifications (read before relying on any probability):**", "",
          "* The probability that the Free Hit scores more in GW14 is a normal approximation: the production ensemble's expected gap divided by the structural model's simulated standard deviation. It is not a directly calibrated ensemble probability.",
          "* The paired simulation covers GW14 only, ignores automatic substitutions, and cannot establish the superiority of the complete GW14-19 chip strategy.",
          "* Any figure from the smoke tests of this tooling (tiny three-gameweek runs) is not decision evidence and is never read by this report.", ""]
    chosen, other = (fh, no) if sel_final == "fh" else (no, fh)
    cw = chosen["best"]["weeks"][0]
    cnt = {k2: sum(1 for i in cw["xi_ids"] if ptype.get(i) == k2) for k2 in (2, 3, 4)}
    nm_ = lambda w_, key: ", ".join(w_[key]) or "-"  # noqa: E731
    cum_sum = sum(w_["xp_lineup"] for w_ in chosen["best"]["weeks"] if w_.get("xp_lineup") is not None)
    summ = ["## DECISION SUMMARY (read this first)", "",
            f"1. **Chip: {'FREE HIT in GW14' if sel_final == 'fh' else 'NONE in GW14'}.**",
            "2. **Transfers: " + ("none to keep permanently; in a Free Hit week you rebuild the whole squad freely and it reverts afterwards, so the free transfer rolls to GW15 (you will have 2; banked free transfers surviving a Free Hit is supported by public histories, 0 of 19 mispredicted, but is not officially stated)." if sel_final == "fh" else (f"{nm_(cw, 'out')} out, {nm_(cw, 'in')} in" if cw["in"] else "none (roll the free transfer)")) + "**",
            ("3. **Complete 15-player Free Hit squad:** XI " + ", ".join(f"{POS.get(ptype.get(i, 0), '?')} {n}" for i, n in zip(cw["xi_ids"], cw["xi"], strict=True)) + "; bench " + ", ".join(f"{n}" for n in cw["bench"]) + "." if sel_final == "fh" else "3. Free Hit squad: not applicable (no chip)."),
            f"4. **Starting XI and formation {cnt[2]}-{cnt[3]}-{cnt[4]}:** " + ", ".join(f"{n}" for n in cw["xi"]) + ".",
            f"5. **Captain {cw['captain']}, vice-captain {cw.get('vice') or 'not available'}.**",
            "6. **Bench order (GK first, then outfielders by priority):** " + "; ".join(f"{n + 1}. {nm}" for n, nm in enumerate(cw["bench"])) + ".",
            f"7. **Expected GW14 points:** {cw['xp_lineup']:.1f} (includes the captain multiplier; automatic substitutions are handled by the bench ordering, not simulated)." if cw.get("xp_lineup") is not None else "7. Expected GW14 points: not available.",
            f"8. **Expected cumulative points through GW19:** solver objective {chosen['best_lower_bound']:.2f} (sum of weekly lineup expectations {cum_sum:.1f}); {sel_final == 'fh' and 'Free Hit' or 'no-chip'} schedule.",
            "9. **Remaining chip schedule:** " + ", ".join(f"{c.upper()} GW{w_}" for c, w_ in sorted(chosen["best"]["schedule"].items(), key=lambda kv: kv[1])) + " (first-half chips expire at the GW19 deadline; weeks other than GW14 are illustrative, re-planned weekly).",
            f"10. **Strongest alternative: {'No chip' if sel_final == 'fh' else 'Free Hit'}**, {chosen['best_lower_bound'] - other['best_lower_bound']:+.2f} expected points worse over GW14-19 ("
            + ("practically insignificant; the bounds overlap" if overlap else "practically insignificant" if tie else "a clear difference") + ")" + (" **[the morning comparison is flagged STALE: see below]**" if stale else "") + ".", ""]
    return L, {"sel": sel_final, "diff": diff, "overlap": overlap, "tie": tie, "stale": stale, "summary": summ}


def fmt_gap(plan: dict) -> str:
    s = plan.get("solver") or {}
    lab = plan.get("optimality", NA)
    if s.get("bound_gap_points") is not None:
        return f"{lab}; bound gap {s['bound_gap_points']:.2f} objective points ({100 * s.get('mip_gap', float('nan')):.2f}% relative), solved in {plan.get('solve_seconds', float('nan')):.0f} s"
    return f"{lab}; solver gap not recorded in this summary"


def main() -> int:
    health = load_json(LEDGER / "health.json") or {}
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry" in sys.argv
    k = int(args[0]) if args else int(health.get("next_event", 0))
    root = LEDGER / "predeadline" / f"GW{k}"
    state = load_json(root / "state.json") or {}
    prod = load_json(root / "last_good" / "production" / "summary.json")
    stag = load_json(root / "last_good" / "staging" / "summary.json")
    now = dt.datetime.now(dt.UTC)
    dl_src = ((prod or {}).get("next_event") or {}).get("deadline") or health.get("next_deadline")
    deadline = pd.Timestamp(dl_src).to_pydatetime() if dl_src else None
    L = [f"# FINAL GW{k} recommendation (assembled {now:%Y-%m-%d %H:%M} UTC; read-only, nothing is executed)", ""]
    if deadline:
        L.append(f"Deadline {deadline:%Y-%m-%d %H:%M} UTC; **{(deadline - now).total_seconds() / 60:.0f} minutes from now**. Manual submission needs about 20 minutes: submit no later than {deadline - dt.timedelta(minutes=20):%H:%M} UTC.")
        L.append("")
    if prod is None:
        fb = state.get("fallback")
        L += ["**NO VALIDATED PRODUCTION RECOMMENDATION FOR THIS GAMEWEEK IN THE LEDGER.**", f"Fallback state: {json.dumps(fb, default=str) if fb else 'none recorded'}.",
              "Use the dashboard's latest report or the previous validated recommendation (see ledger/LATEST_RECOMMENDATION.md for its timestamp); do not rely on this file."]
        text = "\n".join(L)
    else:
        proj = pd.read_parquet(root / "last_good" / "production" / "projections.parquet").set_index("player_id")
        plan = prod["plans"]["recommended"]
        g = plan["gw_plans"][0]
        name = lambda i: proj.at[i, "web_name"] if i in proj.index else str(i)  # noqa: E731
        xp = lambda i: float(proj.at[i, f"{k}_Pts"]) if i in proj.index and f"{k}_Pts" in proj.columns else float("nan")  # noqa: E731
        base = (prod.get("baseline_no_transfer") or {}).get(str(k)) or {}
        hits = int(g.get("hits", 0))
        L += ["## 1. Transfer", "", (f"**{', '.join(g.get('transfers_out_names') or ['-'])} out, {', '.join(g.get('transfers_in_names') or ['-'])} in**" if g.get("transfers_in") else "**No transfer (roll the free transfer)**")
              + f"; free transfers available {g.get('free_transfers', NA)}; bank after £{g.get('itb_after', float('nan')):.1f}m.", "",
              f"## 2. Transfer deductions: **{4 * hits} points** ({hits} extra transfer{'s' if hits != 1 else ''}).", ""]
        mod, h2 = h2_decision()
        res_h2, d_h2, fn_h2 = h2 if h2 else (None, None, None)
        chip_pipe = g.get("chip")
        L += ["## 3. Chip", "", f"The pipeline's weekly plan plays **{chip_pipe or 'no chip'}** in GW{k}."]
        if h2:
            res, d, fn = h2
            a = res["actions"]
            nm = mod.NAMES
            L += [f"The tightened-bound chip study ({fn}, data of {res['stamp']}) ranks first actions by best feasible objective: " + "; ".join(f"{nm[x]} {a[x]['best_lower_bound']:.2f}" for x in d["order"]) + ".",
                  f"Its decision under the pre-registered rule: **{nm[d['rec']]}**; strongest alternative {nm[d['alt']]}. " + (f"Margin over no chip against the conservative upper bound: {d['margin']:+.2f} expected points; lead over no chip {d['lead_over_none']:.2f}." if d["margin"] is not None else ""),
                  "**If these bounds overlap the mathematical evidence cannot distinguish the alternatives; a margin of a few tenths of a point is a toss-up, not an advantage, and no chip is forced because four remain.**"]
        else:
            L.append("The tightened-bound chip study is not available for this gameweek.")
        ptype = {int(i): int(proj.at[i, "element_type"]) for i in proj.index}
        blk, fin_dec = fh_vs_none_block(ptype, proj, k, state, prod)
        if fin_dec and fin_dec.get("summary"):
            L += fin_dec["summary"]
        L += [""] + blk
        L += ["", f"## 4. The pipeline's own weekly plan: captain and vice-captain: **{g.get('captain_name', name(g['captain']))}** (C), **{g.get('vice_captain_name', name(g['vice_captain']))}** (VC)", ""]
        L += ["## 5. Starting XI (expected points this gameweek)", "", "| Pos | Player | xP |", "|---|---|---|"]
        for i in sorted(g["lineup"], key=lambda i: (int(proj.at[i, "element_type"]) if i in proj.index else 9, -xp(i))):
            tag = " (C)" if i == g["captain"] else " (VC)" if i == g["vice_captain"] else ""
            L.append(f"| {POS.get(int(proj.at[i, 'element_type']), '?') if i in proj.index else '?'} | {name(i)}{tag} | {xp(i):.2f} |")
        L += ["", "## 6. Bench, in this exact order", "", "; ".join(f"{n + 1}. {name(i)} ({xp(i):.2f})" for n, i in enumerate(g["bench"])), ""]
        L += ["", "## 7. Expected points", "", f"**{g.get('xp_lineup', float('nan')):.1f}** for the starting XI (with the transfer)" + (f" against {base['xp']:.1f} with no transfer ({g.get('xp_lineup', 0) - base['xp']:+.1f})" if base.get("xp") is not None else "") + f"; 8-gameweek plan objective {plan['objective']:.1f}.", ""]
        alts = [(lab, p["gw_plans"][0]) for lab, p in prod["plans"].items() if lab != "recommended" and p.get("gw_plans")]
        L += ["## 8. Strongest alternatives", ""]
        if h2:
            L.append(f"* Chip: **{mod.NAMES[d_h2['alt']]}** (chip study) and no chip / the pipeline's own plan; see section 3.")
        for lab, p in alts:
            mv = (", ".join(p.get("transfers_out_names") or []) + " -> " + ", ".join(p.get("transfers_in_names") or [])) if p.get("transfers_in") else "roll the free transfer"
            L.append(f"* {lab} ({prod['plans'][lab]['horizon']} GW): {mv}{' with ' + p['chip'] if p.get('chip') else ''}; captain {p.get('captain_name', '?')}.")
        L.append("* Differences between the first moves of the different horizons are within the solver and forecast tie tolerance (Experiment S4.4: at most 0.53 points); the horizon plans are not independent evidence.")
        sp = plan if plan.get("solver") else ((stag or {}).get("plans", {}).get("recommended") or plan)
        sc = (prod.get("chip_schedule") or {}).get("solver_summary") or ((stag or {}).get("chip_schedule") or {}).get("solver_summary") or NA
        L += ["", "## 9. Solver optimality gap", "", f"* Recommended 8-GW plan: {fmt_gap(sp)}" + (" (read from the staging engine, which records solver diagnostics; production solves the same problem)." if sp is not plan else "."),
              f"* Chip schedule search (35 fixed schedules, six gameweeks): {json.dumps(sc)}."]
        if h2:
            L.append("* Chip study: best-feasible objectives within " + ", ".join(f"{mod.NAMES[x]} {d_h2['ub'][x] - res_h2['actions'][x]['best_lower_bound']:.2f}" for x in d_h2["order"]) + " points of their upper bounds (including unsolved completions).")
        cs = (prod.get("chip_schedule") or {}).get("schedules") or []
        L += ["", "## 10. Remaining chip schedule through GW19 (first-half chips expire at the GW19 deadline: Saturday 2 January 13:30 GMT)", ""]
        if cs:
            L.append("* Pipeline's best joint schedule: " + ", ".join(f"{c.upper()} GW{w}" for c, w in sorted(cs[0]["weeks_by_chip"].items(), key=lambda kv: kv[1])) + f" (gain {cs[0]['gain']:.1f}; the ten best schedules lie within a few points, inside the solver tolerance: treat the weeks as illustrative).")
        if h2:
            L.append("* Chip study, best completion after the recommended first action: " + ", ".join(f"{c.upper()} GW{w}" for c, w in sorted(res_h2["actions"][d_h2["rec"]]["best"]["schedule"].items(), key=lambda kv: kv[1])) + ".")
        L.append("* All four chips must be used by GW19 or are lost; the weekly re-plan enforces this in the last gameweeks.")
        dq = prod.get("data_quality") or {}
        rf = state.get("refresh") or {}
        hv = state.get("heavy") or {}
        L += ["", "## 11. Data freshness", "", f"* Production run: generated {prod.get('generated_at', NA)}, data fetched {dq.get('fetched_at', NA)}; flagged players {dq.get('flagged_players', NA)}; players without history {dq.get('players_without_history', NA)}.",
              f"* Staging engine: generated {(stag or {}).get('generated_at', NA)}." if stag else "* Staging engine: not available.",
              f"* Heavy phase: {hv.get('status', NA)} (attempts {hv.get('attempts', NA)}, partial {hv.get('partial', NA)}); final refresh: {rf.get('status', NA)}, checked {rf.get('checked_at', NA)}, data fetched {rf.get('data_fetched_at', NA)}, {rf.get('minutes_left', NA)} minutes before the deadline at that check; material changes: {rf.get('material_changes', NA)}.",
              f"* Fallback in use: {state.get('fallback') or 'no'}.", f"* Squad state: free transfers {prod['squad_state'].get('free_transfers', NA)} (derived from the public history), bank {prod['squad_state'].get('bank', NA)} tenths of £m."]
        L += ["", "## 12. Did the chip study materially change the recommendation?", ""]
        if not h2:
            L.append("Not available: the chip study did not finish or was not run; this recommendation stands on the pipeline alone, whose chip advice is inside its 1.76-point solver tolerance.")
        else:
            same = (d_h2["rec"] == "none") == (not chip_pipe)
            mat = d_h2["margin"] is not None and d_h2["margin"] >= 1.0
            L.append(f"The pipeline's weekly plan plays {chip_pipe or 'no chip'}; the chip study's rule gives {mod.NAMES[d_h2['rec']]}. " + ("They agree." if same else ("They differ, **but the margin is marginal (toss-up), so the study does not materially change the recommendation**; it quantifies how little is at stake." if not mat else "They differ with a material margin: **the chip study changes the recommendation.**")))
        text = "\n".join(L)
    if not dry:
        out = root / "FINAL_RECOMMENDATION.md"
        root.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
        hist = root / "final_history"
        hist.mkdir(exist_ok=True)
        import hashlib

        stable = "\n".join(ln for ln in text.split("\n") if not ln.startswith("# FINAL") and not ln.startswith("Deadline"))
        h = hashlib.sha256(stable.encode()).hexdigest()
        marker = hist / ".last"
        if not marker.exists() or marker.read_text() != h:
            (hist / f"{now:%Y%m%dT%H%M%SZ}.md").write_text(text)
            marker.write_text(h)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
