import pandas as pd
import pytest

from elitefpl.data.asof import AsOfSnapshots, FutureInformationError, assert_visible, visible


def _store(tmp_path, snap_time="2026-12-04T12:00:00+00:00", news_added="2026-12-04T11:00:00Z", file_time=None):
    df = pd.DataFrame({"id": [1, 2], "news_added": [news_added, None], "snapshot_time": [file_time or snap_time] * 2, "ep_next": [3.0, 1.0]})
    (tmp_path / "s").mkdir()
    df.to_parquet(tmp_path / "s" / "GW14_24h.parquet")
    pd.DataFrame([{"season": "2026-27", "event": 14, "offset_h": 24, "snapshot_time": snap_time, "deadline": "2026-12-05T11:00:00+00:00", "hours_before_deadline": 23.0, "file": "s/GW14_24h.parquet"}]).to_csv(tmp_path / "index.csv", index=False)
    return AsOfSnapshots(tmp_path)


def test_returns_snapshot_collected_before_the_decision_time(tmp_path):
    df = _store(tmp_path, snap_time="2026-12-04T10:00:00+00:00", news_added="2026-12-04T09:00:00Z").get("2026-27", 14, 24)
    assert len(df) == 2 and df.attrs["decision_time"] == "2026-12-04 11:00:00+00:00"  # deadline minus 24 h


def test_future_snapshot_is_refused(tmp_path):
    s = _store(tmp_path)  # collected 12:00, decision time 2026-12-04 11:00 -> future information
    with pytest.raises(FutureInformationError):
        s.get("2026-27", 14, 24)


def test_ok_snapshot_and_news_from_the_future_and_gaps(tmp_path):
    ok = _store(tmp_path, snap_time="2026-12-04T10:00:00+00:00", news_added="2026-12-04T09:00:00Z")
    assert len(ok.get("2026-27", 14, 24)) == 2
    assert ok.get("2026-27", 14, 12) is None  # a missing snapshot is a reported gap, never filled
    bad = tmp_path / "b"
    bad.mkdir()
    s2 = _store(bad, snap_time="2026-12-04T10:00:00+00:00", news_added="2026-12-04T10:30:00Z")  # an item stamped after its own collection time
    with pytest.raises(FutureInformationError):
        s2.get("2026-27", 14, 24)


def test_visible_and_assert_visible():
    d = pd.DataFrame({"t": ["2026-12-01T00:00:00Z", "2026-12-03T00:00:00Z"], "v": [1, 2]})
    assert list(visible(d, "t", "2026-12-02T00:00:00Z")["v"]) == [1]
    with pytest.raises(FutureInformationError):
        assert_visible(d, "t", "2026-12-02T00:00:00Z")
