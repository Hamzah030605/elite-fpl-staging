# GW17 decision analysis (2026-12-26, deadline 11:00 UTC)

Written for: the manager (entry 5804101), as a durable record of the pre-deadline analysis. Read-only throughout: nothing was submitted to FPL, nothing was written to the live ledger, no code was deployed.
All runs used isolated folders; the tools and raw outputs are in `gw17_analysis/` beside this file (copy of the scratch work).

## 0. Decision records (kept separate)

| Record | Action |
|---|---|
| **Mechanical (engine rule, pre-registered)** | **Wildcard now**, 9 transfers: Verbruggen>Trafford, Kinsky>Tzolakis, Gabriel>Silva, Hill>Muharemović, Thomas>Jacquet, Diop>Hume, Gibbs-White>B.Fernandes, Tavernier>Groß, Evanilson>Delap. Bank £0.2m, 2 FT next week, BB planned GW19. Confidence low (close call). |
| **Challenger (policy v2, shadow; never decides)** | No chip, 2 transfers: Gibbs-White>B.Fernandes, Evanilson>Kusi-Asare (bank £0.2m, FT next week 1). Curse-adjusted 294.89 vs 289.44 for the rebuild. |
| **Final judgement (mine)** | Same as mechanical: **Wildcard now**, same XI, Haaland (C), B.Fernandes (VC). Confidence low: the leading plans are inside ~1 point over five weeks. |

Team sheet (all three records share the captaincy): XI Trafford; De Cuyper, Silva, Muharemović; B.Fernandes, Barnes, Groß, Wirtz, Gomez; Haaland, Calvert-Lewin. Bench in order: Tzolakis, Delap, Jacquet, Hume. Expected GW17 points 55.5 (59.7 with automatic substitutions).

## A. GW16 retrospective (descriptive; nothing tuned)

* 103 verified: official 103 = XI points 90 + Haaland captain bonus 13; no automatic substitution fired; the 19 points on the bench (Calvert-Lewin 11, Thomas 4, Kinsky 2, Diop 2) did not count. Overall rank 737,655 -> 462,572; total 1010; GW16 average score 68.
* Every one of the 26 distinct pre-registered GW16 plans scored on actual points under identical rules (XI/captain/bench as the plan chose, autosubs by real minutes, hits charged):

| Strategy | Forecast (no subs) | Actual | vs applied | paired z |
|---|---|---|---|---|
| Bench Boost now + Van Hecke>Hill | 68.4 | 123 | +20 | +1.29 |
| Bench Boost now, no transfer | 65.6 | 120 | +17 | +1.02 |
| **Applied: Van Hecke>Hill, no chip** | 56.4 | **103** | 0 | - |
| Roll both transfers | 55.0 | 101 | -2 | -0.14 |
| Challenger (Van Hecke>Hill, Gomez>Groß) | 56.9 | 95 | -8 | -1.94 |
| Mechanical Wildcard (published) | 56.8 | 91 | -12 | -1.41 |

* Rank of the applied plan: 13th of 26 by actual points. Realised minus forecast was +21 to +57 for every plan (the applied plan +46.6): Barnes +13.9, Gomez +11.8, De Cuyper +9.2, Haaland (captained) +13.5, Verbruggen +4.3 = 52.8 points of surplus. The Wildcard plans sold Barnes (18 points); the Bench Boost plans gained from Calvert-Lewin's 11 on the bench.
* Noise: a regular starter's residual sd this week was 3.11; every |z| above is below 2; none of these gaps can establish that a decision was good or bad. The Wildcard's real objective is a five-week horizon and GW17+ has not been played. The Bench Boost gap (+20 realised vs about +10 expected net) is a favourable outcome for a chip that remains available, not evidence the decision was wrong: the chip's value moved to a later week.
* Forecast errors (379 players with xP>0.5 or minutes): MAE 1.81-1.93 for every model, bias -0.2 to -0.3 (forecast below actual), correlation 0.40-0.44; avg of 7 = 1.81. D4 had the highest correlation (0.438) but the margin is one gameweek of noise.
* Decision quality: the pre-registered rules were followed for GW16; the final judgement (no chip) was a near-tie call recorded as low confidence. Nothing here changes any model or policy.

## B. Pipeline, data and model freshness

* Data refreshed 00:05, 01:36 UTC (full engine runs, 6 workers, mains power): same Wildcard recommendation, 0 price changes, no flags. Deadline 11:00 UTC; first kickoff 12:30 UTC (Aston Villa v Leeds); no postponed or provisional fixtures in GW17-19.
* **Prices**: the nightly change happened before the 00:05 run (five falls appear between the 22:53 and 00:05 snapshots), so all analysis is on post-change prices; the next scheduled change is expected after the deadline (inferred from the timing of the last one, not confirmed).
* Free transfers: the app derives the count (2) from history. My independent replay of the season history (chip weeks keep the count) also gives 2. Only your account could confirm it directly. Bank £1.6m, squad value (selling) £98.6m, total budget £100.2m.
* Model coverage, verified against the data (not the column being non-null): control, struct, ridge cover GW17-27; D4 is a copy of control after GW21; A1/D5 forecast 373 players for GW17-21 only; D6 differs from control only in GW17 (odds exist for GW17 only). So **6 models natively cover GW17-21, 3 beyond**; "nine engines agree" overstates the independent evidence. All comparisons below use only natively covering models on identical horizons; nothing is zero-filled.
* control = 0.5 structural + 0.5 ridge (ridge coefficients trained on 2023-24..2025-26, frozen 30 Nov; its inputs are rebuilt through GW16 every run). Struct and ridge deviate from control in exactly opposite directions (correlation of departures -1.00), so control is not independent of them. Independent information: the struct-ridge axis, the D4/D5 minutes adjustments (correlation of departures 0.98 between D4 and D5), and a small A1 effect.
* D4 and D5 are frozen bundles (SHA-256 manifest, read-only, trained through GW12, 4 gameweeks stale). Retraining in place is refused by the code and would break the prospective comparison; a changed model is a new version registered and run alongside before any use. I did not retrain; the sensitivity is "exclude D4/D5" (G3).
* Known engine defects (reported, not fixed): objective -inf for non-control-generated candidates (so "pure-points lead -4.57", "+inf", "optimiser's curse: fail" are artefacts); the scheduler/dashboard button fails with a PermissionError (sealed read-only files) in the deployed staging-2 code (fixed only in the uncommitted worktree).

## C. Challenge of the Wildcard: every transfer (control/6-model xP over GW17-21 unless stated)

