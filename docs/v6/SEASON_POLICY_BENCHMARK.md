# Full-season policy benchmark (Stage 6, Experiment R)

Pre-registered in `docs/v4/EXPERIMENT_REGISTRY.md` (Stage 6, R). Same machinery and paths as Experiment S (`scripts/v6/s_oracle.py`). Evidence class: **simulation on the historical archive**. **Status: partly complete.** The three forecast-source policies and the hindsight bound ran as part of S; the horizon and simple-forecast policies are queued behind AC power (`--specs R`, about 8 minutes) and **have no results yet; absence of results is not evidence.**

**Hypothesis.** The incumbent is not beaten by simple alternatives sharing its information. **Baseline.** Incumbent: H = 3, decay 0.9, archived 50/50 ensemble. **Paths.** Seasons 2024-25 and 2025-26, start gameweeks 3, 14, 25 (36, 25 and 14 decisions), six paths per policy, shared start squads, identical information at each deadline, real prices, free transfers, hits and automatic substitutions. Frozen D4 and D5 have no multi-week historical forecasts (their archives are lead 0), so they are **not** in this benchmark; they are compared prospectively and at forecast level.
**Results so far (points per gameweek, mean over six paths; difference against the incumbent with a block-bootstrap interval):**
| Policy | Points per path (mean) | Points per gameweek | Hits | Transfers | Captain points | Difference vs incumbent |
|---|---|---|---|---|---|---|
| Incumbent (ensemble) | 1,464 | 58.93 | 0.5 | 25.2 | 179 | |
| Ridge-only forecast | 1,464 | 58.90 | 0.3 | 25.3 | 182 | -0.01 [-2.18, +2.14] (3 / 6 paths better) |
| Structural-only forecast | 1,385 | 55.10 | 4.0 | 29.0 | 163 | **-3.19 [-5.13, -1.25]** (1 / 6) |
| Hindsight (realised points known) | 2,584 | 103.19 | 25 | 50 | 432 | +44.81 (diagnostic upper bound only) |
* **The ensemble is worth about 3 points per gameweek over the structural model alone (about 115 a season) and is indistinguishable from ridge alone.** The ranking agrees with forecast-level RMSE (lead 1: ensemble 2.7072, structural 2.7266). The blend's value over the stronger component is not detectable here (-0.01 [-2.18, +2.14]), consistent with Experiment Q: the mixing weight is flat.
* **Power statement.** Six paths over two seasons resolve differences of roughly 2 to 4 points per gameweek (the block-bootstrap half-widths above); three seasons of paths cannot resolve effects below about 110 to 150 points per season (validation protocol). **This benchmark is a check against gross failure and a ladder, not a basis for promoting a change.**
**Queued (no results yet):** greedy one-week (H = 1), rolling H = 5, and the incumbent on simple fixture-based forecasts (fixture-adjusted and shrunk points per game). **Cost:** about 30 seconds per path for H = 3, 2 minutes for H = 5. **Limitations:** two seasons; overlapping paths within a season share outcomes; D4/D5 excluded for lack of multi-week archives; chips are not played in any path (a chip benchmark is Experiment H).
**Recommendation:** none beyond the ranking above; incumbent retained.
