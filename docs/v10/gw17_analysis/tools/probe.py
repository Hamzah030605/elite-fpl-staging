import json, requests, glob, sys
RUN = sorted(glob.glob("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/ledger/engine/GW17/*"))[0]
old = {e["id"]: e for e in json.load(open(RUN + "/frozen/bootstrap-static.json"))["data"]["elements"]}
new = {e["id"]: e for e in requests.get("https://fantasy.premierleague.com/api/bootstrap-static/", timeout=30).json()["elements"]}
rec = json.load(open(RUN + "/recommendation.json")); plan = {t["in_id"] for t in rec["action"]["transfers"]} | {t["out_id"] for t in rec["action"]["transfers"]}
fz = json.load(open(RUN + "/frozen/_freeze.json")); rel = plan | set(fz["squad"])
ch = [(i, old[i]["now_cost"], new[i]["now_cost"]) for i in new if i in old and old[i]["now_cost"] != new[i]["now_cost"]]
print(f"{len(ch)} price changes league-wide since the baseline run; relevant:", [(new[i]["web_name"], o / 10, n / 10) for i, o, n in ch if i in rel] or "none")
fl = [(new[i]["web_name"], new[i]["status"], new[i].get("chance_of_playing_next_round"), new[i]["news"]) for i in rel if (new[i]["status"], new[i].get("chance_of_playing_next_round"), new[i]["news"]) != (old[i]["status"], old[i].get("chance_of_playing_next_round"), old[i]["news"])]
print("flag/news changes on squad or plan players:", fl or "none")
