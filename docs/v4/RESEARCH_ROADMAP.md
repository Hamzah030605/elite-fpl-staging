# Research roadmap (written 2026-12-04, after Stage 4 experiments S4.1-S4.6)

Ranking is by **expected realised points per season** (a squad plays 38 gameweeks), then strength of evidence, cost, data availability and risk of introducing bias. An estimate is written as *unavailable* when
nothing measured supports a number. Orders of magnitude marked "order" are bounds from measured quantities, not forecasts of gains.

The sobering context: every forecast improvement tested so far changes ensemble RMSE by 0.1-0.8% and the best of them moves captain/lineup points by amounts below the minimum detectable effect (about 1 pt/GW for
captaincy, 3-4 pts/GW for season paths). Real progress is therefore (a) removing *measured systematic* biases, which can be shown at forecast level with large samples, and (b) accumulating prospective evidence.

## A. Opportunities, ranked

| # | Opportunity | Evidence | Order of points / season | Data | Cost | Bias risk | Next step |
|---|---|---|---|---|---|---|---|
| 1 | **Double-gameweek calibration.** Ensemble under-forecasts two-fixture players by +0.46 pts (+11%) [+0.14, +0.74], starters +0.86 (+15.6%); same sign in three seasons and all positions (12 DGWs) | measured (audit, S4.7); single-fixture starters are unbiased (+0.03) | order 2-10: lifts DGW players in transfer and chip (BB/TC) choices; unproven at decision level | have (frame) | low: a DGW multiplier or a fixture-count feature fitted walk-forward | small sample of DGWs (12); selection risk | S5.1: walk-forward estimate of a DGW scaling per component (minutes second-match factor 0.93; ridge nfix interaction); evaluate forecast-level, then bench-boost/TC timing replay |
| 2 | **Chip timing under uncertainty** (adaptive vs fixed; WC/FH not yet studied) | S3.5 descriptive: BB fixed 9.5 vs adaptive 13.7 vs average week 12.3 vs oracle 28.7; TC 8.5/11.0/7.1/19.0 (six windows each) | order 5-15 (the whole chip pool is worth about +20 over no chips; the oracle gap is large) | six windows per chip per half: almost none | medium (rolling DP / regression MC) | high (overfitting six points) | design only until the news ledger and more seasons exist; use calibrated simulator for stress tests, not for claims |
| 3 | **Returning-player minutes** (a dedicated returner state in the minutes model) | measured (S4.6): control understates returners' start rate by 0.18 [0.12, 0.24] and 60+ by 0.22; D4 halves the minutes bias (15.6 -> 7.4 min) but does not remove it; regulars over-forecast by 3.8 pp | order 1-5 (about 2 returners per gameweek, +0.45 pts each, few matter to a given squad) | have | low | low | S5.2: add a "games since a >=3-match absence" feature/state to D (new version D5), compare on the returner cohort and overall |
| 4 | **Exact bench-aware XI / captain** (Experiment F; replaces hand-set bench and vice weights) | model-implied +0.31-0.39 pts/GW; realised +0.27 dev, -0.42 holdout, both CIs include 0 | order 10-15 if the model-implied gain were real (it is not established) | have; prospective archive running | done | medium | continue the prospective test; no further tuning |
| 5 | **Prospective evidence machinery** (automatic per-gameweek scoring and challenger refresh) | operational gap: challenger is one gameweek stale; scoring is manual | 0 directly; unlocks every promotion decision | have | low | none | S5.3: scheduled `candidates score`, `shadow score`, `challenger train` after each lockdown, with version bump rules |
| 6 | **Assist-rate finishing blend** (phi = 0.5) | S4.2: +0.0033 log-lik, every season, forwards; downstream RMSE -0.04%, top-end bias -25 to -45% (dev); captain/lineup unmeasurable | order 0-3 | have | trivial | low | fold into the next challenger version (D5) rather than promoting alone |
| 7 | **Calibrated marginals + coherent event dependence** (joint simulator) | S3.4 coherent but means not recalibrated; E calibrated marginals without dependence | 0 for mean-based decisions; improves P(best), regret and chip-variance reporting | have | medium | low | S5.4: combine E's marginals with the event simulator's dependence; validate PIT and teammate correlations |
| 8 | **Value of waiting / information** | none: 4 days of hourly news archive | unavailable | news ledger started 2026-11-30 | medium | high | revisit after about 6 gameweeks of archive; measure how often a flagged status changes between early week and deadline |
| 9 | **Price model** | S4.4 (below): shadow price of budget and an oracle timing bound | bounded by S4.4 | have prices and transfer counts | medium | medium | decide from the S4.4 bound |
| 10 | **Team strength from betting odds** | audit: odds beat the model by 0.010-0.017 log-lik per team-match, larger than any tuning gain (S4.1: <= 0.002) | unavailable (policy test in the earlier audit was underpowered) | no live odds feed | needs a data source | low | only if a legitimate live odds source is available; not pursued |
| 11 | **Hierarchical Bayesian minutes / availability** | D4 already captures most measured minutes gain | order 0-2 beyond D4/D5 | availability history absent | high | medium | defer; superseded by #3 |
| 12 | **Chip dynamic programming / scenario trees** | cannot be validated with 6 windows | unavailable | - | high | very high | do not build until #8 and more seasons exist |

## B. Items closed by Stage 4 (no further effort warranted now)
* Team-goal model tuning (decay, xG weight, ridge penalty): settings at a flat optimum; Dixon-Coles rho = 0.000 (S4.1).
* Actual-goal (finishing) blend for goal rates: no gain, hurts in later seasons (S4.2).
* Solver time limit: pipeline limit (240 s) is sufficient on a quiet machine; the loss seen on 2026-12-04 came from concurrent pipelines (S4.3, S4.3c).

## C. Sequencing
1. S5.3 (evidence machinery) first: it is cheap and every later claim depends on it.
2. S5.1 + S5.2 + #6 as one new frozen challenger version (D5), evaluated forecast-level on development data, then archived prospectively next to D4 (D4 stays frozen).
3. #7 for honest uncertainty display; #2 design work using the simulator.
4. #8 and #9 as the ledger grows.
Each experiment is pre-registered in `EXPERIMENT_REGISTRY.md` before it is run.
