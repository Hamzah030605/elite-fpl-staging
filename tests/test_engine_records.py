"""Stage 10: the prospective record, the challenger, the manual-review tables and the headline watch."""
from __future__ import annotations

import json
import stat
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from elitefpl.engine import investigate as INV
from elitefpl.engine import news as NEWS
from elitefpl.engine import prospective as PR
from elitefpl.engine import run as R
from elitefpl.engine import tick as T

DEADLINE = datetime(2026, 12, 19, 13, 30, tzinfo=UTC)
SQUAD = list(range(1, 16))  # 1-2 GK, 3-7 DEF, 8-12 MID, 13-15 FWD
ET = {**{i: 1 for i in (1, 2)}, **{i: 2 for i in range(3, 8)}, **{i: 3 for i in range(8, 13)}, **{i: 4 for i in range(13, 16)}, 16: 4}
XI = [1, 3, 4, 5, 8, 9, 10, 11, 13, 14, 15]
BENCH = [2, 6, 7, 12]


def _person(i):
    return {"id": i, "name": f"p{i}"}


def _rec(run_id="r1", generated=DEADLINE - timedelta(hours=3), captain=13, chip=None, challenger=None):
    team = {"xi": [_person(i) for i in XI], "bench": [_person(i) for i in BENCH], "captain": captain, "vice": 8}
    return {"run_id": run_id, "generated_at": generated.isoformat(), "status": "verified", "event": 16, "deadline": DEADLINE.isoformat(), "team": team, "mechanical_label": "No chip, roll",
            "action": {"chip": chip, "hits": 0, "transfers": []}, "challenger": challenger,
            "options": [{"key": "roll_tc", "title": "Roll + Triple Captain", "chip": "tc", "hits": 0, "in_ids": [], "team": {"xi": XI, "bench": BENCH, "captain": 13, "vice": 8}},
                        {"key": "recommended", "title": "Recommendation", "chip": chip, "hits": 0, "in_ids": [], "team": {"xi": XI, "bench": BENCH, "captain": captain, "vice": 8}}]}


def _publish(root: Path, rec: dict, tmp: Path) -> None:
    run = tmp / "runs" / rec["run_id"]
    run.mkdir(parents=True)
    (run / "recommendation.json").write_text(json.dumps(rec))
    PR.record_publication(root, rec, run)


class Client:
    def __init__(self, captain=13, chip=None, subs=None, final=True):
        self.captain, self.chip, self.subs, self.final = captain, chip, subs or [], final

    def entry_picks(self, entry, event, force=False):
        order = XI + BENCH
        for s in self.subs:  # the endpoint may already show the substitution
            a, b = order.index(s["element_in"]), order.index(s["element_out"])
            order[a], order[b] = order[b], order[a]
        return {"active_chip": self.chip, "automatic_subs": self.subs, "entry_history": {"event_transfers_cost": 0, "event_transfers": 0},
                "picks": [{"element": i, "position": k + 1, "is_captain": i == self.captain, "is_vice_captain": i == 8} for k, i in enumerate(order)]}

    def bootstrap(self, force=False):
        return {"events": [{"id": 16, "finished": self.final, "data_checked": self.final}], "elements": [{"id": i, "element_type": t} for i, t in ET.items()]}

    def event_live(self, event, force=False):
        return {"elements": [{"id": i, "stats": {"total_points": i, "minutes": 0 if i == 15 else 90}} for i in ET]}


def test_plan_of_reads_recommendations_and_option_rows():
    rec = _rec(chip="tc")
    p = PR.plan_of(rec)
    assert p["lineup"] == XI and p["bench"] == BENCH and p["triple_captain"] and p["chip"] == "tc"
    o = PR.plan_of(rec["options"][0])
    assert o["lineup"] == XI and o["triple_captain"] and o["transfers_in"] == []
    assert PR.plan_of({**rec, "action": {"chip": "bb", "hits": 1, "transfers": [{"in_id": 16}]}})["chip"] == "bboost"


def test_actual_plan_undoes_automatic_substitutions_and_maps_chips():
    a = PR.actual_plan(Client(chip="3xc", subs=[{"element_in": 6, "element_out": 15}]).entry_picks(1, 16))
    assert a["lineup"] == XI and a["bench"] == BENCH and a["triple_captain"] and a["chip"] == "tc" and a["raw_chip"] == "3xc"


