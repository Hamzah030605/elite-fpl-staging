# Ledger contamination incident, 2026-12-11 (audit, repair, prevention)

## What happened
At 18:51 UTC the staging unit-test suite was run in a shell that had `ELITEFPL_LEDGER_DIR=~/elite-fpl-ledger` exported (it had been exported earlier in the same command line for the decision pipeline). The ledger tests resolve their location through `ledger_dir()`, which gives the environment variable precedence, so they wrote into the **live** ledger. Four tests failed (they found the real data they did not expect). Nothing was running from a scheduled job; the owner's account and the production repository were not involved.

## Exactly what the tests wrote or changed (found by listing everything newer than 18:49:30 UTC)
Created (all synthetic: dates in January/March 2026 and "GW7" 2 October 2026, none of which exist in the real ledger that starts on 2026-11-30): `deadline/GW7/` (2 archives), `fixtures/` (3 parquet), `news/` (3 parquet), `runs/` (3 folders), `squad/` (1 json), a new `scores/` folder (1 file); 12 test rows appended to `news/index.csv`; 6 simulated-failure lines in `logs/snapshot.log` (18:51:35).
Overwritten (shared state): `health.json` (it claimed the next deadline was GW7, 2 October, with a network error), `fixtures/latest.hash`, `squad/latest.hash`. `health.json` is read by the scheduled pre-deadline job, so tomorrow's run would have idled had the hourly job not rewritten it; the hourly job would have repaired it at 19:07 UTC.
No pre-existing real archive was overwritten: the synthetic names do not collide with any real stamp.

## Repair (18:52-18:55 UTC)
The synthetic files were removed by an explicit allowlist (no wildcards); the 12 test rows were removed from `news/index.csv` (a copy of the polluted file was kept); the real snapshot job was run, which rewrote `health.json` (next event 15, deadline 2026-12-12 13:30 UTC) and both hash pointers and wrote one new, real archive of each kind; `last_deadline_capture` was restored to its true value (2026-12-05T10:07:02, printed earlier the same day) and the two test-only fields (`last_failure_at`, `last_error`) were removed. The log lines are kept (logs are append-only) with a note line beside them.

## Verification (scripts/v8/ledger_audit.py, results in docs/v8/stage8/ledger_audit_2026-12-11.json)
* 138 files in the manifests of runs, deadline and shadow archives re-hash correctly; 8 files in the candidate-archive manifests too.
* 189 of 189 written news snapshots match the content hash recorded at capture time in `news/index.csv`; none missing; none without an index row.
* The squad and fixture `latest.hash` pointers match the newest archives; all 80 squad files parse.
* Only synthetic rows were removed from the news index (207 rows before, 197 after: 12 removed, 2 real added by the hourly jobs since).
* No file with a stamp older than the incident was modified in the window (every touched file is a shared pointer, an external-capture file, a report copy, or a new archive written by a real job); no sealed record is writable.
* The experiment backup (`~/elite-fpl-backups/gw14-preexperiment-2026-12-04`) matches its own SHA256SUMS; it is the 16:15 UTC run, not the 16:49 freeze, so only its data-independent files (4 of 4) can be, and are, byte-identical to the ledger's shadow record; run outputs differ by design.
* Limits: there is no Time Machine or other backup of the ledger on this Mac, and historical squad and fixture archives carry no per-file hash (only the latest does); for those the evidence is that nothing with an older stamp has a modification time inside the window. The 138-file manifest count equals the count before the incident.

## Prevention (fail closed; tests/test_safety.py)
1. `src/elitefpl/safety.py` is called from the code that resolves the ledger (`ledger_dir()`) and the shadow work area (`shadow_work()`): in a test process (`PYTEST_CURRENT_TEST`, `ELITEFPL_UNDER_TEST`, or `pytest` imported) any location that is the live path, lies under a directory carrying a `.LIVE_LEDGER` / `.LIVE_STATE` marker, or is outside the system temporary directory and the repository data directory raises `LiveStateProtected` **before anything is created**. It does not depend on how the process was started and applies to child processes of a test. Outside test processes nothing changes.
2. Marker files `~/elite-fpl-ledger/.LIVE_LEDGER` and `~/elite-fpl-shadow-work/.LIVE_STATE` (read-only) mark the live locations independently of their path.
3. `tests/conftest.py` removes the two variables for every test and at session start (belt and braces).
4. Regression tests: inherited variable pointing at a marked live ledger (refused, nothing created), at a subdirectory of it, at the real live paths (refused, mtime unchanged), at an unknown location (refused, not created), a child process of a test, the CLI `snapshot` command in a test child, production processes unaffected, and the markers present.
5. Proof: the full suite (240 tests) was run with a marked fake-live ledger and shadow area exported: nothing was written to either, and the real ledger was untouched.
Rule for humans: never export `ELITEFPL_LEDGER_DIR` or `ELITEFPL_SHADOW_WORK` in a shell that runs pytest (the code now refuses, but the habit costs nothing).
