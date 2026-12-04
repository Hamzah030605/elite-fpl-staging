"""Solver diagnostics (Stage 4, S4.3): a plan is never called optimal without evidence, and time-limited plans are flagged wherever they are shown."""

from __future__ import annotations

import highspy

from elitefpl.optimise.chips import solver_summary
from elitefpl.optimise.solver_adapter import optimality_label
from elitefpl.optimise.vendor.open_fpl_solver.solver import highs_diagnostics
from elitefpl.reports.report import solver_cell, solver_overview


def diag(status="Optimal", gap=0.0, hit=False, req=0.0, bound=0.0):
    return {"status": status, "time_limit_hit": hit, "mip_gap": gap, "requested_gap": req, "bound_gap_points": bound}


def test_proven_optimal():
    assert optimality_label(diag(gap=0.0)) == "optimal"
    assert optimality_label(diag(gap=1e-9, hit=True)) == "optimal"  # a proof beats a coincident clock


def test_stopped_at_requested_gap():
    assert optimality_label(diag(gap=0.004, req=0.005)) == "within_gap"


def test_time_limit_reached_just_inside_the_requested_gap_is_within_gap():
    assert optimality_label(diag(status="Time limit reached", hit=True, gap=0.0071, req=0.01)) == "within_gap"


def test_time_limit_with_open_gap_is_time_limited():
    assert optimality_label(diag(status="Time limit reached", hit=True, gap=0.0263, req=0.01, bound=16.6)) == "time_limited"


def test_time_limit_without_incumbent_is_time_limited():
    assert optimality_label(diag(status="Time limit reached", hit=True, gap=float("inf"), req=0.01)) == "time_limited"


def test_missing_diagnostics_are_unknown_not_optimal():
    assert optimality_label(None) == "unknown"
    assert optimality_label({}) == "unknown"
    assert optimality_label({"status": "unavailable (KeyError)"}) == "unknown"


def test_report_cells_never_claim_optimality_without_evidence():
    assert solver_cell({"optimality": "optimal", "solver": diag()}) == "proven optimal"
    assert "within 0.40%" in solver_cell({"optimality": "within_gap", "solver": diag(gap=0.004)})
    assert solver_cell({"optimality": "time_limited", "solver": diag(hit=True, gap=0.026, bound=16.6)}).startswith("TIME-LIMITED")
    assert "16.6" in solver_cell({"optimality": "time_limited", "solver": diag(hit=True, gap=0.026, bound=16.6)})
    assert solver_cell({}) == "not recorded"


def test_overview_flags_time_limited_plans_in_words():
    summary = {"plans": {"h5": {"optimality": "within_gap", "solver": diag(gap=0.004)},
                         "chips_bbtc": {"optimality": "time_limited", "solver": diag(hit=True, gap=0.03, bound=18.0)}}}
    txt = solver_overview(summary)
    assert "1 within gap" in txt and "1 time limited" in txt and "chips_bbtc" in txt and "not proven optimal" in txt


def test_solver_summary_counts_and_largest_bound_gap():
    s = solver_summary([("optimal", diag()), ("time_limited", diag(bound=7.5, hit=True)), ("within_gap", diag(bound=1.2)), ("unknown", {})])
    assert s["n"] == 4 and s["optimal"] == 1 and s["time_limited"] == 1 and s["within_gap"] == 1 and s["unknown"] == 1 and s["max_bound_gap_points"] == 7.5


def test_highs_diagnostics_on_a_real_model():
    """A small knapsack solved to optimality reports status Optimal, zero gap and a bound equal to the objective."""
    m = highspy.Highs()
    m.setOptionValue("output_flag", False)
    vals, wts = [10, 13, 7, 8, 12], [4, 6, 3, 5, 5]
    xs = [m.addVariable(lb=0, ub=1, type=highspy.HighsVarType.kInteger) for _ in vals]
    m.addConstr(sum(w * x for w, x in zip(wts, xs, strict=True)) <= 12)
    m.setObjective(sum(v * x for v, x in zip(vals, xs, strict=True)), sense=highspy.ObjSense.kMaximize)
    m.run()
    d = highs_diagnostics(m, 10.0, 0.0)
    assert d["status"] == "Optimal" and d["time_limit_hit"] is False
    assert abs(d["primal_objective"] - d["dual_bound"]) < 1e-6 and abs(d["bound_gap_points"]) < 1e-6
    assert optimality_label(d) == "optimal"
    assert d["time_limit_s"] == 10.0 and d["requested_gap"] == 0.0
