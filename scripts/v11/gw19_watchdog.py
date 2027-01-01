#!/usr/bin/env python3
"""16:30 UTC watchdog (launchd one-shot): if the 16:00 refresh has not published a finished pack, publish a failure status plus the last verified recommendation to GitHub (staging-2)."""
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
st = json.loads((ROOT / "docs/v10/GW19_PUBLISH_STATUS.json").read_text()) if (ROOT / "docs/v10/GW19_PUBLISH_STATUS.json").exists() else {}
pub = datetime.fromisoformat(st["published_at"]) if st.get("published_at") else None
done = pub is not None and pub.replace(tzinfo=pub.tzinfo or UTC) >= datetime(2027, 1, 1, 16, 0, tzinfo=UTC) and st.get("stage") in ("check", "final") and st.get("status") == "OK"
print("watchdog:", st, "refresh complete:", done)
if not done:
    r = subprocess.run([sys.executable, "scripts/v11/gw19_publish.py", "--failure", f"the 16:00 UTC refresh had not published a finished pack by {datetime.now(UTC):%H:%M} UTC (still running, or failed): last status {st.get('stage')}/{st.get('status')} at {st.get('published_at')}", "--stage", "watchdog"], cwd=str(ROOT), capture_output=True, text=True, check=False)  # noqa: S603
    print(r.stdout + r.stderr)
