"""Pre-deadline recommendation report (Markdown) built from a pipeline summary."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from elitefpl import config

POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}


def pair_transfers(outs: list[int], ins: list[int], proj: pd.DataFrame) -> list[tuple[int, int]]:
    """Pair sells with buys for display: same position first, preferring the same club, then by price."""
    outs, ins = list(outs), list(ins)
    pairs = []
    for o in sorted(outs, key=lambda x: (proj.at[x, "element_type"], -proj.at[x, "price"])):
        same = [i for i in ins if proj.at[i, "element_type"] == proj.at[o, "element_type"]] or ins
        club = [i for i in same if proj.at[i, "team"] == proj.at[o, "team"]]
        pick = (club or sorted(same, key=lambda i: -proj.at[i, "price"]))[0]
        pairs.append((o, pick))
        ins.remove(pick)
    return pairs


def solver_cell(plan: dict) -> str:
    """One-line statement of what the solver can claim about a plan (Stage 4, S4.3). Never 'optimal' unless HiGHS proved it."""
    lab, d = plan.get("optimality", "unknown"), plan.get("solver") or {}
    gap, pts = d.get("mip_gap"), d.get("bound_gap_points")
    ok = gap is not None and gap == gap and gap < 1e9
    if lab == "optimal":
        return "proven optimal"
    if lab == "within_gap":
        return f"within {100 * gap:.2f}% of optimal" if ok else "within requested gap"
    if lab == "time_limited":
        return f"TIME-LIMITED: best found, at most +{pts:.1f} pts left" if (pts is not None and pts == pts and pts < 1e9) else "TIME-LIMITED: no bound"
    return "not recorded"


def objective_tag(plan: dict) -> str:
    """Objectives of different plans are only comparable when horizon and discounting match: say which kind each one is."""
    t = plan.get("objective_type")
    if t is None:
        return ""
    return "(undiscounted)" if t == "regular" else f"(decayed x{plan.get('decay_base') or 0.9:g}/GW)"


def solver_overview(summary: dict) -> str:
    plans = {k: p for k, p in summary.get("plans", {}).items() if k != "nochip11_full"}
    labs = [p.get("optimality", "unknown") for p in plans.values()]
    txt = ", ".join(f"{labs.count(k)} {k.replace('_', ' ')}" for k in ("optimal", "within_gap", "time_limited", "unknown") if labs.count(k))
    cs = (summary.get("chip_schedule") or {}).get("solver_summary")
    if cs:
        txt += f"; chip-schedule search: {cs['n']} solves ({cs['optimal']} optimal, {cs['within_gap']} within gap, {cs['time_limited']} time-limited" + \
               (f", largest remaining bound gap {cs['max_bound_gap_points']:.1f} pts" if cs.get("max_bound_gap_points") is not None else "") + ")"
    slow = [k for k, p in plans.items() if p.get("optimality") == "time_limited"]
    return f"plans: {txt or 'not recorded'}" + (f". **Time-limited plans ({', '.join(slow)}) are the best solution found, not proven optimal.**" if slow else ".")


def _name_map(players: pd.DataFrame) -> dict[int, str]:
    return players.set_index("player_id")["web_name"].to_dict()


def build_report(summary: dict, projections: pd.DataFrame, alerts: list[str] | None = None,
                 sensitivity: dict | None = None) -> str:
    names = _name_map(projections)
    proj = projections.set_index("player_id")
    nxt = summary["next_event"]
    gw = nxt["id"]
    st = summary["squad_state"]
    deadline = pd.Timestamp(nxt["deadline"])
    now = datetime.now(UTC)
    hours = (deadline - pd.Timestamp(now)).total_seconds() / 3600
    lines = [
        f"# Elite FPL - {nxt['name']} recommendation",
        "",
        f"*Generated {summary['generated_at'][:16].replace('T', ' ')} UTC for entry {st['entry_id']} "
        f"({st['team_name']}).*",
        "",
        f"**Deadline:** {deadline.strftime('%a %d %b %Y %H:%M')} UTC ({hours:.1f} h from report time)",
        "",
        f"**Status:** {st['overall_points']} pts, overall rank {st['overall_rank']:,} | bank £{st['bank'] / 10:.1f}m | "
        f"free transfers {st['free_transfers']} (derived) | chips available: "
        + ", ".join(sorted({c['label'] for c in st['chips'] if c['available_now']})),
        "",
    ]
    if alerts:
        lines += ["## Alerts", ""] + [f"- {a}" for a in alerts] + [""]
    main = summary["plans"].get("recommended") or summary["plans"].get("h8") or next(iter(summary["plans"].values()))
    gp = main["gw_plans"][0]
    base = summary["baseline_no_transfer"][str(gw)]
    lines += [
        f"## Recommended action ({main['horizon']}-GW plan)",
        "",
        "| Out | In |",
        "|---|---|",
    ]
    for o, i in pair_transfers(gp["transfers_out"], gp["transfers_in"], proj):
        lines.append(f"| {names[o]} (£{proj.at[o, 'price']:.1f}m) | {names[i]} (£{proj.at[i, 'price']:.1f}m) |")
    if not gp["transfers_in"]:
        lines.append("| - (roll the transfer) | - |")
    lines += [
        "",
        f"- **Captain:** {gp['captain_name']} | **Vice:** {gp['vice_captain_name']}",
        f"- **Chip:** {gp['chip'] or 'none'} | hits: {gp['hits']} | bank after: £{gp['itb_after']:.1f}m",
        f"- **Expected points GW{gw}:** {gp['xp_lineup']:.1f} with transfers vs {base['xp']:.1f} without "
        f"({gp['xp_lineup'] - base['xp']:+.1f})",
        "",
        "### Starting XI",
        "",
        "| Pos | Player | Club | xP |",
        "|---|---|---|---|",
    ]
    for pid in sorted(gp["lineup"], key=lambda p: (proj.at[p, "element_type"], -proj.at[p, f"{gw}_Pts"])):
        tag = " (C)" if pid == gp["captain"] else " (V)" if pid == gp["vice_captain"] else ""
        lines.append(f"| {POS[int(proj.at[pid, 'element_type'])]} | {names[pid]}{tag} | {proj.at[pid, 'team_short'] if 'team_short' in proj else ''} | {proj.at[pid, f'{gw}_Pts']:.2f} |")
    lines += ["", "**Bench (in order):** " + ", ".join(f"{names[p]} ({proj.at[p, f'{gw}_Pts']:.1f})" for p in gp["bench"]), ""]

    lines += ["## Strategy by horizon", "", "Objectives are not comparable across rows unless horizon and discounting match (the 8-GW plan is decayed; the 11-GW plans are undiscounted).", "",
              f"| Horizon | GW{gw} transfers | Captain | Objective | Solver |", "|---|---|---|---|---|"]
    for lbl, p in summary["plans"].items():
        if lbl == "nochip11_full":  # baseline for the Wildcard comparison only
            continue
        g0 = p["gw_plans"][0]
        mv = ", ".join(f"{a}->{b}" for a, b in zip(g0["transfers_out_names"], g0["transfers_in_names"], strict=False)) or "roll"
        chips = [f"{x['chip']} GW{x['gw']}" for x in p["gw_plans"] if x["chip"]]
        lines.append(f"| {lbl} ({p['horizon']} GW){' chips: ' + ', '.join(chips) if chips else ''} | {mv} | {g0['captain_name']} | {p['objective']:.1f} {objective_tag(p)} | {solver_cell(p)} |")
    lines.append("")
    if "nochip11" in summary["plans"]:
        chip_lines = []
        for k, cp in summary["plans"].items():
            if k.startswith("chips"):
                # like-for-like: the Wildcard solve uses the unrestricted pool, so it is compared with the no-chip solve over that pool
                base = summary["plans"].get("nochip11_full", summary["plans"]["nochip11"])["objective"] if k == "chips_wc" else summary["plans"]["nochip11"]["objective"]
                used = ", ".join(f"{x['chip']} GW{x['gw']}" for x in cp["gw_plans"] if x["chip"]) or "not worth using"
                gain = cp["objective"] - base
                if cp.get("optimality") == "time_limited" or gain < -0.5:  # time limit hit (or, for older runs, not using the chip would have scored higher)
                    chip_lines.append(f"- {k.replace('chips_', '').upper()}: solve stopped at its time limit ({solver_cell(cp)}) - gain vs no chips {gain:+.1f} is a lower bound, indicative only")
                else:
                    chip_lines.append(f"- {k.replace('chips_', '').upper()}: best timing {used} ({gain:+.1f} vs no chips)")
        fh_weeks = summary.get("free_hit_scan") or []
        if fh_weeks:
            best = max(fh_weeks, key=lambda w: w["gain"])
            chip_lines.append(f"- FH: best week GW{best['gw']} ({best['gain']:+.1f} vs keeping the squad; single-week solves, "
                              f"range {min(w['gain'] for w in fh_weeks):+.1f} to {best['gain']:+.1f})")
        if chip_lines:
            lines += ["**Chip timing (undiscounted, to GW19 when first-half chips expire; solver gap up to 1%, so "
                      "differences under ~6 points are not significant):**", ""] + chip_lines + [""]
    cs = summary.get("chip_schedule") or {}
    if cs.get("schedules"):
        lines += ["## Coordinated chip schedule (all first-half chips used by their expiry)", "",
                  f"Each chip is pinned to one gameweek per solve, which makes the joint problem solvable "
                  f"({cs['n_solved']} schedules solved, {cs['n_failed']} failed). Objective gain vs no chips, undiscounted; "
                  "differences under ~3 points are within solver tolerance and model noise.", "",
                  "| Schedule | Gain vs no chips | Total xP |", "|---|---|---|"]
        for s_ in cs["schedules"][:6]:
            lines.append("| " + " ".join(f"{c.upper()} GW{w}" for c, w in s_["weeks_by_chip"].items()) +
                         f" | {s_['gain']:+.1f} | {s_['total_xp']:.1f} |")
        wc_lines = [f"WC GW{w}: {v['gain']:+.1f}" for w, v in sorted(cs.get("best_by_wildcard_week", {}).items(), key=lambda kv: int(kv[0]))]
        if wc_lines:
            lines += ["", "Best schedule for each Wildcard week: " + "; ".join(wc_lines)]
        lines.append("")
    if sensitivity:
        failed = sensitivity.get("n_failed", 0)
        note = f" ({failed} of {sensitivity.get('n_requested', sensitivity['n'] + failed)} timed out and are excluded)" if failed else ""
        lines += ["## Robustness (perturbed re-solves of the 5-GW plan)", "",
                  f"{sensitivity['n']} re-solves with projection noise{note}; share of solves containing each move:", ""]
        for k, v in list(sensitivity["in_freq"].items())[:8]:
            lines.append(f"- buy {k}: {v:.0%}")
        for k, v in list(sensitivity["out_freq"].items())[:6]:
            lines.append(f"- sell {k}: {v:.0%}")
        lines.append("")
    rb = summary.get("robustness") or {}
    if rb.get("kept_undated_injuries"):
        lines += ["## Robustness tie-break", "",
                  f"The {rb['base']} optimum kept player(s) ruled out with no return date ("
                  + ", ".join(names.get(p, str(p)) for p in rb["kept_undated_injuries"]) + "). "
                  f"Selling them costs {rb.get('objective_cost', 0):.2f} objective points (tolerance {rb['tolerance']:.1f}); "
                  f"chosen plan: **{rb['chosen']}**.", ""]
    v = summary["validation"]
    if summary.get("solve_failures"):
        lines += ["**Solve failures (plans omitted):** " + "; ".join(summary["solve_failures"]), ""]
    lines += ["## Checks", "",
              "- Legality (independent checker): " + ", ".join(f"{k}: {'PASS' if x['ok'] else 'FAIL'}" for k, x in v.items()),
              "- Solver: " + solver_overview(summary),
              "- Transfers are never executed automatically; apply them yourself in the FPL app.", ""]
    dq = summary["data_quality"]
    lines += ["## Data quality & limitations", "", f"- Data fetched {dq['fetched_at'][:16]} UTC; "
              f"{dq['n_players']} players, {dq['n_player_gw_rows']} player-match rows; {dq['flagged_players']} flagged."]
    lines += [f"- {x}" for x in dq["limitations"] + dq["warnings"]]
    return "\n".join(lines) + "\n"


def write_report(summary_path: Path | None = None, alerts=None, sensitivity=None) -> Path:
    latest = config.PROCESSED_DIR / "latest"
    summary = json.loads((summary_path or latest / "summary.json").read_text())
    projections = pd.read_parquet(latest / "projections.parquet")
    players = pd.read_parquet(latest / "players.parquet")[["id", "team_short"]].rename(columns={"id": "player_id"})
    projections = projections.merge(players, on="player_id", how="left")
    md = build_report(summary, projections, alerts, sensitivity)
    gw = summary["next_event"]["id"]
    out = config.REPORTS_DIR / f"gw{gw}_report.md"
    out.write_text(md)
    (config.REPORTS_DIR / "latest_report.md").write_text(md)
    return out
