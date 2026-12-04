"""End-to-end run: fetch -> squad state -> projections -> optimisation -> validation -> artefacts.

Artefacts are written to ``data/processed/latest/`` (and a timestamped copy) so
the dashboard and the pre-deadline report read one consistent run.
"""

from __future__ import annotations

import copy
import json
import logging
import shutil
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd

from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import Snapshot, fetch_snapshot, save_snapshot
from elitefpl.data.myteam import SquadState, load_squad_state
from elitefpl.models.learned import apply_ensemble
from elitefpl.models.xp import Projection, project
from elitefpl.optimise.chips import chip_schedule_search, free_hit_scan
from elitefpl.optimise.solver_adapter import PlanResult, best_xi_for_squad, run_solver
from elitefpl.optimise.validate import check_plan

log = logging.getLogger(__name__)

# (label, horizon, time limit s, mip gap, chips allowed, extra solver options)
# Chip timing uses the undiscounted objective: every first-half chip must be used by GW19 anyway, and the
# default 0.9/GW decay would push all chips to the earliest week (verified: TC moved GW9 -> GW17 without decay).
UNDISCOUNTED = {"objective": "regular"}
# Stage 4 (S4.3c): the 11-week Bench Boost + Triple Captain solve needs about 125 s alone and about 235 s when four solves share the machine; at the former
# 240 s limit it returned its first incumbent (632.09, -12.1 objective points) as soon as anything else was running. 480 s costs nothing when the solve ends
# early (it stops at its requested gap) and recovers the full result at four-way concurrency.
LONG_SOLVE_SECS = 480
SOLVE_SPECS = [
    ("h1", 1, 30, 0.0, (), {}),
    ("h3", 3, 60, 0.002, (), {}),
    ("h5", 5, 90, 0.005, (), {}),
    ("h8", 8, 150, 0.005, (), {}),
    ("nochip11", 11, LONG_SOLVE_SECS, 0.005, (), UNDISCOUNTED),  # like-for-like baseline for the BB/TC solves
    # One solve per chip family: the joint 4-chip undiscounted MILP can fail to find an incumbent in 240 s.
    ("chips_bbtc", 11, LONG_SOLVE_SECS, 0.01, ("bb", "tc"), UNDISCOUNTED),
    ("chips_wc", 11, LONG_SOLVE_SECS, 0.01, ("wc",), UNDISCOUNTED),  # eleven weeks: the pruned pool (an unrestricted one did not converge, see optimise/chips.py)
    # No joint Free Hit solve: its second full squad matrix never found an incumbent in 240 s (failed on every run).
    # A Free Hit week is independent of the others, so it is scored exactly, one single-period solve per GW
    # (optimise/chips.py::free_hit_scan; seconds in total).
]


_CHIP_NAMES = {"bb": "bboost", "wc": "wildcard", "fh": "freehit", "tc": "3xc"}


def chip_allowed_gws(state: SquadState, chips, gws: list[int]) -> dict[str, list[int]]:
    """Gameweeks in which each requested chip can actually be played from the chip set that is available now.

    The chip solves look 11 GWs ahead (GW11-21) but the first-half chips expire at the GW19 deadline: without this
    restriction a "first-half" Bench Boost could be placed in GW20, i.e. in a week where only the *second-half*
    chip exists (seen in the 2026-11-21 report: 'BB GW20').
    """
    allowed: dict[str, list[int]] = {c: [] for c in _CHIP_NAMES}
    for c in chips:
        for st in state.chips:
            if st.name == _CHIP_NAMES[c] and st.available_now:
                allowed[c] = [g for g in gws if st.start_event <= g <= st.stop_event]
        if not allowed[c]:  # chip not available now (already used / not yet open): never allow it
            allowed[c] = [-1]
    return allowed


def _solve_job(args):
    """Run one solve; failures are returned (not raised) so one plan cannot sink the whole refresh."""
    proj, state, bootstrap, label, horizon, secs, gap, chips, extra = args
    overrides = {"secs": secs, "gap": gap, **extra}
    horizon = min(horizon, len(proj.gws))
    if chips:
        overrides["chip_limits"] = {c: (1 if c in chips else 0) for c in ("bb", "wc", "fh", "tc")}
        overrides["allowed_chip_gws"] = chip_allowed_gws(state, chips, proj.gws[:horizon])
    try:
        return run_solver(proj, state, bootstrap, horizon=horizon, label=label, overrides=overrides)
    except Exception as err:  # noqa: BLE001 - reported in the run summary
        return f"{label}: {type(err).__name__}: {err}"


