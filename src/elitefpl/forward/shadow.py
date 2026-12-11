"""Shadow testing: production and staging recommend from one frozen information set, recorded separately and scored later.

``run_shadow`` freezes the public FPL data once (bootstrap, fixtures, element histories, the manager's public entry pages),
copies that frozen cache into two private data directories, runs the production code and the staging code each against its
own copy (production's repository is only *read*; its own ``data/`` is never touched), and archives both recommendations
as immutable, checksummed records under ``<ledger>/shadow/GW<n>/<stamp>/``. Afterwards ``score_shadow`` applies each
recommendation to the realised gameweek (auto-substitutions, captain fall-back, Triple Captain / Bench Boost, transfer hits)
and ``cumulative`` keeps the prospective production-vs-staging comparison.

No FPL authentication is used anywhere; only public endpoints are read, and the element histories are re-used from the
existing caches whenever they are fresh, so a shadow run costs a handful of requests rather than ~700.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import signal
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.forward.ledger import _make_immutable, _sha, _stamp, ledger_dir, provenance
from elitefpl.safety import check_state_dir

log = logging.getLogger(__name__)

PROD_REPO = Path(os.environ.get("ELITEFPL_PROD_REPO", "~/elite-fpl")).expanduser()
PLAN_LABELS = ("recommended", "h1", "h3", "h5", "nochip11", "nochip11_full", "chips_bbtc", "chips_wc")
SIDE_FILES = ("summary.json", "projections.parquet", "captaincy.parquet", "players.parquet", "fixtures.parquet", "team_model.parquet")


def shadow_work() -> Path:
    """Scratch area of the shadow runs (frozen caches, per-side data); guarded so a test process can never prune or write the live one."""
    d = Path(os.environ.get("ELITEFPL_SHADOW_WORK", Path.home() / "elite-fpl-shadow-work"))
    return check_state_dir(d, "shadow work area")


def shadow_root() -> Path:
    d = ledger_dir() / "shadow"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _canon(x) -> str:
    return json.dumps(x, sort_keys=True, separators=(",", ":"), default=str)


def _data_hash(path: Path) -> str | None:
    try:
        return hashlib.sha256(_canon(json.loads(path.read_text())["data"]).encode()).hexdigest()
    except Exception:  # noqa: BLE001 - an unreadable cache file is reported as a mismatch
        return None


def _cache_manifest(cache: Path) -> dict[str, str | None]:
    return {p.name: _data_hash(p) for p in sorted(cache.glob("*.json"))}


# ---------------------------------------------------------------------------------------------- freezing the information
def freeze_information(frozen: Path, entry_id: int, reuse: list[Path] | None = None, max_age_h: float = 3.0, client=None) -> dict:
    """Fetch the public data once into ``frozen`` (a cache directory). Fresh element histories are copied from ``reuse``."""
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.ingest import players_frame
    from elitefpl.data.myteam import load_squad_state

    frozen.mkdir(parents=True, exist_ok=True)
    client = client or FPLClient(cache_dir=frozen)
    captured = datetime.now(UTC)
    bootstrap = client.bootstrap(force=True)
    client.fixtures(force=True)
    load_squad_state(entry_id, client, bootstrap=bootstrap, force=True)  # public entry, history, transfers and picks pages
    ids = players_frame(bootstrap)["id"].astype(int).tolist()
    reused = 0
    for d in reuse or []:
        for i in ids:
            name = f"element-summary_{i}.json"
            dst = frozen / name
            src = d / name
            if dst.exists() or not src.exists():
                continue
            try:
                if time.time() - json.loads(src.read_text())["fetched_at"] < max_age_h * 3600:
                    shutil.copy2(src, dst)
                    reused += 1
            except Exception:  # noqa: BLE001
                continue
    summaries = client.element_summaries(ids)  # only what is still missing is requested (TTL 6 h on what was copied)
    return {"captured_at": captured.isoformat(), "players": len(ids), "element_summaries_reused": reused,
            "element_summaries_total": len(summaries), "files": _cache_manifest(frozen)}


def seed_work_dir(work_data: Path, frozen: Path, repo_data: Path) -> None:
    """Private data directory for one side: the frozen cache (timestamps refreshed so TTLs do not trigger a re-fetch),
    plus that repository's own model files and odds archive."""
    cache = work_data / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    now = time.time()
    for p in frozen.glob("*.json"):
        payload = json.loads(p.read_text())
        payload["fetched_at"] = now
        (cache / p.name).write_text(json.dumps(payload))
    for sub in (("processed", "models"), ("raw", "football_data")):
        src = repo_data.joinpath(*sub)
        if src.exists():
            shutil.copytree(src, work_data.joinpath(*sub), dirs_exist_ok=True)
    for sub in ("processed", "reports", "raw"):
        (work_data / sub).mkdir(exist_ok=True)


