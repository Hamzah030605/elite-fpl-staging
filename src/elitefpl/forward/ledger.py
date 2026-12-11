"""Forward-test ledger: an append-only, timestamped record of everything a recommendation was based on.

Genuine out-of-sample evidence can only come from forecasts that were made *before* the outcomes were known. Each
pipeline run therefore archives (never overwriting): the full forecast table, news/availability, fixtures, squad
state, model provenance (git commit, dirty flag, model-file hashes, parameters) and the recommendation. A light
``snapshot`` command can be scheduled to capture news and prices between runs (the archive's own injury news is
not available historically, so this is the only way to build an availability data set). ``score_event`` compares
the archived forecasts with realised points once a gameweek has finished.
Nothing here influences any decision.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import platform
import subprocess
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.safety import check_state_dir

log = logging.getLogger(__name__)

NEWS_COLUMNS = ["id", "web_name", "team", "element_type", "status", "chance_of_playing_this_round",
                "chance_of_playing_next_round", "news", "news_added", "now_cost", "selected_by_percent", "transfers_in_event",
                "transfers_out_event", "form", "minutes", "yellow_cards", "red_cards", "penalties_order",
                "corners_and_indirect_freekicks_order", "direct_freekicks_order"]


def ledger_dir() -> Path:
    """Ledger root. ``ELITEFPL_LEDGER_DIR`` (set by the scheduled jobs) places it outside any repository so that
    production and staging records live side by side and survive a clean checkout; default is ``<data>/ledger``."""
    env = os.environ.get("ELITEFPL_LEDGER_DIR")
    d = Path(env).expanduser() if env else config.DATA_DIR / "ledger"
    check_state_dir(d, "ledger")  # fail closed: a test process can never resolve (or create) the live ledger, however its environment was inherited
    d.mkdir(parents=True, exist_ok=True)
    return d


def _stamp(now: datetime | None = None) -> str:
    return (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git(*args: str) -> str | None:
    try:
        out = subprocess.run(["git", *args], cwd=config.PROJECT_ROOT, capture_output=True, text=True, timeout=20, check=True)
        return out.stdout.strip()
    except Exception:  # noqa: BLE001 - provenance must never break a run
        return None


def provenance() -> dict:
    """Identify exactly which code, model files and settings produced a forecast."""
    from elitefpl.models import learned
    from elitefpl.models.xp import ModelParams
    from elitefpl.optimise.solver_adapter import DEFAULT_OPTIONS

    status = _git("status", "--porcelain")
    models = {}
    for name, path in (("ridge_form", learned.RIDGE_PATH), ("backtest_forecasts", config.PROCESSED_DIR / "backtest" / "forecasts_all.parquet")):
        models[name] = {"sha256": _sha(path), "modified": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat()} if path.exists() else None
    return {
        "recorded_at": datetime.now(UTC).isoformat(), "git_commit": _git("rev-parse", "HEAD"), "git_branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "git_dirty": bool(status), "git_dirty_files": len(status.splitlines()) if status else 0,
        "python": sys.version.split()[0], "platform": platform.platform(), "model_files": models,
        "model_params": asdict(ModelParams()), "blend_weight_structural": learned.BLEND_WEIGHT_STRUCTURAL,
        "ridge_features": list(learned.DEPLOYED_FEATURES), "solver_defaults": {k: DEFAULT_OPTIONS[k] for k in
                                                                                ("decay_base", "ft_value", "ft_value_list", "ft_use_penalty", "itb_value",
                                                                                 "bench_weights", "vcap_weight", "weekly_hit_limit", "hit_cost")},
    }


def _news_frame(players: pd.DataFrame, captured_at: datetime) -> pd.DataFrame:
    cols = [c for c in NEWS_COLUMNS if c in players.columns]
    df = players[cols].copy()
    df["captured_at"] = captured_at.isoformat()
    return df


def _frame_hash(df: pd.DataFrame, cols: list[str]) -> str:
    return hashlib.sha256(df[cols].astype(str).to_csv(index=False).encode()).hexdigest()


def archive_news_snapshot(snap, now: datetime | None = None) -> dict:
    """Capture availability/news/prices; skipped (but logged) when nothing changed since the previous capture."""
    now = now or datetime.now(UTC)
    d = ledger_dir() / "news"
    d.mkdir(exist_ok=True)
    df = _news_frame(snap.players, now)
    key_cols = [c for c in df.columns if c not in ("captured_at",)]
    h = _frame_hash(df, key_cols)
    index = d / "index.csv"
    last = pd.read_csv(index).iloc[-1] if index.exists() and index.stat().st_size else None
    changed = last is None or str(last["hash"]) != h
    stamp = _stamp(now)
    if changed:
        df.to_parquet(d / f"{stamp}.parquet")
    row = pd.DataFrame([{"stamp": stamp, "hash": h, "written": changed, "players": len(df),
                         "flagged": int((df["status"] != "a").sum()) if "status" in df else None}])
    row.to_csv(index, mode="a", header=not index.exists(), index=False)
    return {"stamp": stamp, "written": changed, "players": len(df)}


def archive_fixtures(fixtures: pd.DataFrame, now: datetime | None = None) -> dict:
    """Keep every distinct version of the fixture list (rescheduling and double-gameweek vintages)."""
    now = now or datetime.now(UTC)
    d = ledger_dir() / "fixtures"
    d.mkdir(exist_ok=True)
    cols = [c for c in ("id", "event", "kickoff_time", "team_h", "team_a", "finished", "team_h_score", "team_a_score") if c in fixtures.columns]
    df = fixtures[cols].copy()
    h = _frame_hash(df, [c for c in cols if c not in ("team_h_score", "team_a_score", "finished")])
    marker = d / "latest.hash"
    changed = not marker.exists() or marker.read_text() != h
    if changed:
        df.to_parquet(d / f"{_stamp(now)}.parquet")
        marker.write_text(h)
    return {"written": changed, "fixtures": len(df)}


def archive_run(summary: dict, proj, snap, state, now: datetime | None = None) -> Path:
    """Archive one pipeline run. The directory is never overwritten; a numeric suffix is added on collision."""
    now = now or datetime.now(UTC)
    base = ledger_dir() / "runs"
    base.mkdir(exist_ok=True)
    out = base / _stamp(now)
    n = 1
    while out.exists():
        out = base / f"{_stamp(now)}_{n}"
        n += 1
    out.mkdir()
    keep = [c for c in proj.players.columns if c.endswith(("_Pts", "_xMins", "_SD", "_nfix", "_struct", "_ridge"))]
    meta = [c for c in ("web_name", "element_type", "team", "price", "status", "news", "chance_of_playing_next_round", "p_start") if c in proj.players]
    proj.players[meta + keep].reset_index().to_parquet(out / "forecasts.parquet")
    detail_cols = [c for c in ("player_id", "event", "fixture", "team", "opp", "is_home", "lam_for", "lam_against", "p_start_fx", "avail",
                               "xmins", "xg", "xa", "p_cs", "xp") if c in proj.detail.columns]
    proj.detail[detail_cols].to_parquet(out / "projection_detail.parquet")
    _news_frame(snap.players, now).to_parquet(out / "news.parquet")
    snap.fixtures.to_parquet(out / "fixtures.parquet")
    (out / "squad_state.json").write_text(json.dumps(state.to_dict(), indent=2, default=str))
    rec = {k: summary.get(k) for k in ("plans", "baseline_no_transfer", "chip_schedule", "free_hit_scan", "validation", "solve_failures",
                                       "robustness", "next_event")}
    (out / "recommendation.json").write_text(json.dumps(rec, indent=2, default=str))
    next_ev = snap.next_event or {}
    manifest = {
        "run_stamp": out.name, "provenance": provenance(), "next_event": int(next_ev["id"]) if next_ev.get("id") is not None else None, "deadline": str(next_ev.get("deadline_time")),
        "data_fetched_at": snap.fetched_at.isoformat(), "players": int(len(snap.players)), "players_flagged": int((snap.players["status"] != "a").sum()),
        "source_status": snap.source_status, "free_transfers_derived": True, "chips_available": [c.label for c in state.chips if c.available_now],
        "known_gaps": ["injury return dates parsed from news text only", "no confirmed line-ups", "no bookmaker odds in production",
                       "free transfers derived from public history (authenticated endpoint never called)"],
    }
    manifest["files"] = {p.name: _sha(p) for p in sorted(out.iterdir()) if p.is_file()}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    archive_fixtures(snap.fixtures, now)
    archive_news_snapshot(snap, now)
    log.info("ledger: archived run to %s", out)
    return out


# ------------------------------------------------------------------------------------------------ scoring
def list_runs() -> list[dict]:
    out = []
    for m in sorted((ledger_dir() / "runs").glob("*/manifest.json")):
        j = json.loads(m.read_text())
        out.append({"run": j["run_stamp"], "next_event": j["next_event"], "deadline": j["deadline"], "git": (j["provenance"]["git_commit"] or "")[:8],
                    "dirty": j["provenance"]["git_dirty"]})
    return out


def score_event(event: int, client=None, runs: list[dict] | None = None) -> dict:
    """Score the last archived forecast made before the deadline of ``event`` against realised points."""
    from elitefpl.backtest.policy import realised_points
    from elitefpl.data.fpl_client import FPLClient

    client = client or FPLClient()
    runs = [r for r in (runs or list_runs()) if r["next_event"] == event]
    if not runs:
        return {"event": event, "error": "no archived forecast for this gameweek"}
    run = sorted(runs, key=lambda r: r["run"])[-1]
    rdir = ledger_dir() / "runs" / run["run"]
    fc = pd.read_parquet(rdir / "forecasts.parquet").set_index("player_id")
    live = {e["id"]: e["stats"] for e in client.event_live(event)["elements"]}
    col = f"{event}_Pts"
    df = pd.DataFrame({"forecast": fc[col], "struct": fc.get(f"{event}_Pts_struct"), "ridge": fc.get(f"{event}_Pts_ridge")})
    df["actual"] = [live.get(i, {}).get("total_points", 0) for i in df.index]
    df["minutes"] = [live.get(i, {}).get("minutes", 0) for i in df.index]
    df["pos"] = fc["element_type"]
    df = df[fc.get(f"{event}_nfix", 1) > 0]
    err = df["forecast"] - df["actual"]
    sp = df[["forecast", "actual"]].rank().corr().iloc[0, 1]
    out = {"event": event, "run": run["run"], "git": run["git"], "players": int(len(df)), "mae": float(err.abs().mean()), "rmse": float(np.sqrt((err ** 2).mean())),
           "bias": float(err.mean()), "spearman": float(sp), "top20_forecast_actual_mean": float(df.nlargest(20, "forecast")["actual"].mean())}
    rec = json.loads((rdir / "recommendation.json").read_text()).get("plans", {}).get("recommended")
    if rec:
        gp = rec["gw_plans"][0]
        pts = {int(i): live.get(int(i), {}).get("total_points", 0) for i in gp["lineup"] + gp["bench"]}
        mins = {int(i): live.get(int(i), {}).get("minutes", 0) for i in gp["lineup"] + gp["bench"]}
        et = {int(i): int(fc.at[i, "element_type"]) for i in gp["lineup"] + gp["bench"] if i in fc.index}
        out["recommended_team_realised"] = float(realised_points([int(i) for i in gp["lineup"]], [int(i) for i in gp["bench"]], int(gp["captain"]),
                                                                  int(gp["vice_captain"]), et, pts, mins, captain_multiplier=3 if gp.get("triple_captain") else 2))
        out["recommended_team_planned"] = float(gp["xp_lineup"])
    d = ledger_dir() / "scores"
    d.mkdir(exist_ok=True)
    (d / f"event_{event}.json").write_text(json.dumps(out, indent=2))
    return out


# ------------------------------------------------------------------------------------ scheduled snapshot job
import fcntl  # noqa: E402
import logging.handlers  # noqa: E402
import shutil  # noqa: E402
import stat  # noqa: E402
import time  # noqa: E402

WARN_LEDGER_BYTES = 2 * 1024**3
WARN_DISK_FREE_BYTES = 5 * 1024**3
DEADLINE_WINDOW_MIN = 90  # hourly jobs inside this window also write an immutable deadline-time snapshot


class SnapshotBusy(RuntimeError):
    """Another snapshot job holds the lock (overlapping runs are skipped, never queued)."""


class _Lock:
    def __init__(self, name: str = ".snapshot.lock"):
        self.path = ledger_dir() / name

    def __enter__(self):
        self.fh = open(self.path, "w")  # noqa: SIM115
        try:
            fcntl.flock(self.fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as err:
            self.fh.close()
            raise SnapshotBusy("a snapshot job is already running") from err
        return self

    def __exit__(self, *a):
        fcntl.flock(self.fh, fcntl.LOCK_UN)
        self.fh.close()


def _logger() -> logging.Logger:
    d = ledger_dir() / "logs"
    d.mkdir(exist_ok=True)
    target = str(d / "snapshot.log")
    lg = logging.getLogger("elitefpl.ledger.job")
    for h in list(lg.handlers):  # follow the ledger if its location changed (tests; relocated ledger)
        if isinstance(h, logging.handlers.RotatingFileHandler) and h.baseFilename != target:
            lg.removeHandler(h)
            h.close()
    if not lg.handlers:
        h = logging.handlers.RotatingFileHandler(target, maxBytes=1_000_000, backupCount=5)
        h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        lg.addHandler(h)
    lg.setLevel(logging.INFO)
    return lg


def storage_report() -> dict:
    root = ledger_dir()
    by = {}
    total = 0
    for sub in sorted(p for p in root.iterdir() if p.is_dir()):
        size = sum(f.stat().st_size for f in sub.rglob("*") if f.is_file())
        by[sub.name] = size
        total += size
    free = shutil.disk_usage(root).free
    warnings = []
    if total > WARN_LEDGER_BYTES:
        warnings.append(f"ledger is {total / 1e9:.2f} GB (> {WARN_LEDGER_BYTES / 1e9:.0f} GB)")
    if free < WARN_DISK_FREE_BYTES:
        warnings.append(f"only {free / 1e9:.1f} GB of disk free")
    return {"ledger_bytes": total, "by_folder": by, "disk_free_bytes": free, "warnings": warnings}


def _health_path() -> Path:
    return ledger_dir() / "health.json"


def read_health() -> dict:
    p = _health_path()
    return json.loads(p.read_text()) if p.exists() else {"consecutive_failures": 0}


def _write_health(update: dict) -> dict:
    h = {**read_health(), **update}
    _health_path().write_text(json.dumps(h, indent=2, default=str))
    return h


def _make_immutable(directory: Path) -> None:
    """Read-only files and directories (nothing can be added, replaced or deleted without deliberately restoring write access)."""
    for f in directory.rglob("*"):
        if f.is_file():
            f.chmod(stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    for d in sorted((p for p in directory.rglob("*") if p.is_dir()), key=lambda p: len(p.parts), reverse=True):
        d.chmod(stat.S_IRUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)
    directory.chmod(stat.S_IRUSR | stat.S_IXUSR | stat.S_IRGRP | stat.S_IXGRP | stat.S_IROTH | stat.S_IXOTH)


def archive_deadline_snapshot(snap, state, event: int, deadline: datetime, now: datetime, min_gap_minutes: float = 8.0) -> dict:
    """Immutable (read-only, checksummed, never overwritten) record of what was knowable shortly before a deadline."""
    base = ledger_dir() / "deadline" / f"GW{event}"
    base.mkdir(parents=True, exist_ok=True)
    existing = sorted(p for p in base.iterdir() if p.is_dir())
    if existing:
        last = datetime.strptime(existing[-1].name[:15], "%Y%m%dT%H%M%S").replace(tzinfo=UTC)
        if (now - last).total_seconds() < min_gap_minutes * 60:
            return {"written": False, "reason": "recent deadline snapshot exists", "dir": existing[-1].name}
    out = base / _stamp(now)
    if out.exists():
        return {"written": False, "reason": "exists", "dir": out.name}
    out.mkdir()
    _news_frame(snap.players, now).to_parquet(out / "news.parquet")
    snap.fixtures.to_parquet(out / "fixtures.parquet")
    (out / "squad_state.json").write_text(json.dumps(state.to_dict(), indent=2, default=str))
    man = {"event": event, "deadline": deadline.isoformat(), "captured_at": now.isoformat(), "seconds_to_deadline": (deadline - now).total_seconds(),
           "data_fetched_at": snap.fetched_at.isoformat(), "provenance": provenance(), "files": {p.name: _sha(p) for p in sorted(out.iterdir()) if p.is_file()}}
    (out / "manifest.json").write_text(json.dumps(man, indent=2, default=str))
    _make_immutable(out)
    return {"written": True, "dir": out.name, "seconds_to_deadline": man["seconds_to_deadline"]}


def _do_snapshot(client, entry_id: int, now: datetime, window_min: float) -> dict:
    from elitefpl.data.ingest import fetch_snapshot
    from elitefpl.data.myteam import load_squad_state

    snap = fetch_snapshot(client, force=True, with_summaries=False)  # 2 requests: bootstrap-static + fixtures
    res = {"news": archive_news_snapshot(snap, now), "fixtures": archive_fixtures(snap.fixtures, now)}
    nxt = snap.next_event
    state = load_squad_state(entry_id, client, bootstrap=snap.bootstrap, force=True)  # public endpoints only, ~5 requests
    sq = ledger_dir() / "squad"
    sq.mkdir(exist_ok=True)
    payload = json.dumps(state.to_dict(), indent=2, default=str, sort_keys=True)
    h = hashlib.sha256(payload.encode()).hexdigest()
    marker = sq / "latest.hash"
    changed = not marker.exists() or marker.read_text() != h
    if changed:
        (sq / f"{_stamp(now)}.json").write_text(payload)
        marker.write_text(h)
    res["squad_state"] = {"written": changed}
    if nxt:
        deadline = pd.Timestamp(nxt["deadline_time"]).to_pydatetime()
        left_min = (deadline - now).total_seconds() / 60
        _write_health({"next_event": int(nxt["id"]), "next_deadline": deadline.isoformat()})
        if 0 < left_min <= window_min:
            res["deadline_snapshot"] = archive_deadline_snapshot(snap, state, int(nxt["id"]), deadline, now)
    return res


def snapshot_job(client=None, entry_id: int | None = None, now: datetime | None = None, retries: int = 3, backoff: float = 20.0,
                 window_min: float = DEADLINE_WINDOW_MIN, watch_only: bool = False, sleep=time.sleep) -> dict:
    """One idempotent snapshot run, safe to schedule: non-overlapping (file lock), bounded requests (about 7 per run),
    retried with exponential back-off, every failure logged, storage and health recorded. Never authenticates."""
    from elitefpl.data.fpl_client import FPLClient

    log_ = _logger()
    now = now or datetime.now(UTC)
    entry_id = entry_id or config.MANAGER_ID
    try:
        with _Lock():
            if watch_only:  # cheap local check; only touch the network when a deadline is close
                nd = read_health().get("next_deadline")
                if not nd:
                    return {"skipped": "no deadline known yet"}
                left = (datetime.fromisoformat(nd) - now).total_seconds() / 60
                last = read_health().get("last_deadline_capture")
                if not (0 < left <= 20) or (last and (now - datetime.fromisoformat(last)).total_seconds() < 480):
                    return {"skipped": f"deadline in {left:.0f} min"}
            client = client or FPLClient()
            err = None
            for attempt in range(retries):
                try:
                    res = _do_snapshot(client, entry_id, now, 20 if watch_only else window_min)
                    storage = storage_report()
                    cap = {"last_deadline_capture": now.isoformat()} if res.get("deadline_snapshot", {}).get("written") else {}
                    _write_health({"last_success_at": now.isoformat(), "consecutive_failures": 0, **cap, **{k: storage[k] for k in ("ledger_bytes", "disk_free_bytes", "warnings")}})
                    for w in storage["warnings"]:
                        log_.warning("storage: %s", w)
                    log_.info("snapshot ok: %s", json.dumps(res, default=str))
                    return res
                except Exception as e:  # noqa: BLE001 - retried, then recorded
                    err = e
                    log_.warning("snapshot attempt %d/%d failed: %s: %s", attempt + 1, retries, type(e).__name__, e)
                    if attempt < retries - 1:
                        sleep(backoff * 2**attempt)
            h = read_health()
            _write_health({"last_failure_at": now.isoformat(), "last_error": f"{type(err).__name__}: {err}", "consecutive_failures": h.get("consecutive_failures", 0) + 1})
            log_.error("snapshot failed after %d attempts: %s", retries, err)
            return {"error": f"{type(err).__name__}: {err}"}
    except SnapshotBusy:
        log_.info("skipped: another snapshot job is running")
        return {"skipped": "busy"}


def verify_ledger() -> dict:
    """Re-hash every archived file against its manifest and check immutability of deadline snapshots."""
    problems, checked = [], 0
    for man in list((ledger_dir() / "runs").glob("*/manifest.json")) + list((ledger_dir() / "deadline").glob("GW*/*/manifest.json")) + list((ledger_dir() / "shadow").glob("GW*/*/manifest.json")):
        j = json.loads(man.read_text())
        for name, sha in j.get("files", {}).items():
            f = man.parent / name
            checked += 1
            if not f.exists():
                problems.append(f"missing {f}")
            elif _sha(f) != sha:
                problems.append(f"MODIFIED {f}")
            elif "deadline" in man.parts or "shadow" in man.parts:
                if os.access(f, os.W_OK):
                    problems.append(f"writable (not immutable) {f}")
    return {"files_checked": checked, "problems": problems, "ok": not problems}