def plan_to_dict(plan: PlanResult, proj: Projection, bootstrap: dict) -> dict:
    el = {e["id"]: e for e in bootstrap["elements"]}
    out = {"label": plan.label, "horizon": plan.horizon, "gws": plan.gws, "objective": plan.objective,
           "total_xp": plan.total_xp, "solve_seconds": plan.solve_seconds, "optimality": plan.optimality, "solver": plan.diagnostics,
           "objective_type": plan.options.get("objective", "decay"), "decay_base": plan.options.get("decay_base"), "gw_plans": []}
    for gp in plan.plans:
        d = asdict(gp)
        d["transfers_in_names"] = [el[i]["web_name"] for i in gp.transfers_in]
        d["transfers_out_names"] = [el[i]["web_name"] for i in gp.transfers_out]
        d["captain_name"] = el[gp.captain]["web_name"]
        d["vice_captain_name"] = el[gp.vice_captain]["web_name"]
        out["gw_plans"].append(d)
    return out


ROBUST_TOLERANCE = 1.0  # objective points we will give up to avoid betting on an undated injury return


def undated_injuries(state: SquadState, snap: Snapshot) -> list[int]:
    """Squad players ruled out (0%) with no parseable return date, or who have left the league."""
    from elitefpl.models.xp import _parse_return_date

    el = snap.players.set_index("id")
    out = []
    for p in state.picks:
        r = el.loc[p.element]
        chance = r["chance_of_playing_next_round"]
        if r["status"] == "u" or (r["status"] == "i" and (pd.isna(chance) or chance == 0)
                                   and _parse_return_date(r["news"] or "", datetime.now(UTC)) is None):
            out.append(p.element)
    return out


def robust_recommendation(proj: Projection, state: SquadState, snap: Snapshot, base: PlanResult,
                          tolerance: float = ROBUST_TOLERANCE) -> tuple[PlanResult, dict]:
    """Injury-averse tie-break on top of the optimal plan (see README, 'How decisions are made')."""
    kept = [p for p in undated_injuries(state, snap) if p in base.first.lineup + base.first.bench]
    info = {"base": base.label, "kept_undated_injuries": kept, "tolerance": tolerance, "chosen": base.label}
    if not kept:
        return base, info
    overrides = {"secs": 150, "gap": 0.003, "banned_next_gw": kept}
    alt = run_solver(proj, state, snap.bootstrap, horizon=base.horizon, label="robust", overrides=overrides)
    info.update({"base_objective": base.objective, "robust_objective": alt.objective,
                 "objective_cost": base.objective - alt.objective})
    if base.objective - alt.objective <= tolerance:
        info["chosen"] = "robust"
        return alt, info
    return base, info


def captaincy_frame(proj: Projection, plan: PlanResult, snap: Snapshot, n_lineup: int = 8, n_other: int = 4) -> pd.DataFrame:
    """Monte Carlo captaincy table: the recommended XI's best options plus the top non-owned players."""
    from elitefpl.models.simulate import captaincy_table

    gw = plan.gws[0]
    pts = proj.players[f"{gw}_Pts"]
    lineup = sorted(plan.first.lineup, key=lambda p: -pts.get(p, 0))[:n_lineup]
    others = [p for p in pts.sort_values(ascending=False).index if p not in plan.first.lineup][:n_other]
    tbl = captaincy_table(proj, lineup + others, gw, snap.scoring)
    tbl["in_recommended_xi"] = tbl["player_id"].isin(plan.first.lineup)
    return tbl


def current_squad_baseline(proj: Projection, state: SquadState, gws: list[int]) -> dict:
    """Expected points if no transfers are made (best XI each GW from the current 15)."""
    per_gw = {}
    for g in gws:
        xi, bench, cap, vc, total = best_xi_for_squad(proj, state.element_ids, g)
        per_gw[g] = {"lineup": xi, "bench": bench, "captain": cap, "vice_captain": vc, "xp": total}
    return per_gw


def live_market(snap: Snapshot) -> tuple[pd.DataFrame | None, dict]:
    """Pre-match odds for upcoming fixtures (football-data.co.uk); the run continues without them on failure."""
    try:
        from elitefpl.data import odds as odds_mod

        nxt = int(snap.next_event["id"])
        m = odds_mod.fixture_odds(odds_mod.load_upcoming(refresh=True), snap.teams, snap.fixtures)
        m = m[m["event"] >= nxt]
        return (m if len(m) else None), {"ok": True, "fixtures_with_odds": int(len(m)),
                                          "events": sorted(int(e) for e in m["event"].unique())}
    except Exception as err:  # noqa: BLE001
        log.warning("odds unavailable: %s", err)
        return None, {"ok": False, "error": str(err)}


