# Stage 10 completion pass and GW18 preparation (27 Dec 2026, staging only)

Status of this file: written during the pass and updated on 29 Dec 13:10 UTC with the operational evidence (sections 4, 7, 8, 10); the limitations are in section 9. **Stage 10 is not declared complete here.** Production is untouched, nothing was submitted to or changed on the FPL account, nothing was promoted.

Commits (staging-2, pushed to the private staging remote): `cd672ff` part B, `e69959a` test fix, `bf710e2` parts C-F (candidate scoring, studies, pre-registration), `3951325` timed decision pack, then the dashboard commit. Rollback tags: `checkpoint/staging-2-pre-featureB-20261227` (2e97f5c), `checkpoint/staging-2-pre-partCF-20261227` (e69959a). Restore: `git checkout <tag>` in `~/elite-fpl-staging-2`, or the verified backup `~/elite-fpl-backups/stage10-20261227T211838Z`.

## 1. Part B: what was built, how it was checked, what it cannot do

| # | Feature | Where | Evidence it works | Honest limit |
|---|---|---|---|---|
| 1 | Independent exhaustive XI verification | `engine/verify.py`, run in every run; `xi_independent_check` | enumerates all 1,365 11-from-15 subsets with itertools, no solver; agreement within 1.0 expected point is required (the engine never captains a goalkeeper and the verifier states that rule); 7 unit tests | checks the XI/captain/formation for the recommended team and for each strategy in the equal review; it does not re-derive the forecast |
| 2 | Explicit "statistically indistinguishable" labels | `engine/sufficiency.py`; dashboard expander | verdict from the historical win rate of the forecast's choice at each gap (41,366 near-tied pairs: 52% below 0.25 points, 56% at 0.25-0.5, 59% at 0.5-1.0, 64% at 1.0-1.5, 74.5% above 2.5); indistinguishable below 55%, lean 55-65%, clear above; the spread is inflated by 1.07 (measured on this league, 392 manager-weeks) | the win-rate table is for single players/pairs, not whole plans; the cut points are conventions that I state, not a validated optimum |
| 3 | Validated stop rule | `sufficiency.assess()` -> `stop` | stops (says so on the page) only when **every** top-3 alternative is indistinguishable; no tie-break rule beat the forecast in history, so the rule does **not** choose, it says that further analysis will not resolve the choice and that any choice among them is equal in expectation | validated only through the pair win-rate table and the league calibration; plan-level validation would need many more decision-weeks than exist |
| 4 | Suspension-response transfer trees | `engine/suspension_tree.py` (exhaustive replacement search), `investigate.suspension_exposure` | every subset of one-booking-from-a-ban players with its probability, the best legal response with the free transfers and bank left (a hit only if it pays), value with and without response; GW18 numbers in section 5 | booking probabilities are the shrunk season rate per match and independent across players; players' own cutoff is checked club by club (section 5) |
| 5 | Shadow-model prospective recording | `models/minutes_challenger.py`, `engine/shadow.py`, `tick` housekeeping | the frozen model (sha256 in the pre-registration) writes its start probabilities and effects on every run; once the gameweek is data-checked the last pre-deadline file is scored once (write-once); a shadow failure cannot cost a run (regression test) | recording starts with the first run that contains this code (the next live run); there is no earlier prospective data |
| 6 | Equal adversarial review of every leading strategy | `run._strategy_reviews`, `review.py`, dashboard table | the five strongest plans by pure expected points each get the same checks (legality, independent XI, curse, model agreement, minutes stress, suspension exposure, resolution) | the single-player-dependence and "simpler alternative" **re-solves** still exist only for the recommendation: that asymmetry remains and is shown on the page |
| 7 | Automated three-way comparison | `prospective.three_way`, `score_candidates`; dashboard expander | mechanical vs challenger vs the user's played team scored with official points, regret against the best **preserved** candidate (hindsight-only squads and time-limited solves excluded) | needs a data-checked gameweek and a recorded actual team; GW17 is scored by the post-mortem tools (section 7) |

Tests: 330 passed (full suite, staging-2, before the last two small dashboard edits; the affected files were re-run and pass).

## 2. Part C: the minutes challenger M1-minutes-v1

