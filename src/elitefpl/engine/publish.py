"""Atomic publication. Each run owns a directory; ``LATEST`` moves only to a complete, legal recommendation, so a failed or partial run can never replace a good one."""
from __future__ import annotations

import json
import os
import stat
from datetime import UTC, datetime
from pathlib import Path


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text)
    tmp.replace(path)


def publishable(rec: dict) -> bool:
    return rec.get("status") in ("verified", "qualified") and bool(rec.get("legality", {}).get("ok")) and bool(rec.get("team", {}).get("xi"))


def latest(root: Path, event: int | None = None) -> dict | None:
    """The last published recommendation (optionally only if it is for ``event``)."""
    p = root / "LATEST"
    try:
        run = Path(p.read_text().strip())
        rec = json.loads((run / "recommendation.json").read_text())
    except (OSError, ValueError):
        return None
    if event is not None and rec.get("event") != event:
        return None
    return rec


def publish(run_dir: Path, root: Path, rec: dict) -> bool:
    atomic_write(run_dir / "recommendation.json", json.dumps(rec, indent=1, default=str))
    atomic_write(run_dir / "report.md", report_md(rec))
    ok = publishable(rec)
    if ok:
        atomic_write(root / "LATEST", str(run_dir))
        atomic_write(root / "LATEST_RECOMMENDATION.md", report_md(rec))
    seal(run_dir)
    return ok


def seal(run_dir: Path) -> None:
    """Records are immutable once written (same convention as the sealed decision stages)."""
    for p in run_dir.rglob("*"):
        if p.is_file():
            p.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)


def _sheet(t: dict) -> list[str]:
    lines = []
    for pos in ("GK", "DEF", "MID", "FWD"):
        names = [f"{p['name']}{' (C)' if p['id'] == t['captain'] else ' (VC)' if p['id'] == t['vice'] else ''}" for p in t["xi"] if p["pos"] == pos]
        lines.append(f"| {pos} | {', '.join(names)} |")
    lines.append(f"| Bench, in order | {', '.join(p['name'] for p in t['bench'])} |")
    return lines


def report_md(rec: dict) -> str:
    a = rec["action"]
    chip = {None: "No chip", "tc": "Triple Captain", "bb": "Bench Boost", "wc": "Wildcard", "fh": "Free Hit"}[a.get("chip")]
    L = [f"# GW{rec['event']} recommendation ({rec['status'].upper()})", "",
         f"Deadline {rec['deadline']}. Generated {rec['generated_at']} from data fetched {rec['data_fetched_at']}. **Nothing was submitted to FPL: apply it yourself.**", ""]
    for w in rec.get("warnings", []):
        L.append(f"> WARNING: {w}")
    transfers = "; ".join(f"{m['out']} -> {m['in']}" for m in a["transfers"]) or "none (roll)"
    L += ["", "## Team sheet", "", f"**Chip: {chip}.** **Transfers:** {transfers}. Points deduction: {a['points_deduction']}. Bank after: £{rec['bank_after']:.1f}m. Free transfers next week: {rec['free_transfers_next']}.", "",
          "| | |", "|---|---|", *_sheet(rec["team"]), "",
          f"Expected points this gameweek: **{rec['expected_gw_points']:.1f}** (with automatic substitutions {rec['expected_gw_autosub']:.1f}). Confidence: **{rec['confidence']}**" + (" (close call)" if rec["close_call"] else "") + ".", "",
          "## Checklist", "", *[f"- [ ] {c}" for c in rec["checklist"]], "",
          "## Why, and the case against", "", *[f"- {r}" for r in rec["reasons"]], "", f"**Strongest counterargument:** {rec['counterargument']}", ""]
    alt = rec.get("alternative")
    if alt:
        L += [f"**Strongest alternative:** {alt['label']} ({alt['margin']:+.2f} objective points relative to the recommendation; chip {alt['chip'] or 'none'}; "
              f"transfers {', '.join(alt['transfers']) or 'none'}).", ""]
    L += ["## Conditions that would reverse it", "", *[f"- {c}" for c in rec["reverse_if"]], "",
          "## Expected net points (pure forecast points, no heuristic terms)", "", "| Horizon | Recommendation | Alternative |", "|---|---|---|"]
    for k, v in rec["cumulative"].items():
        L.append(f"| {k} | {v:.1f} | {alt['cumulative'].get(k, float('nan')):.1f} |" if alt else f"| {k} | {v:.1f} | - |")
    u = rec["utility_split"]
    L += ["", f"Solver objective {u['objective']:.2f} = pure net points {u['pure_net_points']:.2f} + heuristic utility {u['heuristic_utility']:.2f} (banked transfers, bank, bench and vice weights).", "",
          "## Remaining chip plan (re-planned every week)", "", rec["chip_plan"], "", "## Adversarial review", "", "| Check | Result | Detail |", "|---|---|---|"]
    for c in rec["checks"]:
        L.append(f"| {c['check'].replace('_', ' ')} | {c['status']} | {c['text']} |")
    v2 = rec.get("policy_v2") or {}
    if v2:
        L += ["", "## Shadow policy v2 (recorded, not deciding)", "", v2.get("summary", "")]
    s = rec["solver"]
    L += ["", "## Engine", "", f"Run {rec['run_id']}: {s['solves']} solves ({s['cache_hits']} cached, {s['full_solves']} on the full pool), {rec['timings']['total_s']:.0f} s wall clock. "
          f"Schedules evaluated {s['schedules']}; largest proven gap among the deciding solves {s['max_deciding_gap']:.3f} points. Largest proven screening loss (full pool above the screened bound): {s["max_prune_loss"]:.4f} points.", ""]
    return "\n".join(L)


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
