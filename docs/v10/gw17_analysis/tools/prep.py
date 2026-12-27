"""Rebuild the forecast bundle of a finished engine run from its frozen inputs (the engine deletes its work folder). Usage: prep.py RUN_DIR OUT_DIR"""
import json, os, shutil, subprocess, sys, time
from pathlib import Path
run, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
frozen = out / "frozen"
if not frozen.exists():
    shutil.copytree(run / "frozen", frozen)
    for p in frozen.rglob("*"):
        try: p.chmod(0o700 if p.is_dir() else 0o600)
        except OSError: pass
from elitefpl import config
from elitefpl.engine import forecast as FC
t0 = time.time()
info = FC.prepare_work(out / "data", frozen, refresh_odds=True)
print("prepare_work", info, round(time.time() - t0, 1))
fdir = out / "forecasts"
env = {**os.environ, "ELITEFPL_DATA_DIR": str(out / "data"), "PYTHONWARNINGS": "ignore"}
r = subprocess.run([sys.executable, "-m", "elitefpl.engine.forecast", str(fdir)], env=env, capture_output=True, text=True, timeout=600, cwd=str(config.PROJECT_ROOT))
print("forecast rc", r.returncode, r.stderr[-400:], round(time.time() - t0, 1))
import pandas as pd
A = pd.read_parquet(run / "engines.parquet"); B = pd.read_parquet(fdir / "engines.parquet") if (fdir / "engines.parquet").exists() else None
print(sorted(os.listdir(fdir)))
if B is not None:
    m = A.merge(B, on=["player_id", "t"], suffixes=("_run", "_new"))
    for k in ["control", "struct", "ridge", "d4", "a1", "d5", "d6", "xmins"]:
        d = (m[k + "_run"] - m[k + "_new"]).abs(); print(k, "max abs diff", float(d.max()), "n", int(d.notna().sum()))
