"""Counterfactual evaluator: bookkeeping invariants (needs the downloaded historical archive; skipped otherwise)."""

from __future__ import annotations

import pandas as pd
import pytest

from elitefpl import config
from elitefpl.backtest.history import VAASTAV_DIR

needs_archive = pytest.mark.skipif(not (VAASTAV_DIR / "2025-26" / "merged_gw.csv").exists() or
                                   not (config.PROCESSED_DIR / "v2" / "forecasts_v2.parquet").exists(),
                                   reason="historical archive / v2 forecast frame not available")


@needs_archive
def test_branch_value_equals_the_sum_of_the_weekly_plays():
    from elitefpl.evaluation.counterfactual import branch_value, initial_state, play_week

    fc = pd.read_parquet(config.PROCESSED_DIR / "v2" / "forecasts_v2.parquet")
    ps = initial_state("2025-26", fc, "ensemble", 9, secs=20)
    assert len(ps.squad) == 15 and ps.bank >= 0 and ps.ft == 1
    w1, ps2 = play_week("2025-26", fc, ps, "ensemble", secs=20)
    w2, _ = play_week("2025-26", fc, ps2, "ensemble", secs=20)
    bv = branch_value("2025-26", fc, ps, "ensemble", "ensemble", L=2, secs=20)
    assert bv["weeks"] == 2
    assert bv["net_points"] == pytest.approx(w1.net_points + w2.net_points, abs=1e-6)  # same state, same solves
    assert ps2.k == ps.k + 1 and len(ps2.squad) == 15
    assert ps2.ft == min(max(ps.ft - w1.transfers, 0) + 1, 5)  # free-transfer accounting between weeks


@needs_archive
def test_a_no_transfer_week_banks_a_free_transfer_and_changes_nothing():
    from elitefpl.evaluation.counterfactual import initial_state, play_week

    fc = pd.read_parquet(config.PROCESSED_DIR / "v2" / "forecasts_v2.parquet")
    ps = initial_state("2025-26", fc, "ensemble", 9, secs=20)
    w, nxt = play_week("2025-26", fc, ps, "ensemble", secs=20, no_transfers=True)
    assert w.transfers == 0 and w.hits == 0 and nxt.ft == 2 and sorted(nxt.squad) == sorted(ps.squad)
