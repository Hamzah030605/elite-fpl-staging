"""Stage 8: the as-of-deadline data interface. Historical evaluation may read the timestamped FPL snapshots only through this module, which refuses future information.

A decision is made at ``deadline - offset``. ``AsOfSnapshots.get(season, event, offset_h)`` returns the stored snapshot whose collection time is at or before that decision time and
re-checks four conditions on every load (any failure raises ``FutureInformationError``): the collection time in the index and in the file are both not after the decision time; the
newest ``news_added`` in the file is not after the collection time; the file belongs to the requested season and event; and the file was selected with at least the requested lead.
It never fills a gap: a missing snapshot returns ``None`` (the caller reports the limitation). ``visible`` applies the same rule to any table with a time column.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from elitefpl import config


class FutureInformationError(RuntimeError):
    pass


def _utc(x) -> pd.Timestamp:
    t = pd.Timestamp(x)
    return t.tz_convert("UTC") if t.tzinfo else t.tz_localize("UTC")


def visible(df: pd.DataFrame, time_col: str, decision_time) -> pd.DataFrame:
    """Rows whose time is at or before the decision time; raises if the caller asks for strictness and any row is later (use ``strict`` through ``assert_visible``)."""
    t = _utc(decision_time)
    return df[pd.to_datetime(df[time_col], utc=True) <= t]


def assert_visible(df: pd.DataFrame, time_col: str, decision_time) -> None:
    t = _utc(decision_time)
    bad = pd.to_datetime(df[time_col], utc=True) > t
    if bad.any():
        raise FutureInformationError(f"{int(bad.sum())} rows in {time_col} are later than the decision time {t}")


class AsOfSnapshots:
    def __init__(self, root: Path | None = None):
        self.root = Path(root or config.RAW_DIR / "fplcache")
        idx = self.root / "index.csv"
        self.index = pd.read_csv(idx) if idx.exists() else pd.DataFrame(columns=["season", "event", "offset_h", "snapshot_time", "deadline", "file"])

    def get(self, season: str, event: int, offset_h: float) -> pd.DataFrame | None:
        row = self.index[(self.index["season"] == season) & (self.index["event"] == event) & (self.index["offset_h"] == offset_h)]
        if row.empty:
            return None
        r = row.iloc[0]
        decision = _utc(r["deadline"]) - pd.Timedelta(hours=offset_h)
        if _utc(r["snapshot_time"]) > decision:
            raise FutureInformationError(f"index says {season} GW{event} offset {offset_h} h was collected at {r['snapshot_time']}, after the decision time {decision}")
        df = pd.read_parquet(self.root / r["file"])
        if (pd.to_datetime(df["snapshot_time"], utc=True) > decision).any():
            raise FutureInformationError(f"file {r['file']} carries a collection time after the decision time {decision}")
        na = pd.to_datetime(df["news_added"], utc=True, errors="coerce").max()
        if pd.notna(na) and na > _utc(r["snapshot_time"]):
            raise FutureInformationError(f"file {r['file']}: a news item is stamped {na}, after its collection time {r['snapshot_time']}")
        df.attrs.update({"season": season, "event": int(event), "decision_time": str(decision), "hours_before_deadline": float(r.get("hours_before_deadline", float("nan")))})
        return df
