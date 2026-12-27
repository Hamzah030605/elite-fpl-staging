"""Forecast step, run as its own process so ELITEFPL_DATA_DIR points at the frozen work directory: every engine (control, structural, ridge, A1, D4, D5, D6) on the frozen data.

    ELITEFPL_DATA_DIR=<work>/data python -m elitefpl.engine.forecast <out dir>
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

from elitefpl import config


def prepare_work(work_data: Path, frozen: Path, refresh_odds: bool = True) -> dict:
    """Seed a private data directory from the freeze (same as the shadow runs) and refresh the free odds file if reachable."""
    from elitefpl.forward.shadow import seed_work_dir

    repo_data = Path(config.PROJECT_ROOT) / "data"
    seed_work_dir(work_data, frozen, repo_data)
    info: dict = {"odds_refreshed": False}
    if refresh_odds:
        try:
            import requests

            from elitefpl.data import odds as O

            r = requests.get(O.UPCOMING_URL, timeout=15)
            r.raise_for_status()
            p = work_data / "raw" / "football_data" / "fixtures_upcoming.csv"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(r.content)
            info["odds_refreshed"] = True
        except Exception as err:  # noqa: BLE001 - odds are optional (control ignores them)
            info["odds_error"] = f"{type(err).__name__}: {str(err)[:120]}"
    return info


def main(argv: list[str]) -> int:
    from elitefpl.decision import engines as E

    out = Path(argv[0])
    t0 = time.time()
    meta = E.build(out, bundle_path=out / "bundle.pkl")
    from elitefpl.engine import shadow

    sh = shadow.build(out)  # challenger models recorded beside the validated forecasts: never an input to anything
    (out / "forecast_ok.json").write_text(json.dumps({"seconds": round(time.time() - t0, 1), "event": meta["event"], "rows": meta["rows"], "odds": meta.get("odds"), "shadow": sh}))
    shutil.rmtree(out / "__pycache__", ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
