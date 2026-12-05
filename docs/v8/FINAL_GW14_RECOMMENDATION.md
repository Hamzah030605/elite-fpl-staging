# FINAL GW14 recommendation (assembled 2026-12-05 00:10 UTC; read-only, nothing is executed)

Deadline 2026-12-05 11:00 UTC; **649 minutes from now**. Manual submission needs about 20 minutes: submit no later than 10:40 UTC.

## 1. Transfer

**Van Hecke out, Hill in**; free transfers available 1; bank after £1.7m.

## 2. Transfer deductions: **0 points** (0 extra transfers).

## 3. Chip

The pipeline's weekly plan plays **no chip** in GW14.
The tightened-bound chip study (h2_20261204T214317Z.json, data of 20261204T214317Z) ranks first actions by best feasible objective: Free Hit 369.62; Wildcard 369.60; No chip 368.73; Triple Captain 368.56; Bench Boost 368.00.
Its decision under the pre-registered rule: **Free Hit**; strongest alternative Wildcard. Margin over no chip against the conservative upper bound: +0.33 expected points; lead over no chip 0.88.
**If these bounds overlap the mathematical evidence cannot distinguish the alternatives; a margin of a few tenths of a point is a toss-up, not an advantage, and no chip is forced because four remain.**
## DECISION SUMMARY (read this first)

1. **Chip: FREE HIT in GW14.**
2. **Transfers: none to keep permanently; in a Free Hit week you rebuild the whole squad freely and it reverts afterwards, so the free transfer rolls to GW15 (you will have 2; banked free transfers surviving a Free Hit is supported by public histories, 0 of 19 mispredicted, but is not officially stated).**
3. **Complete 15-player Free Hit squad:** XI GK Trafford, DEF Justin, DEF Silva, DEF Hill, DEF Gabriel, MID Wirtz, MID Barnes, MID B.Fernandes, FWD N.Jackson, FWD Calvert-Lewin, FWD Haaland; bench Dubravka, Thomas, Ahoka, Hughes.
4. **Starting XI and formation 4-3-3:** Trafford, Justin, Silva, Hill, Gabriel, Wirtz, Barnes, B.Fernandes, N.Jackson, Calvert-Lewin, Haaland.
5. **Captain Haaland, vice-captain B.Fernandes.**
6. **Bench order (GK first, then outfielders by priority):** 1. Dubravka; 2. Thomas; 3. Ahoka; 4. Hughes.
7. **Expected GW14 points:** 56.4 (includes the captain multiplier; automatic substitutions are handled by the bench ordering, not simulated).
8. **Expected cumulative points through GW19:** solver objective 369.62 (sum of weekly lineup expectations 353.2); Free Hit schedule.
9. **Remaining chip schedule:** FH GW14, TC GW15, WC GW16, BB GW19 (first-half chips expire at the GW19 deadline; weeks other than GW14 are illustrative, re-planned weekly).
10. **Strongest alternative: No chip**, +0.88 expected points worse over GW14-19 (practically insignificant).


## 3b. Free Hit versus no chip on identical fresh inputs

Study `h2_20261204T233926Z_final.json` run from one snapshot of FPL data taken at 20261204T233926Z UTC (the same inputs for both options; the pre-deadline pipeline froze its own inputs later). Horizon GW14 to GW19; free transfers 1, bank £2.4m.

| | Free Hit in GW14 | No chip in GW14 |
|---|---|---|
| Cumulative expected points GW14-19 (solver objective, best feasible) | **369.62** | **368.73** |
| Upper bound (solved set / including unsolved completions) | 369.65 / 369.65 | 368.89 / 369.29 |
| Optimality gap of the best schedule (objective points) | 0.03 | 0.15 |
| Expected points GW14 | 56.37 | 53.81 |
| Remaining chip schedule | FH GW14, TC GW15, WC GW16, BB GW19 | FH GW15, WC GW16, TC GW17, BB GW19 |

**Difference (Free Hit minus no chip): +0.88 expected points over six gameweeks.** Solved-set separation +0.73; against the conservative bound (unsolved completions allowed, interaction term up to 1.93) +0.33.

**Option A: Free Hit in GW14 (complete temporary 15-player squad)**

