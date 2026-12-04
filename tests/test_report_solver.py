"""The report states what the solver can claim and what kind of objective each plan has (Stage 4). Uses the preserved real GW14 outputs; skipped where they do not exist."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pandas as pd
import pytest

from elitefpl.reports.report import build_report, objective_tag

BACKUP = Path.home() / "elite-fpl-backups" / "gw14-preexperiment-2026-12-04" / "staging"
pytestmark = pytest.mark.skipif(not (BACKUP / "summary.json").exists(), reason="preserved GW14 outputs not available on this machine")


@pytest.fixture(scope="module")
def inputs():
    summary = json.loads((BACKUP / "summary.json").read_text())
    proj = pd.read_parquet(BACKUP / "projections.parquet")
    players = pd.read_parquet(BACKUP / "players.parquet")[["id", "team_short"]].rename(columns={"id": "player_id"})
    return summary, proj.merge(players, on="player_id", how="left")


def test_old_summary_without_diagnostics_renders_as_not_recorded(inputs):
    summary, proj = inputs
    md = build_report(summary, proj)
    assert "| Solver |" in md and "not recorded" in md
    assert "proven optimal" not in md  # never claimed without evidence


def test_time_limited_plan_is_flagged_everywhere(inputs):
    summary, proj = inputs
    s = copy.deepcopy(summary)
    p = s["plans"]["chips_bbtc"]
    p["optimality"] = "time_limited"
    p["solver"] = {"status": "Time limit reached", "time_limit_hit": True, "mip_gap": 0.0263, "requested_gap": 0.01, "bound_gap_points": 16.6}
    s["plans"]["recommended"]["optimality"] = "within_gap"
    s["plans"]["recommended"]["solver"] = {"status": "Optimal", "time_limit_hit": False, "mip_gap": 0.0034, "requested_gap": 0.005, "bound_gap_points": 1.1}
    md = build_report(s, proj)
    assert "TIME-LIMITED: best found, at most +16.6 pts left" in md
    assert "within 0.34% of optimal" in md
    assert "Time-limited plans (chips_bbtc) are the best solution found, not proven optimal" in md
    assert "stopped at its time limit" in md  # the chip-timing line says the gain is a lower bound


def test_objective_kinds_are_labelled():
    assert objective_tag({"objective_type": "regular"}) == "(undiscounted)"
    assert objective_tag({"objective_type": "decay", "decay_base": 0.9}) == "(decayed x0.9/GW)"
    assert objective_tag({}) == ""