def cache_deviation(frozen_files: dict[str, str | None], work_cache: Path) -> dict:
    """Which cached public pages were changed or additionally fetched by a run (a breach of 'identical information')."""
    now = _cache_manifest(work_cache)
    changed = sorted(k for k, v in frozen_files.items() if k in now and now[k] != v)
    added = {k: v for k, v in now.items() if k not in frozen_files}
    return {"changed": changed, "added": sorted(added), "added_hashes": added}


# ---------------------------------------------------------------------------------------------- one side
FAST_SPECS = [("h1", 1, 20, 0.0, (), {}), ("h3", 3, 40, 0.002, (), {}), ("h5", 5, 60, 0.005, (), {}), ("h8", 8, 90, 0.005, (), {})]
_FAST_SNIPPET = """
import sys
from elitefpl.pipeline import run
from elitefpl.reports.report import write_report
specs = %r
kw = dict(specs=specs, chip_search=False)
if %r:
    kw["challenger"] = %r
s = run(**kw)
write_report()
sys.exit(2 if any(not v["ok"] for v in s["validation"].values()) else 0)
"""


def _kill_tree(proc: subprocess.Popen) -> None:
    """The pipeline spawns solver worker processes; kill the whole process group, not just the parent."""
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def _run_side(name: str, repo: Path, work_data: Path, env_extra: dict, log_path: Path, timeout: float, fast: bool = False, challenger: str | None = None,
              low_priority: bool = False) -> dict:
    py = repo / ".venv" / "bin" / "python"
    env = {**os.environ, "ELITEFPL_DATA_DIR": str(work_data), "PYTHONWARNINGS": "ignore", **env_extra}
    if "ELITEFPL_LEDGER_DIR" not in env_extra:
        env.pop("ELITEFPL_LEDGER_DIR", None)  # production code has no ledger and must not see the staging one
    if fast:
        cmd = [str(py), "-c", _FAST_SNIPPET % (FAST_SPECS, challenger, challenger)]
    else:
        cmd = [str(py), "-m", "elitefpl.cli", "run", *(["--challenger", challenger] if challenger else [])]
    if low_priority:
        cmd = ["nice", "-n", "10", *cmd]
    t0 = time.time()
    timed_out = False
    with open(log_path, "w") as fh:
        proc = subprocess.Popen(cmd, cwd=repo, env=env, stdout=fh, stderr=subprocess.STDOUT, start_new_session=True)  # noqa: S603
        try:
            rc = proc.wait(timeout=max(timeout, 1))
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_tree(proc)
            proc.wait()
            rc = None
    return {"side": name, "returncode": rc, "timed_out": timed_out, "timeout_s": round(timeout, 1), "seconds": round(time.time() - t0, 1), "repo": str(repo), "fast": fast}