Full registration and promotion criteria: `MINUTES_CHALLENGER_PREREGISTRATION.md`. Summary of the evidence (script `scripts/v10/minutes_challenger_study.py`):

* **Periods and sample.** 34,144 single-fixture player-gameweeks (2023-24: 11,087; 2024-25: 11,496; 2025-26: 11,561). Evaluated forward over 2025-26 GW8-38 in 11 blocks of three gameweeks (n = 9,964); each block is predicted by a model fitted only on rows that end before its first gameweek (24,180 to 33,799 training rows; asserted in code). No 2026-27 data is used. **Train/test separation and leakage:** features are the player's own past minutes, the existing model's start probability (itself walk-forward), position, price and ownership at the deadline; nothing from the target gameweek.
* **Probability quality.** Brier 0.2015 -> 0.1682 (paired -0.0333, 95% interval -0.0391 to -0.0272, better in 31 of 31 gameweeks); log loss 0.6143 -> 0.5085 (31/31); ECE 0.092 -> 0.015; AUC 0.741 -> 0.812.
* **Calibration slices** (actual / model / M1 start rate): DEF .649/.695/.648; MID .597/.638/.598; FWD .580/.602/.578; GK .843/.848/.833. Regulars (model >= 0.9): .829/.945/.837. Rotation: .654/.719/.666. Fringe: .362/.275/.336. Price 9+ (n 154): .688/.777/.727 (premium players remain optimistic). Club mean absolute gap 0.038 -> 0.010, closer in 19 of 20 clubs. Congestion (short rest, n 1,963): .643/.692/.651.
* **Promoted clubs and new signings:** only 85 rows have fewer than six matches of data (actual .612, model .598, M1 .579): **inconclusive**, and the current forecasts for such players are not validated either.
* **Does better start prediction give better FPL outcomes?** Not demonstrably. On 6,200 random plausible squad-weeks the XI differs in 90.4% of squads and the captain in 31.9%, but realised XI + captain points are 44.246 (current) vs 44.347 (M1): difference +0.10 (95% interval -0.22 to +0.43, 31 gameweeks), not significant. Where it helps is **risk**: the chance that at least one XI player does not start was forecast at 0.763 by the model and 0.894 by M1 against 0.889 actual (Brier 0.120 -> 0.094), and the correlation between forecast bench points and realised bench points rose from 0.083 to 0.210 (relevant to Bench Boost sizing, not to timing, which was not separately evaluated).
* **Limits.** The decision test uses random plausible squads, not complete historical transfer decisions (those would need the full engine replayed over three seasons: not done). Autosubstitution and expected-points effects were measured only through these squads and the bench correlation. M1 is **shadow only**: it changes no forecast, XI, captain, chip or recommendation.

## 3. Part D: the optimiser's curse

**What was -4.57?** It was **not** the curse adjustment. In the GW17 09:31 run the mechanical pick was `d4:best wc` (a Wildcard squad generated by the average/D4 engines) with pure net points 290.213 over GW17-21, against the best plan that does not rebuild, `control:best none`, at 294.782: the difference is -4.569. The curse check subtracts only the part of a lead that rests on newly bought players, discounted by the historical realisation ratio; here that part was zero (the pick led nothing), so the "adjusted" and "pure" margins were both -4.57. The check was warning about **which squad the Wildcard rebuilt into**: the squad rule had chosen the D4/average-generated squad on a cross-engine score (303.449 vs 303.228 for the control-generated Wildcard), although on pure points it was 4.57 behind the best non-rebuild plan, whereas the control-generated Wildcard (same chip) was 295.542, **+0.76 ahead of not rebuilding**. So most of the deficit was squad choice (generator and cross-engine score), not the chip as such. The user's submitted S9 differs from the mechanical S1 in four squad/bench slots (same XI and captain), a control-model refinement worth about +0.5 over GW17-21, so it addressed part of that deficit; its pre-registered static advantage over the unchanged squad is +0.76 in GW17 and +5.45 over GW17-21 under control (+2.9 to +8.7 across other models). The separate **-inf objective** defect (ENG-02) is real and fixed; it is not what the check measured. (An earlier note calling the fail an artefact of that defect was wrong and is corrected in the post-mortem and the register.)

