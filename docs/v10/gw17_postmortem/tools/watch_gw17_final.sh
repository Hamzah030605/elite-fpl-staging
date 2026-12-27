#!/bin/zsh
# Polls the official API until GW17 is data_checked (all fixtures finished, bonus final), then runs refresh_postmortem.sh once. Read-only; stops after 40 hours.
PM=/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm
for i in {1..120}; do
  s=$(curl -s -m 40 -A "Mozilla/5.0" https://fantasy.premierleague.com/api/bootstrap-static/ | ~/elite-fpl-staging-2/.venv/bin/python -I -c "import sys,json; d=json.load(sys.stdin); e=[x for x in d['events'] if x['id']==17][0]; print(int(e['finished']), int(e['data_checked']))" 2>/dev/null)
  echo "$(date -u +%H:%M) finished/data_checked: $s"
  if [[ "$s" == "1 1" ]]; then $PM/tools/refresh_postmortem.sh; echo FINAL_DONE; exit 0; fi
  sleep 1200
done
echo TIMEOUT; exit 1