def data_quality(snap: Snapshot, proj: Projection, state: SquadState | None) -> dict:
    players = snap.players
    q = {
        "fetched_at": snap.fetched_at.isoformat(),
        "sources": snap.source_status,
        "n_players": int(len(players)),
        "n_player_gw_rows": int(len(snap.player_gw)),
        "flagged_players": int((players["status"] != "a").sum()),
        "players_without_history": int((~players["id"].isin(snap.player_gw["player_id"])).sum()),
        "unavailable_left_league": int((players["status"] == "u").sum()),
        "latest_finished_event": int(snap.events[snap.events["finished"]]["id"].max()),
        "data_checked_latest": bool(snap.events[snap.events["finished"]].iloc[-1]["data_checked"]),
        "team_model_matches": int(sum(proj.team_model.n_matches.values()) // 2),
        "warnings": list(state.warnings) if state else [],
        "limitations": [
            "Free transfers are derived from the public transfer history (the authoritative number requires "
            "the authenticated /my-team/ endpoint, which this tool never calls).",
            "Injury return dates come only from FPL news text; 'unknown return' injuries use a 25%/GW return hazard.",
            "Penalty-taker changes and confirmed line-ups are not modelled before they are reflected in the data.",
            "Team strengths use this season's xG/goals only (no bookmaker odds), shrunk towards league average.",
        ],
    }
    return q


def _run_challenger(name: str, proj_struct: Projection, proj_control: Projection, state: SquadState, snap: Snapshot, parallel: bool = True) -> dict:
    """Solve the same plans for a versioned challenger forecast. Never raises: a failure is recorded and the control result stands."""
    t0 = time.time()
    try:
        from elitefpl.experiments import challenger as CH

        if name != "D4":
            raise ValueError(f"unknown challenger {name!r}")
        projD, info, _ = CH.challenger_projection(proj_struct, proj_control, snap)
        specs = sorted((s for s in SOLVE_SPECS if s[0] in ("h1", "h3", "h5", "h8")), key=lambda s: -s[2])
        jobs = [(projD, state, snap.bootstrap, *s) for s in specs]
        if parallel:
            with ProcessPoolExecutor(max_workers=min(len(jobs), 4)) as ex:
                results = list(ex.map(_solve_job, jobs))
        else:
            results = [_solve_job(j) for j in jobs]
        failures = [r for r in results if isinstance(r, str)]
        plans = [r for r in results if not isinstance(r, str)]
        base = next((p for p in plans if p.label == "h8"), None)
        if base is None:
            raise RuntimeError(f"challenger base plan failed: {failures}")
        recommended, robust_info = robust_recommendation(projD, state, snap, base)
        recommended.label = "recommended"
        plans = [recommended, *plans]
        val = {p.label: check_plan(p, state, snap.bootstrap) for p in plans}
        return {"name": name, "version": info["version"], "info": info, "plans": {p.label: plan_to_dict(p, projD, snap.bootstrap) for p in plans},
                "validation": {k: {"ok": v.ok, "errors": v.errors} for k, v in val.items()}, "robustness": robust_info, "solve_failures": failures,
                "runtime_seconds": round(time.time() - t0, 1)}
    except Exception as err:  # noqa: BLE001 - the control recommendation must never be lost to an experiment
        log.error("challenger %s failed: %s", name, err)
        return {"name": name, "error": f"{type(err).__name__}: {err}", "runtime_seconds": round(time.time() - t0, 1)}


def run(entry_id: int | None = None, horizon: int = 11, force: bool = False, parallel: bool = True,
        out_dir: Path | None = None, specs=None, ensemble: bool = True, chip_search: bool = False, challenger: str | None = None) -> dict:
    t0 = time.time()
    entry_id = entry_id or config.MANAGER_ID
    client = FPLClient()
    snap = fetch_snapshot(client, force=force)
    save_snapshot(snap)
    state = load_squad_state(entry_id, client, snap.bootstrap, force=force)
    market, odds_status = live_market(snap)
    proj = project(snap, horizon=horizon, market=market)
    proj_struct = copy.deepcopy(proj) if challenger else None  # the challenger stacks on the structural forecast, before the production blend
    if ensemble:
        proj = apply_ensemble(proj, snap)
    specs = sorted(specs or SOLVE_SPECS, key=lambda s: -s[2])  # longest solves first
    jobs = [(proj, state, snap.bootstrap, *s) for s in specs]
    if parallel:
        with ProcessPoolExecutor(max_workers=min(len(jobs), 4)) as ex:
            results = list(ex.map(_solve_job, jobs))
    else:
        results = [_solve_job(j) for j in jobs]
    failures = [r for r in results if isinstance(r, str)]
    for f in failures:
        log.error("solve failed: %s", f)
    plans = [r for r in results if not isinstance(r, str)]
    order = {s[0]: i for i, s in enumerate(SOLVE_SPECS)}
    plans.sort(key=lambda p: order.get(p.label, 99))
    if not plans:
        raise RuntimeError(f"every solve failed: {failures}")
    base = next((p for p in plans if p.label == "h8"), plans[0])
    recommended, robust_info = robust_recommendation(proj, state, snap, base)
    recommended.label = "recommended"
    plans = [recommended, *plans]
    validations = {p.label: check_plan(p, state, snap.bootstrap) for p in plans}
    for lbl, v in validations.items():
        if not v.ok:
            log.error("plan %s failed validation: %s", lbl, v.errors)

    baseline = current_squad_baseline(proj, state, proj.gws)
    fh = next((c for c in state.chips if c.name == "freehit" and c.available_now), None)
    fh_weeks, fh_failures = ([], [])
    if fh is not None:
        fh_weeks, fh_failures = free_hit_scan(proj, state, snap.bootstrap, gws=[g for g in proj.gws if g <= fh.stop_event])
    chip_schedule = None
    if chip_search:
        try:  # fixed-week, all-chips-used schedule search (about 5 minutes): never allowed to sink the run
            chip_schedule = chip_schedule_search(proj, state, snap.bootstrap, extra_wc_weeks=tuple(proj.gws[:5]))  # compare the next five Wildcard weeks
        except Exception as err:  # noqa: BLE001
            log.error("chip schedule search failed: %s", err)
            chip_schedule = {"failures": [f"{type(err).__name__}: {err}"], "chips": []}
    out_dir = Path(out_dir or config.PROCESSED_DIR / "latest")
    out_dir.mkdir(parents=True, exist_ok=True)
    main = recommended
    captaincy_frame(proj, main, snap).to_parquet(out_dir / "captaincy.parquet")
    proj.players.reset_index().to_parquet(out_dir / "projections.parquet")
    detail_cols = ["player_id", "web_name", "element_type", "team", "opp", "is_home", "event", "fixture", "kickoff_time",
                   "lam_for", "lam_against", "p_start_fx", "avail", "p60", "xmins", "xg", "xa", "p_cs", "p_dc",
                   "pts_app", "pts_goals", "pts_assists", "pts_cs", "pts_gc", "pts_saves", "pts_bonus", "pts_dc",
                   "pts_cards", "xp", "xp_var"]
    proj.detail[detail_cols].to_parquet(out_dir / "projection_detail.parquet")
    proj.team_model.table().to_parquet(out_dir / "team_model.parquet")
    snap.fixtures.to_parquet(out_dir / "fixtures.parquet")
    snap.players.drop(columns=[c for c in snap.players.columns
                               if snap.players[c].map(lambda v: isinstance(v, (list, dict))).any()]).to_parquet(
        out_dir / "players.parquet")
    nxt = snap.next_event
    summary = {
        "generated_at": datetime.now(UTC).isoformat(),
        "runtime_seconds": round(time.time() - t0, 1),
        "entry_id": entry_id,
        "next_event": {"id": int(nxt["id"]), "name": nxt["name"], "deadline": pd.Timestamp(nxt["deadline_time"]).isoformat()},
        "squad_state": state.to_dict(),
        "gws": proj.gws,
        "plans": {p.label: plan_to_dict(p, proj, snap.bootstrap) for p in plans},
        "validation": {k: {"ok": v.ok, "errors": v.errors} for k, v in validations.items()},
        "robustness": robust_info,
        "solve_failures": failures + fh_failures,
        "free_hit_scan": [asdict(w) for w in fh_weeks],
        "chip_schedule": chip_schedule,
        "baseline_no_transfer": {str(k): v for k, v in baseline.items()},
        "data_quality": {**data_quality(snap, proj, state), "odds": odds_status},
        "team_model": {"intercept": proj.team_model.intercept, "home": proj.team_model.home},
        "model_params": asdict(proj.params),
        "model": str(proj.players["model"].iloc[0]) if "model" in proj.players else "structural",
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, default=_json_default))
    try:  # forward-test ledger: append-only record of forecasts, news, state and recommendation (never affects decisions)
        from elitefpl.forward.ledger import archive_run

        archive_run(summary, proj, snap, state)
    except Exception as err:  # noqa: BLE001
        log.warning("ledger archive failed: %s", err)
    if challenger:  # after the control summary is safely on disk, so a timeout here cannot cost the control recommendation
        summary["challenger"] = _run_challenger(challenger, proj_struct, proj, state, snap, parallel)
        summary["runtime_seconds"] = round(time.time() - t0, 1)
        (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, default=_json_default))
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    archive = config.PROCESSED_DIR / "runs" / stamp
    archive.mkdir(parents=True, exist_ok=True)
    for f in out_dir.iterdir():
        shutil.copy2(f, archive / f.name)
    log.info("pipeline finished in %.1fs", time.time() - t0)
    return summary


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    raise TypeError(f"not serialisable: {type(o)}")