**How the adjustment is estimated.** Policy v2, pre-registered 12 Dec: `adjusted margin = pure margin - (1 - r) x G`, with G the forecast gain resting on newly bought players and r = 0.83 (95% interval 0.54-1.12), estimated leave-one-season-out on three seasons of swaps.

**Historical accuracy** (`scripts/v10/curse_study.py`: 78 decision-weeks x 40 random plausible squads = 3,120 squad-decisions, three seasons, GW8-33):

* The best swap's forecast gain averaged 6.48 and realised 5.83 (ratio 0.90, 95% interval 0.68-1.13). **No systematic decline with the number or rank of swaps** (cumulative ratio 0.90-0.93 for 1 to 8 changes).
* The pre-registered ratio is **unstable by season**: leaving out 2023-24, 2024-25, 2025-26 gives r = 0.66, 0.94, 1.00. The data support "about 0.9, uncertain by +/-0.2", not a precise 0.83.
* **Does repeated searching amplify noise?** Yes, mildly: selecting the best of N random two-swap plans, the realisation ratio is 0.91 (N=5), 0.88 (N=20), 0.78 (N=100); raising N from 20 to 100 added +1.0 forecast gain and only +0.2 realised.
* **Are smaller changes more reliable?** The ratio does not rise as changes shrink (0.90 for one change, 0.90 for eight), so smaller is not more *reliable per point*; it is less *exposed* in absolute terms.
* **Out-of-sample policy comparison** (realised 5-week net points, one free transfer, 4-point hits): incumbent (forecast taken at face value) +7.35; curse-adjusted challenger +6.22; always two changes +6.21; always roll 0.00 (incumbent minus roll +7.35, 95% interval +4.86 to +10.49). Challenger minus incumbent **-1.13 per decision (95% interval -2.17 to -0.18)**, driven by 2023-24 (-3.77; 2024-25 +0.37; 2025-26 0.00). **The curse-adjusted challenger is not better; the existing policy stays.** Not tuned to GW17.

**Did the mechanical recommendation disagree for a good reason, and did the final GW17 judgement ignore useful evidence?** The warning was about D4/average-engine squad choice and low-confidence close-call labelling; the Wildcard itself (S9, control-generated) was a different object from the one warned about, so the user's choice did **not** ignore the specific -4.57 evidence, but it did take a low-confidence chip that every one of nine runs labelled a close call. Whether the Wildcard pays is tracked over its original horizon (section 7), not from GW17 alone.

## 4. Part A: engineering acceptance (status)

See the table in section 8. Measured so far (mains power, repaired code):

| Case | cold | warm/prepared | price change | late injury |
|---|---|---|---|---|
| GW18 live data, one chip left (20 solves) | 94.8 s, 89.7 s, 86.1 s (scheduled-path retry) | 13.4 s, 13.5 s | - | - |
| GW17 replay (Wildcard + Bench Boost, 46 solves) | 174.8 s, 210.3 s | 16.4 s, 17.7 s | 173.2 / 195.2 s, 203.8 / 223.5 s (squad / fringe player) | - |
| GW6 four-chip replay (182 solves) | 482.2 s | 50.8 s | 525.3 s / 519.8 s | 317.5 s |

(GW6 single-chip variants: only Free Hit 108.2 s, only Wildcard 105.9 s, only Triple Captain 190.4 s; every run: 0 rule violations.) GW12 and the remaining variants are below (the benchmark finished 28 Dec 00:19 UTC). **The four-chip price-change case is the tightest: about 520 s against the 600 s target.** Quality was not traded for time: no solver limit or gap was changed.

**Heavy four-chip replays, final table** (`stage10_verify/bench2`, mains power, 6 workers; my own light work overlapped some of these, so they are conservative; every row: 0 rule violations, 0 problems):

