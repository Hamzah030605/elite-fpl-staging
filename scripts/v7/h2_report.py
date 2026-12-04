#!/usr/bin/env python3
"""Stage 7, H2: render the chip-study JSON as docs/v7/CHIP_DECISION_GW14.md (one actionable recommendation, the strongest alternative, the evidence separating them).

    .venv/bin/python scripts/v7/h2_report.py [docs/v7/stage7/h2_<stamp>.json]      (default: the newest)
The recommendation is the first action with the highest best-feasible objective; an alternative is *separated* only if the recommended action's lower bound exceeds the
alternative's upper bound over the solved set; otherwise the report says so and the recommendation falls back to the no-chip action unless a chip action is separated
from it (a chip is played only when its advantage is established). Nothing is executed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

NAMES = {"none": "No chip", "wc": "Wildcard", "fh": "Free Hit", "tc": "Triple Captain", "bb": "Bench Boost"}


def sched(s: dict) -> str:
    return ", ".join(f"{k.upper()} GW{v}" for k, v in sorted(s.items(), key=lambda kv: kv[1])) or "no chips"


def effective_bounds(res: dict) -> tuple[dict, float]:
    """Upper bound per first action including the completions that were not solved: their additive estimate is at most the last kept one, and the interaction term is at most the
    largest observed among the best completions (empirical, so conservative). Missing fields (older files, tests) fall back to the solved-set bound."""
    base, g = res["single"]["base_objective"], res["single"].get("gain", {})
    e = lambda s: sum(g.get(f"{c.upper()}{w}", 0.0) for c, w in s.items())  # noqa: E731
    inter = [z["objective"] - base - e(z["schedule"]) for a in res["actions"].values() for z in a.get("top5", [])]
    imax = max(inter) if inter else 0.0
    ub = {}
    for a, r in res["actions"].items():
        solved = r["upper_bound_of_solved_set"]
        if "additive_best" in r and "additive_margin_to_last_kept" in r and inter:
            solved = max(solved, base + r["additive_best"] - r["additive_margin_to_last_kept"] + imax)
        ub[a] = solved
    return ub, imax


def decide(res: dict) -> dict:
    acts = res["actions"]
    ub, imax = effective_bounds(res)
    order = sorted(acts, key=lambda a: -acts[a]["best_lower_bound"])
    best = order[0]
    sep = lambda x, y: acts[x]["best_lower_bound"] > ub[y]  # noqa: E731
    if best == "wc" and "fh" in acts and not sep("wc", "fh"):  # tie between an irreversible and a reversible chip: prefer the reversible one
        best = "fh"
    rec = best if (best == "none" or sep(best, "none")) else "none"
    margin = acts[rec]["best_lower_bound"] - ub["none"] if rec != "none" and "none" in acts else None
    alt = next(a for a in order if a != rec)
    return {"order": order, "best": best, "rec": rec, "alt": alt, "margin": margin, "ub": ub, "imax": imax, "sep": sep,
            "lead_over_none": (acts[rec]["best_lower_bound"] - acts["none"]["best_lower_bound"]) if "none" in acts else None}


def render(res: dict) -> str:
    acts = res["actions"]
    d = decide(res)
    ub, imax, order, best, rec, alt, margin, sep = d["ub"], d["imax"], d["order"], d["best"], d["rec"], d["alt"], d["margin"], d["sep"]
    L = [f"# GW{res['next_event']} chip decision with tightened bounds (study {res['stamp']})", "",
         f"State: bank {res['bank'] / 10:.1f}m, free transfers {res['free_transfers']}, chips available {sorted(res['chips_available'])}; horizon GW{res['weeks'][0]} to GW{res['weeks'][-1]}; "
         f"objective in expected points, undiscounted, as the production chip search. No-chip baseline (stage 0): {res['single']['base_objective']:.2f}. "
         f"Wall time {res['wall_seconds'] // 60} minutes. **Nothing is executed.**", "",
         "| First action in GW14 | Best feasible objective (LB) | Upper bound, solved set | Upper bound incl. unsolved completions | Best remaining schedule | Completions solved / refined / total |", "|---|---|---|---|---|---|"]
    for a in order:
        r = acts[a]
        L.append(f"| {NAMES[a]} | {r['best_lower_bound']:.2f} | {r['upper_bound_of_solved_set']:.2f} | {ub[a]:.2f} | {sched(r['best']['schedule'])} | {r['n_solved']} / {r['n_refined']} / {r['completions_total']} |")
    L += ["", f"Separation (LB of the row's first action minus the upper bound *including unsolved completions* of the column's, interaction term assumed at most {imax:.2f}, the largest observed; positive = separated):", "",
          "| | " + " | ".join(NAMES[a] for a in order) + " |", "|---|" + "---|" * len(order)]
    for x in order:
        L.append(f"| {NAMES[x]} | " + " | ".join("-" if x == y else f"{acts[x]['best_lower_bound'] - ub[y]:+.2f}" for y in order) + " |")
    L += ["", f"**Recommendation: {NAMES[rec]} in GW{res['weeks'][0]}.** Highest best-feasible objective: {NAMES[best]} ({acts[best]['best_lower_bound']:.2f}). "
          + ("It is separated from no chip." if rec != "none" else (f"No chip action is separated from no chip ({', '.join(NAMES[a] for a in order if a != 'none' and acts[a]['best_lower_bound'] > acts['none']['best_lower_bound']) or 'none exceeds it'} "
                                                                       f"{'exceed it' if any(acts[a]['best_lower_bound'] > acts['none']['best_lower_bound'] for a in order if a != 'none') else ''} within the solver's resolution), so a chip is not played on this evidence.")),
          f"**Strongest alternative: {NAMES[alt]}**, {acts[rec]['best_lower_bound'] - acts[alt]['best_lower_bound']:+.2f} objective points {'behind' if acts[rec]['best_lower_bound'] >= acts[alt]['best_lower_bound'] else 'ahead'}; "
          f"{'separated' if sep(rec, alt) else 'NOT separated (the gap is inside the bound uncertainty)'}.", "",
          *(([f"**Strongest practical alternative: no chip** with the week's transfer decision taken as the production plan makes it (this study's best no-chip schedule {('rolls the free transfer' if not acts['none']['best']['weeks'][0]['in'] else 'makes ' + ', '.join(acts['none']['best']['weeks'][0]['out']) + ' to ' + ', '.join(acts['none']['best']['weeks'][0]['in']))}; transfer-versus-roll differences are ties, Experiment S4.4), "
              f"{acts[rec]['best_lower_bound'] - acts['none']['best_lower_bound']:.2f} expected points behind; keeps every chip option open.", "",
              f"**How strong is this?** The recommended chip leads no chip by {acts[rec]['best_lower_bound'] - acts['none']['best_lower_bound']:.2f} expected points over six gameweeks and is separated from it by only {margin:+.2f} "
              f"against the conservative upper bound ({acts[rec]['best_lower_bound'] - acts['none']['upper_bound_of_solved_set']:+.2f} against the solved set alone). Stated advantages realise at 0.3 to 0.7 of face value (Stage 3), so the expected realised "
              f"gain is about {0.3 * (acts[rec]['best_lower_bound'] - acts['none']['best_lower_bound']):.1f} to {0.7 * (acts[rec]['best_lower_bound'] - acts['none']['best_lower_bound']):.1f} points against a gameweek outcome standard deviation of 14 to 26: "
              f"**this is a toss-up between the chip and no chip, with a marginal edge for the chip; it is not a demonstrated advantage.** A Wildcard that ties with a Free Hit is not preferred: it is irreversible and its upper bound is unresolved."]) if rec != "none" and margin is not None and margin < 1.0 else []), "",
          "Caveats: the unsolved completions are covered only by additive screening and the largest interaction term observed among the best completions (" + f"{imax:.2f}" + " points; a different true maximum would move the bounds one for one); a separation is therefore a statement about this solved set plus that assumption, and a margin of a few tenths is not robust. The objective is forecast expected points "
          "(stated advantages realise at 0.3 to 0.7 of face value, Stage 3) and the outcome standard deviation of a gameweek decision is 14 to 26 points, so a difference of a few points is a tie in "
          "realised terms even when the solver separates it.", ""]
    for a in (rec, alt):
        L += [f"## Squad trajectory: {NAMES[a]} first", ""]
        for w in acts[a]["best"]["weeks"]:
            L.append(f"* GW{w['gw']}: chip {w['chip'] or '-'}; captain {w['captain']}; hits {w['hits']}; in {', '.join(w['in']) or '-'}; out {', '.join(w['out']) or '-'}")
        L.append("")
    return "\n".join(L)


def main() -> int:
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted(Path("docs/v7/stage7").glob("h2_2*.json"))[-1]
    res = json.loads(p.read_text())
    out = Path("docs/v7/CHIP_DECISION_GW14.md")
    out.write_text(render(res))
    print(out.read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
