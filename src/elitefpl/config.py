"""Central configuration. Values can be overridden with environment variables."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("ELITEFPL_DATA_DIR", PROJECT_ROOT / "data"))
CACHE_DIR = DATA_DIR / "cache"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = DATA_DIR / "reports"
DB_PATH = DATA_DIR / "elitefpl.sqlite"

FPL_BASE_URL = "https://fantasy.premierleague.com/api"
MANAGER_ID = int(os.environ.get("FPL_MANAGER_ID", "5804101"))

# Politeness: the FPL API is not ours. Keep concurrency low.
HTTP_MAX_WORKERS = int(os.environ.get("ELITEFPL_HTTP_WORKERS", "6"))
HTTP_TIMEOUT = 30
USER_AGENT = "elite-fpl/0.1 (personal research tool)"

# Cache lifetimes (seconds)
TTL_BOOTSTRAP = 30 * 60
TTL_FIXTURES = 60 * 60
TTL_ELEMENT_SUMMARY = 6 * 60 * 60
TTL_ENTRY = 15 * 60

for _d in (CACHE_DIR, RAW_DIR, PROCESSED_DIR, REPORTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)