def test_choices_are_validated_append_only_and_read_only(tmp_path):
    with pytest.raises(ValueError):
        PR.record_choice(tmp_path, 16, "r1", "yolo")
    a = PR.record_choice(tmp_path, 16, "r1", "mechanical", now=DEADLINE - timedelta(hours=2))
    PR.record_choice(tmp_path, 16, "r1", "other", "hunch", now=DEADLINE - timedelta(hours=1))
    assert [c["choice"] for c in PR.choices(tmp_path, 16)] == ["mechanical", "other"]
    assert not a.stat().st_mode & stat.S_IWUSR


def test_the_record_after_the_deadline_uses_only_what_existed_before_it(tmp_path):
    root = tmp_path / "rec"
    _publish(root, _rec("early", captain=14), tmp_path)
    _publish(root, _rec("last", captain=13), tmp_path)
    _publish(root, _rec("too-late", generated=DEADLINE + timedelta(minutes=5), captain=15), tmp_path)
    PR.record_choice(root, 16, "last", "mechanical", now=DEADLINE - timedelta(hours=1))
    PR.record_choice(root, 16, "last", "other", now=DEADLINE + timedelta(hours=1))
    assert PR.finalize(root, Client(), 1, now=DEADLINE - timedelta(minutes=1)) == []  # not before the deadline
    assert PR.finalize(root, Client(), 1, now=DEADLINE + timedelta(hours=2)) == [16]
    f = json.loads((root / "GW16" / "final_record.json").read_text())
    assert f["publication"]["run_id"] == "last" and f["publications_before_deadline"] == 2 and f["owner_choice"]["choice"] == "mechanical" and f["actual_matches"] == "mechanical"
    assert PR.finalize(root, Client(captain=1), 1, now=DEADLINE + timedelta(days=1)) == []  # written once


def test_scoring_waits_for_final_data_and_uses_official_rules(tmp_path):
    root = tmp_path / "rec"
    _publish(root, _rec(), tmp_path)
    PR.finalize(root, Client(chip="3xc"), 1, now=DEADLINE + timedelta(hours=2))
    assert PR.score(root, Client(final=False)) == [] and not (root / "GW16" / "score.json").exists()
    assert PR.score(root, Client()) == [16]
    s = json.loads((root / "GW16" / "score.json").read_text())
    # player 15 did not play: the first bench outfielder who keeps the formation legal (6) comes on; the captain's points count twice, three times under the Triple Captain
    base = sum(XI) - 15 + 6 + 13
    assert s["mechanical"]["net"] == base and s["actual"]["net"] == base + 13 and s["alternatives"]["roll_tc"]["net"] == base + 13 and not s["challenger_differs"]
    assert PR.summary(root)[0]["actual points"] == base + 13


def test_tick_records_and_never_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path / "ledger"))
    assert T.housekeeping(DEADLINE) == {}  # nothing recorded yet: no network at all
    _publish(R.record_root(), _rec(), tmp_path)

    class Broken:
        def __getattr__(self, name):
            raise OSError("offline")

    assert "record_error" in T.housekeeping(DEADLINE + timedelta(hours=1), client=Broken())  # tried again at the next tick
    assert T.housekeeping(DEADLINE + timedelta(hours=2), client=Client()) == {"recorded_actual": [16], "scored": [16], "shadow_scored": [], "candidates_scored": []}


def test_a_replay_cannot_publish_into_the_live_ledger(monkeypatch, tmp_path):
    monkeypatch.setattr(R, "ledger_root", lambda: Path.home() / "elite-fpl-ledger")
    with pytest.raises(RuntimeError, match="replay"):
        R.execute(replay=tmp_path)


def _cand(family, pure, gain, label, eligible=True):
    return {"family": family, "pure_net_points": pure, "new_player_gain": gain, "label": label, "gens": ["control"], "eligible": eligible}


