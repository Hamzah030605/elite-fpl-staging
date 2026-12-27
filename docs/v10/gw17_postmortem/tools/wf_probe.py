import os, sys
PM = "/private/tmp/claude-501/-Users-malikyousufadem-elite-fpl/66437bd0-a007-4dd9-8292-0e8d724e3494/scratchpad/s10/gw17pm"
os.environ["ELITEFPL_DATA_DIR"] = PM + "/rebuild0931/data"
import warnings; warnings.filterwarnings("ignore")
import pandas as pd
from elitefpl import config
from elitefpl.data.fpl_client import FPLClient
from elitefpl.data.ingest import fetch_snapshot
snap = fetch_snapshot(FPLClient(), force=False)
pg = snap.player_gw
print(pg.shape, list(pg.columns)); print(pg.event.min(), pg.event.max()); print(snap.scoring)
print(snap.next_event["id"])
