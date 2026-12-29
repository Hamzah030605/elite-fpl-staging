"""Shared helpers for the B1 audit (section 2: forecast target / loss-function audit). Read-only on data."""
from __future__ import annotations
import numpy as np, pandas as pd
from pathlib import Path

ROOT = Path.home() / "elite-fpl-staging-2"
OUT = ROOT / "docs/v10/model_risk_audit/B1"
SCR = Path("/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/audit2/B1")
SCR.mkdir(parents=True, exist_ok=True)
CONTROL = "ensemble"          # 0.5*structural + 0.5*ridge
MODELS = ["ensemble", "structural", "ridge", "ensemble_mkt", "structural_mkt", "hybrid", "ridge_plus",
          "ensemble_plus", "ensemble_mkt_plus", "ppg", "last5"]
B = 2000

def load(realistic_only=False):
    """Rows with a fixture (nfix>=1; ridge is not zeroed for blanks in the backtest frame) and where the walk-forward ridge exists
    (ridge needs >=5,000 training rows: 2023-24 from GW8, other seasons from GW3). Identical sample for every model -> paired."""
    d = pd.read_parquet(ROOT / "data/processed/backtest/forecasts_all.parquet")
    d = d[(d.nfix >= 1) & d.ridge.notna()].copy()
    d["pos"] = d.element_type.astype(int)
    d["real"] = (d.c_xmins >= 45)                       # 'realistic candidate': expected >=45 minutes (structural info, same for all models)
    d["sel2"] = d.selected >= 2.0
    for w in range(0, 11):                              # blend family structural/ridge (descriptive, in-sample curve)
        d[f"bw{w:02d}"] = (w / 10) * d.structural + (1 - w / 10) * d.ridge
    d["blk"] = d.season + "|" + d.t.astype(str).str.zfill(2)
    return d

def boot_W(nb, B=B, seed=11):
    rng = np.random.default_rng(seed)
    return rng.multinomial(nb, np.ones(nb) / nb, size=B).astype(float)

def pct(v, a=0.05):
    return np.percentile(v, [100 * a / 2, 100 * (1 - a / 2)])

def fmt(x, ci, nd=3):
    return f"{x:+.{nd}f} [{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"

def fmt0(x, ci, nd=3):
    return f"{x:.{nd}f} [{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"
