"""Stage 6 analysis helpers: de-margining methods and the oracle class construction (loaded from scripts/v6 by path)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str):
    path = next(p for v in ("v6", "v7") if (p := ROOT / "scripts" / v / f"{name}.py").exists())
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_demargin_methods_sum_to_one_and_preserve_order():
    nm = _load("n_market")
    odds = np.array([1.9, 3.6, 4.2])  # a typical 1X2 line with a margin
    q = 1 / odds
    assert q.sum() > 1
    for fn in nm.METHODS.values():
        p = fn(q)
        assert abs(p.sum() - 1) < 1e-6
        assert np.all(np.diff(p[np.argsort(-q)]) <= 1e-12)  # same ranking as the raw prices
    # power and Shin both take less from favourites than from long shots, relative to proportional
    prop, powr, shin = (nm.METHODS[k](q) for k in ("proportional", "power", "shin"))
    assert powr[0] > prop[0] and shin[0] > prop[0]


def test_two_way_market_demargin():
    nm = _load("n_market")
    q = 1 / np.array([1.8, 2.05])
    for fn in nm.METHODS.values():
        assert abs(fn(q).sum() - 1) < 1e-6


def test_oracle_classes():
    so = _load("s_oracle")
    d = pd.DataFrame({"minutes": [0, 30, 90, 180], "n": [1, 1, 1, 2], "goals": [0, 0, 3, 1], "assists": [0, 2, 0, 0], "tgf": [0, 1, 5, 2], "tga": [2, 0, 4, 0]})
    c = so.classes(d.copy())
    assert c["A"].tolist() == [0, 1, 1, 1]
    assert c["M"].tolist() == [0, 1, 2, 2]  # 180 minutes over two fixtures = 90 each
    assert c["Pg"].tolist() == [0, 0, 2, 1] and c["Pa"].tolist() == [0, 1, 0, 0]
    assert c["Tga"].tolist() == [2, 0, 2, 0] and c["Tgf"].tolist() == [0, 1, 3, 2]


def test_archive_monitor_flags_missing_failed_and_stale(tmp_path):
    import datetime as dt

    am = _load("archive_monitor")
    now = dt.datetime(2026, 12, 5, 12, 0, tzinfo=dt.UTC)
    f = lambda m: (now - dt.timedelta(minutes=m)).strftime("%Y%m%dT%H%M%SZ")  # noqa: E731
    rows = ["stamp,kind,status,sha256,changed,last_modified,server_date"]
    rows += [f"{f(m)},fpl_ep,ok,x,1,," for m in (200, 170, 140)]  # last success 140 minutes ago: missing
    rows += [f"{f(m)},odds,ok,y,0,," for m in (60, 30)] + [f"{f(0)},odds,failed,,,,"]
    (tmp_path / "checks.csv").write_text("\n".join(rows) + "\n")
    res = am.evaluate(tmp_path, now)
    text = " | ".join(res["warnings"])
    assert not res["ok"] and "fpl_ep: MISSING" in text and "odds: 1 consecutive failed" in text
    # a healthy archive
    rows = ["stamp,kind,status,sha256,changed,last_modified,server_date"] + [f"{f(m)},{k},ok,z,1,," for m in (40, 10) for k in ("fpl_ep", "odds")]
    (tmp_path / "checks.csv").write_text("\n".join(rows) + "\n")
    assert am.evaluate(tmp_path, now)["ok"]


def test_h2_report_recommends_no_chip_unless_a_chip_is_separated():
    h2 = _load("h2_report")

    def act(lb, ub, sched):
        w = [{"gw": 14, "chip": None, "captain": "Haaland", "hits": 0, "in": ["Hill"], "out": ["Van Hecke"]}]
        return {"best_lower_bound": lb, "upper_bound_of_solved_set": ub, "best": {"schedule": sched, "weeks": w}, "n_solved": 25, "n_refined": 5, "completions_total": 260}

    def case(lb_wc, ub_none):
        return {"next_event": 14, "stamp": "x", "bank": 24, "free_transfers": 1, "chips_available": {"wc": [2, 19]}, "weeks": [14, 15], "wall_seconds": 600, "single": {"base_objective": 347.0},
                "actions": {"none": act(368.0, ub_none, {"wc": 16}), "wc": act(lb_wc, lb_wc + 0.3, {"wc": 14})}}

    tie = h2.render(case(368.5, 368.6))  # the chip is ahead by 0.5 but inside the no-chip upper bound: not separated, no chip
    assert "**Recommendation: No chip" in tie and "NOT separated" in tie
    sep = h2.render(case(369.5, 368.6))  # the chip's lower bound exceeds the no-chip upper bound: separated, chip recommended
    assert "**Recommendation: Wildcard" in sep and "It is separated from no chip" in sep