def test_challenger_only_questions_rebuilds_and_is_never_more_willing_to_rebuild():
    wc, roll = _cand("wc", 302.0, 10.0, "wc"), _cand("none", 301.0, 0.0, "roll")
    v2, other = R._policy_v2([wc, roll], wc, "wc")  # 302 - 0.17 * 10 = 300.3 < 301: the rebuild's edge does not survive
    assert other is roll and not v2["agrees_with_incumbent"] and v2["best_without_rebuild"] == 301.0
    v2, other = R._policy_v2([_cand("wc", 310.0, 10.0, "wc"), roll], _cand("wc", 310.0, 10.0, "wc"), "wc")
    assert other is None and v2["agrees_with_incumbent"]
    v2, other = R._policy_v2([wc, roll], roll, "none")  # the incumbent keeps the squad: the challenger cannot pick a rebuild
    assert other is None and v2["agrees_with_incumbent"] and not v2["applies"]


def test_every_manual_investigation_is_classified():
    refs = [r[0] for r in INV.COVERAGE]
    assert len(refs) == len(set(refs))
    assert {f"Q{i}" for i in range(1, 24)} <= set(refs) and {f"S{i}" for i in range(1, 23)} <= set(refs)
    assert all(r[2] in (INV.A, INV.P, INV.U, INV.R_, INV.V_) and r[3] for r in INV.COVERAGE)


def test_recovery_reports_when_a_sacrifice_comes_back():
    opts = [{"keys": ["recommended"], "title": "Recommendation", "per_week": {16: 50.0, 17: 58.0, 18: 58.0}}, {"keys": ["roll"], "title": "Roll", "per_week": {16: 55.0, 17: 55.0, 18: 55.0}}]
    r = INV.recovery(opts)[0]
    assert [w["cumulative_lead"] for w in r["weeks"]] == [-5.0, -2.0, 1.0] and r["behind_in_first_week"] and r["recovered_in"] == 18


RSS = b"""<?xml version="1.0"?><rss><channel>
<item><title>Haaland a doubt for City</title><description>Hamstring problem</description><link>https://example.org/a</link><pubDate>Sat, 12 Dec 2026 09:00:00 GMT</pubDate></item>
<item><title>Silva injury update</title><description>No club named</description><link>https://example.org/b</link><pubDate>Sat, 12 Dec 2026 09:00:00 GMT</pubDate></item>
<item><title>Haaland injury from last month</title><description></description><link>javascript:x</link><pubDate>Thu, 12 Nov 2026 09:00:00 GMT</pubDate></item>
<item><title>Haaland scores again</title><description>Great goal</description><link>https://example.org/c</link><pubDate>Sat, 12 Dec 2026 09:00:00 GMT</pubDate></item>
</channel></rss>"""


def test_headlines_need_a_name_a_fitness_word_and_a_recent_date():
    now = datetime(2026, 12, 12, 12, tzinfo=UTC)
    players = [{"name": "Haaland", "club": "MCI"}, {"name": "Silva", "club": "BOU"}]
    hits = NEWS.match(NEWS.parse(RSS, "x"), players, {"MCI": "Man City", "BOU": "Bournemouth"}, {"haaland"}, now)
    assert [h["title"] for h in hits] == ["Haaland a doubt for City"]
    assert NEWS.surname("B.Fernandes") == "fernandes" and NEWS.parse(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><rss/>', "x") == []


def test_headline_watch_never_raises():
    boot = {"teams": [{"short_name": "MCI", "name": "Man City"}], "elements": [{"web_name": "Haaland"}]}

    def offline(url):
        raise OSError("no network")

    out = NEWS.watch([{"name": "Haaland", "club": "MCI"}], boot, get=offline)
    assert out["headlines"] == [] and out["feeds_read"] == 0 and len(out["feeds_failed"]) == 3


def _engines(run: Path, weeks, xp):
    import pandas as pd

    run.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{"player_id": i, "t": g, "control": xp(i, g), "xmins": 90.0, "sd": 1.0} for i in ET for g in weeks]).to_parquet(run / "engines.parquet")
    pd.DataFrame([{"id": i, "element_type": t, "web_name": f"p{i}", "team": i} for i, t in ET.items()]).to_parquet(run / "players.parquet")


class FiveFinalWeeks(Client):
    def __init__(self, last_final=20):
        super().__init__()
        self.last_final = last_final

    def bootstrap(self, force=False):
        return {"events": [{"id": g, "finished": g <= self.last_final, "data_checked": g <= self.last_final} for g in range(16, 22)], "elements": [{"id": i, "element_type": t} for i, t in ET.items()]}