| Case | GW6 | GW12 |
|---|---|---|
| cold, all chips available (182 / 167 solves) | 482.2 s | 523.3 s |
| warm / prepared (cache hits) | 50.8 s | 150.3 s (40 solves not cached) |
| price change on a squad player | 525.3 s | 521.1 s |
| price change on a fringe player | 519.8 s | 505.9 s |
| late injury (flag on a starter) | 317.5 s | 243.3 s |
| only Free Hit / Wildcard / Triple Captain / Bench Boost left | 108.2 / 105.9 / 190.4 / 140.0 s | 118.0 / 104.4 / 207.7 / 156.4 s |
| no chips left | 114.2 s | 126.6 s |
| blank/double week | 106.9 s | 95.7 s |

Four-chip cold or price-change runs (n = 6): median 520.5 s, worst 525.3 s, p95 about 525 s: **inside 600 s with a margin of about 75 s**. These are the tightest cases; they occur only in weeks where all four chips are available. **Live GW18 runs, one chip left, code of commit 15165b4 and after (engine identical to 89fcd16), uncontended and unattended:** 95.5 s (28 Dec 12:17, mains/battery 100%), 70.9 s, 79.2 s (mains), 99.6 s (battery, 3 workers, 29 Dec 12:52); 22 solves, 0 cache hits, 0 errors in each. The decision pack added 27 s (Bench Boost study at n = 20,000 and assembly): pack total 127 s.

## 5. Part E: Bench Boost GW18 against GW19 (the decision-relevant analysis)

Source: `scripts/v10/gw18_bb_study.py` (paired Monte Carlo, every strategy faces the same random player outcomes; bookings -> bans -> best GW19 response with the free transfers left). The preview below is from the 22:52 UTC run (n = 3,000 paired worlds); the FINAL numbers (n = 20,000, after the Monday-night prices) are in the decision packs under `~/elite-fpl-evidence/gw18/`.

**Yellow-card rule, club by club.** Premier League 2026-27: five cautions up to and including the club's 19th league match is a one-match ban (ten up to the 32nd, two matches). Every squad-relevant club has played 17 league matches, so **GW18 is the club's 18th and GW19 its 19th: a GW18 booking counts and bans the player for GW19; a GW19 booking bans for GW20** (still inside the first-half cutoff). On four cautions now: Hume (SUN), Fernandes (MUN), De Cuyper (BHA), Groß (BHA), Silva (BOU), plus Egan (HUL), Tavernier (BOU), Janelt (BRE) in some plans; chance of a booking in a match 19-21%; P(at least one of the five S9 players is booked in GW18) = 67%, P(nobody banned for GW19) = 33%.

| Strategy | GW18 xP | GW19 xP | GW18-22 | held to GW27 | net BB value | P(all 15 play) | FT at GW19 | paired 2-week mean | P(better than roll) |
|---|---|---|---|---|---|---|---|---|---|
| BB18, no transfers | 68.60 | 57.59 | 293.97 | 576.7 | 8.33 | 0.157 | 3 | 125.58 | 0.55 |
| BB18, 1 transfer | 69.06 | 56.70 | 292.32 | 573.1 | 8.67 | 0.160 | 2 | 125.68 | 0.55 |
| BB18, 2 transfers | 68.62 | 57.36 | 293.76 | 576.4 | 8.11 | 0.159 | 1 | 125.39 | 0.52 |
| Roll, BB19 | 55.71 | 70.81 | 293.08 | 573.8 | 9.02 | 0.157 | 3 | 124.78 | - |
| 1 transfer, BB19 | 56.04 | 70.59 | 293.00 | 574.2 | 9.07 | 0.159 | 2 | 125.39 | 0.54 |
| 2 transfers, BB19 | 56.17 | 70.62 | 294.57 | 577.2 | 8.62 | 0.173 | 1 | 122.84 | 0.42 |
| 3 transfers (-4), BB19 | 52.17 | 70.79 | 290.74 | 573.5 | 8.67 | 0.172 | 1 | 119.82 | 0.31 |

