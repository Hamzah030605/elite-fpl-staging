#!/usr/bin/env python3
"""Markdown tables for the acceptance report from the run records (scenarios.json, recovery.json, scheduler.json). No solving, no network.

    python3 scripts/v10/summarize_acceptance.py --scenarios <scenarios.json> [--recovery <recovery.json>] [--scheduler <scheduler.json>]
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter
from pathlib import Path


def pct(values: list[float], q: float) -> float:
    """Nearest-rank percentile (with few samples p95 equals the worst)."""
    v = sorted(values)
    return v[max(0, math.ceil(q * len(v)) - 1)]


def timing_table(rows: list[dict]) -> list[str]:
    groups = [("Cold (empty solve cache)", "cold"), ("Warm (same data)", "warm"), ("Partially invalidated (one price change)", "partial"), ("Chip variants (cache partly reusable)", "variant")]
    out = ["| Kind of run | n | median s | p95 s | worst s | over 600 s | failed |", "|---|---|---|---|---|---|---|"]
    for name, phase in groups:
        g = [r for r in rows if r["phase"] == phase]
        if not g:
            continue
        t = [r["wall_s"] for r in g if r["state"] == "done"]
        out.append(f"| {name} | {len(g)} | {statistics.median(t):.0f} | {pct(t, 0.95):.0f} | {max(t):.0f} | {sum(x > 600 for x in t)} | {len(g) - len(t)} |" if t else f"| {name} | {len(g)} | - | - | - | - | {len(g)} |")
    return out


def scenario_table(rows: list[dict]) -> list[str]:
    out = ["| Source | Scenario | Run | s | Chips open | Recommendation | Captain | Solves (cached) | D4 missed | Plans rule-checked | Rule violations |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        rec, rules = r.get("recommendation") or {}, r.get("rules") or {}
        if not rec:
            out.append(f"| {r['source']} | {r['scenario']} | {r['phase']} | {r['wall_s']:.0f} | - | FAILED: {r.get('message')} | - | - | - | - | - |")
            continue
        s = rec["solver"]
        action = f"{rec['chip'] or 'no chip'}, {rec['transfers']} transfer(s)" + (f", -{4 * rec['hits']}" if rec["hits"] else "")
        missed = sum("D4 corroboration incomplete" in w for w in rec["warnings"])
        out.append(f"| {r['source']} | {r['scenario']} | {r['phase']} | {r['wall_s']:.0f} | {' '.join(rec['chips_available']) or 'none'} | {action} | {rec['captain']} | {s['solves']} ({s['cache_hits']}) "
                   f"| {'yes' if missed else 'no'} | {rules.get('plans_checked')} | {rules.get('violations') or 'none'} |")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenarios", type=Path, required=True)
    ap.add_argument("--recovery", type=Path)
    ap.add_argument("--scheduler", type=Path)
    a = ap.parse_args()
    rows = json.loads(a.scenarios.read_text())
    done = [r for r in rows if r.get("recommendation")]
    chips = Counter()
    for r in done:
        for k, v in (r.get("rules") or {}).get("weeks_with_chip", {}).items():
            chips[k] += v
    violations = sum(sum((r.get("rules") or {}).get("violations", {}).values()) for r in done)
    print("\n".join(["## Timings", "", *timing_table(rows), "",
                     f"Runs: {len(rows)}, completed: {len(done)}. Solved plans re-checked against FPL rules: {sum(r['rules']['plans_checked'] for r in done)}; violations: {violations}. "
                     f"Chip weeks covered in those plans: {dict(chips)}. Recommendations with an illegal team sheet or an unavailable chip: {sum(bool(r['recommendation']['problems']) for r in done)}.", "",
                     "## Every run", "", *scenario_table(rows)]))
    for path, title in ((a.recovery, "## Recovery"), (a.scheduler, "## Scheduler")):
        if not path:
            continue
        data = json.loads(path.read_text())
        print(f"\n{title}\n")
        if isinstance(data, list):
            print("\n".join(["| Case | Result |", "|---|---|", *[f"| {x['case'].replace('_', ' ')} | {'pass' if x['ok'] else 'FAIL'} |" for x in data]]))
        else:
            print(f"Next deadline GW{data['next_event']} {data['deadline']}.\n")
            print("\n".join(["| Simulated moment | Engine runs | Held awake | What the tick said |", "|---|---|---|---|",
                             *[f"| {t['case']} ({t['hours_before']} h) | {'yes' if t['engine_would_run'] else 'no'} | {'yes' if t['keep_awake'] else 'no'} | {t['tick'].get('ran') or t['tick'].get('idle') or t['tick'].get('error')} |" for t in data["ticks"]]]))


if __name__ == "__main__":
    main()
