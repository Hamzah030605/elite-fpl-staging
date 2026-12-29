"""Re-flag blocks: a block is IRREGULAR if any of its 5 weeks has a fixture count != 10 (any double or blank, however small), taken from merged_gw fixtures per GW (public vaastav data)."""
import sys, pickle; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from common import *
SC = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/F")
irr=set()
for s in SEASONS:
    g=pd.read_csv(ROOT/f"raw/vaastav/{s}/merged_gw.csv",encoding="utf-8",on_bad_lines="skip",low_memory=False); g["GW"]=g.GW.astype(int)
    nf=g.groupby("GW").fixture.nunique()
    for k,v in nf.items():
        if v!=10 and k<=38: irr.add((s,int(k)))
recs=pickle.load(open(SC/"bb_blocks.pkl","rb"))
for r in recs: r["irregular"]=any((r["season"],r["s0"]+j) in irr for j in range(5))
pickle.dump(recs,open(SC/"bb_blocks.pkl","wb"))
n=len(recs); reg=sum(not r["irregular"] for r in recs)
print(f"irregular weeks (fixtures != 10): {sorted(irr)}")
print(f"blocks {n}; regular {reg}; by season regular block starts:", {s: sorted({r['s0'] for r in recs if r['season']==s and not r['irregular']}) for s in SEASONS})
