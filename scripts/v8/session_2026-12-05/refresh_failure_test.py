"""Real-process failure injection for app/refresh.py in an isolated data directory (the live staging result is never touched)."""
import json, os, shutil, signal, subprocess, sys, time
from pathlib import Path
TMP = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/refresh_iso")
shutil.rmtree(TMP, ignore_errors=True)
for sub in ("cache", "processed/latest", "reports", "raw"):
    (TMP / sub).mkdir(parents=True)
shutil.copytree(Path.home() / "elite-fpl-staging-2/data/processed/models", TMP / "processed/models")
if (Path.home() / "elite-fpl-staging-2/data/raw/football_data").exists():
    shutil.copytree(Path.home() / "elite-fpl-staging-2/data/raw/football_data", TMP / "raw/football_data")
(TMP / "processed/latest/summary.json").write_text(json.dumps({"marker": "LAST VALIDATED RESULT", "next_event": {"id": 14}}))
env = {**os.environ, "ELITEFPL_DATA_DIR": str(TMP), "PYTHONWARNINGS": "ignore"}
env.pop("ELITEFPL_LEDGER_DIR", None)
repo = Path.home() / "elite-fpl-staging-2"
py = str(repo / ".venv/bin/python")
status = lambda: json.loads((TMP / "refresh_status.json").read_text()) if (TMP / "refresh_status.json").exists() else {}
marker = lambda: json.loads((TMP / "processed/latest/summary.json").read_text()).get("marker", "REPLACED")
res = {}

def pg_alive(pid):
    try: os.killpg(pid, 0); return True
    except ProcessLookupError: return False

# 1. SIGKILL of the refresh process mid-run -> interrupted, last result preserved, stale lock cleared by the next start
p = subprocess.Popen([py, "-m", "elitefpl.app.refresh", "run", "--sensitivity", "0", "--timeout", "600"], cwd=repo, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
for _ in range(60):
    if status().get("state") == "running" and (TMP / ".refresh.lock").exists(): break
    time.sleep(1)
time.sleep(25)  # let it get into the pipeline run
res["1_running_before_kill"] = status().get("state")
children = subprocess.run(["pgrep", "-g", str(p.pid)], capture_output=True, text=True).stdout.split()
os.killpg(p.pid, signal.SIGKILL)  # the refresh process and its pipeline children die abruptly, as if the Mac lost power to the process
time.sleep(2)
import importlib
os.environ["ELITEFPL_DATA_DIR"] = str(TMP)
sys.path.insert(0, str(repo / "src"))
from elitefpl.app import refresh as R
importlib.reload(R)
st = R.read_status()
res["1_after_sigkill"] = {"state": st["state"], "reason": st.get("reason"), "last_result_intact": marker() == "LAST VALIDATED RESULT", "is_running": R.is_running(), "children_killed": len(children)}

# 2. a second refresh started while one is running is refused (the first is real)
p2 = subprocess.Popen([py, "-m", "elitefpl.app.refresh", "run", "--sensitivity", "0", "--timeout", "600"], cwd=repo, env=env, stdout=open(TMP / "p2.out", "w"), stderr=subprocess.STDOUT, start_new_session=True)
time.sleep(12)
res["2_first_running"] = R.read_status().get("state")
out = subprocess.run([py, "-m", "elitefpl.app.refresh", "run", "--sensitivity", "0"], cwd=repo, env=env, capture_output=True, text=True, timeout=120).stdout
res["2_second_refused"] = json.loads(out).get("state") if out.strip().startswith("{") else out[:200]
res["2_p2_exit_code_when_checked"] = p2.poll()
res["2_p2_output"] = (TMP / "p2.out").read_text()[-300:]
try:
    os.killpg(p2.pid, signal.SIGKILL)
except (PermissionError, ProcessLookupError):
    pass
time.sleep(2)

# 3. a real timeout: the pipeline is stopped by the refresh's own process-group kill, nothing is published
p3 = subprocess.run([py, "-m", "elitefpl.app.refresh", "run", "--sensitivity", "0", "--timeout", "20"], cwd=repo, env=env, capture_output=True, text=True, timeout=300)
st3 = R.read_status()
alive = subprocess.run("pgrep -f 'elitefpl.cli run' | wc -l", shell=True, capture_output=True, text=True).stdout.strip()
res["3_timeout"] = {"state": st3.get("state"), "reason": st3.get("reason"), "last_result_intact": marker() == "LAST VALIDATED RESULT", "lock_released": not (TMP / ".refresh.lock").exists()}
print(json.dumps(res, indent=2))
