#!/usr/bin/env python3
"""GW19 watchdog (launchd one-shots at 16:30, 17:15 and 17:50 UTC on 1 Jan 2027). If the 16:00 check refresh has not published a FINAL status yet:
- refresh process still running  -> publish RUNNING (with the last verified recommendation) and say so;
- refresh not running, no FINAL   -> publish FAILED with the last verified recommendation and the time of the failure.
Publication goes to the private repository (staging-2) and to the same unlisted gist, through gw19_publish.py."""
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sp = ROOT / "docs/v10/GW19_PUBLISH_STATUS.json"
st = json.loads(sp.read_text()) if sp.exists() else {}
pub = datetime.fromisoformat(st["published_at"]) if st.get("published_at") else None
if pub is not None and pub.tzinfo is None:
    pub = pub.replace(tzinfo=UTC)
done = pub is not None and pub >= datetime(2027, 1, 1, 16, 0, tzinfo=UTC) and st.get("stage") in ("check", "final") and st.get("status") == "FINAL"
running = subprocess.run(["/usr/bin/pgrep", "-f", "scripts/v11/gw19_refresh.py"], capture_output=True, text=True, check=False).stdout.strip() != ""  # noqa: S603
now = datetime.now(UTC)
print(f"watchdog {now:%H:%M}Z: status={st.get('status')} stage={st.get('stage')} published={st.get('published_at')} refresh_complete={done} refresh_running={running}", flush=True)
if not done:
    if running:
        args = ["--stage", "started", "--note", f"Watchdog {now:%H:%M} UTC: the 16:00 UTC check refresh is still running (engine run, strategy solves, simulation). The recommendation below is the last verified one (the 11:00 UTC pack)."]
    else:
        args = ["--failure", f"the 16:00 UTC refresh is not running and has not published a FINAL result by {now:%H:%M} UTC (last status {st.get('stage')}/{st.get('status')} at {st.get('published_at')})", "--stage", "watchdog"]
    r = subprocess.run([sys.executable, "scripts/v11/gw19_publish.py", *args], cwd=str(ROOT), capture_output=True, text=True, check=False)  # noqa: S603
    print((r.stdout + r.stderr)[-1500:])
