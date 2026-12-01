#!/bin/sh
# Keep this Mac from idle-sleeping until shortly after the next FPL deadline (read-only; changes no setting, stop with Ctrl-C or `pkill caffeinate`).
# Usage: ops/keep_awake_until_deadline.sh [extra_minutes_after_deadline=45]
EXTRA=${1:-45}
LEDGER=${ELITEFPL_LEDGER_DIR:-$HOME/elite-fpl-ledger}
DEADLINE=$(python3 - "$LEDGER/health.json" <<'PY'
import json, sys
from datetime import datetime, timezone
d = datetime.fromisoformat(json.load(open(sys.argv[1]))["next_deadline"])
print(int((d - datetime.now(timezone.utc)).total_seconds()))
PY
)
SECS=$((DEADLINE + EXTRA * 60))
[ "$SECS" -gt 60 ] || { echo "no upcoming deadline found"; exit 1; }
echo "keeping the Mac awake for $SECS s (until deadline + $EXTRA min). Closing the lid still sleeps it unless it is on power with an external display."
exec caffeinate -i -m -s -t "$SECS"
