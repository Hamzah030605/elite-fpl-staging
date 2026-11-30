"""Forward-test ledger: provenance, de-duplication, immutability and scoring."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest

from elitefpl import config
from elitefpl.data.myteam import ChipStatus, Pick, SquadState
from elitefpl.forward import ledger
from elitefpl.models.xp import project


@pytest.fixture()
def tmp_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    return tmp_path


@pytest.fixture(scope="module")
def proj(world):
    return project(world, horizon=3)


def _state(world):
    el = world.bootstrap["elements"]
    chosen, per_team = [], {}
    for et, need in ((1, 2), (2, 5), (3, 5), (4, 3)):
        for e in sorted([x for x in el if x["element_type"] == et], key=lambda x: x["now_cost"]):
            if need == 0:
                break
            if per_team.get(e["team"], 0) >= 2:
                continue
            chosen.append(e)
            per_team[e["team"]] = per_team.get(e["team"], 0) + 1
            need -= 1
    picks = [Pick(element=e["id"], element_type=e["element_type"], purchase_price=e["now_cost"], selling_price=e["now_cost"], now_cost=e["now_cost"],
                  position=k + 1, multiplier=1, is_captain=k == 0, is_vice_captain=k == 1) for k, e in enumerate(chosen)]
    return SquadState(entry_id=1, team_name="T", manager_name="M", next_event=7, based_on_event=6, picks=picks, bank=5, bank_replayed=5,
                      squad_value_sell=0, free_transfers=1, free_transfers_derived=True, overall_points=0, overall_rank=1, event_points=0,
                      event_rank=1, chips=[ChipStatus("wildcard", "Wildcard", 1, 2, 19, None, True)], history=[])


def test_provenance_identifies_code_models_and_settings(tmp_ledger):
    p = ledger.provenance()
    for key in ("git_commit", "git_dirty", "model_files", "model_params", "blend_weight_structural", "solver_defaults", "ridge_features"):
        assert key in p
    assert p["blend_weight_structural"] == 0.5
    assert p["solver_defaults"]["hit_cost"] == 4


def test_news_snapshots_are_deduplicated_but_every_change_is_kept(world, tmp_ledger):
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    a = ledger.archive_news_snapshot(world, t0)
    b = ledger.archive_news_snapshot(world, t0 + timedelta(hours=1))
    assert a["written"] and not b["written"]
    world.players.loc[world.players.index[0], "status"] = "d"
    try:
        c = ledger.archive_news_snapshot(world, t0 + timedelta(hours=2))
    finally:
        world.players.loc[world.players.index[0], "status"] = "a"
    assert c["written"]
    assert len(list((tmp_ledger / "ledger" / "news").glob("*.parquet"))) == 2


def test_fixture_vintages_are_kept_when_the_schedule_changes(world, tmp_ledger):
    assert ledger.archive_fixtures(world.fixtures)["written"]
    assert not ledger.archive_fixtures(world.fixtures)["written"]
    moved = world.fixtures.copy()
    moved.loc[moved.index[-1], "event"] = int(moved["event"].max()) + 1
    assert ledger.archive_fixtures(moved, datetime(2026, 2, 1, tzinfo=UTC))["written"]


def test_run_archive_is_complete_checksummed_and_never_overwritten(world, proj, tmp_ledger):
    now = datetime(2026, 3, 1, 12, tzinfo=UTC)
    state = _state(world)
    d1 = ledger.archive_run({"plans": {}}, proj, world, state, now)
    d2 = ledger.archive_run({"plans": {}}, proj, world, state, now)
    assert d1 != d2 and d1.exists() and d2.exists()
    m = json.loads((d1 / "manifest.json").read_text())
    for name in ("forecasts.parquet", "news.parquet", "fixtures.parquet", "squad_state.json", "recommendation.json", "projection_detail.parquet"):
        assert (d1 / name).exists() and name in m["files"]
    assert m["next_event"] == 7 and m["provenance"]["git_dirty"] in (True, False)
    assert m["free_transfers_derived"] is True and m["known_gaps"]
    assert [r["next_event"] for r in ledger.list_runs()] == [7, 7]


def test_score_event_uses_the_forecast_made_before_the_outcome(world, proj, tmp_ledger):
    state = _state(world)
    ids = [p.element for p in state.picks]
    gp = {"lineup": ids[:11], "bench": ids[11:], "captain": ids[0], "vice_captain": ids[1], "xp_lineup": 50.0, "triple_captain": False}
    ledger.archive_run({"plans": {"recommended": {"gw_plans": [gp]}}}, proj, world, state, datetime(2026, 3, 1, tzinfo=UTC))

    class FakeClient:
        def event_live(self, event):
            return {"elements": [{"id": int(i), "stats": {"total_points": 3, "minutes": 90}} for i in world.players["id"]]}

    res = ledger.score_event(7, client=FakeClient())
    assert res["event"] == 7 and res["players"] > 0
    assert res["recommended_team_realised"] == 3 * 11 + 3  # eleven players on 3, captain doubled
    assert (tmp_ledger / "ledger" / "scores" / "event_7.json").exists()
    assert "error" in ledger.score_event(30, client=FakeClient())


# ------------------------------------------------------------------------------------ scheduled snapshot job
def _patch_network(monkeypatch, world, state):
    import elitefpl.data.ingest as ingest
    import elitefpl.data.myteam as myteam

    calls = {"snap": 0, "squad": 0}

    def fake_fetch(client, force=False, with_summaries=True):
        calls["snap"] += 1
        assert with_summaries is False  # the hourly job must stay at two bulk requests
        return world

    def fake_squad(entry_id, client, bootstrap=None, force=False):
        calls["squad"] += 1
        return state

    monkeypatch.setattr(ingest, "fetch_snapshot", fake_fetch)
    monkeypatch.setattr(myteam, "load_squad_state", fake_squad)
    return calls


def test_snapshot_job_is_idempotent_and_records_health(world, tmp_ledger, monkeypatch):
    state = _state(world)
    calls = _patch_network(monkeypatch, world, state)
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    first = ledger.snapshot_job(client=object(), entry_id=1, now=t0)
    second = ledger.snapshot_job(client=object(), entry_id=1, now=t0 + timedelta(hours=1))
    assert first["news"]["written"] and first["fixtures"]["written"] and first["squad_state"]["written"]
    assert not second["news"]["written"] and not second["fixtures"]["written"] and not second["squad_state"]["written"]
    assert calls == {"snap": 2, "squad": 2}
    h = ledger.read_health()
    assert h["consecutive_failures"] == 0 and h["last_success_at"].startswith("2026-01-01T01")
    assert len(list((ledger.ledger_dir() / "squad").glob("2026*.json"))) == 1


def test_snapshot_job_retries_then_logs_failure_without_raising(world, tmp_ledger, monkeypatch):
    import elitefpl.data.ingest as ingest

    attempts = []

    def boom(client, force=False, with_summaries=True):
        attempts.append(1)
        raise ConnectionError("network down")

    monkeypatch.setattr(ingest, "fetch_snapshot", boom)
    waits = []
    res = ledger.snapshot_job(client=object(), entry_id=1, now=datetime(2026, 1, 1, tzinfo=UTC), retries=3, backoff=5.0, sleep=waits.append)
    assert "error" in res and len(attempts) == 3 and waits == [5.0, 10.0]
    h = ledger.read_health()
    assert h["consecutive_failures"] == 1 and "network down" in h["last_error"]
    assert "network down" in (ledger.ledger_dir() / "logs" / "snapshot.log").read_text()
    ledger.snapshot_job(client=object(), entry_id=1, now=datetime(2026, 1, 1, 1, tzinfo=UTC), retries=1, sleep=lambda s: None)
    assert ledger.read_health()["consecutive_failures"] == 2


def test_overlapping_jobs_are_skipped_not_queued(world, tmp_ledger, monkeypatch):
    _patch_network(monkeypatch, world, _state(world))
    with ledger._Lock():
        res = ledger.snapshot_job(client=object(), entry_id=1, now=datetime(2026, 1, 1, tzinfo=UTC))
    assert res == {"skipped": "busy"}


def test_deadline_snapshot_is_immutable_and_never_overwritten(world, tmp_ledger, monkeypatch):
    import os

    state = _state(world)
    _patch_network(monkeypatch, world, state)
    nxt = world.next_event
    deadline = nxt["deadline_time"] if hasattr(nxt["deadline_time"], "to_pydatetime") else __import__("pandas").Timestamp(nxt["deadline_time"])
    deadline = deadline.to_pydatetime()
    t = deadline - timedelta(minutes=30)
    res = ledger.snapshot_job(client=object(), entry_id=1, now=t)
    assert res["deadline_snapshot"]["written"]
    d = ledger.ledger_dir() / "deadline" / f"GW{int(nxt['id'])}" / res["deadline_snapshot"]["dir"]
    assert d.is_dir() and not any(os.access(f, os.W_OK) for f in d.iterdir())
    again = ledger.snapshot_job(client=object(), entry_id=1, now=t + timedelta(minutes=2))
    assert not again["deadline_snapshot"]["written"]  # a snapshot from 2 minutes ago already exists
    assert ledger.verify_ledger()["ok"]
    victim = d / "news.parquet"
    victim.chmod(0o644)
    victim.write_bytes(b"tampered")
    bad = ledger.verify_ledger()
    assert not bad["ok"] and any("MODIFIED" in p for p in bad["problems"])


def test_watch_mode_touches_the_network_only_near_a_deadline(world, tmp_ledger, monkeypatch):
    calls = _patch_network(monkeypatch, world, _state(world))
    import pandas as pd

    deadline = pd.Timestamp(world.next_event["deadline_time"]).to_pydatetime()
    ledger.snapshot_job(client=object(), entry_id=1, now=deadline - timedelta(hours=5))  # learns the deadline
    n0 = calls["snap"]
    far = ledger.snapshot_job(client=object(), entry_id=1, now=deadline - timedelta(hours=4), watch_only=True)
    assert "skipped" in far and calls["snap"] == n0
    near = ledger.snapshot_job(client=object(), entry_id=1, now=deadline - timedelta(minutes=10), watch_only=True)
    assert near["deadline_snapshot"]["written"] and calls["snap"] == n0 + 1
    again = ledger.snapshot_job(client=object(), entry_id=1, now=deadline - timedelta(minutes=5), watch_only=True)
    assert "skipped" in again  # one capture per deadline window is enough


def test_storage_report_flags_low_disk(tmp_ledger, monkeypatch):
    import shutil
    from collections import namedtuple

    Usage = namedtuple("Usage", "total used free")
    monkeypatch.setattr(shutil, "disk_usage", lambda p: Usage(100, 99, 1024))
    rep = ledger.storage_report()
    assert any("disk" in w for w in rep["warnings"])
