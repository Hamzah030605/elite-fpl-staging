# GW14: production against DEV/staging, same frozen data (2026-12-05 00:30 UTC)

Naming: "production" = the production repository's pipeline; "DEV/staging" = the staging repository's pipeline (control engine with unrestricted pools) plus the integrated challengers. All three weekly plans below were produced by the existing orchestrator from **one frozen information set (2026-12-04 23:26:40 UTC)**; nothing was modified, no new model was run. **Pending (needs mains power, starts by itself):** the Free Hit versus no-chip optimisation through GW19 re-run on that frozen data for the control engine and for the D4 challenger's forecasts (`docs/v7/stage7/h2_*_frozen_control.json`, `*_frozen_d4.json`).

## Does DEV independently recommend Free Hit or no chip?
* **Neither pipeline's weekly plan plays any chip** (production, staging control and D4 all: chip none). Free Hit does not come from the weekly pipelines; it comes from the dedicated chip study.
* **Their independent coordinated chip-schedule searches (35 fixed schedules over GW14-19, objective gain against no chips) rank a GW14 chip above no chip:**
| First action in GW14 | Production search | DEV/staging search |
|---|---|---|
| Wildcard (best schedule WC14, TC15, BB17, FH19) | **+21.84 (rank 1)** | **+21.94 (rank 1)** |
| Free Hit (best schedule WC16, FH14, TC15, BB17) | +21.45 (rank 3) | +21.52 (rank 3) |
| No chip in GW14 (best schedule WC16, FH19, TC15, BB17) | +20.69 (rank 7) | +20.79 (rank 8) |
| Triple Captain in GW14 | +20.32 (rank 9) | not in the top ten |
| Bench Boost in GW14 | not in the top ten | +20.53 (rank 10) |
Free Hit in GW14 leads the best no-chip-in-GW14 schedule by +0.76 (production) and +0.73 (DEV/staging), inside both searches' solver tolerance (up to 1.77 objective points; production's search solved 33 of 35 schedules, staging's 35). The dedicated study (same ensemble forecasts, tighter bounds, every completion screened) gives +0.88 and ties the Wildcard with the Free Hit. **So DEV does not "recommend" the Free Hit in its weekly plan; its own chip search ranks Wildcard first, Free Hit second, no chip behind them, and all three within the solver's tolerance.** The single-week Free Hit scan (best unconstrained eleven against keeping the squad, GW14) is +2.18 (production) and +2.56 (DEV/staging) expected points.

## Weekly plans, side by side (same frozen data)
| | Production | DEV/staging (control) | D4 challenger |
|---|---|---|---|
| Chip | none | none | none |
| Transfers | Van Hecke out, Hill in | Van Hecke out, Hill in | **Thomas out, Hill in** |
| Free Hit squad | not recommended | not recommended | not recommended |
| Starting XI | Verbruggen; De Cuyper, Gabriel, Hill; Barnes, Wirtz, Gibbs-White, Tavernier; Haaland, Calvert-Lewin, Evanilson | identical | Verbruggen; De Cuyper, Gabriel, Hill; Tavernier, Gibbs-White, Wirtz, Barnes; Evanilson, Calvert-Lewin, Haaland |
| Bench, in order | Kinsky, Gomez, Thomas, Diop | identical | Kinsky, Gomez, **Van Hecke**, Diop |
| Captain / vice | Haaland / Gabriel | Haaland / Gabriel | Haaland / **Calvert-Lewin** |
| Expected GW14 points | 54.51 | 54.51 | 54.28 (on D4's own forecasts) |
| 8-GW plan objective (decayed; own scale per engine) | 328.2 | 328.2 | 324.85 |
| Solver gap, recommended plan | not recorded (production lacks the diagnostics) | within gap, 1.11 points (0.34%) | within gap, about 1.6 points (0.49%) |
| Chip schedule through GW19 (search) | WC14, TC15, BB17, FH19 (+21.84) | WC14, TC15, BB17, FH19 (+21.94) | **not computed by the existing pipeline** (the challenger path solves weekly plans only) |
**Production and DEV/staging control are the same forecasts and give the same weekly plan.** They differ only in how the solver's player pool is restricted (production's chip search prunes the pool, staging's rebuild solves use all players), which moves the Wildcard's single-chip gain (+2.18 against +3.35) and the schedule values by about 0.1.
**Dedicated study, control forecasts (identical inputs, one snapshot taken 13 minutes after the freeze):** Free Hit 369.62 against no chip 368.73 cumulative expected points GW14-19 (+0.88), Free Hit schedule FH14, TC15, WC16, BB19, GW14 expected points 56.4 against 53.8 (roll the free transfer) or 54.5 (the production weekly plan).

## Why the forecasting models differ, and what it does to the decision (GW14 expected points of fixed lineups under each model, from the immutable candidate archive of the same run)
| Lineup | control (production) | structural | A1 | D4 | D5 |
|---|---|---|---|---|---|
| Free Hit eleven, captain doubled | 56.37 | 60.88 | 57.10 | 57.82 | 57.80 |
| No chip: production weekly plan | 54.51 | 55.00 | 54.30 | 54.28 | 54.33 |
| No chip: study plan (roll the transfer) | 53.81 | 53.62 | 53.41 | 53.04 | 53.08 |
| **Free Hit minus production weekly plan** | **+1.86** | +5.88 | +2.80 | **+3.54** | **+3.47** |
* **Every forecast model puts the Free Hit eleven ahead for GW14**, and the challengers (D4, D5) and the structural model put it further ahead than the production ensemble does. Caveat: the Free Hit eleven was chosen under the control forecasts, so under a challenger's forecasts the best Free Hit eleven could differ, and a GW14-only comparison is not the cumulative decision (the Free Hit uses up a chip that the no-chip path plays later). The cumulative comparison under D4 is the pending run.
* **Why they differ.** The structural model is the most extreme (it has no form component and values the Free Hit squad's new names highly: Hill 5.02, Trafford 4.10, B.Fernandes 6.45); the production ensemble averages it with the ridge form model (Hill 4.43, B.Fernandes 5.70), which shrinks those. D4 adds a three-class minutes model: it expects Van Hecke to play fewer minutes (58.5 against Thomas 66.3; Van Hecke 3.35 against the control's 3.72), moves a bench-defender decision (it sells Thomas rather than Van Hecke), and prefers Calvert-Lewin (4.97) to Gabriel (4.56) as vice-captain where the control has Gabriel 4.66, Calvert-Lewin 4.60. D5 is almost identical to D4 (correlation 0.9997 across players) and is not an optimiser input in the pipeline (archive only).
* **Effect on the recommendation:** the Thomas-or-Van Hecke and Gabriel-or-Calvert-Lewin differences are the known ties (at most 0.53 points, the solver's and the forecast's resolution) and do not change the chip decision. For the chip decision, the model differences all push in the same direction (towards the Free Hit), which makes the sign of the preference robust across engines; its size (0.9 control, larger under the others) is still small against outcome noise.

## What is not established yet
The D4 engine's own cumulative GW14-19 Free Hit versus no-chip optimisation and the frozen-data re-run of the control engine (queued; about 30 minutes on mains power). Until they finish, the statement "DEV independently prefers no chip" is false (it plays none in its weekly plan, but its chip search prefers a chip) and the statement "DEV independently recommends the Free Hit" is unproven (it ranks the Wildcard first).
