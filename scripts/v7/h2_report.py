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


def render(res: dict) -> str:
    acts = res["actions"]
    order = sorted(acts, key=lambda a: -acts[a]["best_lower_bound"])
    best = order[0]
    sep = lambda x, y: acts[x]["best_lower_bound"] > acts[y]["upper_bound_of_solved_set"]  # noqa: E731
    rec = best if (best == "none" or sep(best, "none")) else "none"
    alt = next(a for a in order if a != rec)
    L = [f"# GW{res['next_event']} chip decision with tightened bounds (study {res['stamp']})", "",
         f"State: bank {res['bank'] / 10:.1f}m, free transfers {res['free_transfers']}, chips available {sorted(res['chips_available'])}; horizon GW{res['weeks'][0]} to GW{res['weeks'][-1]}; "
         f"objective in expected points, undiscounted, as the production chip search. No-chip baseline (stage 0): {res['single']['base_objective']:.2f}. "
         f"Wall time {res['wall_seconds'] // 60} minutes. **Nothing is executed.**", "",
         "| First action in GW14 | Best feasible objective (LB) | Upper bound, solved set | Gap | Best remaining schedule | Completions solved / refined / total |", "|---|---|---|---|---|---|"]
    for a in order:
        r = acts[a]
        L.append(f"| {NAMES[a]} | {r['best_lower_bound']:.2f} | {r['upper_bound_of_solved_set']:.2f} | {r['upper_bound_of_solved_set'] - r['best_lower_bound']:.2f} | {sched(r['best']['schedule'])} | {r['n_solved']} / {r['n_refined']} / {r['completions_total']} |")
    L += ["", "Separation (LB of the row's first action minus UB of the column's; positive = separated):", "",
          "| | " + " | ".join(NAMES[a] for a in order) + " |", "|---|" + "---|" * len(order)]
    for x in order:
        L.append(f"| {NAMES[x]} | " + " | ".join("-" if x == y else f"{acts[x]['best_lower_bound'] - acts[y]['upper_bound_of_solved_set']:+.2f}" for y in order) + " |")
    L += ["", f"**Recommendation: {NAMES[rec]} in GW{res['weeks'][0]}.** Highest best-feasible objective: {NAMES[best]} ({acts[best]['best_lower_bound']:.2f}). "
          + ("It is separated from no chip." if rec != "none" else (f"No chip action is separated from no chip ({', '.join(NAMES[a] for a in order if a != 'none' and acts[a]['best_lower_bound'] > acts['none']['best_lower_bound']) or 'none exceeds it'} "
                                                                       f"{'exceed it' if any(acts[a]['best_lower_bound'] > acts['none']['best_lower_bound'] for a in order if a != 'none') else ''} within the solver's resolution), so a chip is not played on this evidence.")),
          f"**Strongest alternative: {NAMES[alt]}**, {acts[rec]['best_lower_bound'] - acts[alt]['best_lower_bound']:+.2f} objective points {'behind' if acts[rec]['best_lower_bound'] >= acts[alt]['best_lower_bound'] else 'ahead'}; "
          f"{'separated' if sep(rec, alt) else 'NOT separated (the gap is inside the bound uncertainty)'}.", "",
          "Caveats: the unsolved completions are covered only by additive screening with an interaction allowance of 1.5 points (observed interactions -1.2 to +0.9); the objective is forecast expected points "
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
