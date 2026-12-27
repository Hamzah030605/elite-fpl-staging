"""Freeze one live information set for a run: public data only, incremental, validated.

Player histories are copied from the previous freeze only when nothing about that player can have changed (same minutes, points, starts and GW points in bootstrap, no fixture of his club newly
finished, copy younger than MAX_SUMMARY_AGE_H). If the account pages are unavailable (FPL takes them offline around deadlines) the last frozen account pages are reused and the run is marked
"squad not re-verified": it can still recommend, but it is never presented as fully verified.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path

from elitefpl import config
from elitefpl.data.fpl_client import FPLAPIError, FPLClient
from elitefpl.data.ingest import players_frame
from elitefpl.data.myteam import load_squad_state

MAX_SUMMARY_AGE_H = 24.0
_STAT_KEYS = ("minutes", "total_points", "event_points", "starts")


class CollectError(RuntimeError):
    pass


def _read(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def _finished_teams(fixtures: list[dict], since: datetime) -> set[int]:
    out: set[int] = set()
    for f in fixtures:
        if not (f.get("finished") or f.get("finished_provisional")) or not f.get("kickoff_time"):
            continue
        if datetime.fromisoformat(f["kickoff_time"].replace("Z", "+00:00")).timestamp() > since.timestamp() - 3 * 3600:
            out |= {f["team_h"], f["team_a"]}
    return out


def _reusable_summaries(prev: Path | None, frozen: Path, bootstrap: dict, fixtures: list[dict]) -> int:
    if prev is None or not prev.exists():
        return 0
    meta = _read(prev / "_freeze.json")
    old_boot = _read(prev / "bootstrap-static.json")
    if not meta or not old_boot:
        return 0
    old = {e["id"]: e for e in old_boot["data"]["elements"]}
    changed_teams = _finished_teams(fixtures, datetime.fromisoformat(meta["captured_at"]))
    n = 0
    for e in bootstrap["elements"]:
        o = old.get(e["id"])
        src = prev / f"element-summary_{e['id']}.json"
        if o is None or e["team"] in changed_teams or any(o.get(k) != e.get(k) for k in _STAT_KEYS) or o.get("team") != e.get("team") or not src.exists():
            continue
        payload = _read(src)
        if not payload or time.time() - payload.get("fetched_at", 0) > MAX_SUMMARY_AGE_H * 3600:
            continue
        payload["fetched_at"] = time.time()  # still current: verified unchanged against today's bootstrap
        (frozen / src.name).write_text(json.dumps(payload))  # a new file: the previous run's copy is sealed read-only, and carrying its mode over would block this write
        n += 1
    return n


def next_event(bootstrap: dict, now: datetime) -> tuple[int, datetime]:
    """The first gameweek whose deadline is still ahead. (Just after a deadline the API still marks the old one as next.)"""
    ahead = [(e["id"], datetime.fromisoformat(e["deadline_time"].replace("Z", "+00:00"))) for e in bootstrap["events"]]
    ahead = [(i, d) for i, d in ahead if d > now]
    if not ahead:
        raise CollectError("no future deadline in bootstrap: season over or data not updated")
    return min(ahead, key=lambda t: t[1])


def collect(frozen: Path, previous: Path | None = None, entry_id: int | None = None, client: FPLClient | None = None, now: datetime | None = None) -> dict:
    """Fetch into ``frozen``; returns the freeze record (also written to frozen/_freeze.json)."""
    entry_id = entry_id or config.MANAGER_ID
    now = now or datetime.now(UTC)
    frozen.mkdir(parents=True, exist_ok=True)
    client = client or FPLClient(cache_dir=frozen)
    warnings: list[str] = []
    t0 = time.time()
    try:
        bootstrap = client.bootstrap(force=True)
        fixtures = client.fixtures(force=True)
    except FPLAPIError as err:
        raise CollectError(f"FPL public data unavailable: {err}") from err
    event, deadline = next_event(bootstrap, now)
    flagged = next((e["id"] for e in bootstrap["events"] if e.get("is_next")), None)
    if flagged != event:
        raise CollectError(f"FPL is still rolling over (marks GW{flagged} as next, but GW{event} is the next open deadline): retry in a few minutes")
    squad_verified = True
    try:
        state = load_squad_state(entry_id, client, bootstrap=bootstrap, force=True)
    except FPLAPIError as err:
        if previous is None or not previous.exists():
            raise CollectError(f"account pages unavailable and no previous squad to fall back on: {err}") from err
        for p in previous.glob("entry_*.json"):
            shutil.copyfile(p, frozen / p.name)  # contents only: a sealed file's read-only mode must not follow it into the new freeze
        state = load_squad_state(entry_id, FPLClient(cache_dir=frozen, offline=True), bootstrap=bootstrap, force=False)
        squad_verified = False
        warnings.append(f"Squad NOT re-verified: FPL account pages unavailable ({str(err)[:80]}); using the squad from the previous freeze.")
    ids = players_frame(bootstrap)["id"].astype(int).tolist()
    reused = _reusable_summaries(previous, frozen, bootstrap, fixtures)
    summaries = client.element_summaries(ids)
    if len(summaries) < 0.98 * len(ids):
        raise CollectError(f"only {len(summaries)} of {len(ids)} player histories available")
    files = sorted(p for p in frozen.glob("*.json") if not p.name.startswith("_"))
    h = hashlib.sha256()
    for p in files:
        payload = _read(p) or {}
        h.update(p.name.encode())
        h.update(hashlib.sha256(json.dumps(payload.get("data"), sort_keys=True).encode()).hexdigest().encode())
    rec = {"captured_at": now.isoformat(), "event": event, "deadline": deadline.isoformat(), "entry": entry_id, "squad_verified": squad_verified, "warnings": warnings,
           "players": len(ids), "summaries": len(summaries), "summaries_reused": reused, "data_hash": h.hexdigest()[:16], "seconds": round(time.time() - t0, 1),
           "free_transfers": state.free_transfers, "bank": state.bank / 10, "squad": state.element_ids}
    (frozen / "_freeze.json").write_text(json.dumps(rec, indent=1))
    return rec
