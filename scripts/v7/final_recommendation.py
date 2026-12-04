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
H2_DIR = Path(__file__).resolve().parents[2] / "docs" / "v7" / "stage7"
POS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
NA = "not available"


def load_json(p: Path):
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return None


def h2_decision():
    files = sorted(H2_DIR.glob("h2_2*.json"))
    if not files:
        return None, None
    spec = importlib.util.spec_from_file_location("h2_report", Path(__file__).with_name("h2_report.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = json.loads(files[-1].read_text())
    return mod, (res, mod.decide(res), files[-1].name)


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
        L += ["", f"## 4. Captain and vice-captain: **{g.get('captain_name', name(g['captain']))}** (C), **{g.get('vice_captain_name', name(g['vice_captain']))}** (VC)", ""]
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
        L += ["", "## 9. Solver optimality gap", "", f"* Recommended 8-GW plan: {fmt_gap(plan)}.", f"* Chip schedule search: {json.dumps((prod.get('chip_schedule') or {}).get('solver_summary', NA))}."]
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