* **They are statistically indistinguishable at the top.** Differences of 0.6-0.9 points on a two-week sd of about 18 (sd of the paired difference 7.4-8.8); P(better than roll) is 0.52-0.55. The engine's objective ranks roll+BB19 first (309.4 vs 308.5), the pure GW18-22 points rank BB18 first (293.97 vs 293.08): **the sign flips with the metric**, which is what indistinguishable means. The hit plans (2T and 3T with BB19) are worse (-1.9 and -5.0 against roll in the paired simulation); the 2T plan's pure-points edge over five weeks (+1.5) does not survive the two weeks that include the bans (it needs a hit to respond in 27% of worlds).
* **Expected minutes of all fifteen.** Mean expected minutes 80.8 per player (minimum 67 for Wirtz); P(all fifteen play) is only **0.157** and the expected number not playing is **1.73** in either week: a Bench Boost this year is worth about its net 8-9 points, not the gross bench total (12.9-14.1). M1 (shadow) puts every regular at 0.89-0.96, consistent with this.
* **Suspension exposure.** Waiting (BB19) carries it; playing now (BB18) does not: with the roll plan the mean gain from the best GW19 response is 4.0 points and a ban hits at least one player in 67% of worlds; BB18 has no ban in the Bench Boost week at all (its response value only affects the week after).
* **Does waiting's risk outweigh its benefit?** Break-even shrinkage of the forecast gap (the fraction of the between-weeks forecast advantage that is real) is s* = 3.36 (no transfers), 1.34 (one transfer), 4.19 (two). The validated estimate is **0.37** (95% interval -0.21 to 1.07); at s = 0.37 waiting is worth -1.02, -0.84 and -3.06 points over two weeks, at s = 1 (the forecast taken at face value) -0.80, -0.30, -2.55, at s = 0 -1.14, -1.17, -3.35. With no transfers or two transfers waiting loses at every s in the data's range (-0.21 to 1.07). With **one transfer the break-even sits at the top of that range** (s* 1.34 here; 0.79 in a second n = 4,000 preview, i.e. Monte Carlo noise of about 0.5 in s*): waiting would pay only if the forecast gap were taken at about face value, and then by less than 0.3 points. Overall the risks of waiting outweigh its benefit by about 1 point, below the detectability limit, so this is a lean toward playing early, **not a proven edge**. (One-third shrinkage: the 0.37 comes from the week-to-week slope on three seasons of weekly Bench Boost values: validated; larger values such as 1.0 are shown as experimental bounds only.)
* **Flexibility.** Roll or one transfer keep 3 or 2 free transfers at the GW19 deadline; the two-transfer plans 1; waiting needs those transfers in about two worlds in three to replace a banned player, which is exactly what the extra flexibility pays for.
* **What the previous GW19 plan was not allowed to do:** it was not retained by default. The decision between BB18 (0 or 1 transfer) and roll+BB19 is made on the final pack; the preview already says: no evidence to prefer waiting, mild risk-based reasons to play now, near-equal points.

## 6. Part G: GW18 preparation and automation

* Official: GW18 deadline Tue 29 Dec 2026 18:00 UTC; GW19 Fri 1 Jan 2027 18:30 UTC; first-half chip window ends with the GW19 deadline.
* GW17: all ten fixtures are finished provisionally (23:12 UTC Sunday); the gameweek is not officially finished/data-checked (bonus confirmation).
* **Automated, no Claude required** (`scripts/v10/gw18_decision_pack.py`, started as managed background tasks): provisional pack Tue 07:30 UTC, final pack Tue 12:30 UTC, last check Tue 16:00 UTC. Each refreshes official data, runs the complete repaired engine on the live ledger exactly as the dashboard button does, runs the Bench Boost study, and writes an immutable, hashed, read-only pack under `~/elite-fpl-evidence/gw18/` with a macOS notification. The pack contains only mechanical and challenger material; the final human judgement is written separately.
* The scheduler (launchd tick) will also run when the recommendation is stale; the first such run is expected Mon ~12:17 UTC and a watcher records the evidence (section 8).
* The pack flags: battery power, failed engine run, failed study, missing official data.

## 7. Part F: final GW17 scoring (done: data-checked 28 Dec, scored 16:16 UTC)

Official: GW17 finished and data-checked; **our score 55** (average 60, highest 136), total 1,065, **overall rank 642,483 (from 462,572)**, GW17 rank 7,669,020, bench points 34 (uncounted: no Bench Boost). Mini-league: second, **2 points behind Steve (1,067)**, Louis 1,060. Outputs: `out/*.refresh_20261228T161616Z.txt` in the post-mortem scratch area (provisional versions preserved beside them).

