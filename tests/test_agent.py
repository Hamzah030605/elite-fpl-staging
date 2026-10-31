"""Season-agent mechanics: chip windows, staggered last-chance weeks, Bench Boost / Triple Captain scoring."""

from __future__ import annotations

from elitefpl.backtest.agent import _chip_open
from elitefpl.backtest.policy import realised_points

ET = {1: 1, 2: 2, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3, 9: 3, 10: 4, 11: 4, 12: 1, 13: 2, 14: 3, 15: 4}
XI, BENCH = list(range(1, 12)), [12, 13, 14, 15]


def test_chip_windows_and_staggered_last_chance():
    used = {c: [] for c in ("wc", "fh", "bb", "tc")}
    assert _chip_open("wc", 1, used) == (False, 0)  # wildcard opens in GW2
    assert _chip_open("tc", 5, used) == (True, 17)  # first-half TC forced from GW17
    assert _chip_open("bb", 5, used) == (True, 18)
    assert _chip_open("fh", 5, used) == (True, 19)
    assert _chip_open("wc", 5, used) == (True, 16)
    used["tc"].append(7)
    assert _chip_open("tc", 12, used)[0] is False  # one per half-season
    assert _chip_open("tc", 25, used) == (True, 36)  # second set available again


def test_bench_boost_counts_all_fifteen_and_triple_captain():
    pts = {p: 2 for p in ET}
    mins = {p: 90 for p in ET}
    pts[10] = 10
    assert realised_points(XI, BENCH, 10, 6, ET, pts, mins, bench_boost=True) == 14 * 2 + 10 + 10
    assert realised_points(XI, BENCH, 10, 6, ET, pts, mins, captain_multiplier=3) == 10 * 2 + 10 + 20
    # captain blanks -> vice-captain receives the triple
    mins[10], pts[10] = 0, 0
    total = realised_points(XI, BENCH, 10, 6, ET, pts, mins, captain_multiplier=3)
    assert total == 10 * 2 + 2 + 2 * 2  # ten starters, auto-sub on, vice tripled
