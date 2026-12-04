# Chip policy analysis (Stage 5, Experiment H)

Pre-registered in `docs/v4/EXPERIMENT_REGISTRY.md` (Stage 5, H). Live state: entry 5804101 at the GW14 deadline (11:00 UTC on 2026-12-05), all four first-half chips available (Wildcard, Free Hit, Bench Boost, Triple Captain), none played.
Data for the live part: the chip-schedule search of the 18:04 UTC refresh on 2026-12-04 (35 solved schedules over GW14-19, 0 failed; every solve `within_gap`, largest remaining bound gap 1.76 objective points). Raw rows: `docs/v5/stage5/h_live.json`, `h_windows.json`.
**Nothing is activated and nothing is promoted by this analysis.**

## 1. Rules (re-verified 2026-12-04)
| Rule | Source | Status |
|---|---|---|
| Two sets of four chips; first set must be played before the GW19 deadline, 13:30 GMT on Saturday 2 January; cannot be carried over | Premier League, "What's happening with FPL chips in 2026/27" (dated 20 Jul 2026), read in full | official |
| One chip per gameweek | same page | official |
| Free Hit cannot be played in GW1; a GW19 Free Hit prevents the second set's Free Hit in GW20 | same page | official (the solver and the independent validator enforce it) |
| Chip windows: Wildcard 2-19 / 20-38, Free Hit 2-19 / 20-38, Bench Boost 1-19 / 20-38, Triple Captain 1-19 / 20-38 | FPL API `bootstrap-static` `chips` | official data feed; matches the implementation |
| Saved free transfers are kept after a Wildcard or Free Hit (no +1 added that week); up to five can be rolled | **not stated** on the chips page; a search-engine summary claimed it, the page does not say it | **empirically supported, not officially confirmed** (public histories: 0 of 19 discriminating manager-weeks mispredicted; the alternative rules 5/19 and 14/19) |
Bench Boost counts all 15 players; Triple Captain triples the captain's points (the page gives no further restriction).

## 2. The schedule: no blank or double gameweek exists in the window
Fixtures for GW14-24: every gameweek has 10 fixtures and every club plays once; no unscheduled fixtures. In the three seasons of the archive no double gameweek fell in the first-half chip window (they occurred in GW24-37). Hence there is **no timing signal from the fixture list**, and the forecast gain of a chip is almost the same in every week.

## 3. Live results (objective points, undiscounted, over GW14-19; no-chip baseline 347.47)
Single-chip gain by week of play (chip played once, other chips unused):
| | GW14 | GW15 | GW16 | GW17 | GW18 | GW19 | spread across weeks |
|---|---|---|---|---|---|---|---|
| Wildcard | **3.35** | 1.59 | 0.92 | -0.05 | -0.45 | 0.86 | 3.80 |
| Free Hit | 0.77 | 0.97 | -0.45 | 0.27 | -0.40 | 0.91 | 1.42 |
| Triple Captain | 5.82 | **6.48** | 6.14 | 6.00 | 5.90 | 5.81 | 0.67 |
| Bench Boost | 12.15 | **12.55** | 12.1 | 12.4 | 12.1 | 12.0 | 0.51 |
* **Bench Boost is the dominant lump (about 12 points) and is worth the same in every week** (spread 0.51, below the solver gap). Triple Captain about 6 points, spread 0.67. Wildcard and Free Hit are small (3.4 and 1.0 at best).
* **Opportunity cost of playing now rather than later** (best later week minus now): Wildcard -1.76 (now is better), Free Hit +0.20, Triple Captain +0.66, Bench Boost +0.40. Apart from the Wildcard, all are inside the tie tolerance (1.76); the Wildcard's absolute gain is 3.35 points, itself within noise (the underlying plan rebuilds seven players).
* **Joint schedules.** Best gain 21.94 points for {WC 14, FH 19, TC 15, BB 17}; the ten best schedules lie within 1.6 points of it (21.94 down to 20.38), inside the 1.76-point solver bound gap: **the search cannot rank them.**
* **Interactions** (joint gain minus the sum of the single-chip gains at the same weeks): -1.21 for the best schedule (the chips compete for the same squad value), +0.94 for {WC 16, FH 14, TC 15, BB 17}; all within the tolerance. There is no interaction large enough to change a decision.
* **Terminal squad value and free transfers.** A free Wildcard or Free Hit week leaves the banked free transfers unchanged (empirical rule), so the cost of using them is mainly the squad they leave behind; Stage 3 (S3.3) found a terminal valuation of the form tried does not improve first moves, so none is imposed.
* **Solver quality.** Every chip solve is `within_gap` (gap at most about 0.6% of the objective); the 480 s limit was not reached.

