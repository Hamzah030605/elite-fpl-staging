"""How much availability news arrives late? For a gameweek with an archived deadline snapshot, the share of players flagged at the deadline that were already flagged h hours earlier
(from the hourly news ledger). Flagged = status other than 'a' or a chance of playing below 100. Relevance filter: current ownership.

    .venv/bin/python scripts/v5/g_news_timing.py 2026-12-01T18:30:00Z 20261201T181005Z        # GW13: deadline time, snapshot stamp nearest before it
    .venv/bin/python scripts/v5/g_news_timing.py <deadline> <deadline snapshot stamp>          # GW14 after 2026-12-05 11:00 UTC
"""
import glob
import json
import os
import sys
from pathlib import Path

import pandas as pd

from elitefpl import config

L = Path.home() / "elite-fpl-ledger" / "news"


def main(deadline: str, dl_stamp: str) -> None:
    stamps = sorted(os.path.basename(f)[:16] for f in glob.glob(str(L / "2*.parquet")))
    own = pd.DataFrame(json.loads((config.CACHE_DIR / "bootstrap-static.json").read_text())["data"]["elements"]).set_index("id")["selected_by_percent"].astype(float)

    def snap(s):
        return pd.read_parquet(L / f"{s}.parquet").set_index("id")

    def flag(d):
        return (d["status"] != "a") | (d["chance_of_playing_next_round"].fillna(100) < 100)

    dl = snap(dl_stamp)
    fl_dl = flag(dl)
    out = {"deadline": deadline, "deadline_snapshot": dl_stamp, "rows": []}
    t_dl = pd.Timestamp(deadline)
    for thr in (0.0, 3.0, 10.0):
        rel = own.reindex(dl.index) >= thr
        for st in stamps:
            t = pd.Timestamp(f"{st[:4]}-{st[4:6]}-{st[6:8]}T{st[9:11]}:{st[11:13]}:{st[13:15]}Z")
            hrs = (t_dl - t).total_seconds() / 3600
            if not (3 <= hrs <= 80) or abs(hrs - round(hrs / 6) * 6) > 0.6:
                continue
            e = snap(st).reindex(dl.index)
            e["status"] = e["status"].fillna("a")
            fl_e = flag(e)
            n, known = int((fl_dl & rel).sum()), int((fl_dl & rel & fl_e).sum())
            out["rows"].append({"ownership_at_least_pct": thr, "hours_before_deadline": round(hrs, 1), "flagged_at_deadline": n, "already_flagged": known, "share_already_flagged": known / max(n, 1),
                                "newly_flagged_since": int((~fl_e & fl_dl & rel).sum()), "cleared_since": int((fl_e & ~fl_dl & rel).sum())})
    dest = Path(config.PROJECT_ROOT, "docs", "v5", "stage5", f"g_news_timing_{dl_stamp}.json")
    dest.write_text(json.dumps(out, indent=2))
    for r in out["rows"]:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
