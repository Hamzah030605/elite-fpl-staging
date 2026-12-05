# Session scripts, 2026-12-04 to 2026-12-05 (GW14 decision work)

Copied from the session scratchpad so the analysis is reproducible. All are read-only analysis: none writes to an FPL account, and none reruns the pipeline. Run them from the repo root (`~/elite-fpl-staging-2`) with `.venv/bin/python scripts/v8/session_2026-12-05/<name>.py`: they read `data/processed/v2/*` and the saved decision-run ledger at `~/elite-fpl-ledger-gw14-tonight/` (production `projections.parquet`, candidate archive) and write under `docs/v8/stage8/`.

Six scripts (`alt2.py`, `ladder.py`, `swaps.py`, `cur.py`, `cfg.py`, `ev_vs_jackson.py`) were edited only to find their sibling scripts relative to their own location. The other files are unedited copies; the `.sh` job runners and `refresh_failure_test*.py` still contain absolute scratchpad paths (`/private/tmp/...`): they are historical records of how the overnight jobs were run, not portable.

## GW14 final team and verification (final-answer chain)
* `alt.py`: saved-forecast Free Hit solves on live prices (control, D4, avg, consensus, structural, ridge, retain-four, no-chip) cross-scored under every engine. `alt2.py`: balanced squad variants and pairwise differences with uncertainty. Other scripts execute the first part of `alt.py` (up to the line `A = [385`) to reuse its setup.
* `autosub.py`: automatic-substitution-aware expected points from saved forecasts (archive-calibrated chance of playing, FPL substitution rules, paired draws); `DNP_SCALE=0.5` halves the no-play risk. `cfg.py`: best XI, bench order and captain per squad. `cur.py`: same metric for the no-chip squads.
* `final_verify.py`, `livecheck2.py`, `verify2.py`: live price, availability and legality checks; selling-price derivation check; free-transfer replay inputs.
* `ladder.py`, `swaps.py`: fallbacks if the app shows the squad over budget.
* `horizon.py`: end-of-GW19 squads and GW20-24 continuation from the saved H2 plans. `ev_vs_jackson.py`: Evanilson versus N.Jackson.

## Model tests (archive, read-only)
* `modeltests.py`, `modeltests2.py`: price band, minutes share, fixture favourability, value-pick calibration. `blend.py`: data-optimal structural/ridge blend weight. `players.py`: player-by-player comparison table.

## Earlier GW14 work (overnight)
* `isak.py` (Isak forced into the Free Hit squad), `live_final.py` and `tav_ahoka.py` (Tavernier versus Ahoka with the exact-substitution simulator; note `live_final.py` calls `project()` on a live snapshot), `live_check.py`, `tonight.py`.
* `compare.py`, `k_team.py`, `chal.py`, `g_doc.py`, `s46_d.py`, `dgw.py`, `dgw2.py`, `diag.py`, `world_check.py`, `ab_compare.py`, `announced.py`, `rehearse.py`: earlier-stage helper scripts copied unchanged; not individually described here (read the file header or the Stage 5-8 reports).

## Job runners and tests (historical)
* `chain.sh`, `chain2.sh`, `chain3.sh`, `frozen_dev.sh`, `tonight_chip.sh`, `morning_final_chip.sh`, `watch_*.sh`: AC-gated queues and watchers used on 2026-12-04/05. `apptest*.py`, `refresh_failure_test*.py`: dashboard refresh checks.

## Caveats
* The auto-substitution model is a light one (independent appearances); see `docs/v8/GW14_FH_ROBUSTNESS_REVIEW.md`.
* Results of these scripts are in `docs/v8/stage8/gw14_*.json`.
