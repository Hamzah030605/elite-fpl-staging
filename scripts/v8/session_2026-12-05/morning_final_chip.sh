#!/bin/zsh
# GW14 final chip comparison (Free Hit versus no chip) on fresh data, run BEFORE the pre-deadline heavy phase (08:55 UTC) and never during it.
# 07:20 UTC start, three sequential runs (production ensemble; structural-only and ridge-only sensitivity), watchdog at 08:30 UTC. Read-only; nothing is executed on any account.
export PYTHONWARNINGS=ignore ELITEFPL_LEDGER_DIR=$HOME/elite-fpl-ledger
LOG=$HOME/elite-fpl-ledger/logs/morning_final_chip.log
now() { date -u +%s; }
at() { date -u -j -f "%Y-%m-%d %H:%M" "$1" +%s; }
log() { echo "$(date -u +%H:%M:%S) $*" >> $LOG; }
ac() { pmset -g batt | head -1 | grep -q "AC Power"; }
heavy_started() { python3 -c "import json,sys; d=json.load(open('$HOME/elite-fpl-ledger/predeadline/GW14/state.json')); sys.exit(0 if (d.get('heavy') or {}).get('status') else 1)" 2>/dev/null; }
while [ $(now) -lt $(at "2026-12-05 07:20") ]; do sleep 60; done
cd ~/elite-fpl-staging-2
( while [ $(now) -lt $(at "2026-12-05 08:30") ]; do sleep 30; done; pkill -f "scripts/v7/h2_chip_first_action.py" && echo "$(date -u +%H:%M:%S) WATCHDOG killed the chip study at 08:30 UTC" >> $LOG ) &
WD=$!
run() { # tag, extra args...
  local tag=$1; shift
  if heavy_started; then log "SKIP $tag: the pre-deadline heavy phase has started"; return 1; fi
  if ! ac; then log "SKIP $tag: not on AC power"; return 1; fi
  if [ $(now) -gt $(at "2026-12-05 08:15") ]; then log "SKIP $tag: past 08:15 UTC"; return 1; fi
  log "START $tag"; nice -n 5 .venv/bin/python scripts/v7/h2_chip_first_action.py --actions none,fh --tag $tag "$@" > $HOME/elite-fpl-ledger/logs/morning_$tag.log 2>&1; log "END $tag exit $?"
}
run final --workers 3 --top 25 --paired
run sens_struct --workers 3 --top 12 --w-struct 1.0
run sens_ridge --workers 3 --top 12 --w-struct 0.0
kill $WD 2>/dev/null
log "MORNING CHIP STUDY DONE"
