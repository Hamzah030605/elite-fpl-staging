"""GW14 decision run (tonight) of the pre-deadline orchestrator with the real pipelines, in a throwaway ledger (the real GW13 state is untouched)."""
import json, os, time
from datetime import UTC, datetime, timedelta

os.environ["ELITEFPL_LEDGER_DIR"] = os.path.expanduser("~/elite-fpl-ledger-gw14-tonight")
from elitefpl.forward import ledger, predeadline as P

if __name__ == "__main__":
    t0 = time.time()
    now = datetime.now(UTC)
    ledger._write_health({"next_event": 14, "next_deadline": (now + timedelta(minutes=100)).isoformat()})
    print("HEAVY", json.dumps(P.tick(), default=str), "after", round(time.time() - t0), "s", flush=True)
    st = P.load_state(14)
    print(json.dumps({k: st[k] for k in ("heavy", "sides", "fallback")}, indent=1, default=str)[:2500], flush=True)
    # now move the deadline to 20 minutes away to exercise the refresh phase
    ledger._write_health({"next_event": 14, "next_deadline": (datetime.now(UTC) + timedelta(minutes=20)).isoformat()})
    print("REFRESH", json.dumps(P.tick(), default=str), flush=True)
    print(json.dumps(P.load_state(14)["refresh"], indent=1, default=str)[:1500], flush=True)
    print(open(P.pd_root(14) / "LATEST_RECOMMENDATION.md").read(), flush=True)
