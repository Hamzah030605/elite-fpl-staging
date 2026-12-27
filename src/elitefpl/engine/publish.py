"""Atomic publication. Each run owns a directory; ``LATEST`` moves only to a complete, legal recommendation, so a failed or partial run can never replace a good one."""
from __future__ import annotations

import json
import math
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


def finite(o, path: str = "", found: list | None = None):
    """Copy of ``o`` with every non-finite float replaced by None, and the paths where that happened. ±infinity is not valid JSON and never a meaningful number on a decision page."""
    found = [] if found is None else found
    if isinstance(o, float) and not math.isfinite(o):
        found.append(path or "/")
        return None, found
    if isinstance(o, dict):
        return {k: finite(v, f"{path}/{k}", found)[0] for k, v in o.items()}, found
    if isinstance(o, (list, tuple)):
        return [finite(v, f"{path}[{i}]", found)[0] for i, v in enumerate(o)], found
    return o, found


def _n(x, spec: str = ".2f", none: str = "n/a") -> str:
    return none if x is None else format(x, spec)


def publish(run_dir: Path, root: Path, rec: dict) -> bool:
    rec, bad = finite(rec)
    if bad:
        rec.setdefault("warnings", []).append(f"{len(bad)} value(s) were not finite and are shown as n/a: {', '.join(bad[:3])}.")
        rec["non_finite_removed"] = bad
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
        L += [f"**Strongest alternative:** {alt['label']} ({_n(alt['margin'], '+.2f')} objective points relative to the recommendation ({_n(alt.get('margin_pure'), '+.2f')} pure points); chip {alt['chip'] or 'none'}; "
              f"transfers {', '.join(alt['transfers']) or 'none'}).", ""]
    L += ["## Conditions that would reverse it", "", *[f"- {c}" for c in rec["reverse_if"]], "",
          "## Expected net points (pure forecast points, no heuristic terms)", "", "| Horizon | Recommendation | Alternative |", "|---|---|---|"]
    for k, v in rec["cumulative"].items():
        L.append(f"| {k} | {v:.1f} | {alt['cumulative'].get(k, float('nan')):.1f} |" if alt else f"| {k} | {v:.1f} | - |")
    u = rec["utility_split"]
    L += ["", f"Solver objective {_n(u['objective'])}{'' if u.get('comparable', True) else ' (on the ' + str(u.get('objective_engine')) + ' scale: not comparable with control objectives)'} = pure net points {u['pure_net_points']:.2f} + heuristic utility {_n(u['heuristic_utility'])} (banked transfers, bank, bench and vice weights).", "",
          "## Remaining chip plan (re-planned every week)", "", rec["chip_plan"], "", "## Adversarial review", "", "| Check | Result | Detail |", "|---|---|---|"]
    for c in rec["checks"]:
        L.append(f"| {c['check'].replace('_', ' ')} | {c['status']} | {c['text']} |")
    L += _investigation_md(rec)
    s = rec["solver"]
    L += ["", "## Engine", "", f"Run {rec['run_id']}: {s['solves']} solves ({s['cache_hits']} cached, {s['full_solves']} on the full pool), {rec['timings']['total_s']:.0f} s wall clock. "
          f"Schedules evaluated {s['schedules']}; largest proven gap among the deciding solves {s['max_deciding_gap']:.3f} points. Largest proven screening loss (full pool above the screened bound): {s["max_prune_loss"]:.4f} points.", ""]
    return "\n".join(L)