## 4. Historical test: do other timing policies beat the incumbent's? (sliding six-gameweek windows, template squads)
88 overlapping windows per chip over 2023-24 to 2025-26 (the GW14-19 situation), effective independent windows 27-41. Policies: FIXED (commit at the start), ROLLING (re-plan every deadline: the incumbent), ADAPTIVE (threshold fitted on earlier seasons only), AVERAGE (an arbitrary week), ORACLE (best realised week; an unattainable bound).
| Realised gain per window | Fixed | **Rolling (incumbent)** | Adaptive | Average week | Oracle |
|---|---|---|---|---|---|
| Bench Boost | 12.89 | 12.28 | 12.93 | 12.74 | 23.73 |
| Triple Captain | 9.45 | **9.80** | 7.40 | 7.13 | 15.28 |
Paired differences with the incumbent (95% circular-block-bootstrap interval; minimum detectable effect at 80% power):
* Bench Boost: fixed +0.60 [-0.99, +2.49] (MDE 2.5), adaptive +0.65 [-2.03, +2.97] (MDE 3.6), average +0.46 [-2.23, +3.14]. **No policy, including re-planning, beats an arbitrary week:** the forecast gain of a Bench Boost carries no usable timing information in a window without double gameweeks (all policies capture 52-55% of the oracle, as does the average week).
* Triple Captain: the incumbent beats the adaptive rule by 2.40 [0.20, 4.61] and an arbitrary week by 2.67 [0.92, 4.28]; fixed commitment is indistinguishable (-0.34 [-1.03, +0.43], MDE 1.07). **The incumbent's weekly re-planning has real timing skill for Triple Captain (about +2.7 points per window over a random week).**
* The adaptive threshold (the user-requested "scenario-dependent activation" in its simplest form) is *worse* than the incumbent for Triple Captain and equal for Bench Boost. Limits: template squads, windows overlap, forecasts of the archive, no Wildcard/Free Hit test possible.

## 5. Coordinated recommendation (do not activate anything)
1. **GW14: play no chip.** Every chip's opportunity cost of waiting is within the solver's resolution except the Wildcard, whose gain (+3.4) is too small and too uncertain to justify a seven-player rebuild; the transfer Van Hecke -> Hill (or Thomas -> Hill) is made with the free transfer.
2. **Keep re-planning weekly with the incumbent's rule** (play a chip when the current week is the best of the remaining weeks by the forecasts made at that deadline). This is the policy with measured timing skill for Triple Captain and no worse for Bench Boost than any alternative tested.
3. **Pencilled schedule (illustrative, not binding, all within noise):** Triple Captain in the week its forecast captain gain peaks (GW15 now), Bench Boost around GW17, Free Hit as a use-it-or-lose-it at the end (GW19; note it prevents a second-set Free Hit in GW20), Wildcard only if a squad rebuild is attractive on its own merits. **All four must be used by the GW19 deadline (13:30 GMT, 2 January) or are lost**; the weekly re-plan enforces this by forcing the remaining chips in the last gameweeks.
4. **Information that would change this:** a blank or double gameweek announced inside GW15-19 (none exists now and none occurred in this window in three seasons; if one appears, Bench Boost and Triple Captain move there), or a bench-relevant injury wave.

## 6. Decision on Experiment H
* Baseline (incumbent, weekly re-plan): TC +9.80, BB +12.28 per six-week window historically; live plan gain +21.9 over GW14-19.
* Challengers tested (fixed commitment, adaptive threshold, independent per-chip): **no improvement** (BB +0.6 and +0.65, intervals include 0, MDE 2.5-3.6; TC -0.34 and -2.40).
* Estimated points improvement from changing the chip policy: **none established; 0 (+- the detectable effect of about 1-3.6 points per window).**
* Cost: minutes (reuses the schedule search and the Stage 3 archive). **Decision: reject all alternatives; the incumbent chip policy stays.** Stopping criterion met (intervals include 0 and MDE exceeds the effect of interest).
* Limitations: six-week windows overlap; BB/TC gains from template squads (not optimised preparation); WC/FH untestable historically; uncertainty about future blank/double gameweeks is represented only by the historical base rate (none in this window); no scenario-tree chip model was built (it could not be validated with this data).
