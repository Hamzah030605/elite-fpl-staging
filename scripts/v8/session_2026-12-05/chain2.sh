#!/bin/zsh
cd ~/elite-fpl-staging-2
export PYTHONWARNINGS=ignore
while kill -0 $(cat /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/g_main.pid) 2>/dev/null; do sleep 20; done
echo "G finished $(date -u +%H:%M:%S)" > /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/chain2.status
nice -n 8 .venv/bin/python scripts/v5/l_regret.py run --workers 3 > /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/l_run.log 2>&1
echo "L finished $(date -u +%H:%M:%S)" >> /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/chain2.status
nice -n 8 .venv/bin/python scripts/v5/g_world.py run --workers 3 --seeds 0:18 --policies early0.3,early0.6,early0.9 --tag wait > /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/g_wait.log 2>&1
echo "wait finished $(date -u +%H:%M:%S)" >> /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/chain2.status
touch /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/chain2.done
