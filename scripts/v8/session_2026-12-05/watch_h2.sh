#!/bin/zsh
# After the chip study ends, render docs/v7/CHIP_DECISION_GW14.md from its JSON (light; read-only).
SP=/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad
until grep -q "END h2chip" $SP/chain3.status 2>/dev/null; do sleep 30; done
cd ~/elite-fpl-staging-2 && PYTHONWARNINGS=ignore .venv/bin/python scripts/v7/h2_report.py > $SP/h2_report.out 2>&1
echo "$(date -u +%H:%M:%S) h2 report rendered exit $?" >> $SP/chain3.status