| Out (sells) | In (buys) | xP out | xP in | delta | Reason |
|---|---|---|---|---|---|
| Verbruggen 4.8 | Trafford 5.2 | 17.4 | 18.0 | +0.6 | tie-level (noTrafford -0.23); LEE fixtures even |
| Kinsky 4.5 | Tzolakis 4.7 | 15.2 | 17.1 | +2.0 | form 5.0 vs 2.8; saves 4.3/90 |
| Gabriel 8.1 | Silva 5.3 | 23.1 | 20.2 | -2.9 | sells value for budget: frees £2.8m. keepGabriel costs 0.4 pure / 1.45 sub-aware |
| Hill 5.9 | Muharemović 5.5 | 20.1 | 20.1 | 0.0 | NO real reason: a tie broken by "more engines generated it" and £0.4m; keepHill variant -0.13 pure / -0.41 sub-aware (noise) |
| Thomas 3.9 | Jacquet 5.3 | 14.5 | 18.6 | +4.1 | bench cover/BB19 value |
| Diop 3.8 | Hume 4.1 | 10.9 | 16.6 | +5.7 | Diop 1.7 ppg; Hume pens/corners 3rd order, form 6.0 |
| Gibbs-White 8.0 | B.Fernandes 11.7 | 22.5 | 27.8 | +5.3 | see D |
| Tavernier 6.6 | Groß 6.4 | 20.2 | 21.5 | +1.3 | Groß 100 pts (49.9% owned), starts every game |
| Evanilson 6.5 | Delap 5.3 | 18.4 | 16.4 | -2.0 | frees £1.2m; Delap is bench cover (minutes 83/59/0/83/67 last five): noDelap -0.36, tie |

Answers to the ten questions (constrained Wildcards solved on the full pool; pure 6-model GW17-21 / substitution-aware delta vs the published squad):

1. Why sell Gabriel? His £8.1m funds Fernandes and cheap quality elsewhere. Keeping him costs -0.40 / -1.45. A genuine, small preference.
2. Why sell Hill? Not a real preference; keeping him is -0.13 / -0.41. Equivalent. If you prefer keeping a player you just bought, A3 (sells only Gabriel of the pair, buys Bogle) is a legitimate tie.
3. Muharemović over Hill? Equal xP (20.05 vs 20.08), £0.4m cheaper, Hill's fixtures slightly easier, Muharemović +150k net transfers (price-rise candidate). A tie.
4. Retain Gomez and Barnes? Selling Gomez -1.20 / -1.41; Barnes -2.23 / -3.23; both -3.70 / -5.15. Strongly supported (value per £m 7.9 and 6.8; Barnes form 9.4).
5. Delap? Selling alternatives: noDelap -0.36 / -0.18 (N.Jackson+Petrović), keep Evanilson -0.55 / -0.87, Thiago -1.72, Kusi-Asare -1.58. A bench-quality tie.
6. Trafford+Tzolakis? noTrafford -0.23, noTzolakis -0.23, neither -0.92 / -1.41, keep Verbruggen+Kinsky -1.01 / -1.48. Best pair; small margins.
7. Jacquet+Hume? noJacquet+Hume -0.17 / -0.61; Hume alone -0.18. Near-ties.
8. Fernandes? noFernandes -1.56 pure (0 of 6 models) / -0.64 sub-aware. See D.
9. Afford Fernandes plus Gabriel or Hill? Yes: Fernandes+Gabriel (bank £0.0m) -0.40 / -1.45; Fernandes+Hill -0.13 / -0.41; both together needs selling Wirtz: -1.43 / -2.07.
10. Smaller Wildcard? exactly 7 changes -0.23 / -0.62; 6 -0.96 / -1.25; 5 -1.53 / -1.32; 4 -1.62 / -1.71; 3 -2.36 / -4.04. Seven or more are needed to get within a quarter-point pure.

Honest summary of what the nine transfers buy: Wildcard transfers cost nothing; the squad improves by +5.0 xP over holding the current squad for five weeks and by +10.6 to GW26 (held basis), of which the 2-transfer Fernandes pair alone delivers +5.4 (279.74 vs 279.29 for the full Wildcard squad when held with no later moves). The rest of the Wildcard's value is bench/keeper quality (Bench Boost GW19 worth 9.7 net) and chip economics, not nine large upgrades.

## D. Fernandes

* Minutes: 15 starts in 16, 1,350 minutes, xmins 84, chance of playing 100%, no news. Penalties 1st, corners/indirect free kicks 1st, direct free kicks 1st.
* Sustainable or form? Season: 7 goals vs 6.37 xG, 4 assists vs 4.31 xA, 86 points vs 81.8 underlying (5.73 vs 5.45 per game). Last 3: 34 points vs 26.8 underlying (11.3 vs 8.9 per game) is the form spike; the forecast (5.56 per week over GW17-21) sits on the season line, not on form 7.8. Points are spiky: last ten [1,1,2,10,2,4,1,16,3,15].
* Premium midfielders (price >= £8.0m, available): Fernandes 27.8 xP GW17-21 (4.78 per £m); Wirtz (owned) 23.3; Gibbs-White (owned) 22.5; Palmer 20.4; Rogers 20.4; Barcola 17.4; Semenyo 12.0. He is the only premium midfielder clearly ahead of what you own.
* Marginal improvement vs combined downgrades: Fernandes over Gibbs-White +5.3 xP; the three funding downgrades (Gabriel>Silva, Hill>Muharemović, Evanilson>Delap) cost -4.9. His net contribution to the Wildcard is -1.56 pure / -0.64 sub-aware if he is removed.
* Stress tests (re-planned solver, 6-model pure GW17-21): Wildcard-now falls from 293.93 to 292.37 under a 10% cut and stays there (the solver drops him); the best waiting plan overtakes at 292.72. Fixed plan (buy him, then he disappoints): -3.2 at -10%, -6.2 at -20%, -8.9 at -30% for the Wildcard; the one-transfer plan equals it at a 2.5% cut; the roll equals it at 13.2%.
* If he misses GW17: the published plan loses -2.0, the two-transfer-now plan -2.75; plans that have not bought him yet lose nothing (Bench Boost now + 2T: 294.60). The engine's "single-player dependence" flag is real.
* Ordinary free transfers: Gibbs-White+Evanilson > Fernandes+Kusi-Asare (bank £0.2m, no hit) is the best Fernandes route: +5.44 over keeping the squad vs +2.24 for the best 2-transfer plan without him. Affordable only as a pair (no single sale funds him).

## E/F/J. Chip schedules and alternatives

