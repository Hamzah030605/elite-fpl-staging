#!/bin/zsh
cd ~/elite-fpl-staging-2
export PYTHONWARNINGS=ignore
.venv/bin/python scripts/v4/s48_horizon_disagreement.py > /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s48.log 2>&1
.venv/bin/python scripts/v4/s44_budget_value.py > /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s44.log 2>&1
echo done > /private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/chain.done