* Starting XI: GK Trafford, DEF Gabriel, DEF Hill, DEF Justin, DEF Silva, MID B.Fernandes (VC), MID Barnes, MID Wirtz, FWD Calvert-Lewin, FWD Haaland (C), FWD N.Jackson (formation 4-3-3)
* Bench, in order: 1. Dubravka (GK); 2. Thomas (DEF); 3. Ahoka (MID); 4. Hughes (MID)
* Captain Haaland, vice-captain B.Fernandes
* Transfers: free in a Free Hit week; the permanent squad reverts afterwards
* Hits: 0 (0 points); expected points this gameweek 56.37

* Expected points by gameweek: GW14 56.4, GW15 60.9, GW16 56.5, GW17 54.0, GW18 54.0, GW19 71.3

**Option B: no chip in GW14**

* Starting XI: GK Verbruggen, DEF De Cuyper, DEF Gabriel (VC), DEF Van Hecke, MID Barnes, MID Gibbs-White, MID Tavernier, MID Wirtz, FWD Calvert-Lewin, FWD Evanilson, FWD Haaland (C) (formation 3-4-3)
* Bench, in order: 1. Kinsky (GK); 2. Gomez (MID); 3. Thomas (DEF); 4. Diop (DEF)
* Captain Haaland, vice-captain Gabriel
* Transfers: none (the free transfer rolls)
* Hits: 0 (0 points); expected points this gameweek 53.81

* Expected points by gameweek: GW14 53.8, GW15 56.8, GW16 56.5, GW17 60.0, GW18 54.0, GW19 71.3

**Sensitivity to the player forecasts** (same study, different forecast engines; Free Hit minus no chip):

* production ensemble: +0.88
* structural model only: +5.15
* ridge form model only: not available in this report (that run did not complete).
* Sign agrees across all engines.

**Paired simulation of GW14 only** (existing Monte Carlo with shared team goals-against, 20,000 draws, static elevens with the captain doubled, automatic substitutions ignored): the structural-model mean difference is +6.90 points; standard deviation of the difference 13.0; Free Hit scores more in 69% of draws; 5th/50th/95th percentile -15.0 / +7.0 / +28.0. The simulation uses the structural model, whose mean gap can differ from the production ensemble's (+2.56 expected points for this gameweek in the study's objective); **a normal approximation using the ensemble's gap and the structural simulation's spread (not a directly calibrated ensemble probability) puts the chance that Free Hit scores more at about 58%.** **A paired simulation of the cumulative difference through GW19 is not supported by the existing infrastructure** (the season simulator does not model chips), so the six-gameweek comparison above is expected-value only.

### Staleness check against the pipeline's later forecasts

Not stale on these checks: the pipeline's later forecasts reproduce the study's GW14 expected points for both lineups within 0.5, the sign of the gap agrees, no studied lineup player is flagged, and the final refresh reported no_material_change. This tests GW14 only: the cumulative GW14-19 objective cannot be recomputed without re-running the study.

**Cross-check on the pipeline's frozen forecasts (its joint chip-schedule search over GW14-19, 0.5% solver gap, ten best schedules listed):** best schedule with a Free Hit in GW14 minus best with no chip in GW14 = +0.76 expected points.

### Selected action: **Free Hit in GW14** (basis: the chip study of 20261204T233926Z UTC (cumulative expected net points through GW19))

On the study's inputs the Free Hit leads no chip by +0.88 expected points over six gameweeks (about 0.3 to 0.6 realised at the Stage 3 discount) against a gameweek outcome standard deviation of 14 to 26 points. **This difference is practically insignificant; the solver separates them only marginally.** The recommendation rests on cumulative expected net points through GW19, not on the GW14 simulation. The Wildcard is not evaluated here (not preferred: irreversible, unresolved bound).

**Methodological qualifications (read before relying on any probability):**

* The probability that the Free Hit scores more in GW14 is a normal approximation: the production ensemble's expected gap divided by the structural model's simulated standard deviation. It is not a directly calibrated ensemble probability.
* The paired simulation covers GW14 only, ignores automatic substitutions, and cannot establish the superiority of the complete GW14-19 chip strategy.
* Any figure from the smoke tests of this tooling (tiny three-gameweek runs) is not decision evidence and is never read by this report.


