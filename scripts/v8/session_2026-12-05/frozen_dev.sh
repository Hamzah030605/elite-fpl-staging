#!/bin/zsh
# GW14 comparison on the SAME frozen data as tonight's production recommendation (shadow freeze 23:26:40 UTC): Free Hit versus no chip, optimised through GW19, under
# (a) the production/control ensemble and (b) the frozen D4 challenger's projection. Mains power only (the battery guard also pauses it when unplugged). Read-only.
export PYTHONWARNINGS=ignore
SP=/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad
ac() { pmset -g batt | head -1 | grep -q "AC Power"; }
while ! ac; do sleep 20; done
echo "$(date -u +%H:%M:%S) AC power detected: seeding the frozen data" >> $SP/frozen_dev.status
cd ~/elite-fpl-staging-2
FROZEN=$HOME/elite-fpl-shadow-work/GW14_20261204T232640Z/frozen_cache
WD=$HOME/elite-fpl-shadow-work/GW14_20261204T232640Z/dev_study/data
rm -rf $HOME/elite-fpl-shadow-work/GW14_20261204T232640Z/dev_study
.venv/bin/python -c "
from pathlib import Path
import os
from elitefpl.forward.shadow import seed_work_dir
seed_work_dir(Path('$WD'), Path('$FROZEN'), Path(os.path.expanduser('~/elite-fpl-staging-2/data')))
print('seeded')" >> $SP/frozen_dev.status 2>&1
export ELITEFPL_DATA_DIR=$WD
echo "$(date -u +%H:%M:%S) START frozen_control" >> $SP/frozen_dev.status
nice -n 5 .venv/bin/python scripts/v7/h2_chip_first_action.py --actions none,fh --workers 3 --top 25 --paired --frozen --engine control --tag frozen_control > $SP/frozen_control.log 2>&1
echo "$(date -u +%H:%M:%S) END frozen_control exit $?" >> $SP/frozen_dev.status
echo "$(date -u +%H:%M:%S) START frozen_d4" >> $SP/frozen_dev.status
nice -n 5 .venv/bin/python scripts/v7/h2_chip_first_action.py --actions none,fh --workers 3 --top 25 --frozen --engine d4 --tag frozen_d4 > $SP/frozen_d4.log 2>&1
echo "$(date -u +%H:%M:%S) END frozen_d4 exit $?" >> $SP/frozen_dev.status
echo "$(date -u +%H:%M:%S) ALL DONE" >> $SP/frozen_dev.status
