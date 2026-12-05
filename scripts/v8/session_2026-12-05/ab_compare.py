import json, os, re
import pandas as pd
AB=os.path.expanduser("~/elite-fpl-ab")
def load(s): 
    d=f"{AB}/{s}_data"; return json.load(open(f"{d}/processed/latest/summary.json")), d
A,da=load("A"); B,db=load("B")
out={}
def strip(o):
    if isinstance(o,dict): return {k:strip(v) for k,v in o.items() if k not in ("generated_at","runtime_seconds","solve_seconds","fetched_at","seconds","wall","solver","optimality")}
    if isinstance(o,list): return [strip(v) for v in o]
    return o
for key in ("plans","validation","solve_failures","robustness","free_hit_scan","baseline_no_transfer","next_event","gws","model","model_params","squad_state"):
    a,b=strip(A.get(key)),strip(B.get(key)); out[key]="IDENTICAL" if a==b else "DIFFERENT"
ca,cb=A.get("chip_schedule") or {},B.get("chip_schedule") or {}
out["chip_schedule.schedules"]="IDENTICAL" if strip(ca.get("schedules"))==strip(cb.get("schedules")) else "DIFFERENT"
out["chip_schedule.n_solved/n_failed"]=[(ca.get("n_solved"),ca.get("n_failed")),(cb.get("n_solved"),cb.get("n_failed"))]
for lbl in ("recommended","h1","h3","h5","nochip11","chips_bbtc","chips_wc"):
    pa,pb=A["plans"][lbl],B["plans"][lbl]
    out[f"{lbl}"]=dict(objective=(round(pa["objective"],4),round(pb["objective"],4)), solve_s=(round(pa["solve_seconds"]),round(pb["solve_seconds"])),
        first_move_same=(pa["gw_plans"][0]["transfers_in"]==pb["gw_plans"][0]["transfers_in"] and pa["gw_plans"][0]["captain"]==pb["gw_plans"][0]["captain"] and pa["gw_plans"][0]["lineup"]==pb["gw_plans"][0]["lineup"]))
for f in ("projections","players","fixtures","team_model","captaincy","projection_detail"):
    x=pd.read_parquet(f"{da}/processed/latest/{f}.parquet"); y=pd.read_parquet(f"{db}/processed/latest/{f}.parquet")
    out[f"parquet.{f}"]="IDENTICAL" if x.equals(y) else "DIFFERENT"
ra=open(f"{da}/reports/gw14_report.md").read(); rb=open(f"{db}/reports/gw14_report.md").read()
norm=lambda s: re.sub(r"Generated .*? UTC|\(\d+\.\d h from report time\)|Data fetched \S+ UTC","",s)
out["report_text"]="IDENTICAL (ignoring timestamps)" if norm(ra)==norm(rb) else "DIFFERENT"
print(json.dumps(out,indent=1,default=str))
json.dump(out,open("/Users/malikyousufadem/elite-fpl-ab/ab_compare.json","w"),indent=2,default=str)
