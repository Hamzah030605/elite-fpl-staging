#!/bin/zsh
# Heavy verification and research work (Stage 7). Starts a step only on AC power and never after 03:00 UTC on 2026-12-05 (protects the 08:55 UTC pre-deadline run).
# Strictly sequential: nothing here may overlap another step or the deadline pipeline.
SP=/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad
export PYTHONWARNINGS=ignore
CUTOFF=$(date -u -j -f "%Y-%m-%d %H:%M" "2026-12-05 03:00" +%s)
log() { echo "$(date -u +%H:%M:%S) $*" >> $SP/chain3.status; }
ac() { pmset -g batt | head -1 | grep -q "AC Power"; }
step() { # name, command...
  local name=$1; shift
  while ! ac; do sleep 30; [ $(date -u +%s) -gt $CUTOFF ] && { log "SKIPPED $name (no AC before cutoff)"; return 1; }; done
  [ $(date -u +%s) -gt $CUTOFF ] && { log "SKIPPED $name (past cutoff)"; return 1; }
  log "START $name"; "$@" > $SP/chain3_$name.log 2>&1; log "END $name exit $?"
}
cd ~/elite-fpl-staging-2
# the chip study (started 21:43 UTC by the previous incarnation of this chain) is adopted: wait for it to finish
log "ADOPTED h2chip (running)"; while pgrep -f "scripts/v7/h2_chip_first_action.py" > /dev/null; do sleep 20; done; log "END h2chip (adopted)"
step rehearsal nice -n 5 .venv/bin/python $SP/rehearse.py
cd ~/elite-fpl
step devrefresh nice -n 5 .venv/bin/python -m elitefpl.app.refresh run --sensitivity 16
cd ~/elite-fpl-staging-2
step fplcache nice -n 10 .venv/bin/python scripts/v7/fplcache_fetch.py --seasons 2023-24,2024-25,2025-26 --pause 0.4
step rpolicies nice -n 8 .venv/bin/python scripts/v6/s_oracle.py run --workers 3 --specs R
step lpartial nice -n 8 .venv/bin/python scripts/v6/s_oracle.py run --workers 3 --specs L
step g2wait nice -n 8 .venv/bin/python scripts/v5/g_world.py run --workers 3 --seeds 0:18 --policies early0.3,early0.6,early0.9 --tag wait
log "CHAIN3 DONE"
touch $SP/chain3.done
