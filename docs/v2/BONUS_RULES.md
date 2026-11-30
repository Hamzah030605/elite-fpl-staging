# Bonus points in 2026/27: what is official, what is exact, what is predictive

## 1. What the official source says (read verbatim, 2026-11-30)
Premier League, "All you need to know about changes to FPL for 2026/27" (31 Jul 2026), section *Tweaks to Bonus Points System*:

> Some tweaks have been made to the BPS for 2026/27 to reduce overlap with defensive contribution points and improve the
> bonus-point prospects of goalkeepers, full-backs and attacking players.

The page publishes **no BPS weights or formula**. Two related facts from the same page: projected bonus points are now shown
live after 20 minutes of each match, and the gameweek "lockdown" (scores final) moved to 09:00 UK time the day after the last
match. Consequence for this project: a score read before lockdown is provisional, and `shadow score` marks it so.

## 2. Exact scoring reconstruction (independent of the BPS formula)
A player-match total is rebuilt from its components using the observed `bonus`, so the BPS change cannot affect it. Result:
every archived player-match reconstructs exactly (docs/v2/pit_audit.json, P4) and 600/600 public manager-weeks reproduce the
official score (docs/v2/scoring_reconciliation.json). The 2026/27 archive rebuilt from the live feed has the same property.

## 3. Predictive bonus modelling (what can go wrong)
The expected-bonus component of the projection (`c_pts_bonus`) was fitted on earlier seasons. Its calibration by position,
one-week-ahead, players with an expected 30+ minutes (docs/v2/bonus_calibration.json; bias = actual minus predicted bonus points
per player-gameweek, 95% interval by resampling gameweeks):

| season | GK | DEF | MID | FWD |
|---|---|---|---|---|
| 2023-24 | -0.065 [-0.110, -0.020] | -0.032 [-0.048, -0.013] | +0.001 [-0.014, +0.016] | -0.040 [-0.089, +0.006] |
| 2024-25 | -0.071 [-0.115, -0.023] | -0.032 [-0.048, -0.015] | -0.008 [-0.023, +0.007] | +0.037 [-0.021, +0.099] |
| 2025-26 GW3-12 | -0.062 [-0.110, -0.003] | -0.000 [-0.039, +0.042] | +0.005 [-0.035, +0.039] | -0.137 [-0.256, -0.010] |
| **2026-27 GW3-12** | **+0.049 [-0.011, +0.122]** | -0.037 [-0.070, -0.004] | -0.018 [-0.051, +0.015] | +0.052 [-0.069, +0.187] |

Reading: goalkeepers moved from over-predicted (about -0.065 in three seasons) to under-predicted (+0.049), a swing of about
+0.11 points per goalkeeper-gameweek that points the way the official note describes, but the 2026/27 interval includes zero
and the sample is 209 goalkeeper-gameweeks. Raw bonus per 90 shows the same direction (GK +67%, interval -6% to +194%; DEF -16%,
MID +2%, FWD +6%; docs/v2/bonus_shift.json). The effect on a forecast is small (a bonus point is worth one point and a goalkeeper
averages about 0.25 per gameweek), so no recalibration is applied. **Recommendation:** keep the model unchanged, re-run
`scripts/v2/bonus_calibration_check.py` at GW20 and GW30, and recalibrate the goalkeeper and defender intercepts only if the
interval then excludes zero. Full-backs cannot be separated from centre-backs in this archive; that is a limitation.