* **Forecast vs outcome.** Pre-deadline expected 55.5; realised 55 (the provisional 49 was Fernandes still to play). The 'stinker' of 49 became an average-minus-5 week, one sd (about 9.8) inside the forecast.
* **Candidates, official points.** Submitted S9 55; engine mechanical S1 55 (identical XI and captain; S9 bench 34 vs S1 bench 12 uncounted); unchanged squad 58 (+3, z 0.41); no-chip challenger variants 61 and 62; hindsight-best XI of the S9 squad 83; best hindsight one- and two-transfer squads 78 and 98; hindsight Bench Boost plans 18-19 above S9 (not knowable beforehand: pre-deadline value had rank correlation -0.39 with realised among Bench Boost candidates).
* **Wildcard tracking (static pair, A = Wildcard squad S9, B = original squad):** realised A - B = **-3** in GW17 against +0.76 expected (sd of the difference about 9); expectations GW17-19 +2.70, GW17-21 +5.45. **One week of -3 is 0.3 sd; the Wildcard is not called a success or a failure; the verdict date is after GW21.**
* **League projection (static squads, GW18-22):** P(ahead of Steve after GW22) 0.81 (0.71-0.75 with the spread inflated 1.3-1.6x); P(top of the league) 0.72; illustrative, not calibrated.

## 8. Acceptance table

See section 11 of `STAGE10_REMEDIATION_RESULTS.md` for the original table; the changes this pass are:

| Criterion | Status |
|---|---|
| First live scheduled run publishes a fresh, verified recommendation | **met**: 28 Dec 12:17 UTC launchd tick ('material change: Barnes price 6.6 -> 6.7'), 95.5 s, verified, legal, page FULLY VERIFIED, health ok, 0 open alerts, launchd exit 0; later runs 28 Dec 18:17 (70.9 s), 29 Dec 08:17 (79.2 s) and an overnight hold for mains power (alerts 06:03-07:47) behaved as designed (evidence file `first_scheduled_run_evidence.json`: PASS) |
| Dashboard FAILED explained and cleared by a successful run | met (stale `status.json` from the 26 Dec failure was newer than the old GW17 record; a real run on the live ledger published a verified GW18 record and the page shows FULLY VERIFIED) |
| Automatic recovery after failures | met on scratch with the real clock (injected failure -> cold retry -> verified); sleep recovery unit-tested, **real sleep not benchmarked** |
| Scheduler failures cannot be reported as successful | met (failure signatures, streak counter, warnings at 2, alerts at 3, backoff; tick exit code, notification) |
| Heavy historical four-chip scenarios re-run | **met for GW6 and GW12** (22 scenario rows, 0 violations); earlier GW3, GW14 and Stage 9 families were not re-run today |
| Cold/warm/prepared/price-change/late-injury runtimes reported separately | met (section 4, final table) |
| Independent XI verification, resolution labels, stop rule, suspension trees, shadow recording, equal review, three-way comparison | built, tested, committed (section 1) |
| Minutes challenger evaluated and registered shadow-only | met (section 2; promotion criteria fixed in advance) |
| Optimiser's curse explained and tested out of sample | met (section 3): incumbent policy retained |
| GW18 vs GW19 Bench Boost prioritised | met (final pack `final_20261229T125234Z`, section 10) |
| Final GW17 scoring | met (section 7); Wildcard verdict deliberately deferred to after GW21 |
| Complete backup restored successfully | met (restore-verified 21:18 UTC); **met for commit 89fcd16: backup `stage10-20261229T125748Z` created and restore-tested 29 Dec 13:00 UTC (26 checks, 0 failures; bundle HEAD 89fcd16; restored code 43 tests pass; restored ledger verifies 225 files)**; later documentation commits are not in it |

## 9. Unresolved limitations (honest list)