## 4. The pipeline's own weekly plan: captain and vice-captain: **Haaland** (C), **Gabriel** (VC)

## 5. Starting XI (expected points this gameweek)

| Pos | Player | xP |
|---|---|---|
| GK | Verbruggen | 3.43 |
| DEF | Gabriel (VC) | 4.66 |
| DEF | Hill | 4.43 |
| DEF | De Cuyper | 4.05 |
| MID | Barnes | 4.57 |
| MID | Wirtz | 4.55 |
| MID | Gibbs-White | 4.40 |
| MID | Tavernier | 4.07 |
| FWD | Haaland (C) | 5.82 |
| FWD | Calvert-Lewin | 4.60 |
| FWD | Evanilson | 4.10 |

## 6. Bench, in this exact order

1. Kinsky (3.15); 2. Gomez (3.53); 3. Thomas (2.93); 4. Diop (2.13)


## 7. Expected points

**54.5** for the starting XI (with the transfer) against 53.8 with no transfer (+0.7); 8-gameweek plan objective 328.2.

## 8. Strongest alternatives

* Chip: **Wildcard** (chip study) and no chip / the pipeline's own plan; see section 3.
* h1 (1 GW): Van Hecke -> Hill; captain Haaland.
* h3 (3 GW): roll the free transfer; captain Haaland.
* h5 (5 GW): Thomas -> Hill; captain Haaland.
* nochip11 (11 GW): Van Hecke -> Hill; captain Haaland.
* chips_bbtc (11 GW): roll the free transfer; captain Haaland.
* chips_wc (11 GW): Diop, Van Hecke, Gomez, Tavernier, Gibbs-White, Evanilson -> Silva, Groß, B.Fernandes, Barry, Hume, Ahoka with WC; captain Haaland.
* Differences between the first moves of the different horizons are within the solver and forecast tie tolerance (Experiment S4.4: at most 0.53 points); the horizon plans are not independent evidence.

## 9. Solver optimality gap

* Recommended 8-GW plan: within_gap; bound gap 1.11 objective points (0.34% relative), solved in 8 s (read from the staging engine, which records solver diagnostics; production solves the same problem).
* Chip schedule search (35 fixed schedules, six gameweeks): {"n": 60, "optimal": 0, "within_gap": 60, "time_limited": 0, "unknown": 0, "max_bound_gap_points": 1.7660624691043267, "gap_requested": null}.
* Chip study: best-feasible objectives within Free Hit 0.03, Wildcard 2.02, No chip 0.55, Triple Captain 0.12, Bench Boost 0.89 points of their upper bounds (including unsolved completions).

## 10. Remaining chip schedule through GW19 (first-half chips expire at the GW19 deadline: Saturday 2 January 13:30 GMT)

* Pipeline's best joint schedule: WC GW14, TC GW15, BB GW17, FH GW19 (gain 21.8; the ten best schedules lie within a few points, inside the solver tolerance: treat the weeks as illustrative).
* Chip study, best completion after the recommended first action: FH GW14, TC GW15, WC GW16, BB GW19.
* All four chips must be used by GW19 or are lost; the weekly re-plan enforces this in the last gameweeks.

## 11. Data freshness

* Production run: generated 2026-12-04T23:29:40.390165+00:00, data fetched 2026-12-04T23:26:45.953680+00:00; flagged players 199; players without history 0.
* Staging engine: generated 2026-12-04T23:38:21.515461+00:00.
* Heavy phase: done (attempts 1, partial False); final refresh: no_material_change, checked 2026-12-04T23:38:56.709045+00:00, data fetched 2026-12-04T23:38:56.934081+00:00, 20.0 minutes before the deadline at that check; material changes: [].
* Fallback in use: no.
* Squad state: free transfers 1 (derived from the public history), bank 24 tenths of £m.

## 12. Did the chip study materially change the recommendation?

The pipeline's weekly plan plays no chip; the chip study's rule gives Free Hit. They differ, **but the margin is marginal (toss-up), so the study does not materially change the recommendation**; it quantifies how little is at stake.
