import sys; sys.path.insert(0, "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17b/tools")
from solvelib import *
if __name__ == "__main__":
    from common import pid, el, nm, byname
    P = {n: pid(n) for n in ["Gabriel", "Hill", "B.Fernandes", "Barnes", "Gomez", "Trafford", "Tzolakis", "Jacquet", "Hume", "Delap", "Verbruggen", "Kinsky", "Evanilson", "Haaland", "Calvert-Lewin", "Silva", "Muharemović", "Wirtz", "Groß", "Tavernier", "Gibbs-White", "De Cuyper", "Thomas", "Diop"]}
    for n in ("N.Jackson", "Thiago", "Kusi-Asare", "Ødegaard"):
        if n in byname: P[n] = pid(n)
    V = {  # tag: (locked, banned)
        "base": ([], []),
        "keepGabriel": ([P["Gabriel"]], []), "keepHill": ([P["Hill"]], []), "keepBoth": ([P["Gabriel"], P["Hill"]], []), "sellBoth": ([], [P["Gabriel"], P["Hill"]]),
        "noFernandes": ([], [P["B.Fernandes"]]),
        "Fernandes+Gabriel": ([P["B.Fernandes"], P["Gabriel"]], []), "Fernandes+Hill": ([P["B.Fernandes"], P["Hill"]], []), "Fernandes+Gabriel+Hill": ([P["B.Fernandes"], P["Gabriel"], P["Hill"]], []),
        "noBarnes": ([], [P["Barnes"]]), "noGomez": ([], [P["Gomez"]]), "noBarnes+Gomez": ([], [P["Barnes"], P["Gomez"]]),
        "noTrafford": ([], [P["Trafford"]]), "noTzolakis": ([], [P["Tzolakis"]]), "noTrafford+Tzolakis": ([], [P["Trafford"], P["Tzolakis"]]), "keepVerbruggen": ([P["Verbruggen"]], []), "keepKinsky": ([P["Kinsky"]], []), "keepVerb+Kinsky": ([P["Verbruggen"], P["Kinsky"]], []),
        "noJacquet": ([], [P["Jacquet"]]), "noHume": ([], [P["Hume"]]), "noJacquet+Hume": ([], [P["Jacquet"], P["Hume"]]), "keepThomas+Diop": ([P["Thomas"], P["Diop"]], []),
        "noDelap": ([], [P["Delap"]]), "keepEvanilson": ([P["Evanilson"]], []), "noSilva": ([], [P["Silva"]]), "noMuharemovic": ([], [P["Muharemović"]]), "noGross": ([], [P["Groß"]]),
        "keepGibbsWhite": ([P["Gibbs-White"]], []), "keepTavernier": ([P["Tavernier"]], []), "keepWirtz+Gomez+Barnes": ([P["Wirtz"], P["Gomez"], P["Barnes"]], []),
    }
    for n in ("N.Jackson", "Thiago", "Kusi-Asare", "Ødegaard"):
        if n in P: V[f"lock{n}"] = ([P[n]], [])
    jobs = []
    for eng in ("control", "d4", "avg"):
        for tag, (lk, bn) in V.items():
            for f in ({"wc": 17, "bb": 19},) + (({"wc": 17, "bb": 18},) if tag in ("base", "keepGabriel", "keepHill", "keepBoth", "sellBoth", "noFernandes") else ()):
                jobs.append({"id": f"{eng}|{sid(f)}|{tag}", "engine": eng, "forced": f, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "locked": lk, "banned": bn, "tags": {"kind": "constrained", "variant": tag}})
        # a Wildcard of exactly N changes (the chip is still played in GW17), and ordinary N-transfer plans with the Wildcard held back
        for n in (3, 4, 5, 6, 7, 8):
            jobs.append({"id": f"{eng}|WC17-BB19|WCn{n}", "engine": eng, "forced": {"wc": 17, "bb": 19}, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "num_transfers": n, "tags": {"kind": "wcn", "n": n}})
        for f in ({"wc": 18, "bb": 19}, {"wc": 19, "bb": 18}, {"wc": 18, "bb": 17}, {"wc": 19, "bb": 17}):
            for n in (0, 1, 2, 3, 4):
                jobs.append({"id": f"{eng}|{sid(f)}|N{n}", "engine": eng, "forced": f, "horizon": 5, "secs": 240, "gap": 0.001, "tier": "full", "num_transfers": n, "tags": {"kind": "moves", "n": n}})
    print(len(jobs), "jobs", flush=True)
    run_jobs(jobs, str(SP / "res_batch2.json"))
