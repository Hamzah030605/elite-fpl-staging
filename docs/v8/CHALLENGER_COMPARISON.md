# Integrated challenger comparison (Stage 8, Experiment AE)

Pre-registered (Stage 8 AE). **Status: nothing is promoted; the integrated comparison is staged for after GW14.** Contenders: incumbent control, D4 (frozen), D5 (frozen), D6 (archived from GW15), and any justified D7 (none exists). Identical rows and the same optimiser; ablations to isolate each component; an untouched evaluation block (prospective gameweeks from GW14 are the only block no analysis has seen); the number of looks at 2023-24 to 2025-26 is acknowledged as a research-level overfitting risk, so **promotion rests on replication seasons or prospective gameweeks, never on the development seasons**.
**What is known now (historical, lead 0, 38,556 player-gameweeks, 2023-24 to 2025-26; Stage 6/7):**
| | RMSE | MSE minus control [95%] | Captain top-3 minus control | Transfer top-5 minus control |
|---|---|---|---|---|
| Control | 2.7072 | | | |
| D4 (stack) | 2.6971 | -0.0541 [-0.0797, -0.0252] | -0.05 [-0.38, +0.28] | -0.06 [-0.53, +0.42] |
| D5 | same decisions as D4 (forecast correlation 0.9997) | not separately historical-tested at lead 0 | | |
| D6 (market blend) | 2.7039 | -0.0180 [-0.0299, -0.0065] | +0.06 [-0.07, +0.21] | +0.13 [-0.24, +0.49] |
**No contender shows a decision-level gain;** D4 and D6 improve squared error. Multi-week chip, hit and net cumulative points comparisons need full-horizon forecasts, which only the control and structural forecasts have; D4, D5, D6 are lead 0 to 4 (D6: lead 0 only), so for them the sequential comparison is limited to short-horizon policies (H1). Computational cost: control (one projection plus ridge), D4/D5 (about two minutes of fitting once, seconds to apply), D6 (one extra projection, about 10 seconds).
**Promotion criteria (restated):** D4/D5: not promoted (frozen; discussion needs ten scored gameweeks plus decision-level gains); D6: `D6_MODEL_SPECIFICATION.md` section 3; D7: W2 section 3. A forecasting gain without a decision gain is never a promotion. **Credible remaining improvement across all contenders combined: under 0.3 points per gameweek on current evidence.** Retain the incumbent.
