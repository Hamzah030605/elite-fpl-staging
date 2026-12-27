# GW17 post-mortem (2026-12-27) — PROVISIONAL until GW17 is data-checked

Status of the numbers: GW17 is **not finished** (fetched 2026-12-27 15:25 UTC: 7 of 10 fixtures finished, Coventry–Chelsea live, Man Utd–Forest and Crystal Palace–Arsenal still to play; `data_checked=false`). Every realised number below is "so far" or "projected" (unplayed players taken at their *pre-deadline* control forecast and labelled as such). Nothing was backdated or regenerated: forecasts are the archived pre-deadline values (the rebuild of the 09:31 bundle reproduces them with max |difference| 0.0).
Re-score when final: `gw17_postmortem/tools/refresh_postmortem.sh` (re-fetches official data into a new dated folder, keeps the provisional outputs, re-runs every scorer). A watcher (`watch_gw17_final.sh`) runs it automatically once the API shows `data_checked`.

Constraints respected: no FPL account call other than public read-only GETs, production and live ledger untouched (read only), no model tuned to GW17, no deployment, no promotion.

---

## 0. Executive summary (the ten questions)

**1. What went wrong?** Less than it looks. At 15:25 UTC the submitted XI had 49 points with Fernandes (expected 5.7) still to play. On the ten XI players whose matches had finished, the model expected **49.8 and they scored 49**; the XI is therefore on forecast (projected 54.7 vs 55.5 pre-deadline). The felt miss has four sources, none a forecasting failure: (a) an unfinished gameweek and a provisional "average 42" that is not comparable (GW1-16 averages: mean 53.6; we have beaten the average by 9.8 points per week); (b) the **bench scored 34 against 13.3 expected** (Kinsky 10, O'Nien 10, Jackson 9) in a gameweek where **39% of defenders kept a clean sheet against a forecast 27%** (every finished-fixture defender and keeper beat forecast; DEF +0.88, z≈2.2); (c) the submitted XI was the pre-deadline best of 550 legal XIs by only **0.09 points** and scored lowest of the top twelve (those twelve span 0.63 expected points and 54.7–69.7 realised); (d) Wirtz played 19 minutes (−3.3 vs forecast). The Wildcard itself bought only +0.76 expected points in GW17; its case was future weeks.

**2. How many points were realistically avoidable?** In expectation, **about 0–1**. Hindsight regret against the perfect XI of the same squad is 28 points (82.7 vs 54.7), but a typical 15-player squad carries 13.9 ± 7.5 points of such hindsight regret (S9 sits in the upper 5% tail, P=0.048; the unchanged squad's 10.0 is ordinary). Against concrete pre-deadline alternatives the realised gaps on finished players are +5 (unchanged squad; +8.5 projected), +1 (keep Gabriel), +3 (keep Hill, seven transfers), −1 (no Fernandes) and +19 (Bench Boost now) — but **every paired z-score is below 2** (+1.35 unchanged squad; +1.2 keep-Gabriel; +0.75 keep-Hill/seven-transfer; +1.0 no-Fernandes; +1.7 Bench Boost now), i.e. within noise, exactly as in GW16. The one decision where the user's prior pointed one way and the model the other was Jackson over Gomez: realised +7 for Jackson, expected −0.08 (a coin-flip we resolved by the model).

**3. Was the Wildcard decision reasonable?** Defensible but weak. It was the engine's own pre-registered recommendation and the best of ~125 Wildcard variants, yet the engine labelled it `confidence: low`, `close_call: true` in **every one of 9 runs**, with `simpler_alternative`, `value_of_waiting`, `single_player_dependence` and `funding_moves` all `warn`. Its optimiser's-curse check **failed** (pure-points lead −4.57 against the best no-rebuild plan) and its curse-adjusted challenger preferred not rebuilding (294.89 vs 289.44) — both pointed the way the realised GW17 outcome did, and I wrongly dismissed the first as an artefact of the −inf bug. Expected benefit over the unchanged squad: +0.76 in GW17, +5.45 over GW17-21 and +10.8 over GW17-26 under control, but **+2.9 (ridge) to +8.7 (struct) over GW17-21**: the models disagree by a factor of three. GW17 alone cannot judge it (the user's instruction; tracking protocol in §I).

**4. Was the starting-XI decision reasonable?** Yes by the stated rule (it was rank 1 of 550), but the rule has no tie-handling: 6 XIs were within 0.5 points and 29 within 1.0, and the realised range across the six was 54.7–62.7. Selecting the argmax of near-ties is a coin-flip that looks like a decision. It is a decision-process weakness (P-01), not a model error.

**5. Which models or components failed?** None *failed* in GW17: on the 172 finished-fixture players forecast to play ≥30 minutes, RMSE is 3.08–3.13 for all six engines (ρ 0.24–0.29) and no engine separates from the others. Pre-existing weaknesses found out-of-sample (not caused by GW17): start-probability optimism for regular starters (94.6% predicted vs 84.1% actual, n=498), over-dispersed clean-sheet probabilities (predicted 37% realised 20%), ridge has no fixture signal (identical across GW17-21 for 583/686 players, and is the least accurate engine), cheap defenders slightly **over**-forecast (the opposite of the hypothesis), long-horizon skill barely above a points-per-game baseline.

**6. Which weaknesses existed before GW17?** All of those in §5 plus the engineering failures: the sealed-file `PermissionError` had broken **55 scheduled engine runs from 18 to 26 Dec** (15 on deadline day, plus the dashboard run at 10:50 UTC), so the "one-click" path produced nothing and every decision run was manual (§L).

**7. What should we fix first?** (1) Deploy the already-written permission/Free-Hit/tick fixes with regression tests and make a complete backup (P0). (2) Add a pre-registered **tie rule and stop rule** driven by paired-noise estimates, so that low-confidence close calls end in minutes, not hours (P1). (3) Calibrate start probability and clean-sheet probability against the walk-forward evidence before any new analysis is built on them (P1). Detail: `STAGE10_REMEDIATION_PLAN.md`.

**8. How will we verify the fixes improve decisions?** Pre-registered prospective protocol, GW18 onward: forecasts frozen before each deadline; metrics fixed in advance (calibration slope 0.9-1.1; start-probability bias < 3 pp; CS calibration within ±3 pp per decile; paired realised-points comparison of old vs new rule with bootstrap CI over ≥10 gameweeks); nothing promoted on a single gameweek. Walk-forward GW3-16 numbers in this document are the baseline.

**9. What remains uncertain?** Final GW17 numbers; whether the free-transfer count after a Wildcard is 2 or 3 (derived, not observable from public data); the second-half chip reset; the value of the Wildcard over GW18-22 (tracked); only four complete prospective gameweeks exist for control/D4/A1/D5 (D5 three), so engine comparisons are weak; the as-of walk-forward model excludes the live availability matrix (live archive bias is +0.24 against +0.05 as-of; cause unproven).

**10. What should we do for GW18?** Deadline **Tue 29 Dec 18:00 UTC**. Hold S9 and the Bench Boost GW19 plan. Do not make reactive transfers: the mini-league projection (§J) gives roughly a 55-75% chance of regaining first by GW22 with static squads and no differentials. Before the deadline: (a) wait for GW17 to be finalised and the overnight price change; (b) confirm the free-transfer count on the FPL transfers page (engine assumes 2); (c) run the standard engine once on mains power; (d) note **Silva, De Cuyper, Groß and Hume are each on 4 yellow cards**; the 5-caution rule runs "up to and including the club's 19th league match", so a booking in GW18 could ban someone in the GW19 Bench Boost week — keep a free transfer available for the GW19 deadline.

---

## A. Evidence preservation

Preserved read-only in `~/elite-fpl-evidence/gw17/` (copies; originals untouched; nothing written to any ledger):

| File | Contents | SHA-256 |
|---|---|---|
| `gw17_pre_deadline_evidence.tar.gz` | 8 GW17 engine runs (frozen inputs, `engines.parquet`, `recommendation.json`, `solves.json`, `report.md`), ledger GW17 `candidates/`, `deadline/`, `predeadline/`, `shadow/`, 36 news and 5 squad snapshots up to 10:59 UTC, 14 solver result files (`res_batch*`), the pre-deadline decision analysis and its tools. 5,809 files, each hashed in `FILES_PRE_DEADLINE.sha256`. | `eefcd264…1dda` |
| `gw17_post_deadline_outcomes_20261227T152516Z.tar.gz` | Official outcome data fetched after the deadline (live points, fixtures, picks, league). Kept apart from the pre-deadline bundle. | `5d9bd223…880c` (full hashes in `ARCHIVE_HASHES.txt`) |

The four records, kept separate and scored with their own published XI and captain:

| Record | Action | Pre-deadline xP (XI+captain) | Realised so far | Projected (pending at forecast) |
|---|---|---|---|---|
| **Mechanical S1** (engine, `avg` objective, 9 runs) | Wildcard, 9 transfers; bench Tzolakis, Jacquet, Hume, Delap | 55.49 | 49 | 54.7 |
| **Final judgement S9 = actually submitted** (Wildcard activated 10:26:59 UTC, XI Trafford; De Cuyper, Silva, Muharemović; Fernandes, Barnes, Wirtz, Groß, Gomez; Haaland (C), Calvert-Lewin; VC Fernandes; bench Kinsky, N.Jackson, Hume, O'Nien) — verified against the official picks | Wildcard, 8 transfers | 55.49 | 49 | 54.7 |
| **Shadow-staging decision** (09:09, staging engine's own pick) | No chip, Tavernier+Gibbs-White → Fernandes+Ahoka | 55.50 | 53 | 63.3 |
| **Challenger** (policy v2, 05:47 run — the pre-registered challenger) | No chip, Gibbs-White → Fernandes, Evanilson → Kusi-Asare | 55.82 | 54 | 64.3 |
| Reference: no transfers, no chip | roll | 54.73 | 54 | 63.2 |

S1 and S9 have **the identical XI and captain**, so GW17 cannot distinguish the overnight investigation (S1→S9) from the engine's mechanical output; their difference is the bench (S1 bench scored 11, S9 bench 34 — uncounted without a Bench Boost) and later weeks.

---

## B. Every alternative scored (177 distinct pre-deadline first-week actions incl. named squads)

Method: all 14 solver result files plus the converged 26 Dec 05:47 ledger run, deduplicated by (chip, squad, captain, XI, bench, hits): 170 engine plan actions, plus the named squads and an exhaustive pre-deadline search of one- and two-transfer moves (446 legal one-transfer and 88,539 legal two-transfer moves from the original squad, ranked by 5-week control value; leaders scored) = **177 distinct (squad, chip) candidates** (120 Wildcard, 38 no-chip, 19 Bench Boost). Each is scored with FPL rules (captain/vice armband, automatic substitutions in bench order with formation validity, Bench Boost counts all 15, hits deducted); the scorer reproduces the official score of **all 16 completed gameweeks** from picks + live data. Excluded: the 25 Dec 05:33 run's non-converged solves (battery, gap up to 164 points, labelled `time_limited`). A Wildcard and a Bench Boost cannot share a gameweek, so "Bench Boost now" candidates are *alternatives to* the Wildcard, never an addition to S9.

| Family | n | mean projected | range | Spearman(pre-deadline xP, realised) |
|---|---|---|---|---|
| Wildcard | 120 | 57.6 | 43.6 – 68.3 | +0.50 |
| No chip (roll, 1-2 transfers) | 38 | 62.6 | 46.6 – 70.2 | +0.62 |
| Bench Boost now (1-2 transfers) | 19 | 82.1 | 76.4 – 91.3 | −0.25 (no information) |

Named squads (control-XI protocol, identical rule for all):

| Squad | Chip | xP pre | so far | projected | z vs S9 (finished players only) |
|---|---|---|---|---|---|
| Original squad, no transfers | – | 54.7 | 54 | 63.2 | +1.35 (expected −4.2, realised +5.0) |
| G5 keep Gabriel | WC | 56.2 | 50 | 60.3 | +1.22 |
| H5 keep Hill | WC | 55.7 | 52 | 57.7 | +0.75 |
| W5 seven transfers | WC | 55.7 | 52 | 57.7 | +0.75 |
| N5 no Fernandes | WC | 55.1 | 48 | 57.2 | +1.04 |
| **S9 (submitted)** | WC | 55.5 | 49 | 54.7 | – |
| S1 / S13 (Petrović) | WC | 55.5 | 49 | 54.7 | 0 (same XI) |
| Best Bench-Boost-now by pre-deadline xP (`d4|BB17`: 1-2 transfers; all 15 count) | BB | 68.5 (15 + captain) | 69 | 78.3 | +1.76 (expected +6.6, realised +19) |
| Best no-chip by pre-deadline xP (`control|WC18-BB19|MISS19|waitN2`: Fernandes+Kusi-Asare) | – | 56.1 | 53 | 67.9 | +1.70 |

**Regret against the best genuinely available pre-deadline alternative.** The highest-scoring candidate in hindsight is a Bench Boost plan at ~91 (**+36 over S9**), but nobody could have picked it ex ante (rank correlation of pre-deadline value with realised value among the Bench Boost candidates is −0.25). The meaningful comparison is with each family's *ex-ante* leader: no-chip leaders 63-68 (**+9 to +13 over S9**), Bench-Boost-now leaders 78-82 (**+24 to +27**). All are within noise (finished-player z 1.4-1.8) but the sign is the **same in two consecutive weeks** (GW16: Bench Boost now 123 vs 103 actual; GW17: 78-82 vs 54.7), so the policy of waiting for a better Bench Boost week deserves a prospective test (§H, §I). The size is largely luck: the bench of every Bench-Boost candidate was lifted by the same clean-sheet shock.

**Hypothetical hindsight bounds (not available pre-deadline, shown only to bound noise):** best XI of S9 82.7 (79 so far); best one-transfer squad 83.3; best two-transfer 103.3; best Wildcard squad 146.2 (all with unplayed players at forecast). The perfect-hindsight Wildcard is unreachable and is the wrong comparator.

Files: `results/gw17_candidates_scored.csv`, `results/paired_vs_s9.csv`, `results/regret.txt`.

---

## C. The starting-XI decisions

All 550 legal XIs of S9 were enumerated (`results/gw17_all_xis_s9.csv`). The submitted XI is rank 1 by 0.09 xP; top-12 table:

| Rank | Formation | xP | realised so far | projected | benched |
|---|---|---|---|---|---|
| 1 (submitted) | 3-5-2 | 55.49 | 49 | 54.7 | Kinsky, Hume, O'Nien, N.Jackson |
| 2 | 3-4-3 | 55.40 | 56 | 61.7 | Kinsky, Hume, O'Nien, Gomez |
| 3 | 3-4-3 | 55.13 | 55 | 60.7 | …Groß |
| 4 | 3-4-3 | 55.09 | 57 | 62.7 | …Wirtz |
| 5 | 3-5-2 | 55.03 | 57 | 62.7 | Trafford, Hume, O'Nien, N.Jackson (Kinsky starts) |
| 6 | 3-5-2 | 55.02 | 53 | 58.7 | Kinsky, Muharemović, O'Nien, N.Jackson |
| 10 | 3-4-3 | 54.94 | 64 | 69.7 | Trafford, Hume, O'Nien, Gomez |

Best XI per formation (pre-deadline control choice): 3-5-2 55.49 → 54.7; 3-4-3 55.40 → 61.7; 4-4-2 54.81 → 57.7; 4-3-3 54.45 → 63.7; 5-3-2 53.45 → 64.7; 5-2-3 53.05 → 72.7. Spearman correlation between pre-deadline xP and realised points over all 550 XIs is only +0.30; among the near-ties it is nil.

Per-decision comparison (control xP; model range in brackets: struct/ridge/D4/A1/D5; sd = model predictive sd; full table `results/gw17_player_decomposition.csv`):

| Decision | Chosen | Alternative | xP | start prob / xmins | fixture (FDR) | p(CS) | p(attacking return) | Actual minutes / points | Reasonable pre-deadline? |
|---|---|---|---|---|---|---|---|---|---|
| Trafford over Kinsky | Trafford 3.50 [3.64/3.36/3.47/3.46/3.48] sd 2.05 | Kinsky 3.05 [3.27/2.83/3.19/3.11/3.20] sd 1.96 | +0.45; all six engines favour Trafford | 0.95 / 84 both | Trafford @AVL (3), Kinsky v BOU (3) | 0.28 vs 0.31 | – | Trafford 90′/2 (conceded 2, 3 saves); Kinsky 90′/10 (CS 4, 3 bonus, 1 save) | Yes: a 0.45 edge on sd≈2; the CS probability actually favoured Kinsky, the edge came from saves and the ridge half |
| Calvert-Lewin over N.Jackson | CL 4.49 [4.35/4.62/4.55/4.49/4.56] | Jackson 3.95 [3.87/4.03/3.81/3.84/3.84] | +0.54 | 0.95/82 vs 0.95/76 (p60 0.91 vs 0.82) | CL @AVL (3), Jackson v LEE (3) | 0.29 / 0.29 | 0.39 vs 0.33 | CL 90′/2 (xG 0.06); Jackson 76′/9 (goal, xG 0.63, 3 bonus) | Yes; note the two face each other, so owning both hedged the match |
| Silva over Hume and O'Nien | Silva 3.89 [4.25/3.53/3.89/3.79/3.89] | Hume 3.35, O'Nien 2.94 | +0.54/+0.95 | 0.95/84 vs 0.95/83 vs 0.89/78 | Silva @TOT (3), Hume/O'Nien @EVE (3) | 0.27 vs 0.24 | 0.13 vs 0.15 / 0.10 | Silva 90′/2; Hume 90′/5 (CS, yellow); O'Nien 90′/10 (CS, assist, bonus) | Yes (DC and CS components favoured Silva); hindsight reversed |
| Muharemović over Hume and O'Nien | 3.82 | as above | +0.47/+0.88 | 0.95/84 | @AVL (3) | 0.28 | 0.09 | 90′/1 (conceded 2) | Yes |
| Five midfielders rather than 4 DEF or 3 FWD | 3-5-2 | 4-4-2, 3-4-3, 5-3-2 | 55.49 vs 54.81 / 55.40 / 53.45 | – | – | – | – | 54.7 vs 57.7 / 61.7 / 64.7 (projected) | Yes by xP; the walk-forward record shows **no** midfielder over-forecast vs defenders (MID −0.05, DEF −0.17 per appearance, GW3-16); GW17's reversal is the clean-sheet shock |

Where the points came from (expected component | actual): De Cuyper 4.49 xP → 10 (assist +3 vs +0.50 expected, CS +4, xA 0.62); Haaland 6.21 → 12 (goal+assist+3 bonus); Kinsky 3.05 → 10 (CS +4 vs +1.15; bonus +3 vs +0.13); O'Nien 2.94 → 10 (CS +4, assist +3 vs +0.09); Jackson 3.95 → 9 (goal +4, bonus +3); and the misses: Muharemović −2.8, Barnes −2.5, Calvert-Lewin −2.5, Wirtz −3.3 (19 minutes), Silva −1.9, Gomez −2.0.

Forecast error vs the model's own uncertainty: of the 14 finished players only Kinsky (z +3.5) and O'Nien (z +2.7) lie beyond 2 sd. Probability of those outcomes under comparable players' empirical distributions (walk-forward GW6-16): Kinsky ≥10: 5.5%; O'Nien ≥10: 2.4%; Jackson ≥9: 16%; Hume ≥5: 23%. The four-player bench total of ≥34 has an independent-bootstrap probability of 0.4% (it is higher in reality because clean-sheet outcomes are positively correlated within a gameweek, which is exactly what happened).

**How much regret could realistically have been avoided?** Information: none of the pre-deadline inputs (frozen inputs, fixtures, news — 0 changes after 09:31) predicted the clean-sheet shock, Wirtz's early exit, or the specific bench spikes. Decision rule: with 29 XIs inside one point there is no rule that would have beaten a random choice among them in expectation. Realistic avoidable regret: **≈0–1 point in expectation; 0 with the information available**. Strengthened on 2026-12-27 with three seasons of out-of-sample data (see `STAGE10_REMEDIATION_RESULTS.md`): among near-tied players the forecast pick wins 52–56% and no tie-break rule beats it; the forecast-driven XI beats random by 1.76 points and points-per-game by 0.48 per week; goalkeeper and defender selection are as accurate as midfield and attack.

---

## D. Forecast-error decomposition

Method: the structural model's own component detail (`Projection.detail`: appearance, goals, assists, clean sheet, goals conceded, saves, bonus, defensive contribution, cards) rebuilt from the frozen 09:31 inputs (reproduces the archived forecasts with max abs difference 0.0), compared with realised components from the official `explain` data. Control = 0.5·structural + 0.5·ridge; ridge has no component split, so control−structural is shown as one "ridge/ensemble adjustment" term. Realised components reproduce every official point (10,636 of 10,636 player-matches GW1-16; GW17 explain data used directly).

**GW17 (finished-fixture players forecast ≥30 minutes, n=172):** mean forecast 2.79, actual 3.33, bias +0.54 (se 0.23, z 2.3); GK +1.34 (n=13), DEF +0.88 (se 0.40, n=59), MID +0.36, FWD −0.30. Price bracket for defenders: ≤£4.5m +1.26 (n=30), £4.5-5.5m +0.50. Clean-sheet rate among those defenders: 39% vs 27% forecast. This is a **gameweek-wide upward shock concentrated in clean sheets**, not a model-specific error.

**Out-of-sample baseline (walk-forward structural, GW3-16, players forecast ≥30 min, n=3,831; actual − forecast):**

| Cut | bias | z | note |
|---|---|---|---|
| GK | +0.33 | +1.9 | £5.0-5.5m GKs +1.05 (z 2.8, n=84); saves component +0.077 (z 2.0) |
| DEF | −0.17 | −2.1 | ≤£4.5m −0.29 (z −2.3); £5.0-5.5m −0.32 (z −1.7); goals −0.11 (z −4.3); appearance −0.11 (z −5.6) |
| MID | −0.05 | −0.7 | |
| FWD | −0.01 | −0.1 | assists +0.19 (z 3.9) |
| FDR 4 fixtures | −0.27 | −2.9 | FDR 2 +0.17 (z 1.7): the model under-separates hard/easy fixtures slightly |
| Calibration slope (actual on forecast) | 0.89 (se 0.05); MID 0.82 | | forecasts mildly over-dispersed |

**Hypotheses asked.** *Cheap defenders under-estimated?* **No — over-estimated** (−0.29 below £4.5m). *Defensive contributions under-estimated?* **No**: predicted 14.6% vs realised 11.4% (0.1-0.2 bin), 41.7% vs 42.7% (0.35-0.5 bin); well calibrated, slightly high at the low end. *GK save potential under-estimated?* **Plausibly yes for mid-priced keepers** (+1.05 at £5.0-5.5m, z 2.8; saves z 2.0), unproven after multiple-testing correction. *Clean-sheet probability:* predicted 0.37 → realised 0.20 and predicted 0.45 → 0.30: **over-dispersed**, over-states strong defences (confirmed). *Start probability:* in the squad-relevant pool predicted 0.946 → actual 0.841 for p≥0.9 (n=498; expected minutes 80.4 vs 72.6); the challenger's 60+-minute probability on the same pool is calibrated (0.92 → 0.95; 0.85 → 0.89).

Files: `results/calib_walkforward.txt`, `results/gw17_player_decomposition.csv`, `results/luck.txt`.

---

## E. Fixture and data-integrity audit (each item traced)

| Check | Result |
|---|---|
| Frozen pre-deadline fixtures (09:31) vs official now, all 380 fixtures | 0 differences (event, teams, difficulty, kickoff) |
| Opponent and home/away mapping used by the structural model | 686 GW17 player rows vs official fixtures: **0 mismatches** |
| Fixture reschedules during the fortnight | ledger snapshot 22 Dec vs 11 Dec: 26 fixtures moved (the Boxing Day schedule); the final frozen set already contains them |
| Squad/status/news changes after 09:31 (S9 and original squad) | **none** (Wirtz's 19-minute exit has no flag) |
| Scoring rules | engine scoring table reproduces **10,636/10,636** official player-match totals (GW1-16): no rule error |
| Selling prices and bank | predicted bank £0.1m = official £0.1m; team value £101.7m |
| Free-transfer accounting | derived (2) and reproduces history; the post-chip rule (no +1) is **not verifiable** from public data → confirm on the transfers page |
| Data leakage | archived forecasts' `captured_at` precede each deadline; GW17 capture 09:10, deadline 11:00; walk-forward uses `as_of_event` (current prices/position metadata are the only non-point-in-time inputs) |
| Copied forecasts counted as independent | D4 equals control after GW21 and D6 after GW17; A1/D5 cover 373 players for GW17-21 only; the analysis used native-coverage windows only and never zero-filled a missing forecast; the engine's `model_agreement` check now states the engines are not independent (still counts nine) |
| Missing forecasts | 25 Dec run: non-converged solves (see K E-04); none in the 26 Dec 05:47/09:31 runs |
| Stale cached inputs | frozen element summaries of the 09:31 run re-fetched at 09:31:57 UTC; D4/D5 frozen on GW12 data by design (not a cache fault) |

Files: `results/integrity.txt`.

---

## F. Optimisation audit

*Objective.* Per week the solver maximises Σ xP·(lineup + captain + 0.1·vice + bench weights {GK 0.03, first outfield 0.21, second 0.06, third 0.002}), discounted by 0.84 per week (`solver.py` lines ~335, 848-866). In Bench Boost weeks the bench variables are forced to zero (lines 464-466) → **no double-counting** of bench value. The fixed bench weights imply ≈1.05 points of automatic-substitution value per week; realised automatic-substitution points over our GW1-16 non-Bench-Boost weeks were 1.56 ± 0.62 (9 substitutions): consistent, so the heuristic is not a defect.

*Independent XI check.* Exhaustive enumeration of all 1,365 11-subsets (legality checked by position counts, formation-independent) matches the engine's formation search to 0.0 on 513 comparisons (control/struct/D4 × all 171 non-Bench-Boost candidate squads). Engine plans: of 151 converged non-Bench-Boost plans, 14 have an XI more than 0.05 below the exhaustive optimum, with a **maximum shortfall of 0.52 points**; all are bench-weight/vice-captain trade-offs the objective makes on purpose. (Plans from the 25 Dec run with XIs 2-17 points short are non-converged solves labelled `time_limited` and are excluded.)

*Strong squad, weak XI?* The Wildcard's XI in GW17 (55.49) sits between the best 2-transfer no-chip XI (55.82) and the unchanged squad (54.73). Building the bench for Bench Boost 19 therefore cost nothing visible in the GW17 XI. S9's and S1's benches have the same expected GW17 value (13.3 vs 13.8 xP); the realised 34 vs 11 bench points are luck, and are only banked in the Bench Boost week or through autosubstitution.

*Lineup selection by each model, same squad actually held (realised, GW13-16, chip weeks as played; D5 from GW14):* control 279, structural 290, A1 282, D4 292, naive points-per-game 266, shrunk 272; our actual 289. Differences between engines (±13 over four weeks) are inside weekly noise (sd of a weekly XI difference ≈5); the naive baselines were lower in all four weeks' sum but not significantly.

Files: `results/optaudit.txt`, `results/process.txt`.

---

## G. Model calibration and independence (out-of-sample)

**Prospective accuracy (archived pre-deadline captures, 372 relevant players per week; actual − forecast):**

| Model | RMSE GW13-16 | MAE | bias | Spearman | RMSE GW17 (finished, n=263) |
|---|---|---|---|---|---|
| control | 2.723 | 1.801 | +0.244 | 0.512 | 2.613 |
| structural | 2.731 | 1.818 | +0.196 | 0.500 | 2.600 |
| A1 | 2.739 | 1.862 | +0.187 | 0.484 | 2.632 |
| D4 | 2.720 | 1.842 | +0.158 | 0.506 | 2.598 |
| D5 (GW14-16: 2.782/2.897/2.765 vs control 2.771/2.899/2.783) | – | – | +0.175 | – | 2.596 |
| naive points-per-game | 2.856 | 2.002 | +0.077 | 0.377 | 2.815 |
| shrunk points-per-game | 2.832 | 1.952 | +0.194 | 0.377 | 2.813 |

Paired squared-error difference vs control (95% bootstrap CI over player-weeks): structural +0.043 (−0.034, +0.121); A1 **+0.085 (+0.043, +0.126)** (worse); D4 −0.018 (−0.076, +0.041); naive **+0.740 (+0.496, +0.980)**; shrunk **+0.603 (+0.420, +0.781)**. So: control clearly beats points-per-game baselines at lead 0; A1 is slightly worse; D4/D5/structural are indistinguishable from control.

**Incremental value (leave-one-gameweek-out stacking of actual−control on model deviations):** mean out-of-sample MSE gain per held-out week: A1 −0.006, D4 +0.011, structural −0.008, D5 −0.005, A1+D4+D5 −0.025, with signs flipping week to week. **No engine adds demonstrable value beyond control** (n=4 weeks; low power).

**Independence.** Forecast correlation 0.97-1.00; correlation of *deviations from control*: D4–D5 0.99, D4–A1 0.68, A1–structural 0.18, D4–structural 0.44. Independent evidence units: structural, ridge, the D4/D5 cluster, A1 (control is their blend).

**Ridge.** On full engine pools it is the least accurate: GW16 RMSE 3.138 vs structural 3.104; GW17 3.127 vs 3.080; bias +0.48/+0.64; lowest ρ. It has **no fixture signal** (identical across GW17-21 for 583 of 686 players).

**Horizon.** RMSE by lead (control/struct/D4/A1/naive): lead 0 2.723/2.731/2.720/2.739/2.856; lead 1 2.811/2.820/2.813/2.813/2.873; lead 2 2.843/2.848/2.846/2.843/2.873; lead 3 2.793/2.805/2.799/2.796/2.876. The advantage over a points-per-game baseline shrinks from 0.13 at lead 0 to 0.03-0.08 at leads 2-3; long-horizon plans (Wildcard value, Bench Boost timing) rest on forecasts with little incremental skill.

**Starting probability and clean sheets (walk-forward GW6-16):** P(start) 0.16→0.19, 0.45→0.46, 0.70→0.64, 0.85→0.73, 0.95→0.83 (n=922/657/533/346/1,511): optimistic above 0.6. p(CS): see §D.

No weights were tuned to GW17. Files: `results/prospective.txt`, `results/integrity.txt`.

---

## H. Decision-process audit

| Activity | What it changed | Measured value |
|---|---|---|
| Nine engine runs on record (25 Dec 09:20 – 26 Dec 09:34) | Nothing: eight identical Wildcard-9 recommendations (25 Dec 22:57, 00:08, 01:39, 05:49, 06:30, 08:22, 09:06, 09:34); the earlier 25 Dec 09:20 run (battery, 3 workers) was `qualified` with **no chip** because its solves did not converge | 0 for the decision; guarded against price/news change (none) |
| ~740 solved plans / 14 batches (squad variants, haircuts, suspension tree) | S1 → S9: 4 squad/bench slots, **XI unchanged** | GW17 realised effect **0 by construction**; expected +0.5 (GW17-21) / +1.7 (GW17-26), small, model-dependent; future effect trackable |
| Fernandes haircut grid, N.Jackson/O'Nien checks, Petrović variant | Kept S9 (all ties) | 0 |
| Suspension model and tree | Informs GW19 | 0 in GW17 (none of the trio booked) |
| Bench Boost timing (GW18 vs GW19) | Kept GW19 | open |
| Final-hour Jackson-vs-Gomez advice | Model default kept | realised −7 (coin-flip lost) |

Findings: (1) **Close calls were treated as separable.** Differences between candidates were ≤1 point against a weekly sd of ≈5 per XI; the engine's own label was `low confidence / close call` in all nine runs. (2) **The engine's optimiser's-curse check was a genuine warning that I dismissed as a bug (CORRECTED 2026-12-27).** The check failed with finite numbers: the recommended Wildcard schedule's pure net points were **4.57 below** the best plan that does not rebuild, with no new-player gain to discount; the engine's separate curse-adjusted policy (policy v2) preferred not rebuilding too (294.89 vs 289.44, i.e. 5.45). I had treated 'fail' as a symptom of the −inf defect. The −inf defect is real but separate: the published pick's own objective and its margins are ±∞ in the report. In GW17 the no-chip alternatives then scored higher (z +1.35, within noise). Among 120 Wildcard variants the top-10% by pre-deadline xP had mean xP 56.2 and mean realised 60.7 vs family mean 57.6: no selection-bias evidence in one week. (3) **Minimax-regret scenarios were not representative**: 14 scenarios covered model disagreement, haircuts, suspensions and absence rates (S9 max regret 4.25) but no *gameweek-wide outcome shock*; realised regret against concrete alternatives was 8.5-20. (4) **The simulations and confidence labels were uncalibrated** (labelled so at the time); the "small genuine improvement" language for S9 vs S1 had no calibration behind it. (5) **Human judgement did not add value in GW17**: the engine's mechanical Wildcard and the final S9 have the same XI and score. (6) Simpler rules: for lineup selection, points-per-game baselines were not better (§F); for chips, the question "does waiting for a better Bench Boost week beat using it now" is open (two consecutive weeks favoured now).
My own errors this week (already disclosed or newly noted): overstated independence ("9/9 models agree"), a wrong assumption about overnight price changes, a gross-vs-net Bench Boost comparison, and recommending the model default on Jackson-vs-Gomez without stating how weak a ~52% call it was (the later three-season test shows the forecast pick is nonetheless the best available tie-break, so the call itself was sound; the −7 is variance).

---

## I. Wildcard and Bench Boost timing

*Pre-deadline evidence.* Control engine objective: WC17+BB19 311.88, WC17+BB18 311.69, WC18+BB19 310.99, WC18+BB17 310.00 (solver gaps 0.14-0.39; spread ≤1.9) — a tie. Wildcard-now value over holding: +0.76/+2.70/+5.45/+10.79 (GW17/17-19/17-21/17-26, control); structural +1.2/+3.8/+8.7/+17.6; ridge +0.6/+1.8/+2.9/+5.9; D4 +5.6 and D5 +5.7, A1 +5.0 over GW17-21. The "benefit of waiting" (information about injuries and form) is not valued by the engine at all (`value_of_waiting: warn`).

*Realised, GW17 only.* Wildcard (S9) 54.7 projected; no-chip 63.2-64.3; Bench Boost now 84-92 (finished players: +19-20, z≈1.7). Selling Gabriel and Hill: keep-Gabriel 60.3, keep-Hill 57.7 (z 1.2/0.75, Gabriel still to play). Fernandes dependence: the no-Fernandes squad N5 57.2 (his match is still to be played). Underestimating the existing squad: the engine valued it at 54.7 in GW17 — the same as S9's 55.5 minus 0.76 — and realised 63.2 projected; one week.

*Strong-bench opportunity.* S9's bench scored 34 unused points in GW17; with the same bench in GW19 the engine's net Bench Boost estimate is 10.35 (control) and the calibrated autosub model reduces the gross 13.4 by the value of the bench in a normal week. **GW17's bench is a reminder that bench points are real but unforecastable by week**; bench-value rank correlation between pre-deadline and realised is +0.19 across the 26 Bench Boost candidates.

*Do not judge the Wildcard on one week.* Tracking protocol (pre-registered here): each gameweek GW18-GW22 compute, with the pre-deadline control XI rule and realised official points, (a) S9 held static vs (b) the original squad held static, plus the Bench Boost GW19 realised net; cumulative difference vs the pre-deadline expectation (+2.70 GW17-19, +5.45 GW17-21, control). `refresh_postmortem.sh` can be pointed at later events.

---

## J. Mini-league (GR Storage FPL, 8 managers)

GW17 points (live standings; the picks API caches stale `points` values, so these are recomputed from live data): Steve **88**, Louis 72, Mark 68, Daniel 67, Cliff 63 (Bench Boost played), Mason 58, us **49** (Fernandes still to play), Chris 7. League totals now: Steve 1,066, us 1,059, Louis 1,054, Cliff 1,039, Mark 982, Mason 947, Daniel 944, Chris 765. Projected after GW17 completes (pending at forecast): Steve 1,069.7, us 1,064.7 — **5 behind, not 39**.

Players explaining the Steve-minus-us gap (Steve x1 each unless noted): **João Pedro +17** (Chelsea, live at the time, 65′), **Van Hecke +9**, **Manzambi +8**, **Ajer +7**, **Verbruggen +7** — five players we do not own scoring 48 between them, offset by our starters he does not own (Trafford, Barnes, Silva, Gomez: −2 each; Muharemović −1). Four of Steve's starters are clean-sheet defenders/keeper (three Brighton: Verbruggen, Van Hecke, De Cuyper; plus Ajer) — the same shock that lifted our bench. Overlap with us: 6 of 15 (Haaland captain for everyone except Chris; De Cuyper, Groß, Wirtz, Haaland, Calvert-Lewin shared).

Chips used (first-half pattern, verify rule): Steve BB GW2, TC GW4, WC GW6 → free hit left; Louis BB1, WC3, TC7 → FH; Cliff TC7, WC16, BB17 (played this week) → FH; Mark WC8 → BB, TC, FH; Mason WC7, TC11, BB15 → FH; Daniel TC11 → WC, BB, FH; Chris none. **We have only the Bench Boost left** (FH GW14, TC GW15, WC GW17) — the least flexible chip position in the league.

Forward projection (control xP, XI re-chosen weekly, static squads, normal-approximation independent outcomes, rivals' unused chips unplayed, Bench Boost GW19 for us; expected GW18-22: us 295.4, Steve 264.7, Louis 266.1): P(we lead the league after GW22) = 0.69; P(ahead of Steve) = 0.79 (0.73 / 0.69 if the difference sd is inflated 30% / 60% for common shocks). Treat as **0.55-0.75** after the optimiser's-curse caveat (our squad was selected for high forecasts; calibration slope 0.89; only four weeks of prospective evidence; rivals will transfer). Recommendation: **no differential transfers purely to regain the lead**; the Bench Boost week carries most of the expected edge (+15 gross in GW19).

Files: `results/league.txt`.

---

## K. Root-cause register

See `ROOT_CAUSE_REGISTER.md` (28 issues, each with evidence, severity, impact, detectability, correction, regression test, validation, priority and the required five-way classification; ordinary variance is *not* classed as a defect).

## L. Stage 10 engineering audit and why hours of manual work remained

Evidence: `engine/status.json` (dashboard run 10:50:04 UTC 26 Dec: `PermissionError … frozen/element-summary_1.json`), `launchd-decision.out` (110 PermissionError lines = **55 distinct failed engine runs, 18-26 Dec**: 30 on 18 Dec, 1 on 19 Dec, 9 on 25 Dec, 15 on 26 Dec until 09:47), `launchd-deadline-watch.err` (151 "skipped: another snapshot job is running" since 21 Dec), `launchd-decision.err` (14 DNS/timeouts), 9 uncommitted worktree files not deployed, the Stage 9 backup missing `forecasts-staging.tar.gz`.

Why the one-click goal was not met in practice: (1) the click path failed at the moment of use, so each decision was run by hand in an isolated ledger with the fixes (the worktree changes), ~9 minutes per run, ×9 runs; (2) the engine's output was honest but unresolved (low confidence, close call) and nothing in the product turns that into a stop rule or tie-break; (3) investigations were added question by question (variants, haircuts, suspensions, bench timing, Jackson, O'Nien, Petrović) with no value-of-information ranking; (4) the useful ones were never automated (net Bench Boost, native-coverage panel, paired-noise tie detection, retrospective scoring, suspension tree).
Prioritised plan: `STAGE10_REMEDIATION_PLAN.md`.

## M. Deliverables

`docs/v10/GW17_POSTMORTEM.md` (this file), `docs/v10/ROOT_CAUSE_REGISTER.md`, `docs/v10/STAGE10_REMEDIATION_PLAN.md`; scripts and raw outputs in `docs/v10/gw17_postmortem/` (`tools/`, `results/`); evidence in `~/elite-fpl-evidence/gw17/`.
