import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    from common import pid, el
    P = {n: pid(n) for n in ["Gibbs-White", "Wirtz", "B.Fernandes", "Evanilson", "Kusi-Asare", "N.Jackson", "Kinsky", "Trafford", "Thiago", "Gomez", "Groß", "Diop", "Jacquet", "Tavernier", "Gabriel", "Barnes"]}
    mv = lambda o, i: {"transfer_out": P[o], "transfer_in": P[i]}
    V = {"CH2": [mv("Gibbs-White", "B.Fernandes"), mv("Evanilson", "Kusi-Asare")],
         "CH2w": [mv("Wirtz", "B.Fernandes"), mv("Evanilson", "Kusi-Asare")],
         "NF2": [mv("Evanilson", "N.Jackson"), mv("Kinsky", "Trafford")],
         "T1jackson": [mv("Evanilson", "N.Jackson")], "T1thiago": [mv("Evanilson", "Thiago")], "T1gomezgross": [mv("Gomez", "Groß")],
         "BBnow1": [mv("Diop", "Jacquet")]}
    jobs = []
    for tag, bk in V.items():
        for f in ({"wc": 18, "bb": 19}, {"wc": 19, "bb": 18}, {"wc": 18, "bb": 17}, {"wc": 19, "bb": 17}):
            for eng in ("control", "d4", "avg"):
                jobs.append({"id": f"{eng}|{sid(f)}|{tag}", "engine": eng, "forced": f, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "booked": bk, "only_booked_transfers": True, "num_transfers": len(bk), "tags": {"kind": "booked", "variant": tag}})
    print(len(jobs), "jobs", flush=True)
    run_jobs(jobs, str(SP / "res_batch4.json"))
