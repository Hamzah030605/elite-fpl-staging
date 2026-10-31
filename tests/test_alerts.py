"""Set-piece duty change alerts."""

from __future__ import annotations

import numpy as np
import pandas as pd

from elitefpl.alerts import set_piece_changes


def _frame(pens):
    return pd.DataFrame({
        "web_name": ["Taker", "Backup", "Other", "Rival"], "element_type": [3, 4, 2, 4],
        "penalties_order": pens, "direct_freekicks_order": [np.nan] * 4,
        "corners_and_indirect_freekicks_order": [np.nan] * 4,
    }, index=[1, 2, 3, 4])


def test_promotion_to_first_choice_penalty_taker_is_flagged_with_value():
    prev = _frame([2, 1, np.nan, 2])
    cur = _frame([1, 2, np.nan, 2])
    out = set_piece_changes(prev, cur, squad={1}, ids=prev.index)
    assert any(a.startswith("SQUAD SET-PIECE: Taker penalties #2 -> #1") and "+0.5 xP/GW" in a for a in out)
    # non-squad player losing #1 duty is also reported (affects transfer targets)
    assert any("Backup penalties #1 -> #2" in a and "-0.4" in a for a in out)


def test_irrelevant_changes_are_ignored():
    prev = _frame([1, 2, 3, 4])
    cur = _frame([1, 2, 4, 3])  # changes among non-squad, non-first-choice players
    assert set_piece_changes(prev, cur, squad={1}, ids=prev.index) == []