def _investigation_md(rec: dict) -> list[str]:
    """The challenger and the manual-review tables."""
    L: list[str] = []
    ch = rec.get("challenger")
    if ch:
        L += ["", "## Uncertainty-aware challenger (shadow: recorded, never decides)", "", ch["summary"]]
        if not ch["agrees"]:
            L += ["", f"**{ch['label']}**: " + ("; ".join(f"{m['out']} -> {m['in']}" for m in ch["transfers"]) or "no transfer") + ".", "", "| | |", "|---|---|", *_sheet(ch["team"])]
    if rec.get("options"):
        hz = list(rec["cumulative"])
        L += ["", "## Plans compared", "", "| Plan | Chips | " + " | ".join(hz) + " | vs rec. | Engines ahead/behind | First-week p10-p90 | Bank | Free transfers by week |", "|---|---|" + "---|" * (len(hz) + 5)]
        for o in rec["options"]:
            spread = f"{o['p10']:.0f}-{o['p90']:.0f}" if "p10" in o else "-"
            L.append(f"| {' = '.join([o['title'], *o['also']])} | {o['chips_played']} | " + " | ".join(f"{o['cumulative'].get(k, float('nan')):.1f}" for k in hz)
                     + f" | {_n(o['margin'], '+.2f')} | {o['engines_ahead']}/{o['engines_behind']} | {spread} | £{o['bank_after']:.1f}m | {' '.join(str(x) for x in o['ft_path'])} |")
    if rec.get("recovery"):
        L += ["", "## When points given up now come back (cumulative lead of the recommendation)", "", "| Against | " + " | ".join(f"GW{w['gw']}" for w in rec["recovery"][0]["weeks"]) + " |",
              "|---|" + "---|" * len(rec["recovery"][0]["weeks"])]
        for r in rec["recovery"]:
            L.append(f"| {r['against']} | " + " | ".join(f"{w['cumulative_lead']:+.1f}" for w in r["weeks"]) + " |")
    if rec.get("thresholds"):
        L += ["", "## Break-even thresholds (arithmetic, no re-optimisation)", "", *[f"- {t}" for t in rec["thresholds"]]]
    if rec.get("chip_weeks"):
        L += ["", "## Best solved plan with each chip in each week (objective)", "", "| Chip | Week: objective |", "|---|---|"]
        for chip, rows in rec["chip_weeks"].items():
            L.append(f"| {chip.upper()} | " + "; ".join(f"GW{r['gw']}: {r['objective']:.2f}{'' if r['full_pool'] else ' (screened)'}" for r in rows) + " |")
    if rec.get("week_table"):
        L += ["", "## Captain and bench by week (plan without a chip)", "", "| GW | Best captains in squad (xP, fixture, blank chance) | Best any player | Bench xP (start chance) |", "|---|---|---|---|"]
        for w in rec["week_table"]:
            caps = "; ".join(f"{c['name']} {c['xp']:.2f} {c['fixture']}" + (f" {c['p_blank']:.0%}" if c["p_blank"] is not None else "") for c in w["captains"])
            start = f" ({w['bench_p_start']:.0%})" if w["bench_p_start"] is not None else ""
            L.append(f"| {w['gw']} | {caps} | {w['best_any']['name']} {w['best_any']['xp']:.2f} | {w['bench_points']:.1f}{start} |")
    if rec.get("captains"):
        eng = list(rec["captains"][0]["xp"])
        L += ["", "## Captain options this week", "", "| Player | Fixture | " + " | ".join(eng) + " | Blank | 10+ | Market team goals |", "|---|---|" + "---|" * (len(eng) + 3)]
        for c in rec["captains"]:
            L.append(f"| {c['name']}{'' if c['in_squad'] else ' (not in squad)'} | {c['fixture']} | " + " | ".join(f"{c['xp'][e]:.2f}" for e in eng)
                     + f" | {c['p_blank']:.0%} | {c['p_double_digits']:.0%} | {c['market_team_goals'] if c['market_team_goals'] is not None else '-'} |")
    sl = rec.get("since_last")
    if sl:
        L += ["", f"## What changed since the last recommendation ({sl['generated_at']})", "", *[f"- {x}" for x in sl["plan"] + sl["players"]]]
        if not sl["previous_squad_affordable"]:
            L.append(f"- The previous squad is no longer affordable (short by £{sl['previous_squad_short_by']:.1f}m).")
    n = rec.get("news")
    if n is not None:
        L += ["", "## Headlines mentioning your players (not used by the forecasts)", ""]
        L += [f"- {h['player']}: {h['title']} ({h['source']}, {h['published'][:16]}) {h['link']}" for h in n["headlines"]] or [f"- None found in {n['feeds_read']} feeds. That is not evidence anyone is fit."]
    return L


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
