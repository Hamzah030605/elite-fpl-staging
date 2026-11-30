"""Shadow testing: frozen information, deviation detection, mechanical scoring and the cumulative comparison."""

from __future__ import annotations

import json
import os
import time

from elitefpl import config
from elitefpl.forward import ledger, shadow


def _write_cache(path, name, data, fetched_at=1.0):
    (path / f"{name}.json").write_text(json.dumps({"url": name, "fetched_at": fetched_at, "data": data}))


def test_seeded_cache_is_fresh_but_content_identical_and_deviations_are_detected(tmp_path):
    frozen = tmp_path / "frozen"
    frozen.mkdir()
    _write_cache(frozen, "bootstrap-static", {"elements": [1, 2]}, fetched_at=1.0)
    _write_cache(frozen, "fixtures", [3, 4], fetched_at=1.0)
    manifest = shadow._cache_manifest(frozen)
    repo_data = tmp_path / "repo" / "data"
    (repo_data / "processed" / "models").mkdir(parents=True)
    (repo_data / "processed" / "models" / "ridge_form.pkl").write_bytes(b"model")
    work = tmp_path / "work"
    shadow.seed_work_dir(work, frozen, repo_data)
    assert (work / "processed" / "models" / "ridge_form.pkl").read_bytes() == b"model"
    seeded = json.loads((work / "cache" / "fixtures.json").read_text())
    assert time.time() - seeded["fetched_at"] < 60  # TTL will not trigger a re-fetch
    assert shadow.cache_deviation(manifest, work / "cache") == {"changed": [], "added": [], "added_hashes": {}}
    _write_cache(work / "cache", "fixtures", [3, 5])  # the run re-fetched changed data
    _write_cache(work / "cache", "entry_9", {"x": 1})  # and an extra page
    dev = shadow.cache_deviation(manifest, work / "cache")
    assert dev["changed"] == ["fixtures.json"] and dev["added"] == ["entry_9.json"]


def test_extra_pages_with_equal_content_on_both_sides_still_count_as_identical_information():
    same = {"changed": [], "added": ["entry_9.json"], "added_hashes": {"entry_9.json": "h"}}
    assert shadow._added_pages_agree({"sides": {"production": {"information_deviation": same}, "staging": {"information_deviation": same}}})
    diff = {**same, "added_hashes": {"entry_9.json": "other"}}
    assert not shadow._added_pages_agree({"sides": {"production": {"information_deviation": same}, "staging": {"information_deviation": diff}}})


def _gp(lineup, bench, captain, vice, hits=0, chip=None, tc=False):
    return {"gw": 13, "chip": chip, "lineup": lineup, "bench": bench, "captain": captain, "vice_captain": vice, "triple_captain": tc, "hits": hits,
            "transfers_in": [], "transfers_out": [], "xp_lineup": 50.0, "captain_name": f"P{captain}"}


def test_scoring_applies_autosubs_captain_fallback_and_hits():
    # 1 GK, 4 DEF, 4 MID, 2 FWD in the XI; bench GK, DEF, MID, FWD. The captain (id 11, FWD) does not play: vice (id 10) gets the armband.
    et = {1: 1, 2: 2, 3: 2, 4: 2, 5: 2, 6: 3, 7: 3, 8: 3, 9: 3, 10: 4, 11: 4, 12: 1, 13: 2, 14: 3, 15: 4}
    live = {i: {"total_points": 2, "minutes": 90} for i in et}
    live[11] = {"total_points": 0, "minutes": 0}
    live[10] = {"total_points": 8, "minutes": 90}
    live[13] = {"total_points": 5, "minutes": 90}
    gp = _gp([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11], [12, 13, 14, 15], captain=11, vice=10, hits=2)
    sc = shadow._score_plan(gp, live, et)
    # XI points: 1..9 -> 2 each = 18, id 10 -> 8, id 11 -> 0 replaced by the first legal bench player who played.
    # Bench order: 12 (GK, cannot replace an outfielder), 13 (DEF, replaces FWD 11: 4 DEF -> 5 DEF is legal, FWD 2 -> 1 is legal) -> +5.
    assert sc["gross"] == 18 + 8 + 5 + 8  # vice captain's extra 8 (armband doubles his points)
    assert sc["net"] == sc["gross"] - 8 and sc["hits"] == 2


def test_cumulative_comparison_aggregates_scored_gameweeks(tmp_path, monkeypatch):
    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path))
    sc = shadow.shadow_root() / "scores"
    sc.mkdir()
    for ev, (a, b) in {13: (50.0, 55.0), 14: (60.0, 58.0)}.items():
        rec = {"stamp": "x", "identical_information": True, "sides": {
            "production": {"recommended": {"net": a, "captain_points": 6}}, "staging": {"recommended": {"net": b, "captain_points": 9}}}}
        (sc / f"GW{ev}.json").write_text(json.dumps({"event": ev, "final": True, "records": [rec]}))
    (sc / "GW15.json").write_text(json.dumps({"event": 15, "final": False, "records": [rec]}))  # provisional: must be ignored
    res = shadow.cumulative()
    assert res["gameweeks"] == 2 and res["staging_minus_production_total"] == 3.0
    assert res["gameweeks_staging_better"] == 1 and res["gameweeks_production_better"] == 1


def test_shadow_records_become_immutable(tmp_path):
    d = tmp_path / "rec"
    (d / "production").mkdir(parents=True)
    (d / "production" / "decision.json").write_text("{}")
    ledger._make_immutable(d)
    assert not os.access(d / "production" / "decision.json", os.W_OK) and not os.access(d / "production", os.W_OK)
    for p in (d / "production", d):  # restore so pytest can clean up
        p.chmod(0o755)
    (d / "production" / "decision.json").chmod(0o644)
    assert config  # silence unused import in minimal environments


def test_repo_provenance_hashes_every_uncommitted_file_including_the_first(tmp_path):
    import subprocess

    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    for n in ("a.py", "b.py"):
        (tmp_path / n).write_text("x")
    git("add", ".")
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
    for n in ("a.py", "b.py"):
        (tmp_path / n).write_text("changed " + n)
    (tmp_path / "new.py").write_text("n")
    prov = shadow._repo_provenance(tmp_path)
    assert set(prov["uncommitted_sha256"]) == {"a.py", "b.py", "new.py"}


def test_predeadline_job_is_due_only_inside_its_window_and_only_once(tmp_path, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from elitefpl.forward import predeadline

    monkeypatch.setenv("ELITEFPL_LEDGER_DIR", str(tmp_path))
    now = datetime.now(UTC)
    ledger._write_health({"next_event": 13, "next_deadline": (now + timedelta(hours=5)).isoformat()})
    assert predeadline.due(now)["due"]
    assert not predeadline.due(now - timedelta(hours=20))["due"]  # too early
    assert not predeadline.due(now + timedelta(hours=4))["due"]  # too close to the deadline (1 h left)
    rec = shadow.shadow_root() / "GW13" / "20261201T130000Z"
    rec.mkdir(parents=True)
    (rec / "record.json").write_text("{}")  # a record written just now
    assert not predeadline.due(now)["due"]  # already done in this window
