"""Change detection between the two most recent pipeline runs.

Flags injuries/suspensions/status changes, price moves and fixture changes for
squad players first, then league-wide notable changes. Read-only: nothing here
ever acts on the FPL account.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from elitefpl import config


SET_PIECE_DUTIES = {"penalties_order": "penalties", "direct_freekicks_order": "direct free kicks",
                    "corners_and_indirect_freekicks_order": "corners/indirect FKs"}
# Approximate value of becoming a club's first-choice penalty taker: ~0.1 penalty goals per team-match in the
# Premier League x goal points by position. The model only learns a duty change through later xG, so these
# alerts flag the lag; they never alter projections (no point-in-time history exists to validate an adjustment).
PENALTY_XP_PER_GW = {1: 1.0, 2: 0.6, 3: 0.5, 4: 0.4}


def set_piece_changes(prev: pd.DataFrame, cur: pd.DataFrame, squad: set[int], ids) -> list[str]:
    """Set-piece duty changes for squad players, plus any change involving a club's first-choice taker."""
    out = []
    for col, label in SET_PIECE_DUTIES.items():
        if col not in cur or col not in prev:
            continue
        for i in ids:
            before, after = prev.at[i, col], cur.at[i, col]
            if (pd.isna(before) and pd.isna(after)) or before == after:
                continue
            if i not in squad and 1 not in (before, after):
                continue
            fmt = lambda v: "none" if pd.isna(v) else f"#{int(v)}"  # noqa: E731
            note = ""
            if col == "penalties_order" and 1 in (before, after):
                sign = "+" if after == 1 else "-"
                note = f" (approx. {sign}{PENALTY_XP_PER_GW[int(cur.at[i, 'element_type'])]:.1f} xP/GW, not yet in projections)"
            tag = "SQUAD " if i in squad else ""
            out.append(f"{tag}SET-PIECE: {cur.at[i, 'web_name']} {label} {fmt(before)} -> {fmt(after)}{note}")
    return out


def _runs() -> list[Path]:
    root = config.PROCESSED_DIR / "runs"
    return sorted([p for p in root.iterdir() if p.is_dir()]) if root.exists() else []


def detect_changes(prev_dir: Path | None = None, cur_dir: Path | None = None, top_n: int = 15) -> list[str]:
    runs = _runs()
    cur_dir = cur_dir or (runs[-1] if runs else None)
    prev_dir = prev_dir or (runs[-2] if len(runs) > 1 else None)
    if cur_dir is None:
        return ["No pipeline runs found yet."]
    cur = pd.read_parquet(cur_dir / "players.parquet").set_index("id")
    summary = json.loads((cur_dir / "summary.json").read_text())
    squad = {p["element"] for p in summary["squad_state"]["picks"]}
    alerts: list[str] = []
    # Always report current squad availability problems.
    for pid in squad:
        r = cur.loc[pid]
        if r["status"] != "a":
            chance = r["chance_of_playing_next_round"]
            alerts.append(f"SQUAD: {r['web_name']} - status '{r['status']}'"
                          f"{f' ({int(chance)}%)' if pd.notna(chance) else ''}: {r['news']}")
    if prev_dir is None:
        return alerts or ["No changes to compare (first run)."]
    prev = pd.read_parquet(prev_dir / "players.parquet").set_index("id")
    common = cur.index.intersection(prev.index)
    status_changed = [i for i in common if (cur.at[i, "status"], cur.at[i, "news"]) != (prev.at[i, "status"], prev.at[i, "news"])]
    price_changed = [i for i in common if cur.at[i, "now_cost"] != prev.at[i, "now_cost"]]
    for i in status_changed:
        tag = "SQUAD " if i in squad else ""
        alerts.append(f"{tag}NEWS: {cur.at[i, 'web_name']} {prev.at[i, 'status']}->{cur.at[i, 'status']}: {cur.at[i, 'news'] or 'cleared'}")
    for i in price_changed:
        tag = "SQUAD " if i in squad else ""
        alerts.append(f"{tag}PRICE: {cur.at[i, 'web_name']} {prev.at[i, 'now_cost'] / 10:.1f} -> {cur.at[i, 'now_cost'] / 10:.1f}")
    new_players = cur.index.difference(prev.index)
    for i in new_players:
        alerts.append(f"NEW PLAYER: {cur.at[i, 'web_name']} added to the game")
    alerts += set_piece_changes(prev, cur, squad, common)
    try:
        fc = pd.read_parquet(cur_dir / "fixtures.parquet").set_index("id")
        fp = pd.read_parquet(prev_dir / "fixtures.parquet").set_index("id")
        both = fc.index.intersection(fp.index)
        moved = [i for i in both if (fc.at[i, "event"] != fp.at[i, "event"]) or (str(fc.at[i, "kickoff_time"]) != str(fp.at[i, "kickoff_time"]))]
        for i in moved[:top_n]:
            alerts.append(f"FIXTURE: fixture {i} moved GW{fp.at[i, 'event']} -> GW{fc.at[i, 'event']} ({fc.at[i, 'kickoff_time']})")
    except FileNotFoundError:
        pass
    squad_first = sorted(alerts, key=lambda a: (not a.startswith("SQUAD"), a))
    return squad_first[: max(top_n, sum(a.startswith("SQUAD") for a in alerts))]