Six placements of WC and BB (best plan for each; pure = no substitution credit, 6 models GW17-21; sub-aware = engine's calibrated autosubstitution model, control+D4 at the archive and half no-play rate; 17-26 = control/struct/ridge, squad held after GW21):

| Placement | Best plan | pure 17-21 | pure 17-26 | sub-aware 17-21 |
|---|---|---|---|---|
| WC17 + BB19 | published Wildcard | 293.93 | 578.15 | **312.70** |
| WC17 + BB18 | WC now, BB next week | 293.50 | 579.29 | 312.18 (312.74 for a D4-built squad) |
| WC18 + BB19 | 2T Fernandes now, WC next week | 294.19 | 578.43 | 311.74 (312.43 for the d4-built N2) |
| WC18 + BB17 | BB now + Diop,Evanilson>Silva,Barry | 294.60 | 581.78 | 310.21 |
| WC19 + BB17 | BB now, WC GW19 | 293.21 | 580.23 | 309.78 |
| WC19 + BB18 | roll, BB GW18, WC GW19 | 292.89 | 580.02 | 309.34 |
| BB only, WC unused | BB17 / BB18 / BB19 | 290.33 / 289.16 / 289.09 | 574.9 / 569.4 / 570.1 | 309.0 / 308.1 / 307.7 |

Both chips are used before expiry in every leading plan; leaving the Wildcard unused is worse by 3+ points. Leaving either chip to GW19 costs 1.6-4.5 (sub-aware) and removes any second chance.

**Gross vs net Bench Boost.** Bench points (gross) 11-14 per week; net of normal autosubstitutions 6.3-9.7 (8.4-12.0 at half the no-play rate): published Wildcard squad 8.6/7.9/8.7/7.9/7.8 for GW17-21; current squad 7.2/7.0/6.3/7.2/6.8; a squad with a cheap bench (Kusi-Asare) 4.2-5.0. The pure-points ranking (Bench Boost now + 2T first) counts a Bench Boost week fully but gives the bench no credit in normal weeks; on the complete (substitution-aware) basis it falls to -2.5 vs the Wildcard. Rotation stress (every expected minute -10): the Wildcard's lead over Bench Boost now widens from 1.4-2.0 to 5.8-6.4 points.

Leading alternatives, full team sheets (XI / captain / bench):
* A Wildcard now: above. B 2T Fernandes now: GK Verbruggen; Gabriel, De Cuyper, Hill; Fernandes, Barnes, Wirtz, Gomez, Tavernier; Haaland, Calvert-Lewin; bench Kinsky, Thomas, Diop, Kusi-Asare; C Haaland, VC Fernandes; Wildcard GW18 builds the same squad as A (identical final squad). D Bench Boost now + Diop,Evanilson>Silva,Barry: GK Verbruggen; Gabriel, De Cuyper, Hill, Silva; Gibbs-White, Barnes, Wirtz, Gomez; Haaland, Calvert-Lewin; bench Kinsky, Thomas, Tavernier, Barry; WC GW18 (cheap bench afterwards: Dubravka, Kusi-Asare, O'Nien). E 1T Evanilson>Thiago. F roll (bank £1.6m, 3 FT). 3 transfers (-4) is -3.2 to -4.3 in every schedule.
* Exhaustive no-chip transfer search (exact selling prices; 6 models; squad held GW17-21): top single Evanilson>N.Jackson +1.38 (6/6), Evanilson>Thiago +1.18, Thomas>Muharemović +1.16, Gomez>Groß +1.12; top pair Evanilson+Kinsky>N.Jackson+Trafford +2.24; best containing Fernandes +5.44.

## G. Forecast robustness and uncertainty (all uncalibrated simulations are labelled)

* Correlations 0.89-0.999 (ridge least); groups of independent information: {struct, ridge, control} / {D4, D5} / {A1}.
* Pairwise model agreement (6 models, pure): Wildcard-now beats the roll in 6/6 but loses to 2T-Fernandes+WC18 (0/6) and BB-now+2T (0/6), and ties 1T (3/6). On the substitution-aware basis the Wildcard leads every one of these.
* Leave-one-out and stale D4: the ranking is stable except that excluding D4 and D5 widens the Bench-Boost-now+2T lead on the pure basis (296.7 vs 295.8).
* Paired simulation (3,000-4,000 runs; gamma points, team-week shocks sd 0.30, absences from xmins; truth = a random native model; uncalibrated): GW17-21 differences between the leading plans are +/-1.5 with sd 9-18 and P(better) 0.47-0.57: statistical ties. Bench Boost now + Fernandes pair is clearly worst (-4.1, P 0.40). At doubled absence rates the Wildcard-now family leads the Bench-Boost-now plans.

## H. Free-transfer valuation (pure and substitution-aware, GW17-21, terminal vs immediate)

* Free transfers held: Wildcard now 2/3/5 at GW18/19/21 and 5 at GW22 (cap reached at GW21, makes no transfers GW18-21); 2T-then-WC 1/1/3, 4; BB now + 2T 1/1/3, 4; roll 3/3/5, 5.
* Substitution-aware points: the Wildcard leads for every value of a free transfer from 0 to 2 (terminal basis) and up to 1.39 (immediate basis); above that rolling leads (by 0.11 at 1.5, 0.61 at 2.0).
* Pure points (no substitution credit): Bench Boost now + 2T leads below 0.67 per transfer, the Wildcard from 0.75; on the immediate basis the roll leads above 0.79.
* Double counting: the Wildcard plan makes no transfer GW18-21, so the engine's FT_VALUE credit is for transfers the plan never uses; their worth is the real-world option (injuries, price moves, hits avoided), and the cap of 5 wastes any further saving.
* The engine's objective carries +13 to +16 points of heuristic utility on every plan (bench weights 0.03/0.21/0.06/0.002, FT values 2/1.6/1.3/1.1, bank 0.08 per £m, vice 0.1, FT-use penalty 0.2, no transfers in the last two horizon weeks). Reported separately from every expected-points table above.

## I. Prices and affordability

* Selling prices from the transfer history (FPL rule: purchase + half the rise, full fall): Verbruggen 4.8, Kinsky 4.5, Gabriel 8.1, Hill 5.9, De Cuyper 5.5, Thomas 3.9, Diop 3.8, Wirtz 7.8, Gibbs-White 8.0, Tavernier 6.6, Barnes 6.3, Gomez 5.0, Haaland 15.7, Evanilson 6.5, Calvert-Lewin 6.2 = £98.6m + £1.6m bank = £100.2m. Not verifiable from your login (not available to me); the app's own state replay agrees.
* Wildcard cost: £100.0m, bank after £0.2m, legality verified by the engine and by independent arithmetic (shape 2/5/5/3, max 3 per club; no flags).
* Stress tests (arithmetic + re-solved): any one or two incoming rises of £0.1m leave the plan legal (bank £0.0-0.1m). Four rises (Fernandes, Hume, Trafford, Tzolakis) or four falls on sold players break it; the re-optimised fallback differs only on the bench (O'Nien/Ajer for Hume/Jacquet) and costs 0.3-1.3 points. FPL's projections put no incoming player at or above 100% at the next change (Hume 82% -> 97%), and that change falls after the deadline.
* Value of money: about 0.14-0.34 pure points per £0.1m over five weeks.

## K. Final adversarial review

* **Strongest case against the Wildcard:** on pure points (no substitution credit), on the 8-week horizon and in the model-by-model table, two-transfer plans keep the chip and end at the same final squad (B) or a stronger long-horizon structure (D). Wildcard now beats the 2T-then-WC18 plan by nothing in GW17 starting-XI terms (-0.3) and spends its 7 extra transfers one week early. Its edge is below one point per five weeks (MC ties). It depends on one player: a 2.5% cut in Fernandes's forecast equals the one-transfer plan; missing GW17 costs 2.0. Nine transfers commit £100.0m at today's prices with a £0.2m margin.
* **Strongest case for:** (1) on the complete, substitution-aware expectation the Wildcard leads every waiting plan by 0.6-1.4 and every Bench-Boost-now plan by 2.5-3.3, and widens under rotation stress; (2) with all unvalidated heuristics removed the solver itself chooses the Wildcard (296.60 pure vs 295.86 BB-now vs 295.3-295.5 waiting; substitution-aware 312.3-312.5 vs 303-308 for Bench Boost now and 310.9-312.3 for the waiting plans; the 2T-then-Wildcard plan ties it on that basis); (3) the six-model consensus objective reproduces the published squad exactly; (4) it keeps two free transfers (2T-first leaves one) and reaches the cap; (5) a later Wildcard faces price drift (rising buys Hume/Fernandes/Jacquet, falling sells Evanilson/Diop/Gibbs-White: roughly £0.3-0.5m, about 0.1-0.7 points); (6) it makes the best Bench Boost squad (net 9.7 at GW19); (7) it is the pre-registered rule.
* **Nine transfers justified?** Not by large upgrades: +0.6 to +1.4 over the waiting alternatives, +0.3 to +5 depending on basis. They are free (chip) and fund a stronger bench/keepers; fewer than seven changes costs 1-2 points.
* **Defence sacrificed?** Starting defence xP over five weeks 62.0 vs 65.0 now (-0.6 per week); bench defence +9.8. Clean-sheet and fixture quality are comparable (Silva 0.31 CS/90, Gabriel 0.44).
* **Is waiting costly?** 0 to 1 point in expectation (pure +0.26 for B, sub-aware -0.96), two banked free transfers, and £0.3-0.5m of price drift; it buys information about GW17 results.
* **Bench Boost now better structure?** Only on the pure basis; no on the substitution-aware basis or under rotation stress.
* **Unvalidated assumptions that matter:** FT/bank/bench heuristics in the objective; the no-play calibration behind the substitution-aware numbers; model independence (about 3 independent forecasts); the 5-week horizon; derived free-transfer count; the 0.83 realisation ratio in policy v2; Fernandes's level of 5.56 per week.
* **With all heuristics removed:** Wildcard now (above).

## L. Verification log and limitations

* Full engine runs at 00:05, 01:36, 06:28 and 08:18 UTC (the last on battery power at 100%, 3 workers): identical action every time, bank after £0.2m, 0 price changes since 00:05, no flags on any squad or plan player; prices and flags probed every 10 minutes from 01:42 to 08:20 with no change.
* Press-conference summary (Fantasy Football Scout, 23 Dec; a summary of a long page): Maresca said Haaland needs rest at some point (rotation hint; the vice-captain covers him if he does not play); Bournemouth's Rose said rotation continues; nothing reported about Fernandes, Wirtz, Barnes, Gomez, Calvert-Lewin or the Leeds trio. Silva, Groß and De Cuyper carry four yellow cards each (suspension risk later). Unverified: no official page lists these.
* Limitations: simulations uncalibrated; forecasts highly correlated; D4/D5 four gameweeks stale; solver horizons 5 and 8 weeks (8-week solves stopped with gaps up to 3 points); free-transfer count and selling prices derived from history; backup of the Stage 9 forecasts archive missing; scheduler/button broken until the staging fix is approved.

---

# M. Final squad-selection investigation (08:20-10:15 UTC, requested after provisional acceptance of Wildcard GW17 + Bench Boost GW19)

Raw tables: `gw17_analysis/results/final_squads_out.txt` (T1-T3), `final2_out.txt` (T4-T7), `final3_out.txt` (balanced minimax), `alts_out.txt` / `alts9_out.txt` (slot alternatives), tools in `gw17_analysis/tools/`. All evaluations: squad held, Bench Boost GW19, XI/captain re-chosen weekly, substitution-aware (control/struct/ridge x no-play rate 1.0 and 0.5), GW17-26 on control/struct/ridge only (the only models that natively cover it). D4 equals control after GW21 and D6 after GW17, so neither is counted as evidence there; D4/D5 are one cluster (departure correlation 0.98).

## M1. Finding in one paragraph
The published Wildcard (S1) is the *provably optimal* squad for the engine's avg(control, D4) objective (gap 0.000) and a legitimate near-tie, but it is partly tuned to the stale D4 model (the engine's tie-break counts avg and D4 as two engines although avg contains D4). The squad optimised on the control model (S9) has the **same starting XI** and differs in three bench slots: Kinsky (kept) for Tzolakis, N.Jackson for Delap, O'Nien for Jacquet. It is also what an equal-weight blend of the four independent forecast units picks (S13, identical except Petrović for Kinsky), and what a control-model optimisation to GW26 picks apart from two bench slots (S11). S9 scores +0.46 (GW17-21) and +1.67 (GW17-26) substitution-aware, has the best XI after Bench Boost (+1.9 over GW20-26), the lowest max and mean regret, and beats S1 in 6 of 6 paired simulations (+0.5 to +1.1 over GW17-21; +2.0 to +4.0 over GW17-26). It loses to S1 by up to 1.25 under struct, the D4/D5 cluster and A1 (GW17-21), and has a net Bench Boost 0.56 lower.

## M2. Squads (exact first-week Wildcards; all legal by the engine's check; bank after)
* S1 published (bank £0.2m): in Trafford, Muharemović, Silva, Groß, B.Fernandes, Tzolakis, Jacquet, Delap, Hume; out Kinsky, Verbruggen, Diop, Thomas, Hill, Gabriel, Tavernier, Gibbs-White, Evanilson.
* **S9 recommended (bank £0.1m, 8 transfers)**: in Trafford, Muharemović, Silva, Hume, O'Nien, Groß, B.Fernandes, N.Jackson; out Verbruggen, Hill, Gabriel, Diop, Thomas, Tavernier, Gibbs-White, Evanilson; Kinsky and De Cuyper, Wirtz, Barnes, Gomez, Haaland, Calvert-Lewin retained. XI Trafford; De Cuyper, Silva, Muharemović; B.Fernandes, Barnes, Wirtz, Groß, Gomez; Haaland, Calvert-Lewin; bench Kinsky, N.Jackson, Hume, O'Nien; C Haaland, VC B.Fernandes. GW17 expected 55.5 (59.6 with autosubs).
* S2 keep Gabriel (bank £0.0m): in Tzolakis, Silva, Groß, B.Fernandes, Petrović, Thomas-Asante, Hume, O'Nien. S3 keep Hill (£0.2m): in Trafford, Silva, Groß, B.Fernandes, Tzolakis, Delap, Bogle, Hume. S4 keep both (Wirtz sold; £0.0m): in Trafford, Silva, Groß, B.Fernandes, Tzolakis, Barry, Hume, Ahoka. S6 keep both and Wirtz (cannot afford Fernandes; £0.3m): in Trafford, Groß, Tzolakis, Silva, Delap, Elvedi. S7 exclude Fernandes (£0.0m): in Trafford, Silva, Groß, Tzolakis, N.Jackson, Bogle, Hume. S8 seven-transfer (£0.0m): in Trafford, Silva, Groß, B.Fernandes, Delap, Muharemović, O'Nien, keeping Kinsky and Hill.

## M3. Values (static squads; pure = no substitution credit; sub = autosub-aware)
| Squad | pure 17 / 17-19 / 17-21 / 17-26 | sub 17 / 17-19 / 17-21 / 17-26 | net BB19 (rate 1 / .5) | XI-only GW20-26 | sub GW20-26 |
|---|---|---|---|---|---|
| S1 published | 55.10 / 182.76 / 293.93 / 578.15 | 59.38 / 191.49 / 311.43 / 611.95 | 9.79 / 11.95 | 394.49 | 420.46 |
| S2 keep Gabriel | 55.79 / 182.03 / 293.53 / 579.22 | 59.82 / 190.92 / 310.98 / 611.65 | 8.51 / 10.57 | 395.90 | 420.73 |
| S3 keep Hill | 55.27 / 182.66 / 293.80 / 578.27 | 59.58 / 191.64 / 311.65 / 612.49 | 9.62 / 11.96 | 394.44 | 420.84 |
| S4 keep both | 55.61 / 181.66 / 292.50 / 577.02 | 59.82 / 190.81 / 310.49 / 610.27 | 8.96 / 10.97 | 394.00 | 419.46 |
| S6 keep both + Wirtz | 54.92 / 182.32 / 292.03 / 574.38 | 59.09 / 190.84 / 309.40 / 607.98 | 9.87 / 12.04 | 391.32 | 417.14 |
| S7 no Fernandes | 54.84 / 182.47 / 292.37 / 574.37 | 59.12 / 191.75 / 311.06 / 610.99 | 10.28 / 12.66 | 391.00 | 419.25 |
| S8 seven-transfer | 55.25 / 182.14 / 293.70 / 579.33 | 59.53 / 191.00 / 311.27 / 612.58 | 8.88 / 11.01 | 396.03 | 421.58 |
| **S9 control-built** | 55.08 / 181.92 / 293.51 / 578.46 | 59.37 / 191.26 / **311.89 / 613.62** | 9.23 / 11.46 | 395.30 | **422.37** |
| S13 equal-weight units | 55.08 / 181.99 / 293.57 / 578.45 | 59.37 / 191.22 / 311.83 / 613.55 | 9.19 / 11.43 | 395.30 | 422.33 |

Building a strong bench barely costs the XI after GW19: the cheap-bench squad (S10) has +2.5 XI points over GW20-26 but gives up 3.0 of net Bench Boost and 1.9 of substitution-aware points. Optimising the complete squad through GW26 (horizon 10, control, gap 0.0006) returns S1/S9's XI with two different bench players (S11), so the next three weeks are not driving the choice.

## M4. Per forecast model (substitution-aware GW17-21)
Struct / ridge / D4 / D5 / A1: S1 314.91 / 308.89 / 314.91 / 323.16 / 326.64; S9 313.81 / 310.62 / 313.78 / 321.78 / 326.38; S3 312.67 / 311.58 / 313.87 / 321.97 / 325.87; S7 311.84 / 310.61 / 313.40 / 321.52 / 327.13. No squad wins all four independent units: S1 wins struct and D4/D5, S3 wins ridge, S7 wins A1. S9 is never more than 1.25 behind the winner.

## M5. Rotation and minutes
All squads share the XI: mean expected minutes 82.1, no XI player below 75, about 1.65 points of expected output at risk from minutes shortfall. Bench expected minutes S1 81.4, S9 80.3 (O'Nien 78, 10 starts of 16; N.Jackson 76, 15 of 16; Delap 76, 13 of 16). Rotation stress (-10 minutes): S1 +12.31, S9 +11.97 (the gain is an artefact of the model; only differences matter, and they are 0.3). Doubled absences: S9 +18.35 vs S1 +17.92.

## M6. Fernandes forecast reductions (control, substitution-aware, GW17-26, squad held)
| Squad | 0% | 2.5% | 5% | 10% | 15% | 20% |
|---|---|---|---|---|---|---|
| S1 | 621.31 | 619.79 | 618.28 | 615.34 | 612.45 | 609.57 |
| S9 | 624.06 | 622.54 | 621.03 | 618.09 | 615.21 | 612.33 |
| S3 | 621.83 | 620.32 | 618.81 | 615.86 | 612.98 | 610.10 |
| S7 (no Fernandes) | 622.33 | 622.33 | 622.33 | 622.33 | 622.33 | 622.33 |

Break-even against the squad without him: S1 loses to S7 after a 1.7% cut; S9 after 2.9%. Among squads that hold him S9 is the most robust (max regret across the cuts 10.0 vs 12.8 for S1); S7 is immune but its central value is lower and it has the highest paired spread (sd 21-29 vs 13-17). A realistic haircut is small: the engine's pre-registered realisation ratio of 0.83 applied to his advantage over Gibbs-White is a cut of about 3% of his total forecast.

## M7. Suspension
Rule (secondary sources, consistent across Fantasy Football Hub, Fantasy Football Scout and Vavel; official FA table is an image I could not read): five yellow cards within a club's first 19 league matches = one-match ban; the 19th match is the club's, not the Gameweek number, and whether the 19th itself counts is unverified, so a 2-match and a 3-match window are shown. Delap is the in-season check: fifth yellow in GW13, 0 minutes in GW14. De Cuyper, Groß and Silva are each on 4 (card rate 0.25 per appearance, shrunk 0.20): P(ban in GW18-20) 0.49-0.58 each (3-match window; 0.36-0.44 for 2); P(at least one of the three) 0.86; expected missed starts 1.75 across the squad, expected cost 3.1-3.5 points (3.1 for a 2-match window). All candidate squads share the trio, so it does not change the ranking. Avoiding them does not pay: without Silva -0.3 net of the suspension loss, without De Cuyper -3.6, without all three -5.1, without Groß +0.4 (swap to Gibbs-White; inside the noise). Calvert-Lewin, Fernandes, Hume, Jacquet, Gabriel are on 3 (about 8% ban probability each).

## M8. Slot alternatives (each in the squad that contains it, other slots fixed; substitution-aware GW17-26 with Bench Boost GW19, and net BB)
S1 slots: Trafford beats Roefs -2.1, Kinsky -2.4, Donnarumma -2.4; Tzolakis beats Roefs -0.6, Kinsky -1.0, Sels -1.0; Jacquet beats Mukiele -0.7, Thiaw -1.3, Hall -1.3, Calafiori -1.3, O'Nien -2.8; Hume beats Ajayi -0.7, Mendy -1.0, O'Nien -1.1; Delap beats Thomas-Asante -0.4, Muniz -1.0, Emersonn -1.5. N.Jackson is not affordable in S1 for Delap alone; S9 reaches him by retaining Kinsky and taking O'Nien. S9 slots: Kinsky beats Petrović -0.08, Leno -0.3, Rushworth -0.7; N.Jackson beats Evanilson -3.0, Barry -3.5, Delap -5.5, Thomas-Asante -6.0; O'Nien beats Egan -0.4, Thomas -0.6, Mfuni -0.9; Hume beats Ajayi -0.5, Mendy -0.7; Trafford beats Tzolakis -1.3, Roefs -4.6. Price direction: Trafford, Tzolakis, Hume rising (buy before), N.Jackson falling (-150k net transfers; progress -14% to -26%), Evanilson/Gibbs-White/Tavernier falling.
Expected minutes: Delap 76 (83/59/0/83/67 last five), O'Nien 78 (10 starts), N.Jackson 76 (15 starts), Jacquet 83, Hume 83 (13 starts), Trafford 84, Tzolakis 84, Kinsky 84. Hume and O'Nien are both Sunderland (correlated), Calvert-Lewin/Trafford/Muharemović are Leeds and N.Jackson is Villa (their GW17 opponent), a mild hedge.

## M9. Haaland
He has played at least 60 minutes in 16 of 16 gameweeks (90 in 15, 79 in one); no zero or short appearance all season. Mean points per full game: Haaland 7.12 (sd 3.8), Fernandes 5.73 (sd 6.7). Captain choice by extra expected points under the armband rule you gave (vice-captain takes over only at zero minutes): with Haaland 92/87/83% likely to play 60+ minutes the edge for Haaland is +1.27/+1.02/+0.96; at 75% (10% none, 15% short) +0.67; at 65% +0.34; level at about 55% (20% none, 25% short); Fernandes only ahead below that. Model view: Haaland ahead of Fernandes in 5 of 6 models (control +0.50, ridge +1.25, A1 +0.47; struct -0.24; D4/D5 +0.05). Kick-off: Haaland Saturday 20:00 at Newcastle, Fernandes Sunday 16:30 at home to Forest (the armband cannot be changed after the 11:00 deadline either way). Recommendation unchanged: Haaland (C), Fernandes (VC).

## M10. Minimax regret and optimality
Balanced regret (forecast units, GW26 units, rotation, doubled absences, suspension, Fernandes +/-5%, +/-10%): max / mean: S9 4.25 / 0.95; S13 4.34 / 1.05; S11 5.55 / 2.09; S3 6.47 / 2.09; S8 6.48 / 2.31; S1 7.00 / 2.30; S7 8.93 / 2.26. S9's central value is not lower than S1's (+1.7 substitution-aware GW17-26); a slightly lower central squad (S7, no Fernandes) is robust to one risk only and not materially better overall. Optimality: S1 optimal for avg (proven, gap 0.000); S9 optimal for control (gap 0.028); five distinct squads sit within 0.5 of the control optimum and nine within 1.0 (e.g. keeping Hill loses only 0.05), so "the" optimum is not unique and the choice among near-equivalents should follow robustness, not the tie-break.

## M11. Strongest case against the recommendation (S9) and what would reverse it
* The S9 over S1 edge is small (0.5 over five weeks, 1.7-4 over ten) and model-dependent: it is carried by ridge (+1.7/+3.3) and by the control model at the high-substitution rate; struct (-1.1), D4/D5 (-1.25), A1 (-0.26) and Bench Boost net (-0.56) favour S1. If you trust struct/D4 more than ridge, S1 is the better squad.
* Its bench is thinner in minutes (O'Nien 10 starts, Kinsky form 2.8, N.Jackson price falling), bank £0.1m, and S1 is the pre-registered, verified squad.
* The substitution-aware figures rest on the archive no-play calibration; all simulations are uncalibrated.
* Wildcarding at all: on pure points without substitution credit, two transfers now with the Wildcard in GW18 lead by 0.3-0.7 (section E); a Fernandes forecast cut above ~3% erases his edge (S9 vs S7).
* Assumptions that would reverse the squad choice: struct/D4 more reliable than ridge; bench players play far less than the archive suggests; N.Jackson or O'Nien flagged before you submit (then use S1).

## M12. Final verification (09:02 UTC official data, full engine run, 3 workers on battery at 79%)
Mechanical recommendation unchanged (S1, 9 transfers). 0 price changes since 00:05; no flags on any of the 15 players of either squad; free transfers 2, bank £1.6m. S9 (bank after £0.1m) and S1 (£0.2m) both verified legal with the live selling prices (tools/check_squad.py). Next scheduled price change is expected after the 11:00 deadline.

---

# N. Targeted investigation before locking (09:10-09:40 UTC)

Raw outputs: `gw17_analysis/results/item12_out.txt`, `tree_out.txt`, `res_batch13/14.json`, tools in `gw17_analysis/tools/` (item12.py, item9.py, tree.py, item7.py, njackson.py, onien.py, batch13/14.py).

## N1. Fernandes re-optimised at 0/3/5/10% (the whole Wildcard re-solved, control engine; cut applies to all weeks)
Horizon 5: 0% S9 (Fernandes in), 3% S9 again (obj 310.95), 5% **Fernandes dropped** (obj 310.39, squad = the Fernandes-free optimum), 10% dropped. Horizon 10 (to GW26): 0% in, 3% in, 5% in (bank 0.0), 10% dropped. avg engine: in at 0 and 3%, out at 5%. Static value (control, substitution-aware, GW17-26): at 0% S9 624.06 vs Fernandes-free 622.33 (+1.73); 3% 622.24 (-0.09, a tie); 5% 621.03 (-1.30); 10% 618.09 (-4.25); at +5% 627.34 (+5.01). **Why still acquire him:** it is a tie at 3% by construction; the case is (a) my central haircut is 0-3%, not more: his forecast (5.56 a week) is 3% below his season average (5.73) and 2% above his underlying rate (5.45); (b) the squad optimiser still buys him at 3%; (c) the Fernandes-free squad buys a better bench (Bench Boost +1.1) but a much weaker XI after it (-4.3 over GW20-26) and loses 5.0 if he is 5% better than forecast; (d) mean regret 0.80 vs 1.60. If you believe the haircut is 5% or more, the exact Fernandes-free squad is N5 below.

## N2. Exact squads (control-built, re-optimised; all legal on 09:31 data)
* S9 recommended: in Trafford, Muharemović, Silva, Hume, O'Nien, Groß, B.Fernandes, N.Jackson; out Verbruggen, Hill, Gabriel, Diop, Thomas, Tavernier, Gibbs-White, Evanilson (bank £0.1m). Bench Kinsky, N.Jackson, Hume, O'Nien.
* H5 keep Hill (bank £0.1m): in Trafford, Silva, Groß, B.Fernandes, Tzolakis, Muharemović, Thomas-Asante, O'Nien; out Kinsky, Verbruggen, Diop, Thomas, Gabriel, Tavernier, Gibbs-White, Evanilson. XI Trafford; De Cuyper, Hill, Silva; B.Fernandes, Barnes, Wirtz, Groß, Gomez; Haaland, Calvert-Lewin; bench Tzolakis, Muharemović, Thomas-Asante, O'Nien.
* W5 seven transfers (bank £0.1m): in Trafford, Silva, Groß, B.Fernandes, Muharemović, Hume, Thomas-Asante; out Verbruggen, Diop, Thomas, Gabriel, Tavernier, Gibbs-White, Evanilson (keeps Hill and Kinsky). Bench Kinsky, Muharemović, Thomas-Asante, Hume.
* G5 keep Gabriel (bank £0.0m): in Tzolakis, Silva, Groß, B.Fernandes, Hume, Thomas-Asante, O'Nien; out Verbruggen, Diop, Thomas, Hill, Tavernier, Gibbs-White, Evanilson. XI Tzolakis; Gabriel, De Cuyper, Silva; Fernandes, Barnes, Wirtz, Groß, Gomez; Haaland, Calvert-Lewin.
* N5 no Fernandes (bank £0.0m): in Trafford, Silva, Groß, Tzolakis, N.Jackson, Bogle, Hume; out Kinsky, Verbruggen, Diop, Thomas, Hill, Tavernier, Evanilson; keeps Gabriel and Gibbs-White (VC).

| Squad | sub 17-21 | sub 17-26 | net BB19 | XI GW20-26 | GW17 | suspension loss | bench P(play) | bank | max / mean regret |
|---|---|---|---|---|---|---|---|---|---|
| S9 | 311.89 | 613.62 | 10.35 | 395.3 | 55.5 / 59.7 | 3.41 | 0.87 | £0.1m | 4.25 / 0.80 |
| S13 (Petrović) | 311.83 | 613.55 | 10.31 | 395.3 | same | 3.41 | 0.87 | £0.1m | 4.34 / 0.88 |
| S1 published | 311.43 | 611.95 | 10.87 | 394.5 | 55.5 / 59.7 | 3.47 | 0.89 | £0.2m | 7.00 / 2.17 |
| H5 keep Hill | 311.89 | 613.24 | 10.20 | 396.0 | 55.7 / 59.9 | 3.10 | 0.87 | £0.1m | 5.49 / 1.33 |
| W5 seven transfers | 311.69 | 613.05 | 10.01 | 396.0 | 55.7 / 59.9 | 3.08 | 0.89 | £0.1m | 5.70 / 1.48 |
| G5 keep Gabriel | 311.04 | 611.75 | 9.57 | 395.9 | 56.2 / 60.1 | 3.90 | 0.87 | £0.0m | 7.00 / 2.86 |
| N5 no Fernandes | 311.06 | 610.99 | 11.47 | 391.0 | 55.1 / 59.5 | 2.94 | 0.88 | £0.0m | 5.33 / 1.60 |

Classification: S9 vs H5 and W5 = statistical ties (0.0-0.6 points over ten weeks; H5/W5 slightly lower suspension loss and higher GW17, S9 a more reliable bench forward than Thomas-Asante, 65 expected minutes, 9 starts). S9 vs S13 = tie. S9 vs G5 = small but consistent advantage (0.9 over five weeks, 1.9 over ten; regret 2.86). S9 vs S1 = small improvement (0.5 / 1.7), mostly N.Jackson for Delap.

## N3. N.Jackson (Aston Villa FWD, £7.0m)
Minutes by round: 0, 70, 84, 45, 87, 90, 90, 81, 90, 85, 72, 82, 73, 59, 90, 87 (15 starts of 16; every one of the last 6). Villa's other forwards: Madjo 82 minutes, Abraham 71, no starts: no competition. Status available, no news, 2 yellows. Season: 9 goals vs 6.6 xG (2.4 above), 2 assists vs 1.4 xA; actual 5.53 points/game vs 4.77 underlying (factor 0.86); last 6: 3 goals vs 3.14 xG, 4.83 vs 4.67 (one 20-point haul inside); penalty order 3. Delap: 13 starts, competition from Igor Jesus (548 minutes, 288 in the last 6), minutes 83/59/0/83/67, underlying 3.66 per game. Model forecasts GW17-21: N.Jackson 20.8 (control), struct 21.5, ridge 20.1, D4 20.4, A1 20.6, D5 20.5 vs Delap 15.8, 17.9, 13.7, 17.5, 15.9, 17.7: advantage +2.8 to +6.4. Regressing both to their underlying rates still leaves about +3.2. The advantage is credible; it is bench value (Bench Boost, cover for Haaland/Calvert-Lewin).

## N4. O'Nien (Sunderland DEF, £3.9m) in GW19
90 minutes in each of his last nine matches (minutes: 66, 0x5, 31, then nine 90s); the four Sunderland regulars (Reinildo, Mukiele, Hume, O'Nien) each played all 540 minutes of the last six; Danso (360 in last six) and Meunier (190) are the competition; Ballard injured, Alderete 75%. The engine uses 78 expected minutes (its season-long smoothing) and a calibrated P(plays) of 0.84; the recent record supports 0.85-0.90 (Laplace on 6 of 6 starts: 0.88). Three matches in eight days (Everton away 26 Dec, Man United away 30 Dec, Hull at home 2 Jan) is the rotation risk. GW19 expected points 3.18 (control; 3.61 struct, 2.75 ridge) include the chance he does not play; the non-play loss is about 0.6 points. Affordable alternatives: Thomas 2.62, Egan 2.93 (four yellows), O'Shea 2.25, Mfuni 2.44; Hume 3.62 and Jacquet 3.98 are the only better bench defenders and Jacquet needs S1's budget.

## N5. Suspension rule (authoritative) and the 86%
Premier League, "Essential Information for Players 2026-27", Yellow Cards section (contents list: pages 5-8; the table sits on the first of them) and the Premier League's own 21 Dec 2026 explainer: five cautions in league matches, cut-off point **up to and including 19 Premier League matches** (the club's own), one-match automatic suspension in the Premier League; ten cautions up to and including 32 matches, two matches; 15 and 20 later. A club's own match count, so a postponed fixture moves the 19th; this season's list of GW17 bans for fifth yellows picked up in GW16 (5-7 days earlier) shows the ban applies to the next league match. Unresolved detail: a bullet under the cup table says suspensions start "7 days following the final caution"; it appears to apply to cups.
How 0.86 arises: per-appearance card rate p = (4 + 12 x 0.13) / (16 + 12) = 0.199 for each of De Cuyper, Groß and Silva (a shrinkage to a 13% prior); each needs one more card; matches GW17, 18, 19 count: P(at least one card) = 1-(1-0.199)^3 = 0.485 each; assuming independence, P(at least one of three) = 1-(0.515)^3 = 0.864. That is the chance at least one is banned for at least one of GW18-20, **not** the chance of a ban in the Bench Boost week. Bench Boost week (banned in GW19 = first card in GW18): (1-p)p = 0.159 each; number of the trio banned in GW19: 0 -> 0.595, 1 -> 0.338, 2 -> 0.064, 3 -> 0.004 (expected 0.48). In GW18: 0.515 / 0.383 / 0.095 / 0.008. Raw rate 0.25: 0.58 each, 0.93 combined; two-match window: 0.36 each, 0.74 combined.

## N6. GW18 and GW19 transfers conditional on suspensions (solver, bans known at each deadline; S9 with bank £0.1m, 2 free transfers at GW18 and 3 at GW19; S1 similar)
* GW18 bans (any number): no transfers needed; the XI is re-chosen and the bench covers; loss 0.0-1.0.
* One banned in GW19 (probability 0.338): one transfer using a free transfer: Jacquet for De Cuyper, or O.Dango for Groß, or Jacquet for Silva; gain 3.3-3.7 over doing nothing; remaining loss 0.4-1.4.
* Two banned in GW19 (0.064): two transfers (e.g. Hill and Lewis-Potter for De Cuyper and Groß); gain 6.5-7.2; remaining loss 1.7-2.6; no hit.
* Three banned (0.004): three transfers (Jacquet, Hill, Lewis-Potter for De Cuyper, Silva, Groß); bank rises to £0.3m; no hit; FT 3 available.
* Expected cost of suspensions after responding (pure GW17-21): S9 0.94 (Bench Boost GW19) vs 1.26 (GW18); S1 1.09 vs 0.97; if ignored 2.6-2.8.

## N7. Bench Boost GW18 vs GW19
Net Bench Boost (after normal autosubstitutions): S9 9.64 (GW18) vs 10.35 (GW19); S1 10.05 vs 10.87; under -10 expected minutes S9 6.52 vs 6.97, S1 6.87 vs 7.36. With the suspension tree: expected value S9 292.57 (GW19) vs 291.27 (GW18); S1 292.84 vs 291.41. GW19 is better for both by 0.7-1.4.

## N8. Petrović (S13) vs Kinsky (S9)
Both £4.5m; Kinsky is retained (sells at £4.5m), Petrović is a ninth transfer; bank £0.1m either way. Sub-aware GW17-21 311.83 vs 311.89, GW17-26 613.55 vs 613.62; net Bench Boost 10.31 vs 10.35; per model S13 minus S9: control -0.05, struct -0.10, ridge -0.01, D4 +0.08, D5 +0.01, A1 -0.09; regret max 4.34 vs 4.25, mean 0.88 vs 0.80. GW19 xP 2.87 vs 2.89 (Tzolakis 3.50). Official fixture difficulty favours Petrović in GW19 (Aston Villa at home, 3) over Kinsky (Man City away, 5), the models see no difference; both 16/16 starts, 84 expected minutes, no cards. Price: Petrović 76% of the way to a rise, Kinsky falling. A tie; Kinsky is one fewer transaction.

## N9. Minimax regret (14 scenarios; see table above): S9 4.25 / 0.80; S13 4.34 / 0.88; Fernandes-free N5 5.33 / 1.60; H5 5.49 / 1.33; W5 5.70 / 1.48; S1 7.00 / 2.17; G5 7.00 / 2.86. Price-change scenario: prices are frozen until the nightly change after the deadline; if Trafford, Tzolakis and Hume all rose before you applied, S9, H5, W5, S1 would need one repair swap (bank -0.1m).

## N10. Verification at 09:31 UTC (official data): 0 price changes, no flags on any player of S9, S13, H5, W5, G5, N5 or S1, all legal; engine recommendation unchanged. Web check for late team news found nothing on N.Jackson, O'Nien, Hume, Kinsky, Silva, Groß or De Cuyper (Sunderland: Le Fee, Xhaka, Brobbey out, Danso expected to start; unverified secondary reports).
