# Reproducing the Stage 1 and Stage 2 results

All commands run from `~/elite-fpl-staging-2` with its own virtual environment (`.venv/bin/python`).

| What | Command | Output |
|---|---|---|
| Chip free-transfer rule from public histories | `scripts/v2/verify_chip_ft_rule.py` | `docs/v2/rule_verification.json` |
| Scoring/auto-sub/captain reconciliation vs FPL | `scripts/v2/verify_scoring_against_public_data.py 50` | `docs/v2/scoring_reconciliation.json` |
| Point-in-time and scoring audit of the archives | `scripts/v2/audit_point_in_time.py` | `docs/v2/pit_audit.json` |
| Player-pool pruning audit | `scripts/v2/audit_pool_pruning.py` | `docs/v2/pool_pruning_audit.json` |
| Forecast baselines, nested blend weight, power | `scripts/v2/run_forecast_baselines.py` | `docs/v2/forecast_baselines.json`, `data/processed/v2/forecasts_v2.parquet` |
| Policy (season-simulation) baselines | `scripts/v2/run_policy_baselines.py` | `docs/v2/policy_baselines.json` |
| Counterfactual decision pilot | `scripts/v2/run_counterfactual_pilot.py` | `docs/v2/counterfactual_pilot.json` |
| Forward-test snapshot (news, prices, fixtures) | `ELITEFPL_LEDGER_DIR=~/elite-fpl-ledger .venv/bin/elitefpl snapshot` | `~/elite-fpl-ledger/` |
| **Stage 2** enriched point-in-time frame (four seasons) | `scripts/v2/build_stage2_frame.py` | `data/processed/v2/stage2_frame.parquet` |
| Controls (ridge, ensemble, baselines) and proof they equal Stage 1 / production | `scripts/v2/stage2_controls.py` | `docs/v2/stage2/controls_replication.json` |
| A fixture-aware ridge | `scripts/v2/exp_a_fixture_ridge.py` | `docs/v2/stage2/expA_{dev,holdout}.json` |
| B top-end calibration | `scripts/v2/exp_b_topend_calibration.py` | `docs/v2/stage2/expB_{dev,holdout}.json` |
| C captaincy model and the naive-PPG investigation | `scripts/v2/exp_c_captaincy.py` | `docs/v2/stage2/expC.json` |
| D expected minutes (distribution, suspensions) | `scripts/v2/exp_d_minutes.py [--no-holdout]`, `exp_d_decomposition.py` | `docs/v2/stage2/expD*.json` |
| E Monte Carlo calibration | `scripts/v2/exp_e_old_mc.py` then `exp_e_monte_carlo.py --mode=ens [--no-holdout]` | `docs/v2/stage2/expE*.json` |
| F bench-aware lineup optimisation | `scripts/v2/exp_f_bench_aware_xi.py [--no-holdout]` | `docs/v2/stage2/expF*.json` |
| Transfer-decision counterfactual for the finalists | `scripts/v2/run_stage2_counterfactual.py` | `docs/v2/stage2/counterfactual_stage2.json` |
| Bonus calibration by position | `scripts/v2/bonus_calibration_check.py` | `docs/v2/bonus_calibration.json` |
| Shadow run (production + staging, frozen information) | `.venv/bin/elitefpl shadow run` | `~/elite-fpl-ledger/shadow/` |
| Candidate forecasts for the next gameweek | `.venv/bin/elitefpl candidates run` | `~/elite-fpl-ledger/candidates/` |

Every holdout read is logged in `docs/v2/holdout_registry.json` (the registry refuses a second read of an identical configuration;
an unchanged re-read is flagged `repeat`; a re-run after a bug fix is a new configuration carrying a `note`).

Determinism: bootstrap and Monte Carlo steps use fixed seeds. The optimiser is a time-limited MILP (HiGHS) with a
relative gap of 0.1-1%, so two runs can pick different near-tied plans; objective values agree to within the gap.
Inputs that live outside git (and must be preserved for exact reproduction): `data/processed/models/ridge_form.pkl`
(sha256 begins `4fc0662bb0942395`), `data/processed/backtest/forecasts_all.parquet`, and the archives under
`data/raw/vaastav/`.