def _repo_provenance(repo: Path) -> dict:
    def git(*a, strip=True):
        try:
            out = subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, timeout=20, check=True).stdout
            return out.strip() if strip else out
        except Exception:  # noqa: BLE001
            return None
    porcelain = (git("status", "--porcelain", strip=False) or "").splitlines()  # leading status columns are significant: do not strip
    files = [ln[3:] for ln in porcelain]
    return {"repo": str(repo), "git_commit": git("rev-parse", "HEAD"), "git_branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "uncommitted_files": porcelain, "uncommitted_sha256": {f: _sha(repo / f) for f in files if (repo / f).is_file()}}


def decision_record(summary: dict) -> dict:
    """The decision a side recommends for the coming gameweek, in a form that can be scored mechanically."""
    def first_week(plan: dict | None) -> dict | None:
        if not plan or not plan.get("gw_plans"):
            return None
        gp = plan["gw_plans"][0]
        keep = ("gw", "chip", "lineup", "bench", "captain", "vice_captain", "triple_captain", "transfers_in", "transfers_out", "free_transfers",
                "hits", "itb_after", "xp_lineup", "transfers_in_names", "transfers_out_names", "captain_name", "vice_captain_name")
        return {**{k: gp.get(k) for k in keep}, "plan_total_xp": plan.get("total_xp"), "plan_objective": plan.get("objective"), "plan_horizon": plan.get("horizon")}
    plans = summary.get("plans", {})
    return {"event": summary.get("next_event"), "generated_at": summary.get("generated_at"), "model": summary.get("model"),
            "recommended": first_week(plans.get("recommended")), "alternatives": {k: first_week(plans.get(k)) for k in PLAN_LABELS if k != "recommended"},
            "chip_schedule": summary.get("chip_schedule"), "free_hit_scan": summary.get("free_hit_scan"), "validation": summary.get("validation"),
            "predictive_intervals": summary.get("predictive_intervals"),  # not produced by either engine yet; Stage 2 experiment E adds them
            "squad_state": summary.get("squad_state")}


def _prune_work(base: Path, keep_days: int) -> None:
    """Scratch directories of earlier runs (a frozen cache and two data directories, about 60 MB each) are not part of the record."""
    if not base.exists():
        return
    for d in base.iterdir():
        try:
            if d.is_dir() and time.time() - d.stat().st_mtime > keep_days * 86400:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            continue


def side_is_valid(summary: dict | None, event: int) -> tuple[bool, str]:
    """A recommendation may become the 'last good' one only if the run produced a validated plan for this gameweek."""
    if not summary:
        return False, "no summary"
    if (summary.get("next_event") or {}).get("id") != event:
        return False, "summary is for another gameweek"
    v = summary.get("validation", {})
    if "recommended" not in v or not v["recommended"].get("ok"):
        return False, "recommended plan failed validation"
    if "recommended" not in summary.get("plans", {}):
        return False, "no recommended plan"
    return True, "ok"


def run_shadow(entry_id: int | None = None, only: tuple[str, ...] = ("production", "staging"), timeout: int = 3600, reuse_cache: bool = True,
               end_by: datetime | None = None, fast: bool = False, challenger: str | None = "D4", reserve_s: float = 60.0, on_side_done=None) -> dict:
    """Freeze the public data once, run each side on its own copy, archive both recommendations.

    ``end_by`` is a hard wall-clock limit: each side gets at most the time left (minus ``reserve_s``) and is killed (whole process
    group) when it runs out; a side that has no time left is skipped and recorded as such. Production always runs first and
    staging at low priority, so a slow experiment can never delay the production recommendation.
    ``on_side_done(name, summary_or_None, result)`` lets a caller store the validated recommendation as soon as a side finishes."""
    from elitefpl.data.fpl_client import FPLClient
    from elitefpl.data.ingest import fetch_snapshot

    entry_id = entry_id or config.MANAGER_ID
    stamp = _stamp()
    _prune_work(shadow_work(), keep_days=3)
    client0 = FPLClient()
    nxt = fetch_snapshot(client0, with_summaries=False).next_event
    event = int(nxt["id"])
    root = shadow_root() / f"GW{event}" / stamp
    work = shadow_work() / f"GW{event}_{stamp}"
    frozen = work / "frozen_cache"
    reuse = [PROD_REPO / "data" / "cache", config.CACHE_DIR] if reuse_cache else []
    info = freeze_information(frozen, entry_id, reuse=reuse)
    root.mkdir(parents=True)
    sides = {"production": (PROD_REPO, PROD_REPO / "data"), "staging": (config.PROJECT_ROOT, config.DATA_DIR)}
    result: dict = {"event": event, "stamp": stamp, "deadline": nxt["deadline_time"], "fast": fast, "frozen_at": info["captured_at"],
                    "information": {k: v for k, v in info.items() if k != "files"}, "sides": {}}
    for name in only:
        repo, repo_data = sides[name]
        out = root / name
        out.mkdir()
        left = (end_by - datetime.now(UTC)).total_seconds() - reserve_s if end_by else float("inf")
        if left < 30:
            result["sides"][name] = {"side": name, "returncode": None, "skipped": "no time left before the cut-off", "time_left_s": round(left, 1)}
            if on_side_done:
                on_side_done(name, None, result["sides"][name])
            continue
        wd = work / name / "data"
        seed_work_dir(wd, frozen, repo_data)
        extra = {"ELITEFPL_LEDGER_DIR": str(work / name / "ledger")} if name == "staging" else {}
        log_path = root.parent / f"{stamp}_{name}.log"
        run = _run_side(name, repo, wd, extra, log_path, min(timeout, left), fast=fast, challenger=challenger if name == "staging" else None, low_priority=name == "staging")
        run["provenance"] = _repo_provenance(repo)
        run["information_deviation"] = cache_deviation(info["files"], wd / "cache")
        latest = wd / "processed" / "latest"
        for f in SIDE_FILES:
            if (latest / f).exists():
                shutil.copy2(latest / f, out / f)
        for rep in sorted((wd / "reports").glob("*.md"))[-1:]:
            shutil.copy2(rep, out / "report.md")
        summary = None
        summary_path = out / "summary.json"
        if summary_path.exists() and run["returncode"] in (0, 2):  # 2 = ran to completion but a plan failed validation
            summary = json.loads(summary_path.read_text())
            (out / "decision.json").write_text(json.dumps(decision_record(summary), indent=2, default=str))
            run["generated_at"] = summary.get("generated_at")
            run["next_event"] = summary.get("next_event")
            run["solve_failures"] = summary.get("solve_failures")
            run["chip_schedule_failed"] = (summary.get("chip_schedule") or {}).get("n_failed")
        ok, why = side_is_valid(summary, event)
        run["valid"], run["validity_note"] = ok and run["returncode"] == 0, why if run["returncode"] == 0 else f"run did not finish cleanly (returncode {run['returncode']}, timed_out {run['timed_out']})"
        if log_path.exists():
            shutil.copy2(log_path, out / "run.log")
        run["archive_dir"] = out
        run["frozen_at"] = info["captured_at"]
        result["sides"][name] = run
        if on_side_done:
            on_side_done(name, summary if run["valid"] else None, run)
    done = {k: v for k, v in result["sides"].items() if "information_deviation" in v}
    result["identical_information"] = bool(done) and (all(not s["information_deviation"]["changed"] and not s["information_deviation"]["added"] for s in done.values()) or _added_pages_agree({"sides": done}))
    result["staging_provenance"] = provenance()
    (root / "frozen_information.json").write_text(json.dumps({"captured_at": info["captured_at"], "files": info["files"]}, indent=2))
    (root / "record.json").write_text(json.dumps(result, indent=2, default=str))
    man = {"event": event, "stamp": stamp, "files": {str(p.relative_to(root)): _sha(p) for p in sorted(root.rglob("*")) if p.is_file() and p.name != "manifest.json"}}
    (root / "manifest.json").write_text(json.dumps(man, indent=2))
    _make_immutable(root)
    return result


def _added_pages_agree(result: dict) -> bool:
    """Pages a side fetched on its own count as identical information only if both sides saw the same content."""
    sides = list(result["sides"].values())
    if len(sides) < 2:
        return False
    a, b = (s["information_deviation"] for s in sides[:2])
    return not a["changed"] and not b["changed"] and a["added_hashes"] == b["added_hashes"]


# ---------------------------------------------------------------------------------------------- scoring
def _score_plan(gp: dict | None, live: dict, et: dict) -> dict | None:
    from elitefpl.backtest.policy import realised_points

    if not gp:
        return None
    lineup, bench = [int(i) for i in gp["lineup"]], [int(i) for i in gp["bench"]]
    ids = lineup + bench
    pts = {i: live.get(i, {}).get("total_points", 0) for i in ids}
    mins = {i: live.get(i, {}).get("minutes", 0) for i in ids}
    chip = gp.get("chip")
    gross = realised_points(lineup, bench, int(gp["captain"]), int(gp["vice_captain"]), et, pts, mins, bench_boost=chip == "bboost",
                            captain_multiplier=3 if gp.get("triple_captain") else 2)
    hits = int(gp.get("hits") or 0)
    return {"gross": float(gross), "hits": hits, "net": float(gross - 4 * hits), "expected_xi": gp.get("xp_lineup"), "captain": gp.get("captain_name"),
            "captain_points": pts.get(int(gp["captain"])), "chip": chip, "transfers": len(gp.get("transfers_in") or [])}


def score_shadow(event: int, client=None) -> dict:
    """Realised points of every archived recommendation for ``event`` (latest shadow record before the deadline)."""
    from elitefpl.data.fpl_client import FPLClient

    client = client or FPLClient()
    recs = sorted((shadow_root() / f"GW{event}").glob("2*/record.json"))
    if not recs:
        return {"event": event, "error": "no shadow record for this gameweek"}
    live = {e["id"]: e["stats"] for e in client.event_live(event)["elements"]}
    boot = client.bootstrap(force=True)
    el = {e["id"]: e["element_type"] for e in boot["elements"]}
    ev = next((e for e in boot["events"] if e["id"] == event), {})
    # scores are final only after the gameweek lockdown (09:00 UK the day after the last match): bonus can still change before then
    out = {"event": event, "final": bool(ev.get("finished") and ev.get("data_checked")), "records": []}
    for rec_path in recs:
        rec = json.loads(rec_path.read_text())
        row = {"stamp": rec["stamp"], "identical_information": rec["identical_information"], "sides": {}}
        for side in rec["sides"]:
            dec_path = rec_path.parent / side / "decision.json"
            if not dec_path.exists():
                continue
            dec = json.loads(dec_path.read_text())
            row["sides"][side] = {"recommended": _score_plan(dec["recommended"], live, el),
                                  "alternatives": {k: _score_plan(v, live, el) for k, v in (dec.get("alternatives") or {}).items()}}
        out["records"].append(row)
    (shadow_root() / "scores").mkdir(exist_ok=True)
    (shadow_root() / "scores" / f"GW{event}.json").write_text(json.dumps(out, indent=2))
    return out


def cumulative() -> dict:
    """Prospective production-vs-staging comparison over every scored gameweek (final pre-deadline record of each)."""
    rows = []
    for p in sorted((shadow_root() / "scores").glob("GW*.json"), key=lambda q: int(q.stem[2:])):
        s = json.loads(p.read_text())
        if not s.get("records"):
            continue
        last = s["records"][-1]
        a, b = (last["sides"].get(k, {}).get("recommended") for k in ("production", "staging"))
        if a and b and s.get("final"):  # provisional scores (before lockdown) are never aggregated
            rows.append({"event": s["event"], "production_net": a["net"], "staging_net": b["net"], "diff": b["net"] - a["net"],
                         "production_captain": a["captain_points"], "staging_captain": b["captain_points"], "identical_information": last["identical_information"]})
    df = pd.DataFrame(rows)
    res: dict = {"gameweeks": len(df), "rows": rows}
    if len(df):
        d = df["diff"].to_numpy(float)
        res.update({"production_total": float(df["production_net"].sum()), "staging_total": float(df["staging_net"].sum()), "staging_minus_production_total": float(d.sum()),
                    "mean_diff_per_gw": float(d.mean()), "gameweeks_staging_better": int((d > 0).sum()), "gameweeks_production_better": int((d < 0).sum()),
                    "note": "Prospective evidence only; at this sample size the interval below is wide and not a basis for promotion by itself."})
        if len(d) >= 4:
            rng = np.random.default_rng(0)
            boots = [rng.choice(d, len(d)).mean() for _ in range(5000)]
            res["mean_diff_ci95"] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    (shadow_root() / "cumulative.json").write_text(json.dumps(res, indent=2))
    return res
