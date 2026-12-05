#!/bin/zsh
# Read-only: from the end of the GW14 heavy phase until 10 minutes after the deadline, assemble ledger/predeadline/GW14/FINAL_RECOMMENDATION.md every 5 minutes (nice 15; negligible load).
export ELITEFPL_LEDGER_DIR=$HOME/elite-fpl-ledger PYTHONWARNINGS=ignore
END=$(date -u -j -f "%Y-%m-%d %H:%M" "2026-12-05 11:10" +%s)
cd ~/elite-fpl-staging-2
while [ $(date -u +%s) -lt $END ]; do
  if python3 -c "import json,sys; d=json.load(open('$HOME/elite-fpl-ledger/predeadline/GW14/state.json')); sys.exit(0 if (d.get('heavy') or {}).get('status')=='done' or d.get('fallback') else 1)" 2>/dev/null; then
    nice -n 15 .venv/bin/python scripts/v7/final_recommendation.py 14 > /dev/null 2>> $HOME/elite-fpl-ledger/logs/final_recommendation.err
  fi
  sleep 300
done