1. The first unattended run is verified, but only five unattended/live runs exist (all one-chip weeks); a failure-and-recovery sequence on the live ledger has not happened (it was shown on a scratch ledger); a real sleep/wake has not been benchmarked.
2. Heavy-scenario families re-run for GW6 and GW12 only; p95 over six four-chip runs is the worst observed; four-chip runs finish in 506-525 s, about 75 s inside the target; battery-path timing exists for one live run (99.6 s).
3. Part B equal review covers solve-free checks for every strategy; re-solve-based checks only for the recommendation.
4. Minutes challenger is shadow only; evidence from random squads, not full historical decisions; promoted/new-player slice inconclusive; the 10-gameweek prospective test has not started.
5. Curse ratio r is unstable by season (0.66/0.94/1.00): the policy is tested, not proven.
6. Bench Boost studies model independent bookings and an assumed 2.5% unflagged unavailability; forecast error is in the model variances, not added again; the shrinkage 0.37 has a wide interval.
7. Free-transfer count (2) is derived, not read from FPL: the user must confirm it on the transfers page.
8. Production has none of this; promotion is out of scope and not authorised.

## 10. Operations record, 28-29 Dec (feature freeze: operational verification only)

* **Failure: the Tuesday 07:30 provisional and 12:30 final packs were never produced.** Cause: I had started them as background tasks of the working session; when that session ended, the tasks were stopped, and the watchers and the benchmark waiter with them (the GW17 and scheduled-run watchers had already completed). This broke the design rule that the weekly workflow must not need Claude running. Repair: the 12:52 UTC final pack was produced by hand at once; the 16:00 UTC last-check pack is now a one-shot **launchd job** (`com.elitefpl.gw18.check1600`, in `~/Library/LaunchAgents`, to be removed after use) that does not depend on any session. The 07:30 provisional pack cannot be recreated; the unattended 08:17 record (same mechanical label) stands in as the morning record.
* **Final pack `~/elite-fpl-evidence/gw18/final_20261229T125234Z`** (immutable, hashed): engine run 20261229T125235Z-77310 verified and legal in 99.6 s on battery with 3 workers (22 solves); every decision feature executed in the live record (`xi_verification` max gap 0.00, `statistical_resolution`, `suspension_tree`, `strategy_reviews` x5, `shadow_minutes` M1 with 691 rows); study with all eight strategies at n = 20,000.
* **Result:** mechanical roll + Bench Boost GW19; final judgement Bench Boost now with no transfers (record `FINAL_JUDGEMENT_20261229T1305Z.md`). Paired two-week means: BB18 1T 125.95, BB18 0T 125.81, BB18 2T 125.77, 1T+BB19 125.21, roll+BB19 124.86, 2T+BB19 123.25, BB18 3T 122.12, 3T+BB19 120.14. Waiting for GW19 is worth a positive amount on **0 of 9** pair/basis combinations at the validated shrinkage 0.37 and at 1.0: the risk of waiting (-1.6 to -3.3 points over two weeks) exceeds its forecast advantage (+0.5 to +1.2 before shrinkage, about +0.2 to +0.4 after), though by about one point, which is below the detectability limit.

### Report deficiencies found by using the pack alone (to fix after GW18; not fixed during the freeze)

1. **No decision line**: the pack reports the mechanical choice (roll + BB19) next to a study whose paired simulation prefers BB18; the reconciliation (objective vs pure points vs risk-aware simulation) had to be done by hand.
2. **The main review and the equal review disagree about the same plan**: main review: optimiser's-curse ok (+0.83), confidence medium; equal review of the identical plan: curse fail, model agreement fail, confidence low. Cause: the main review's comparator is the objective runner-up (BB18 1T), the equal review's is the best pure-points alternative (2T no chip, 295.09). The conservative reading is used.
3. **The pack omits the exact team sheet and the buy/sell prices of every strategy** (extracted by hand from `solves.json`/the squad): for BB18 0T there are no transfers; for the one-transfer variants Wirtz sells at £7.8m (market £8.1m) and Gibbs-White costs £7.9m, leaving £0.0m.
4. **Two-week simulation vs five-week forecast**: the Monte Carlo covers GW18-19 only; the three-basis waiting table shows the conclusion survives, but the pack does not say which horizon governs.
5. **Free transfers 2 are derived, not read**; the pack prints a reminder but cannot check.
6. **Bench-boost study text is written before its last line**; 'finished in' never appears in the file (cosmetic); no pack-level execution-time line.
7. **Timer fragility** (above).
8. Strategy equal review covers solve-free checks only; simpler-alternative re-solves exist only for the recommendation (known).