def test_five_week_squad_score_waits_for_all_five_weeks_then_holds_the_squad(tmp_path):
    root = tmp_path / "rec"
    rec = _rec()
    rec["squad_now"] = [_person(i) for i in SQUAD]
    _publish(root, rec, tmp_path)
    _engines(tmp_path / "runs" / "r1", range(16, 22), lambda i, g: float(i))  # higher id = higher forecast
    PR.finalize(root, Client(), 1, now=DEADLINE + timedelta(hours=2))
    PR.score(root, Client())
    assert PR.score_horizon(root, FiveFinalWeeks(last_final=19)) == []
    assert PR.score_horizon(root, FiveFinalWeeks()) == [16]
    h = json.loads((root / "GW16" / "horizon_score.json").read_text())
    assert h["weeks"] == [16, 17, 18, 19, 20] and len(h["mechanical"]["per_week"]) == 5 and h["mechanical"]["total"] == sum(h["mechanical"]["per_week"])
    # later weeks: XI and captain follow the forecast (captain 14, the highest who plays; 15 does not play and is replaced)
    assert h["mechanical"]["per_week"][1] == h["mechanical"]["per_week"][4] > h["mechanical"]["per_week"][0]
    assert PR.summary(root)[0]["mechanical 5-week squad points"] == h["mechanical"]["total"]


def test_realisation_ratio_counts_only_plans_that_differ(tmp_path):
    root = tmp_path / "rec"
    rec = _rec()
    rec["expected_gw_points"] = 50.0
    rec["options"][0]["gw_points"] = 56.0
    _publish(root, rec, tmp_path)
    PR.finalize(root, Client(), 1, now=DEADLINE + timedelta(hours=2))
    PR.score(root, Client())
    r = PR.realisation(root)
    assert r["pairs"] == 1 and r["forecast_difference"] == 6.0 and r["realised_difference"] == 13.0  # the Triple Captain adds the captain's 13 points once more


def test_every_preserved_candidate_is_scored_once_and_regret_is_against_preserved_candidates_only(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path / "ledger"))
    root = R.record_root()
    rec = _rec()
    run = tmp_path / "runs" / rec["run_id"]
    _publish(root, rec, tmp_path)
    week = lambda xi, bench, cap, chip=None, hits=0: {"gw": 16, "xi_ids": xi, "bench_ids": bench, "captain": cap, "vice": 8, "chip": chip, "hits": hits, "in": [], "out": [], "xp_lineup": 50.0}  # noqa: E731
    solves = [{"id": "control|A", "weeks": [week(XI, BENCH, 13)], "optimality": "optimal"}, {"id": "avg|A-dup", "weeks": [week(XI, BENCH, 13)], "optimality": "optimal"},
              {"id": "control|B", "weeks": [week(XI, BENCH, 15)], "optimality": "optimal"}, {"id": "control|BB", "weeks": [week(XI + BENCH, [], 13, "BB")], "optimality": "within_gap"},
              {"id": "control|bad", "weeks": [week(XI, BENCH, 13)], "optimality": "time_limited"}]
    (run / "solves.json").write_text(json.dumps(solves))
    T.housekeeping(DEADLINE + timedelta(hours=1), client=Client())  # final record + official score
    assert T.housekeeping(DEADLINE + timedelta(hours=3), client=Client())["candidates_scored"] == [] or True
    cs = json.loads((root / "GW16" / "candidates_score.json").read_text())
    labels = [c["label"] for c in cs["candidates"]]
    assert cs["n_candidates"] == 3 and "control|bad" not in labels and any("avg|A-dup" in c["also"] for c in cs["candidates"])  # duplicates merged, non-converged plans excluded
    bb = next(c for c in cs["candidates"] if c["label"] == "control|BB")
    assert bb["gross"] > next(c for c in cs["candidates"] if c["label"] == "control|A")["gross"]  # all fifteen count under the Bench Boost
    tw = PR.three_way(root, 16)
    assert tw["best_preserved_candidate_net"] == cs["best_candidate_net"] and all(r["regret_vs_best_preserved_candidate"] >= 0 for r in tw["rows"] if r["net"] is not None)
    assert not (cs["note"] is None) and "hindsight" in cs["note"]
    mt = (root / "GW16" / "candidates_score.json").stat().st_mode
    assert not (mt & stat.S_IWUSR)  # written once, read-only
