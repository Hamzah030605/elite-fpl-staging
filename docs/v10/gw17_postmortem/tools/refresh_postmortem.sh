#!/bin/zsh
# Re-fetch OFFICIAL GW17 data (read-only public API) into a new dated folder and re-run every outcome-dependent scorer. Provisional outputs are preserved, never overwritten.
# Usage: refresh_postmortem.sh   (needs the staging-2 venv and the stage-10 worktree; no FPL account call, no ledger write)
PM=/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm
TS=$(date -u +%Y%m%dT%H%M%SZ); O=$PM/official_$TS; mkdir -p $O; B=https://fantasy.premierleague.com/api
for p in bootstrap-static fixtures "event/17/live" "entry/5804101" "entry/5804101/history" "entry/5804101/transfers" "entry/5804101/event/17/picks"; do curl -s -m 60 -A "Mozilla/5.0" "$B/$p/" -o $O/$(echo $p | tr '/' '_').json; done
cp $O/entry_5804101_event_17_picks.json $O/picks_event_17.json
curl -s -m 60 -A "Mozilla/5.0" "$B/leagues-classic/1866928/standings/?page_standings=1" -o $O/league_1866928.json
for e in 6584976 5218048 582104 2625640 8695830 7221677 8762681; do for k in picks17 hist; do :; done; curl -s -m 30 -A "Mozilla/5.0" "$B/entry/$e/event/17/picks/" -o $O/lg_picks17_$e.json; curl -s -m 30 -A "Mozilla/5.0" "$B/entry/$e/history/" -o $O/lg_hist_$e.json; done
for f in $PM/official/picks_event_{1..16}.json $PM/official/live_event_{1..16}.json; do cp $f $O/; done   # past events are final
echo $TS > $O/FETCHED_AT
cp -R $PM/out $PM/out_provisional_before_$TS   # keep the previous outputs
export PM_OFFICIAL=$O
cd ~/elite-fpl-stage10 && export PYTHONPATH=$PWD/src
PY=~/elite-fpl-staging-2/.venv/bin/python
for s in cands gw17_players luck score_all regret xi_alts records league prospective optaudit integrity process; do echo "== $s"; $PY -I $PM/tools/$s.py > $PM/out/$s.refresh_$TS.txt 2>&1; tail -1 $PM/out/$s.refresh_$TS.txt | cut -c1-120; done
$PY -I - <<PYEOF
import json; b=json.load(open("$O/bootstrap-static.json")); e=[x for x in b["events"] if x["id"]==17][0]; print("GW17 finished:", e["finished"], "data_checked:", e["data_checked"], "average:", e["average_entry_score"])
PYEOF
echo "outputs: $PM/out/*.refresh_$TS.txt  (official data: $O)"
