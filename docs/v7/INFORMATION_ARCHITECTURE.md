# Prospective information archive (Stage 7, section 2)

Status 2026-12-04 22:00 UTC. All files are immutable once written, stamped in UTC with the **collection time** in the file name and, where the source provides one, the **publication time** in the data. Evaluations select by collection time only (no later file is ever visible to an earlier decision).

## 1. What is captured, by whom, how often
| Information | Where | Cadence | Publication time | Collection time | Status |
|---|---|---|---|---|---|
| Availability flags, injury news text, news added time | ledger `news/<stamp>.parquet` (677 players: status, chance this/next round, news, `news_added`) | hourly at :07 (launchd `snapshot`) | `news_added` (FPL's own stamp of the item) | file stamp | **running** since 2026-11-30 |
| Prices, ownership, transfers in/out, form, minutes, set-piece orders | same files | hourly | none from FPL (state at collection) | file stamp | running |
| Fixture information (kick-off times, rescheduling) | ledger `fixtures/` (written when changed) | hourly check | none | file stamp | running |
| Manager squad, bank, free transfers, chips | ledger `squad/` | hourly | none | file stamp | running |
| **Official FPL expected points** (`ep_this`, `ep_next`) | ledger `external/fpl_ep/<stamp>.parquet` | every 30 minutes (:12, :42) by `com.elitefpl.external.capture` | none (the endpoint sends no `Last-Modified`) | file stamp; `content_changed` flag per capture | **agent installed 2026-12-04**; first captures 21:04 and 21:30 UTC |
| **Bookmaker pre-match odds** (football-data.co.uk fixtures file) | ledger `external/odds_fixtures/<stamp>.csv` (stored when the file changes) | every 30 minutes | **`Last-Modified` of the source file** (for example 14:39 UTC for a 21:30 collection), recorded in `index.csv` and `checks.csv` | file stamp | installed |
| Existing model forecasts (control, structural, D4, D5; D6 from GW15) | ledger `candidates/GW<k>/<stamp>/forecasts.parquet` + manifest with hashes | at the heavy run and refreshes before each deadline | n/a | stamp | running; D6 patch ready, applied after the GW14 deadline |
| Official outcomes (points, minutes) for scoring | fetched at scoring time from the official live endpoint, scoring only when the gameweek is final | after each gameweek | n/a | scoring time | scorer built (`forward/leaderboard.py`), first use after GW14 |
| **Historical FPL snapshots** (back to 2021-04, four a day) | third-party public repository `randdalf/fplcache` (Unlicense), acquired by `scripts/v7/fplcache_fetch.py` into `data/raw/fplcache/` | backfill, queued behind AC power | `news_added`; capture time = path | path time (checked against the newest `news_added` in each file: never later) | **queued** |
Cross-check of the third-party source against our own hourly snapshots (2026-12-02/03, two overlapping pairs 39 and 134 minutes apart, 675-677 players): status, news text and prices identical for every player; ownership identical (one pair) or 96% (the other, consistent with movement over 134 minutes); the chance-of-playing field compares unequal only because of None versus NaN encoding and is normalised in the loaders.
**Not captured, and why.** Predicted line-ups, confirmed pre-match team sheets, press-conference transcripts, club statements, journalist reports and player-specific scorer odds: no source with a verified free licence, a stable machine-readable format and timestamps was identified; nothing is scraped from paywalled or terms-restricted pages and no access control is bypassed. Post-match line-ups (who started and for how long) come from the official live endpoint at scoring time and are the ground truth for minutes, not an input.

## 2. Preventing contamination
1. **Point-in-time selection only:** analyses take the latest file with collection time at or before the decision time (a deadline minus an offset); `scripts/v7/fplcache_fetch.py` stores the actual hours-before-deadline of every file used. Offsets are reported, never rounded in our favour.
2. **Publication never after collection** (`availability.admissible` rejects an item published after it was collected); items with unknown publication time are treated as published at collection.
3. **Immutability:** archive files are written once, atomically; candidate archives are checksummed and made read-only; derived tables are rebuilt from raw files and never overwrite them; captured rows are never edited, corrected values appear as new rows.
4. **Frozen challengers:** D4, D5 are read-only bundles with SHA-256 manifests; D6 is a definition (weight 0.75, scope next gameweek) hashed into every archive manifest; changing any of them creates a new version with its prospective record reset.
5. **No post-hoc projections as forecasts:** the archive's historical `xP` column is excluded (Stage 6); the third-party snapshots are admissible only because each carries its own capture time.

## 3. Monitoring (missing, stale, failed)
* `scripts/v6/external_capture.py` writes, per fetch attempt, one row to `external/checks.csv` (stamp, kind, ok/failed, content hash, changed, source `Last-Modified`, server date) and rewrites `external/health.json` at the end of every run via `scripts/v7/archive_monitor.py`.
* Warnings: no successful capture of a kind in the last 45 minutes (expected every 30 plus 15 grace); consecutive failed fetches; FPL feed content unchanged for 24 hours; newest stored odds file older than 72 hours; every gap over 45 minutes in the last 48 hours is listed.
* **Limit stated plainly:** an agent that has stopped cannot report itself; the age of the last success is computed from the clock whenever the monitor runs (at the end of each capture, by hand, or from a dashboard view). Today's `health.json`: no warnings. The existing ledger `health.json` (hourly snapshots, pre-deadline orchestrator) is separate and unchanged.
* Tests: `tests/test_stage6_scripts.py::test_archive_monitor_flags_missing_failed_and_stale`.

## 4. Open items
Verify one capture-agent firing under launchd (first scheduled fire :42 after installation); exercise `forward/leaderboard.run` on GW14 once final (it needs `ELITEFPL_LEDGER_DIR` as the launchd jobs have it); acquire the historical snapshots when power returns.
