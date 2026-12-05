#!/bin/zsh
# After tonight's pipeline finishes: Free Hit versus no chip on one fresh snapshot (production ensemble), then two forecast-engine sensitivities. Strictly sequential; read-only.
export PYTHONWARNINGS=ignore ELITEFPL_LEDGER_DIR=$HOME/elite-fpl-ledger-gw14-tonight
SP=/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad
while pgrep -f "scratchpad/tonight.py" > /dev/null; do sleep 10; done
cd ~/elite-fpl-staging-2
echo "$(date -u +%H:%M:%S) START final" >> $SP/tonight_chip.status
nice -n 5 .venv/bin/python scripts/v7/h2_chip_first_action.py --actions none,fh --workers 3 --top 25 --paired --tag final > $SP/tonight_chip_final.log 2>&1; echo "$(date -u +%H:%M:%S) END final exit $?" >> $SP/tonight_chip.status
nice -n 5 .venv/bin/python scripts/v7/h2_chip_first_action.py --actions none,fh --workers 3 --top 12 --w-struct 1.0 --tag sens_struct > $SP/tonight_chip_struct.log 2>&1; echo "$(date -u +%H:%M:%S) END sens_struct exit $?" >> $SP/tonight_chip.status
nice -n 5 .venv/bin/python scripts/v7/h2_chip_first_action.py --actions none,fh --workers 3 --top 12 --w-struct 0.0 --tag sens_ridge > $SP/tonight_chip_ridge.log 2>&1; echo "$(date -u +%H:%M:%S) END sens_ridge exit $?" >> $SP/tonight_chip.status
echo "$(date -u +%H:%M:%S) ALL DONE" >> $SP/tonight_chip.status
