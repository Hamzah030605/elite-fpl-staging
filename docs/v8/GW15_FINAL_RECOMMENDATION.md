# GW15 final recommendation (decision run 20261211T192622Z, deadline 2026-12-12 13:30:00+00:00)

Written for the account owner. **Nothing was executed on any FPL account**; the system is read-only and every move is applied by you. Generated 2026-12-11 19:26 UTC from the shadow record 20261211T171200Z (information frozen 2026-12-11T17:12:01.223956+00:00, frozen-set hash 3afdb7c32033208e), by the full decision-selection pipeline (`elitefpl decide`), the generalisation of the process that selected the GW14 Free Hit squad. Live verification at 2026-12-11T19:26 UTC.

## 1. Decision

1. **Transfer:** roll the free transfer (no transfer). Hits: 0.
2. **Chip:** play TC. Rule: TC is separated from no chip under control by +0.26 objective points (the two solves' proven gaps sum to 0.30); chips tied with the best within 0.3: TC, WC; D4 agrees (D4 picks TC). Squad level: 1 eligible candidate(s) of the 'tc' family are within 0.5 score points of the best and are statistically tied.
3. **Starting XI** (3-5-2): Verbruggen, Gabriel, De Cuyper, Van Hecke, Barnes, Gibbs-White, Wirtz, Gomez, Tavernier, Haaland, Calvert-Lewin.
4. **Captain** Haaland, **vice-captain** Gabriel.
5. **Bench, in order:** 1. Kinsky, 2. Evanilson, 3. Thomas, 4. Diop.
6. **After the move:** bank £2.4m, 2 free transfer(s) next gameweek.
7. **Expected GW15 points of this exact team sheet** (no automatic substitutions): control 60.9, d4 60.6, d5 60.5, d6 61.5, a1 60.6, struct 61.9, ridge 59.8, avg 60.7, cons3 60.4. With automatic substitutions modelled (mean of control and D4): 65.4 (control 66.3, D4 67.7; half no-play risk 63.6 / 64.2).
8. **Cumulative expected net points** (control; forecast-backed through GW19 by the optimised plan, GW20-24 with the end squad held): GW15 60.9, GW15-17 172.5, GW15-19 297.8, GW15-24 569.4. Against the roll: GW15 +6.44, GW15-17 +0.41, GW15-19 +0.41, GW15-24 +0.41. GW15-38 is scenario-only (section 7).
9. **Strongest alternatives:** 1 of 5 eligible 'tc'-family candidates lie within 0.5 score points of the best and are statistically tied with the pick (the best candidate outside the tie is robust|tc15:best1:cons3 at 0.95 lower); chip alternatives (opportunity costs) are in section 7a, every first action in section 6, every candidate squad in section 8. Dependence of the pick on the stated reference rate: primary: conservative half no-play rate + solver terminal terms: control|tc15:best0 (1 tied); archive no-play rate: control|tc15:best0 (1 tied); forecast-backed only (no solver terminal terms): robust|tc15:best1:cons3 (2 tied); plain forecasts, no substitutions, no terminal terms: robust|tc15:best1:cons3 (2 tied).
10. **Remaining first-half chip schedule** (illustrative; re-planned weekly; control / D4): TC GW15, WC GW16, BB GW18 / TC GW15, WC GW16, BB GW19. All first-half chips expire at the GW19 deadline; the second-half set is a fresh one.
11. **Confidence: low: a marginal edge inside the noise, a toss-up with no chip.** TC is separated from no chip under control by +0.26 objective points (the two solves' proven gaps sum to 0.30); chips tied with the best within 0.3: TC, WC; D4 agrees (D4 picks TC). Squad level: 1 eligible candidate(s) of the 'tc' family are within 0.5 score points of the best and are statistically tied. Late-news reversals (a single plausible absence that changes the top action): Hill (d4 top becomes robust|tc15:best1:avg).
12. **Live verification:** ALL CHECKS PASS: OK squad currently has 15 players; OK every player to sell is in the squad; OK affordable at selling prices (bank 2.4 + sell 0.0 - buy 0.0 = 2.4); OK squad shape 2 GK / 5 DEF / 5 MID / 3 FWD ({'GK': 2, 'DEF': 5, 'MID': 5, 'FWD': 3}); OK at most three players per club ({'BHA': 3}); OK incoming players available ([]); OK no player in the final squad is flagged ([]); OK hit count equals the plan (0 transfer(s), 1 free transfer(s) -> 0 hit(s)); OK chip tc available now (window GW1-GW19); OK deadline unchanged (live 2026-12-12T13:30:00Z vs frozen 2026-12-12 13:30:00+00:00); OK official bank equals the replayed bank (2.4 vs 2.4); OK captain available (status a, no news flag) (Haaland: status a, chance 100, news ''); OK captain expected minutes at least 60 (control and D4) (83.4 / 80.3); OK vice-captain available (Gabriel: a/None); OK no price change among squad players since the freeze ([]).

### What would reverse this recommendation

- A fresh flag (doubt/injury/suspension) on any starter above, or on the incoming player, before the deadline: rerun `elitefpl decide refresh` (it reuses the expensive solves when nothing material changed).
- **Triple Captain timing:** if Haaland is ruled out before the deadline, the Triple Captain is worth clearly less now than in a later week: do NOT play it now (section 8, late news, timing table).
- A late-news absence of a player in the late-news table (it shows which top action each absence would select within the chosen family).
- If the live transfer page shows a different free-transfer count or bank than the verified state (bank £2.4m, 1 free transfer(s)).

### Uncertainty ledger: solver uncertainty, forecasting uncertainty and statistical ties are different things

| Kind | Evidence | Reading |
|---|---|---|
| Solver uncertainty | the chip's advantage over the upper bound of no chip is 0.26 objective points; the two solves' proven gaps sum to 0.30 | INSIDE solver uncertainty: the solver cannot say the chip is better |
| Forecasting uncertainty | expected advantage 0.41 points over five weeks against the outcome noise of the captain's points (SD of the realised difference now vs later 5.6) | P(playing now realises more than waiting) = 0.53: marginal (not resolvable) |
| Statistical ties | squads: 1 eligible candidate(s) of the chosen family within the tolerance of the best (control\|tc15:best0); chips: TC, WC are tied under control and TC, WC under D4 | tied options cannot be ranked by the objective; the stated tie-break (least squad restructuring) picks one |

**The Triple Captain's advantage is not conclusive**: it is smaller than the solver's own proven gaps and a tiny fraction of the outcome noise of a single gameweek. It is the best-supported choice among tied alternatives under the stated rules (least squad restructuring, D4 agreeing), not a demonstrated edge.

### Pre-deadline verification of the people the decision depends on (live official data; expected minutes from the frozen forecasts)

| Role | Player | Status | Chance of playing | News | Price | Expected minutes (control / D4) | Owned % |
|---|---|---|---|---|---|---|---|
| Captain | Haaland | a | 100 | none | £15.8m | 83.4 / 80.3 | 77.2 |
| Vice-captain | Gabriel | a |  | none | £8.2m | 83.8 / 79.3 | 28.9 |

Squad news and expected minutes: Gabriel a/None 83.8'; Tavernier a/None 71.4'; Evanilson a/None 79.9'; Verbruggen a/None 83.8'; Van Hecke a/100 80.4'; De Cuyper a/None 77.0'; Gomez a/None 78.5'; Thomas a/100 81.2'; Diop a/None 83.8'; Calvert-Lewin a/100 81.5'; Wirtz a/100 78.6'; Haaland a/100 83.4'; Barnes a/None 83.1'; Gibbs-White a/100 83.6'; Kinsky a/None 83.8'. Price changes since the freeze: none. Remaining chips: Wildcard (GW2-19), Bench Boost (GW1-19), Triple Captain (GW1-19).

### What changed since the previous decision run (20261211T192403Z_auto_reuse)

Nothing: chip, transfers, XI, bench, captaincy and the remaining chip schedule are identical.

## 2. Phase 1: GW14 pipeline recovered and compared with what had been run for GW15

Recovered from commits 7f81769 (robustness review, final team V, verification, 47 session scripts), 4541653 (forced Isak re-optimisation), f62af5c (combined control + D4 evidence, live verification, D4 chip comparison) and their predecessors (ccb6f9a final recommendation, 1a9c77d production vs DEV, 8aef4c6 frozen-data/D4 chip study, 615760a morning chip tooling), the documents `docs/v8/GW14_FH_ROBUSTNESS_REVIEW.md`, `GW14_FINAL_TEAM.md`, `docs/v7/CHIP_DECISION_GW14.md`, `docs/v8/stage8/gw14_*.json`, `docs/v7/stage7/h2_*.json`, the GW14 ledger (`~/elite-fpl-ledger-gw14-tonight`, shadow records 20261204T164905Z / 20261204T232640Z / 20261205T085506Z, four candidate archives) and the session scripts. **The GW14 final squad did not come from the standard pipeline**: neither weekly plan (production, staging control, D4) played any chip; the Free Hit and the squad V came from the dedicated steps below (the standard searches even ranked a Wildcard first). Running `shadow run` and `candidates run` for GW15 therefore reproduced only steps 1-5.

Implementation status for GW15: **S** = already executed (standard pipeline), **N** = executed now by the new pipeline `elitefpl decide` (code in `src/elitefpl/decision/`, generalised from the GW14 scripts, which were hard-coded to GW14 columns and the scratchpad ledger).

| # | GW14 step | GW14 implementation (inputs; configuration; objective and limits) | Outputs | GW15 |
|---|---|---|---|---|
| 1 | Hourly ledger snapshots | `elitefpl snapshot` (launchd, minute :07): news, prices, fixtures, squad state | `ledger/{news,squad,fixtures}` | S (running) |
| 2 | External capture | `scripts/v6/external_capture.py` (launchd :12/:42): FPL ep_next, football-data odds | `ledger/external/` | S (running; feeds D6) |
| 3 | Frozen information + shadow run | `elitefpl shadow run`: public data frozen once (per-file hashes), production (`~/elite-fpl`) and staging (+`--challenger D4`) each run `elitefpl run`: refresh, squad state, ensemble projections, solves h1 (30 s, gap 0), h3 (60 s, 0.2%), h5 (90 s, 0.5%), h8 (150 s, 0.5%), nochip11 / chips_bbtc / chips_wc (480 s, 0.5-1%, undiscounted), fixed-week chip-schedule search (18 schedules), free-hit scan, robustness, independent legality check | `ledger/shadow/GW<k>/<stamp>` (immutable) | S (17:12 UTC, valid, identical information) |
| 4 | Candidate archive | `elitefpl candidates run`: control, structural, A1, D4, D5 (and D6 from GW15), naive baselines, leads 0-2 | `ledger/candidates/GW<k>/<stamp>` | S (17:22; D6 first archived) |
| 5 | Pre-deadline orchestration | `elitefpl predeadline` (launchd): heavy phase 125-60 min before the deadline, final refresh 25-6 min, last validated recommendation retained | `ledger/predeadline/GW<k>`, `LATEST_RECOMMENDATION.md` | scheduled for 11:25 UTC on the deadline day |
| 6 | Production versus DEV/staging/D4 comparison on one freeze | `compare.py`, `ab_compare.py` on the shadow outputs | `GW14_PRODUCTION_VS_DEV.md` | N (report section 4; identical plans) |
| 7 | **H2 chip study, control engine** | `scripts/v7/h2_chip_first_action.py`: first actions {none, WC, FH, TC, BB}, completions over fixed chip schedules (a free-placement MILP is useless: 51-point gap), stage 0 single-chip gains (gap 0.5%, 120 s), stage 1 top-25 completions per action (0.5%, 120 s), stage 2 refinement (gap 0.05%, 600 s) of every completion whose upper bound reaches the best lower bound; undiscounted regular objective; separation only if LB > UB incl. screening allowance. GW14: 6 weeks, 21 min wall | `docs/v7/stage7/h2_*.json`, `CHIP_DECISION_GW14.md` | **N** (`chipstudy_control`, horizon 5 = GW15-19, FH dropped: used) |
| 8 | H2 chip study, D4 engine, frozen data | same script, `--engine d4 --frozen` on the shadow freeze (cache seeded from the frozen set) | `h2_*_frozen_d4.json` | **N** (`chipstudy_d4`) |
| 9 | H2 structural-only / ridge-only sensitivity | `--w-struct 1.0 / 0.0` (ridge run abandoned in GW14) | `h2_*_sens_struct.json` | N (structural and ridge engines re-solved in the robustness stage; full H2 per engine not repeated) |
| 10 | Paired first-gameweek Monte Carlo (FH vs none) | `--paired`, structural simulator, static XIs | `paired_first_gameweek` | not applicable (needs the Free Hit); replaced by paired substitution-aware draws (step 14) |
| 11 | Chip decision rule and report | `h2_report.py`: recommend the best feasible first action only if separated from no chip, else no chip | `CHIP_DECISION_GW14.md` | **N** (same `decide`/`render`, reused unchanged) |
| 12 | Final-recommendation formatter | `scripts/v7/final_recommendation.py` (assembles the predeadline outputs + H2) | `FINAL_GW14_RECOMMENDATION.md` | superseded for the decision by `GW15_FINAL_RECOMMENDATION.md`; still runs in the scheduled path |
| 13 | Alternative squads under every engine | `alt.py`, `alt2.py` on saved forecasts + live prices: optimum under control, D4, avg(ctrl,D4), cons3(ctrl,D4,ridge), structural, ridge; retain-four; minutes-reliability filter; REBUILD_POOL, gap 0.01%, 60 s | `gw14_alt_squads.json` | **N** (`robust`: Wildcard squads under every engine, retain-established, exclusions; best transfer under every engine) |
| 14 | Automatic-substitution-aware scoring | `autosub.py`, `cfg.py`, `cur.py`: P(plays | expected minutes) calibrated per GK/outfield on the archive, points when playing = forecast / P, independent appearances, FPL auto-sub rules, 6000 paired draws, half-risk sensitivity | `gw14_autosub_*.json` | **N** (`autosub`; reproduces the GW14 documented figures exactly: V 60.20 / 63.36, half-risk 58.40 / 61.22) |
| 15 | Captaincy, vice-captaincy, bench order | `cfg.py`: formations x bench permutations x captain choice on the substitution-aware value | `gw14_final_configs.json` | **N** (`decision`) |
| 16 | Forced inclusion / exclusion tests | `tav_ahoka.py`, `live_final.py` (locked/banned + exact-substitution simulator), `isak.py`, `ev_vs_jackson.py` | `gw14_tavernier_vs_ahoka.json`, `gw14_isak_forced*.json`, `gw14_evanilson_vs_jackson.json` | **N** (locked/banned solves; Gomez to Groß and every credible transfer enumerated exactly) |
| 17 | Horizon analysis | `horizon.py`: end-of-GW19 squads, held-squad GW20-24 on saved forecasts, GW25-38 persistence scenarios | `gw14_horizon_plans.json` | **N** (`horizons`; forecast-backed, scenario and solver terms kept separate) |
| 18 | Archive model tests | `modeltests*.py`, `blend.py`: 36,331 player-gameweeks, block bootstrap by gameweek (fixture weighting, price bands, minutes share, blend weight 0.45 [0.38, 0.53]) | review section 3 | not re-run: static archive inputs, conclusions still apply |
| 19 | Price, budget and fallback verification | `verify2.py`, `livecheck2.py`, `final_verify.py`, `ladder.py`, `swaps.py` (selling prices derived with the official rule, budget, fallback ladder) | `gw14_budget_ladder.json` | **N** (`state` and `verify`: selling prices, bank, affordability of the exact transfer) |
| 20 | Free-transfer and chip-rule verification | official text (Rules/FAQ), solver FT dynamics, `rule_verification.json` (464 manager-weeks, 0 mismatches) | review section 10 | N (state stage: derived FT, chip windows and expiry; rule unchanged) |
| 21 | Final live availability / legality check | `final_verify.py` at 06:23 UTC on deadline day | review section 10 | **N** (`verify`; rerun by `elitefpl decide refresh`) |
| 22 | Report and ledger archive | `GW14_FH_ROBUSTNESS_REVIEW.md`, `GW14_FINAL_TEAM.md`, copies in the ledger | docs + ledger | **N** (`GW15_FINAL_RECOMMENDATION.md`, sealed evidence directory with hashes) |

Not part of the decision and not repeated: the Stage 8 research queue (historical snapshot audit, W2, AA-AE), the dashboard refresh checks, the battery-guard work.

**Gaps found against the GW15 work done before this request:** steps 6-22 (all of the decision-selection layer) were missing; only 1-5 had been executed. All applicable ones are now implemented in `elitefpl.decision` and executed for GW15 on the same frozen information set (shadow record 20261211T171200Z, frozen 17:12:01 UTC).

## 3. Starting state, validated against current official FPL data (Phase 2)

Checked 2026-12-11T19:26 UTC. Deadline 2026-12-12T13:30:00Z (unchanged from the frozen set: True). Bank £2.4m (official; replayed 2.4m); free transfers 1 (derived from the public transfer history, the authoritative count needs the authenticated page: True); squad selling value £97.5m + bank = budget £99.9m (sum of current prices £99.7m); selling prices are derived with the official rule (50% of any rise, rounded down) and match it for every player (no mismatches). Chips used: freehit GW14. Chips available: wildcard (expires GW19, deadline 2027-01-01T18:30:00Z), bboost (expires GW19, deadline 2027-01-01T18:30:00Z), 3xc (expires GW19, deadline 2027-01-01T18:30:00Z). Flagged in your squad: none. Changes since the freeze: 9.

| Player | Club | Pos | Purchase | Now | Selling | Status | Owned % |
|---|---|---|---|---|---|---|---|
| Verbruggen | BHA | GK | 4.7 | 4.8 | 4.7 | a | 27.0 |
| Kinsky | TOT | GK | 4.5 | 4.5 | 4.5 | a | 17.4 |
| Gabriel | ARS | DEF | 8.0 | 8.2 | 8.1 | a | 28.9 |
| Van Hecke | TOT | DEF | 5.0 | 5.3 | 5.1 | a | 24.4 |
| De Cuyper | BHA | DEF | 5.3 | 5.7 | 5.5 | a | 52.7 |
| Thomas | COV | DEF | 4.0 | 4.0 | 4.0 | a | 6.4 |
| Diop | IPS | DEF | 4.0 | 3.8 | 3.8 | a | 8.8 |
| Tavernier | BOU | MID | 6.5 | 7.0 | 6.7 | a | 36.9 |
| Gomez | BHA | MID | 5.0 | 5.1 | 5.0 | a | 4.1 |
| Wirtz | LIV | MID | 7.5 | 8.0 | 7.7 | a | 34.6 |
| Barnes | NEW | MID | 6.1 | 6.4 | 6.2 | a | 23.1 |
| Gibbs-White | NFO | MID | 8.0 | 8.0 | 8.0 | a | 15.3 |
| Evanilson | BOU | FWD | 6.3 | 6.8 | 6.5 | a | 30.8 |
| Calvert-Lewin | LEE | FWD | 6.0 | 6.3 | 6.1 | a | 24.7 |
| Haaland | MCI | FWD | 15.5 | 15.8 | 15.6 | a | 77.2 |

Notable flagged players outside your squad: João Pedro (CHE, i/0, 23.1%), Virgil (LIV, d/50, 15.4%). Blank or double gameweeks in the next ten: none.

Fixtures of your clubs, next five gameweeks (current official fixture list):

| Club | GW15 | GW16 | GW17 | GW18 | GW19 |
|---|---|---|---|---|---|
| ARS | BOU (H) | MUN (H) | CRY (A) | FUL (A) | IPS (H) |
| BOU | ARS (A) | COV (H) | TOT (A) | CRY (A) | AVL (H) |
| BHA | EVE (H) | IPS (H) | FUL (A) | TOT (A) | MUN (H) |
| COV | AVL (H) | BOU (A) | CHE (H) | BRE (H) | LIV (A) |
| IPS | NEW (H) | BHA (A) | BRE (H) | CHE (H) | ARS (A) |
| LEE | LIV (A) | FUL (H) | AVL (A) | HUL (A) | EVE (H) |
| LIV | LEE (H) | TOT (H) | HUL (A) | AVL (A) | COV (H) |
| MCI | CHE (H) | HUL (H) | NEW (A) | EVE (A) | TOT (H) |
| NEW | IPS (A) | BRE (A) | MCI (H) | NFO (H) | CHE (A) |
| NFO | SUN (A) | EVE (H) | MUN (A) | NEW (A) | FUL (H) |
| TOT | HUL (A) | LIV (A) | BOU (H) | BHA (H) | MCI (A) |

Market odds in the frozen set: 10 GW15 fixtures (football-data file sha256 b0a4942af3b6); D6 blends them into the structural forecast at weight 0.75; the control ignores them (market weight 0).

## 4. Frozen information set and forecasting engines (Phase 3)

| Player | Pos | Control | Struct | Ridge | A1 | D4 | D5 | D6 | xMins | Owned |
|---|---|---|---|---|---|---|---|---|---|---|
| Haaland | FWD | 6.44 | 6.60 | 6.28 | 6.38 | 6.34 | 6.31 | 6.51 | 83 | yes |
| B.Fernandes | MID | 5.91 | 6.44 | 5.38 | 5.88 | 6.08 | 6.08 | 5.74 | 84 |  |
| Gabriel | DEF | 4.71 | 5.02 | 4.41 | 4.65 | 4.61 | 4.60 | 4.88 | 84 | yes |
| De Cuyper | DEF | 4.60 | 5.01 | 4.19 | 4.68 | 4.66 | 4.66 | 4.50 | 77 | yes |
| Barnes | MID | 4.54 | 4.61 | 4.48 | 4.64 | 4.69 | 4.69 | 4.66 | 83 | yes |
| Gibbs-White | MID | 4.49 | 4.46 | 4.52 | 4.49 | 4.54 | 4.55 | 4.53 | 84 | yes |
| Groß | MID | 4.40 | 4.41 | 4.39 | 4.50 | 4.58 | 4.59 | 4.32 | 83 |  |
| Wirtz | MID | 4.33 | 4.14 | 4.51 | 4.26 | 4.15 | 4.15 | 4.50 | 79 | yes |
| Isak | FWD | 4.20 | 4.03 | 4.38 | 4.14 | 3.90 | 3.91 | 4.41 | 78 |  |
| Calvert-Lewin | FWD | 4.05 | 3.73 | 4.36 | 3.96 | 3.90 | 3.92 | 4.07 | 82 | yes |
| Palmer | MID | 4.00 | 3.98 | 4.01 | 3.79 | 3.81 | 3.80 | 3.96 | 82 |  |
| Vuskovic | DEF | 3.93 | 4.51 | 3.35 | 4.01 | 4.09 | 4.13 | 3.85 | 80 |  |
| Mbeumo | MID | 3.86 | 4.16 | 3.57 | 3.88 | 4.14 | 4.12 | 3.76 | 63 |  |
| Rudoni | MID | 3.81 | 4.16 | 3.47 | 3.88 | 4.06 | 4.09 | 3.70 | 78 |  |

Rank correlation with control over the 262 players with >= 30 expected minutes: struct 0.957, ridge 0.950, a1 0.986, d4 0.975, d5 0.975, d6 0.990.

Regeneration on the frozen set against what was archived for this gameweek (maximum absolute difference): control vs production projections 0.0, vs staging projections 0.0; candidate archive: control_ensemble 0.0, ens_D4_stacked 0.09963411941466144, ens_A1_global 0.0, ens_D5 0.0, ens_D6 0.0, structural 0.0. The D4 difference (<= 0.10 in 2 rows) is the archive storing the raw stacked value (slightly negative) where the pipeline clips at zero. The archived GW15 candidate outputs are therefore reusable as inputs.

Models: control = production 0.5 structural + 0.5 ridge; D4 D4-ens-v1 (hash b4e9dda62bbc0ab8, trained through GW12, 2 gameweeks stale); D5 D5-layoff-v1 (hash 65a29029316f1621); D6 D6-odds-w075-v1 (hash c3de38def6bb5a99, market weight 0.75, odds for 10 fixtures, odds file sha256 b0a4942af3b6). Challengers forecast GW15-19 only; beyond that their columns carry the control value. Unvalidated challengers are sensitivity evidence, not decisions.

### The standard pipeline's own answer (frozen shadow record)

| Side | Plan | Chip | GW15 moves | Hits | Captain | Vice | XI xP | Objective |
|---|---|---|---|---|---|---|---|---|
| production | recommended | - | roll | 0 | Haaland | Gabriel | 54.44 | 327.9 |
| production | h1 | - | Gomez>Groß | 0 | Haaland | Gabriel | 55.04 | 59.4 |
| production | h3 | - | roll | 0 | Haaland | Gabriel | 54.44 | 158.6 |
| production | h5 | - | roll | 0 | Haaland | Gabriel | 54.44 | 239.0 |
| production | nochip11 | - | Gomez>Groß | 0 | Haaland | Gabriel | 55.04 | 629.8 |
| production | chips_bbtc | TC | Gomez>Groß | 0 | Haaland | Gabriel | 61.48 | 649.1 |
| production | chips_wc | WC | Kinsky>Tzolakis, Verbruggen>Ajer, Thomas>Groß, Van Hecke>B.F | 0 | Haaland | B.Fernandes | 56.53 | 632.6 |
| staging | recommended | - | roll | 0 | Haaland | Gabriel | 54.44 | 327.9 |
| staging | h1 | - | Gomez>Groß | 0 | Haaland | Gabriel | 55.04 | 59.4 |
| staging | h3 | - | roll | 0 | Haaland | Gabriel | 54.44 | 158.6 |
| staging | h5 | - | roll | 0 | Haaland | Gabriel | 54.44 | 239.0 |
| staging | nochip11 | - | Gomez>Groß | 0 | Haaland | Gabriel | 55.04 | 629.8 |
| staging | chips_bbtc | TC | Gomez>Groß | 0 | Haaland | Gabriel | 61.48 | 649.1 |
| staging | chips_wc | WC | Kinsky>Tzolakis, Verbruggen>Ajer, Thomas>Groß, Van Hecke>B.F | 0 | Haaland | B.Fernandes | 56.53 | 632.6 |
| D4 challenger | recommended | - | roll | 0 | Haaland | Barnes | 54.24 | 326.3 |
| D4 challenger | h5 | - | Gomez>Groß | 0 | Haaland | Barnes | 54.79 | 236.7 |
| D4 challenger | h3 | - | roll | 0 | Haaland | Barnes | 54.24 | 157.4 |
| D4 challenger | h1 | - | Tavernier>Rudoni | 0 | Haaland | Barnes | 54.77 | 59.4 |

Production and staging control produced identical plans and objectives on the same frozen data. Standard chip search (fixed-week, GW15-19): WC GW15, BB GW16, TC GW17 +21.4; WC GW15, TC GW16, BB GW17 +21.4; TC GW15, WC GW16, BB GW17 +21.1.

## 5. Chip study under control and D4, reproducing the GW14 H2 methodology (horizon GW15-19)

### Control (production ensemble)


State: bank 2.4m, free transfers 1, chips available ['bb', 'tc', 'wc']; horizon GW15 to GW19; objective in expected points, undiscounted, as the production chip search. No-chip baseline (stage 0): 291.55. Wall time 15 minutes. **Nothing is executed.**

| First action in GW14 | Best feasible objective (LB) | Upper bound, solved set | Upper bound incl. unsolved completions | Best remaining schedule | Completions solved / refined / total |
|---|---|---|---|---|---|
| Wildcard | 313.07 | 313.21 | 314.35 | WC GW15, TC GW16, BB GW19 | 12 / 12 / 12 |
| Triple Captain | 312.79 | 312.94 | 312.94 | TC GW15, WC GW16, BB GW18 | 16 / 3 / 16 |
| No chip | 312.38 | 312.54 | 312.54 | WC GW16, TC GW17, BB GW18 | 22 / 6 / 36 |
| Bench Boost | 311.65 | 311.79 | 311.79 | BB GW15, WC GW16, TC GW17 | 16 / 3 / 16 |

Separation (LB of the row's first action minus the upper bound *including unsolved completions* of the column's, interaction term assumed at most 0.57, the largest observed; positive = separated):

| | Wildcard | Triple Captain | No chip | Bench Boost |
|---|---|---|---|---|
| Wildcard | - | +0.14 | +0.53 | +1.28 |
| Triple Captain | -1.56 | - | +0.26 | +1.00 |
| No chip | -1.97 | -0.55 | - | +0.59 |
| Bench Boost | -2.70 | -1.29 | -0.89 | - |

**Recommendation: Wildcard in GW15.** Highest best-feasible objective: Wildcard (313.07). It is separated from no chip.
**Strongest alternative: Triple Captain**, +0.28 objective points behind; separated.

**Strongest practical alternative: no chip** with the week's transfer decision taken as the production plan makes it (this study's best no-chip schedule rolls the free transfer; transfer-versus-roll differences are ties, Experiment S4.4), 0.69 expected points behind; keeps every chip option open.

**How strong is this?** The recommended chip leads no chip by 0.69 expected points over six gameweeks and is separated from it by only +0.53 against the conservative upper bound (+0.53 against the solved set alone). Stated advantages realise at 0.3 to 0.7 of face value (Stage 3), so the expected realised gain is about 0.2 to 0.5 points against a gameweek outcome standard deviation of 14 to 26: **this is a toss-up between the chip and no chip, with a marginal edge for the chip; it is not a demonstrated advantage.** A Wildcard that ties with a Free Hit is not preferred: it is irreversible and its upper bound is unresolved.

Caveats: the unsolved completions are covered only by additive screening and the largest interaction term observed among the best completions (0.57 points; a different true maximum would move the bounds one for one); a separation is therefore a statement about this solved set plus that assumption, and a margin of a few tenths is not robust. The objective is forecast expected points (stated advantages realise at 0.3 to 0.7 of face value, Stage 3) and the outcome standard deviation of a gameweek decision is 14 to 26 points, so a difference of a few points is a tie in realised terms even when the solver separates it.

##### Squad trajectory: Wildcard first

* GW15: chip WC; captain Haaland; hits 0; in Tzolakis, Hill, Groß, Trafford, Barry, Ajer, Silva; out Kinsky, Verbruggen, Diop, Thomas, Van Hecke, Tavernier, Evanilson
* GW16: chip TC; captain Haaland; hits 0; in -; out -
* GW17: chip -; captain Haaland; hits 0; in -; out -
* GW18: chip -; captain Haaland; hits 0; in -; out -
* GW19: chip BB; captain Haaland; hits 0; in -; out -

##### Squad trajectory: Triple Captain first

* GW15: chip TC; captain Haaland; hits 0; in -; out -
* GW16: chip WC; captain Haaland; hits 0; in Hill, Groß, Tzolakis, Barry, Elvedi, Ajayi; out Kinsky, Diop, Thomas, Van Hecke, Gomez, Evanilson
* GW17: chip -; captain Haaland; hits 0; in -; out -
* GW18: chip BB; captain Haaland; hits 0; in -; out -
* GW19: chip -; captain Haaland; hits 0; in -; out -


### D4


State: bank 2.4m, free transfers 1, chips available ['bb', 'tc', 'wc']; horizon GW15 to GW19; objective in expected points, undiscounted, as the production chip search. No-chip baseline (stage 0): 288.78. Wall time 10 minutes. **Nothing is executed.**

| First action in GW14 | Best feasible objective (LB) | Upper bound, solved set | Upper bound incl. unsolved completions | Best remaining schedule | Completions solved / refined / total |
|---|---|---|---|---|---|
| Wildcard | 310.82 | 310.97 | 312.79 | WC GW15, BB GW16, TC GW18 | 12 / 7 / 12 |
| Triple Captain | 310.77 | 310.86 | 310.86 | TC GW15, WC GW16, BB GW19 | 16 / 2 / 16 |
| No chip | 310.08 | 310.17 | 310.17 | WC GW16, TC GW17, BB GW19 | 25 / 3 / 36 |
| Bench Boost | 308.16 | 308.27 | 308.35 | BB GW15, WC GW16, TC GW18 | 16 / 4 / 16 |

Separation (LB of the row's first action minus the upper bound *including unsolved completions* of the column's, interaction term assumed at most 3.45, the largest observed; positive = separated):

| | Wildcard | Triple Captain | No chip | Bench Boost |
|---|---|---|---|---|
| Wildcard | - | -0.04 | +0.64 | +2.46 |
| Triple Captain | -2.02 | - | +0.59 | +2.41 |
| No chip | -2.70 | -0.77 | - | +1.73 |
| Bench Boost | -4.63 | -2.70 | -2.01 | - |

**Recommendation: Wildcard in GW15.** Highest best-feasible objective: Wildcard (310.82). It is separated from no chip.
**Strongest alternative: Triple Captain**, +0.05 objective points behind; NOT separated (the gap is inside the bound uncertainty).

**Strongest practical alternative: no chip** with the week's transfer decision taken as the production plan makes it (this study's best no-chip schedule rolls the free transfer; transfer-versus-roll differences are ties, Experiment S4.4), 0.73 expected points behind; keeps every chip option open.

**How strong is this?** The recommended chip leads no chip by 0.73 expected points over six gameweeks and is separated from it by only +0.64 against the conservative upper bound (+0.64 against the solved set alone). Stated advantages realise at 0.3 to 0.7 of face value (Stage 3), so the expected realised gain is about 0.2 to 0.5 points against a gameweek outcome standard deviation of 14 to 26: **this is a toss-up between the chip and no chip, with a marginal edge for the chip; it is not a demonstrated advantage.** A Wildcard that ties with a Free Hit is not preferred: it is irreversible and its upper bound is unresolved.

Caveats: the unsolved completions are covered only by additive screening and the largest interaction term observed among the best completions (3.45 points; a different true maximum would move the bounds one for one); a separation is therefore a statement about this solved set plus that assumption, and a margin of a few tenths is not robust. The objective is forecast expected points (stated advantages realise at 0.3 to 0.7 of face value, Stage 3) and the outcome standard deviation of a gameweek decision is 14 to 26 points, so a difference of a few points is a tie in realised terms even when the solver separates it.

##### Squad trajectory: Wildcard first

* GW15: chip WC; captain Haaland; hits 0; in Tzolakis, Hume, Groß, B.Fernandes, Petrović, Barry, Elvedi, O'Nien; out Kinsky, Verbruggen, Diop, Thomas, Van Hecke, Tavernier, Wirtz, Evanilson
* GW16: chip BB; captain Haaland; hits 0; in -; out -
* GW17: chip -; captain Haaland; hits 0; in -; out -
* GW18: chip TC; captain B.Fernandes; hits 0; in -; out -
* GW19: chip -; captain Haaland; hits 0; in -; out -

##### Squad trajectory: Triple Captain first

* GW15: chip TC; captain Haaland; hits 0; in -; out -
* GW16: chip WC; captain Haaland; hits 0; in Muharemović, Silva, Groß, Tzolakis, Elvedi, O.Dango; out Kinsky, Diop, Thomas, Van Hecke, Wirtz, Gomez
* GW17: chip -; captain Haaland; hits 0; in -; out -
* GW18: chip -; captain Haaland; hits 0; in -; out -
* GW19: chip BB; captain Haaland; hits 0; in -; out -


Convergence standards, as in GW14: stage 0 and stage 1 at gap 0.5% / 120 s; stage 2 refinement at gap 0.05% / 600 s for every completion whose upper bound can still reach the best lower bound; an action is separated from another only if its lower bound exceeds the other's upper bound (the unsolved completions are covered by the largest interaction term observed).

## 6. Every first action, solved on the same horizon, objective and limits (control engine)

| Family | Plan | Chip | Moves | Hits | Objective | vs roll | Gap | Optimality | GW15 net | GW15-19 net | d GW15 | d GW15-19 | d GW15-24 | P(beats roll) GW15 | P(beats roll) GW15-19 | End GW19: FT / bank | Statistical status vs roll |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Wildcard | first:wc | WC | Kinsky>Tzolakis, Verbruggen>Hill, Diop>Groß, T | 0 | 313.07 | 0.69 | 0.14 | within_gap | 55.16 | 298.12 | 0.72 | 0.69 | 0.25 | 0.55 | 0.53 | 4 FT / £0.1m | marginal (not resolvable) |
| Triple Captain | first:tc | TC | roll | 0 | 312.79 | 0.41 | 0.14 | within_gap | 60.88 | 297.84 | 6.44 | 0.41 | 0.41 | not available | not available | 4 FT / £0.0m | marginal (not resolvable) |
| Triple Captain + roll | tc15:best0 | TC | roll | 0 | 312.79 | 0.41 | 0.13 | within_gap | 60.88 | 297.84 | 6.44 | 0.41 | 0.41 | not available | not available | 4 FT / £0.0m | marginal (not resolvable) |
| roll | best0 | - | roll | 0 | 312.38 | 0.00 | 0.15 | within_gap | 54.44 | 297.43 | 0.00 | 0.00 | 0.00 | not available | not available | 4 FT / £0.0m | baseline |
| no chip (H2 best) | first:none | - | roll | 0 | 312.38 | 0.00 | 0.15 | within_gap | 54.44 | 297.43 | 0.00 | 0.00 | 0.00 | not available | not available | 4 FT / £0.0m | within solver uncertainty |
| Bench Boost | first:bb | BB | roll | 0 | 311.65 | -0.74 | 0.14 | within_gap | 66.92 | 297.01 | 12.49 | -0.42 | 2.75 | not available | 0.49 | 4 FT / £0.1m | marginal (not resolvable) |
| Triple Captain + 1 transfer (exact swap) | tc15:swap:Tavernier>Rudoni | TC | Tavernier>Rudoni | 0 | 311.42 | -0.96 | 0.38 | within_gap | 61.01 | 297.62 | 6.57 | 0.19 | 0.02 | 0.96 | 0.51 | 3 FT / £0.5m | marginal (not resolvable) |
| 1 transfer (best) | best1 | - | Gomez>Groß | 0 | 311.37 | -1.01 | 0.75 | within_gap | 55.04 | 298.03 | 0.60 | 0.60 | 0.60 | 0.56 | 0.56 | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Gomez | - | Gomez>Groß | 0 | 311.37 | -1.01 | 0.19 | within_gap | 55.04 | 298.03 | 0.60 | 0.60 | 0.60 | 0.56 | 0.56 | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Gomez>Groß | - | Gomez>Groß | 0 | 311.37 | -1.01 | 0.21 | within_gap | 55.04 | 298.03 | 0.60 | 0.60 | 0.60 | 0.56 | 0.56 | 3 FT / £0.0m | marginal (not resolvable) |
| Triple Captain + 1 transfer (exact swap) | tc15:swap:Thomas>Silva | TC | Thomas>Silva | 0 | 311.22 | -1.16 | 0.23 | within_gap | 60.88 | 297.84 | 6.44 | 0.41 | 0.41 | not available | not available | 3 FT / £0.0m | marginal (not resolvable) |
| Triple Captain + 1 transfer (exact swap) | tc15:swap:Diop>Silva | TC | Diop>Silva | 0 | 311.20 | -1.18 | 0.23 | within_gap | 60.88 | 297.84 | 6.44 | 0.41 | 0.41 | not available | not available | 3 FT / £-0.0m | marginal (not resolvable) |
| Triple Captain + 1 transfer (exact swap) | tc15:swap:Thomas>Hill | TC | Thomas>Hill | 0 | 311.19 | -1.19 | 0.23 | within_gap | 60.88 | 297.84 | 6.44 | 0.41 | 0.41 | 0.98 | 0.55 | 3 FT / £0.0m | marginal (not resolvable) |
| Triple Captain + 1 transfer (exact swap) | tc15:swap:Diop>Hill | TC | Diop>Hill | 0 | 311.17 | -1.21 | 0.21 | within_gap | 60.88 | 297.84 | 6.44 | 0.41 | 0.41 | 0.98 | 0.55 | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Evanilson | - | Evanilson>Barry | 0 | 311.05 | -1.33 | 0.33 | within_gap | 54.54 | 297.54 | 0.11 | 0.11 | 0.11 | 0.51 | 0.51 | 3 FT / £0.0m | marginal (not resolvable) |
| Triple Captain + 1 transfer (best) | tc15:best1 | TC | Gomez>Groß | 0 | 311.05 | -1.33 | 1.07 | within_gap | 61.48 | 297.95 | 7.04 | 0.52 | 0.35 | 0.96 | 0.52 | 3 FT / £0.9m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Tavernier>Rudoni | - | Tavernier>Rudoni | 0 | 311.01 | -1.37 | 0.29 | within_gap | 54.57 | 297.21 | 0.13 | -0.22 | -0.39 | 0.51 | 0.49 | 3 FT / £0.5m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Tavernier | - | Tavernier>Rudoni | 0 | 311.01 | -1.37 | 0.38 | within_gap | 54.57 | 297.21 | 0.13 | -0.22 | -0.39 | 0.51 | 0.49 | 3 FT / £0.5m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Kinsky | - | Kinsky>Tzolakis | 0 | 310.91 | -1.48 | 0.22 | within_gap | 54.46 | 297.45 | 0.03 | 0.03 | 0.03 | 0.50 | 0.50 | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Thomas | - | Thomas>Ajayi | 0 | 310.90 | -1.49 | 0.24 | within_gap | 54.44 | 297.43 | 0.00 | 0.00 | 0.00 | not available | not available | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Diop | - | Diop>Ajayi | 0 | 310.88 | -1.50 | 0.33 | within_gap | 54.44 | 297.43 | 0.00 | 0.00 | 0.00 | not available | not available | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Van Hecke | - | Van Hecke>Ajayi | 0 | 310.82 | -1.57 | 0.33 | within_gap | 54.30 | 297.29 | -0.14 | -0.14 | -0.14 | 0.49 | 0.49 | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Thomas>Muharemović | - | Thomas>Muharemović | 0 | 310.81 | -1.57 | 0.20 | within_gap | 54.44 | 297.43 | 0.00 | 0.00 | 0.00 | not available | not available | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Van Hecke>Hill | - | Van Hecke>Hill | 0 | 310.80 | -1.58 | 0.19 | within_gap | 54.41 | 297.40 | -0.03 | -0.03 | -0.03 | 0.50 | 0.50 | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Diop>Silva | - | Diop>Silva | 0 | 310.80 | -1.59 | 0.19 | within_gap | 54.44 | 297.43 | 0.00 | 0.00 | 0.00 | not available | not available | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Diop>Muharemović | - | Diop>Muharemović | 0 | 310.80 | -1.59 | 0.19 | within_gap | 54.44 | 297.43 | 0.00 | 0.00 | 0.00 | not available | not available | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Thomas>Hill | - | Thomas>Hill | 0 | 310.78 | -1.60 | 0.13 | within_gap | 54.44 | 297.43 | 0.00 | 0.00 | 0.00 | 0.50 | 0.50 | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Diop>Hill | - | Diop>Hill | 0 | 310.77 | -1.62 | 0.18 | within_gap | 54.44 | 297.43 | 0.00 | 0.00 | 0.00 | 0.50 | 0.50 | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Verbruggen | - | Verbruggen>Tzolakis | 0 | 310.67 | -1.71 | 0.45 | within_gap | 54.46 | 296.97 | 0.03 | -0.46 | -0.63 | 0.50 | 0.48 | 3 FT / £0.8m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Van Hecke>Silva | - | Van Hecke>Silva | 0 | 310.65 | -1.73 | 0.19 | within_gap | 54.21 | 297.20 | -0.22 | -0.22 | -0.22 | 0.48 | 0.48 | 3 FT / £0.0m | marginal (not resolvable) |
| 1 transfer (exact swap) | swap:Thomas>Silva | - | Thomas>Silva | 0 | 310.57 | -1.81 | 0.47 | within_gap | 54.44 | 296.94 | 0.00 | -0.49 | -0.65 | not available | 0.48 | 3 FT / £0.9m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Calvert-Lewin | - | Calvert-Lewin>Barry | 0 | 310.39 | -1.99 | 0.41 | within_gap | 54.18 | 296.68 | -0.26 | -0.75 | -0.92 | 0.47 | 0.47 | 3 FT / £0.7m | marginal (not resolvable) |
| 1 transfer (forced out) | out:Barnes | - | Barnes>Rudoni | 0 | 310.04 | -2.34 | 0.25 | within_gap | 53.71 | 296.35 | -0.73 | -1.08 | -1.25 | 0.44 | 0.45 | 3 FT / £0.3m | marginal (not resolvable) |
| 1 transfer (forced out) | out:De Cuyper | - | De Cuyper>Vuskovic | 0 | 310.01 | -2.37 | 0.35 | within_gap | 53.76 | 296.40 | -0.68 | -1.03 | -1.19 | 0.44 | 0.46 | 3 FT / £0.3m | marginal (not resolvable) |

The no-chip family uses the control study's best no-chip schedule for the later chips; `best0`..`best3` force exactly 0..3 transfers in the first gameweek (hits charged at 4 points each); `out:` forces one named player out (replacement free); `swap:` is an exact transfer; `pair-out`/`triple-out` force two or three named players out; `first:` rows are the study's best plan for that chip. D4-engine versions of every row are in the stored result.

## 7. Short-term and long-term comparison (Phase 5)

| Plan | Engine | net GW15 | net GW15-17 | net GW15-19 | net GW15-24 | d vs roll 15-24 | d vs roll to GW38 @0% | @50% | @100% |
|---|---|---|---|---|---|---|---|---|---|
| roll / best0 | control | 54.44 | 172.12 | 297.43 | 569.01 | 0.00 | 0.00 | 0.00 | 0.00 |
| roll / best0 | d4 | 54.24 | 170.66 | 293.49 | 565.08 | 0.00 | 0.00 | 0.00 | 0.00 |
| roll / best0 | avg | 54.32 | 171.34 | 295.41 | 567.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| roll / best0 | ridge | 54.22 | 170.03 | 292.97 | 566.79 | 0.00 | 0.00 | 0.00 | 0.00 |
| roll / best0 | struct | 55.45 | 176.03 | 305.14 | 579.25 | 0.00 | 0.00 | 0.00 | 0.00 |
| 1 transfer (best) / best1 | control | 55.04 | 172.72 | 298.03 | 569.62 | 0.60 | 0.60 | 0.60 | 0.60 |
| 1 transfer (best) / best1 | d4 | 54.79 | 171.22 | 294.05 | 565.64 | 0.56 | 0.56 | 0.56 | 0.56 |
| 1 transfer (best) / best1 | avg | 54.90 | 171.92 | 295.99 | 567.58 | 0.58 | 0.58 | 0.58 | 0.58 |
| 1 transfer (best) / best1 | ridge | 54.63 | 170.43 | 293.37 | 567.20 | 0.41 | 0.41 | 0.41 | 0.41 |
| 1 transfer (best) / best1 | struct | 55.72 | 176.31 | 305.41 | 579.53 | 0.28 | 0.28 | 0.28 | 0.28 |
| 2 transfers (-4) / best2 | control | 52.15 | 169.76 | 294.79 | 566.21 | -2.80 | -2.80 | -3.04 | -3.27 |
| 2 transfers (-4) / best2 | d4 | 52.70 | 169.01 | 291.56 | 562.98 | -2.10 | -2.10 | -2.33 | -2.57 |
| 2 transfers (-4) / best2 | avg | 52.43 | 169.38 | 293.17 | 564.59 | -2.41 | -2.41 | -2.65 | -2.88 |
| 2 transfers (-4) / best2 | ridge | 50.57 | 166.38 | 289.55 | 563.38 | -3.41 | -3.41 | -3.41 | -3.41 |
| 2 transfers (-4) / best2 | struct | 54.44 | 175.27 | 303.76 | 578.22 | -1.03 | -1.03 | -0.55 | -0.06 |
| 1 transfer (forced out) / out:Gomez | control | 55.04 | 172.72 | 298.03 | 569.62 | 0.60 | 0.60 | 0.60 | 0.60 |
| 1 transfer (forced out) / out:Gomez | d4 | 54.79 | 171.22 | 294.05 | 565.64 | 0.56 | 0.56 | 0.56 | 0.56 |
| 1 transfer (forced out) / out:Gomez | avg | 54.90 | 171.92 | 295.99 | 567.58 | 0.58 | 0.58 | 0.58 | 0.58 |
| 1 transfer (forced out) / out:Gomez | ridge | 54.63 | 170.43 | 293.37 | 567.20 | 0.41 | 0.41 | 0.41 | 0.41 |
| 1 transfer (forced out) / out:Gomez | struct | 55.72 | 176.31 | 305.41 | 579.53 | 0.28 | 0.28 | 0.28 | 0.28 |
| 1 transfer (exact swap) / swap:Gomez>Groß | control | 55.04 | 172.72 | 298.03 | 569.62 | 0.60 | 0.60 | 0.60 | 0.60 |
| 1 transfer (exact swap) / swap:Gomez>Groß | d4 | 54.79 | 171.22 | 294.05 | 565.64 | 0.56 | 0.56 | 0.56 | 0.56 |
| 1 transfer (exact swap) / swap:Gomez>Groß | avg | 54.90 | 171.92 | 295.99 | 567.58 | 0.58 | 0.58 | 0.58 | 0.58 |
| 1 transfer (exact swap) / swap:Gomez>Groß | ridge | 54.63 | 170.43 | 293.37 | 567.20 | 0.41 | 0.41 | 0.41 | 0.41 |
| 1 transfer (exact swap) / swap:Gomez>Groß | struct | 55.72 | 176.31 | 305.41 | 579.53 | 0.28 | 0.28 | 0.28 | 0.28 |
| Triple Captain + roll / tc15:best0 | control | 60.88 | 172.53 | 297.84 | 569.42 | 0.41 | 0.41 | 0.41 | 0.41 |
| Triple Captain + roll / tc15:best0 | d4 | 60.58 | 171.34 | 294.17 | 565.76 | 0.68 | 0.68 | 0.68 | 0.68 |
| Triple Captain + roll / tc15:best0 | avg | 60.71 | 171.89 | 295.96 | 567.54 | 0.55 | 0.55 | 0.55 | 0.55 |
| Triple Captain + roll / tc15:best0 | ridge | 60.50 | 170.03 | 292.97 | 566.79 | 0.00 | 0.00 | 0.00 | 0.00 |
| Triple Captain + roll / tc15:best0 | struct | 62.04 | 176.85 | 305.95 | 580.06 | 0.81 | 0.81 | 0.81 | 0.81 |
| Wildcard / first:wc | control | 55.16 | 172.75 | 298.12 | 569.26 | 0.25 | 0.25 | -0.38 | -1.00 |
| Wildcard / first:wc | d4 | 54.96 | 171.58 | 294.67 | 565.81 | 0.73 | 0.73 | 0.11 | -0.51 |
| Wildcard / first:wc | avg | 55.03 | 172.05 | 296.24 | 567.38 | 0.38 | 0.38 | -0.24 | -0.86 |
| Wildcard / first:wc | ridge | 54.45 | 169.63 | 292.04 | 564.30 | -2.49 | -2.49 | -4.68 | -6.88 |
| Wildcard / first:wc | struct | 56.47 | 178.30 | 308.06 | 581.69 | 2.44 | 2.44 | 1.76 | 1.08 |
| Triple Captain / first:tc | control | 60.88 | 172.53 | 297.84 | 569.42 | 0.41 | 0.41 | 0.41 | 0.41 |
| Triple Captain / first:tc | d4 | 60.58 | 171.34 | 294.17 | 565.76 | 0.68 | 0.68 | 0.68 | 0.68 |
| Triple Captain / first:tc | avg | 60.71 | 171.89 | 295.96 | 567.54 | 0.55 | 0.55 | 0.55 | 0.55 |
| Triple Captain / first:tc | ridge | 60.50 | 170.03 | 292.97 | 566.79 | 0.00 | 0.00 | 0.00 | 0.00 |
| Triple Captain / first:tc | struct | 62.04 | 176.85 | 305.95 | 580.06 | 0.81 | 0.81 | 0.81 | 0.81 |
| Bench Boost / first:bb | control | 66.92 | 185.45 | 297.01 | 571.76 | 2.75 | 2.75 | 7.18 | 11.61 |
| Bench Boost / first:bb | d4 | 67.04 | 184.01 | 293.24 | 567.99 | 2.91 | 2.91 | 7.35 | 11.78 |
| Bench Boost / first:bb | avg | 66.98 | 184.73 | 295.04 | 569.79 | 2.79 | 2.79 | 7.23 | 11.66 |
| Bench Boost / first:bb | ridge | 65.49 | 181.74 | 291.70 | 566.61 | -0.18 | -0.18 | 1.34 | 2.85 |
| Bench Boost / first:bb | struct | 68.35 | 189.77 | 304.48 | 581.99 | 2.74 | 2.74 | 7.49 | 12.25 |

Forecast-backed: GW15-19 (optimised plan on saved forecasts) and GW20-24 (the end-of-window squad held, no transfers or chips, saved forecasts). Scenario only: GW25-38, where the difference in per-gameweek expected points over GW20-24 persists at 0%, 50% or 100%; second-half chips are a fresh identical set; absolute levels beyond GW24 are not forecast. Solver terminal values (free-transfer and bank heuristics) are inside the objective and shown in the stored result, never added to the forecast-backed columns.

### 7a. Chip opportunity costs and future flexibility

| Engine | First action | Best feasible objective (LB) | vs no chip now (= opportunity cost of deferring that chip to its best later week, other chips re-timed) | Upper bound incl. unsolved completions |
|---|---|---|---|---|
| control | Wildcard now | 313.07 | 0.69 | 314.35 |
| control | Triple Captain now | 312.79 | 0.41 | 312.94 |
| control | No chip now | 312.38 | 0.00 | 312.54 |
| control | Bench Boost now | 311.65 | -0.74 | 311.79 |
| d4 | Wildcard now | 310.82 | 0.73 | 312.79 |
| d4 | Triple Captain now | 310.77 | 0.68 | 310.86 |
| d4 | No chip now | 310.08 | 0.00 | 310.17 |
| d4 | Bench Boost now | 308.16 | -1.92 | 308.35 |

Reading: every plan uses all three remaining first-half chips by the GW19 deadline (the second-half set is fresh and identical), so the question is timing, not whether to use them. The right-hand figures are what each timing is worth against the best plan that does not play a chip now; differences below the solves' proven gaps (about 0.15 each) or below 1 point are marginal. The free-transfer and bank state at the end of the window is in the last columns of section 6 (rolling banks the transfer for a larger move later; a Wildcard resets the squad but leaves the saved transfers untouched).

## 8. Robustness and alternative teams (Phase 6)

### Candidate squads of the chosen family, scored and selected by stated rules

| Candidate squad | Generated on | May win? | Hits | Transfers in | Plain mean GW window | Subs adj (half) | Subs adj (archive) | Score (half rate) | Score (archive rate) | Established kept | Tie |  |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| control\|tc15:best0 | control | yes | 0 | 0 | 295.66 | 3.17 | 6.29 | 304.83 | 307.95 | 8 | tie | PICK |
| d4\|tc15:best0 | d4 | sensitivity only | 0 | 0 | 295.42 | 3.17 | 6.29 | 304.60 | 307.73 | 8 |  |  |
| robust\|tc15:best1:cons3 | control,d4,ridge | yes | 0 | 1 | 296.27 | 3.11 | 6.21 | 303.88 | 306.98 | 8 |  |  |
| robust\|tc15:best1:avg | control,d4 | yes | 0 | 1 | 296.12 | 3.11 | 6.21 | 303.74 | 306.85 | 8 |  |  |
| d4\|tc15:best1 | d4 | sensitivity only | 0 | 1 | 296.03 | 3.11 | 6.21 | 303.65 | 306.76 | 8 |  |  |
| control\|tc15:best1 | control | yes | 0 | 1 | 295.60 | 3.11 | 6.21 | 303.28 | 306.38 | 8 |  |  |
| control\|tc15:best2 | control | yes | 1 | 2 | 293.19 | 3.23 | 6.37 | 300.94 | 304.08 | 8 |  |  |
| robust\|tc15:best1:ridge | ridge | sensitivity only | 0 | 1 | 293.01 | 3.11 | 6.21 | 300.63 | 303.73 | 8 |  |  |
| robust\|tc15:best1:struct | struct | sensitivity only | 0 | 1 | 292.34 | 3.17 | 6.27 | 300.01 | 303.12 | 8 |  |  |

**How much the pick depends on the stated reference:**

| Reference for the score | Pick | Squads statistically tied | Primary pick tied here? | Primary pick's gap to that reference's best |
|---|---|---|---|---|
| primary: conservative half no-play rate + solver terminal terms | control\|tc15:best0 | 1 | yes | 0.00 |
| archive no-play rate | control\|tc15:best0 | 1 | yes | 0.00 |
| forecast-backed only (no solver terminal terms) | robust\|tc15:best1:cons3 | 2 | NO | 0.55 |
| plain forecasts, no substitutions, no terminal terms | robust\|tc15:best1:cons3 | 2 | NO | 0.61 |

**Rules (generic, not specific to this week):**

```

1. Chip. A chip is recommended only if, under the production (control) engine, its best feasible objective exceeds the upper bound of no chip (the GW14 separation rule). Chips tied with the
   best within TIE objective points are interchangeable for the objective; the one that restructures the squad least is preferred (Triple Captain, Bench Boost, Free Hit, Wildcard). D4 corroborates.
2. Candidate squads of the chosen family (no chip, TC, BB, WC or FH) come from every generator run: the control-optimal plans, the plans re-optimised on consensus engines (average of control and D4;
   control + D4 + ridge), retain-established and exclusion variants, and the independently optimised D4, structural, ridge, D5 and D6 squads.
3. Eligibility (optimiser's curse): only squads generated on the incumbent control engine, or on a consensus that includes it, may win; squads optimised on a single challenger or component are scored
   and reported as sensitivity evidence, because they look best on the engine that selected them.
4. Score = the mean over control, D4, average and consensus of the cumulative net expected points over the optimised window (forecast-backed), plus the solver's terminal valuation of the
   end-of-window free transfers and bank (an assumption inside the production objective, reported separately), with the first gameweek replaced by its substitution-aware value, the
   mean of control and D4 at HALF the archive no-play rate. The archive rate is documented as likely overstated (it includes players whose expected minutes were mis-forecast) and rewards bench depth
   most, so the conservative rate is the reference; the archive rate and the plain forecasts are reported as sensitivities.
5. Ties: eligible squads within SQUAD_TIE of the best score are not distinguishable. Break them by fewer hits, then (for transfer families) fewer transfers, then the broadest consensus of
   generating engines, then more retained established players, then the score.
6. XI, bench order, captain and vice maximise the same substitution-aware expectation. Nothing is executed.
```

### Independently optimised squads across engines (net expected points, GW15-19)

| Squad / plan | First-week moves | Objective | control GW15-19 | D4 | D5 | D6 | A1 | struct | ridge | avg | cons3 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| robust\|tc15:best1:cons3 | Gomez>Groß | 308.63 | 298.44 | 294.73 | 294.23 | 299.04 | 299.24 | 306.23 | 293.37 | 296.54 | 295.37 |
| robust\|wc:d6 | Kinsky>Hill, Diop>Groß, Thomas>Barry, Van Hecke>Tz | 313.35 | 298.17 | 294.10 | 293.59 | 298.48 | 299.14 | 304.42 | 294.01 | 296.09 | 295.20 |
| control\|first:wc | Kinsky>Tzolakis, Verbruggen>Hill, Diop>Groß, Thoma | 313.07 | 298.12 | 294.67 | 294.28 | 298.29 | 299.57 | 308.06 | 292.04 | 296.24 | 294.32 |
| robust\|wc:control+exclude:Barry | Kinsky>Tzolakis, Verbruggen>Hill, Diop>Groß, Thoma | 312.86 | 298.09 | 294.97 | 294.58 | 298.17 | 299.72 | 307.64 | 292.07 | 296.34 | 294.61 |
| d4\|first:wc | Kinsky>Tzolakis, Verbruggen>Hume, Diop>Groß, Thoma | 310.82 | 298.09 | 296.06 | 295.73 | 297.99 | 298.77 | 307.73 | 291.76 | 296.91 | 294.65 |
| robust\|tc15:best1:avg | Gomez>Groß | 309.93 | 298.07 | 294.97 | 294.46 | 298.67 | 299.09 | 306.55 | 292.84 | 296.47 | 294.97 |
| robust\|best1:cons3 | Gomez>Groß | 308.27 | 298.03 | 294.05 | 293.53 | 298.57 | 298.80 | 305.41 | 293.37 | 295.99 | 295.01 |
| robust\|best1:d6 | Gomez>Groß | 311.91 | 298.03 | 294.05 | 293.53 | 298.57 | 298.80 | 305.41 | 293.37 | 295.99 | 295.01 |
| control\|best1 | Gomez>Groß | 311.37 | 298.03 | 294.05 | 293.53 | 298.57 | 298.80 | 305.41 | 293.37 | 295.99 | 295.01 |
| control\|swap:Gomez>Groß | Gomez>Groß | 311.37 | 298.03 | 294.05 | 293.53 | 298.57 | 298.80 | 305.41 | 293.37 | 295.99 | 295.01 |
| robust\|wc:avg | Kinsky>Tzolakis, Verbruggen>Hume, Diop>Groß, Thoma | 311.31 | 297.94 | 295.33 | 294.95 | 297.84 | 298.35 | 307.07 | 291.76 | 296.44 | 294.32 |
| robust\|wc:control+exclude:Hill | Kinsky>Tzolakis, Verbruggen>Hume, Diop>Groß, Thoma | 312.82 | 297.94 | 295.33 | 294.95 | 297.84 | 298.35 | 307.07 | 291.76 | 296.44 | 294.32 |
| robust\|wc:cons3 | Kinsky>Ajer, Diop>Groß, Thomas>B.Fernandes, Van He | 310.07 | 297.89 | 293.19 | 292.78 | 297.99 | 297.81 | 301.51 | 295.77 | 295.45 | 295.49 |
| control\|first:tc | roll | 312.79 | 297.84 | 294.17 | 293.67 | 298.45 | 298.65 | 305.95 | 292.97 | 295.96 | 294.68 |
| robust\|wc:control+exclude:Groß | Kinsky>Tzolakis, Diop>Ajayi, Thomas>Rudoni, Van He | 312.78 | 297.83 | 294.22 | 293.91 | 297.69 | 297.78 | 307.19 | 291.24 | 295.91 | 294.12 |
| robust\|best1:avg | Gomez>Groß | 309.38 | 297.66 | 294.29 | 293.76 | 298.20 | 298.65 | 305.74 | 292.84 | 295.92 | 294.61 |
| robust\|wc:d5 | Kinsky>Tzolakis, Verbruggen>Muharemović, Diop>Groß | 309.94 | 297.53 | 295.36 | 295.01 | 297.55 | 299.32 | 309.34 | 290.36 | 296.23 | 293.80 |
| d4\|first:bb | roll | 308.16 | 297.49 | 294.25 | 293.82 | 297.78 | 297.38 | 303.69 | 292.59 | 295.70 | 294.66 |
| robust\|wc:ridge | Kinsky>Ajer, Diop>Groß, Thomas>B.Fernandes, Van He | 310.59 | 297.44 | 291.30 | 290.85 | 297.65 | 297.11 | 301.30 | 296.02 | 294.26 | 294.72 |
| control\|best0 | roll | 312.38 | 297.43 | 293.49 | 292.97 | 297.98 | 298.21 | 305.14 | 292.97 | 295.41 | 294.31 |
| control\|swap:Thomas>Muharemović | Thomas>Muharemović | 310.81 | 297.43 | 293.49 | 292.98 | 297.98 | 298.27 | 305.50 | 292.97 | 295.41 | 294.31 |
| control\|first:none | roll | 312.38 | 297.43 | 293.49 | 292.97 | 297.98 | 298.21 | 305.14 | 292.97 | 295.41 | 294.31 |
| control\|swap:Van Hecke>Hill | Van Hecke>Hill | 310.80 | 297.40 | 293.15 | 292.64 | 297.65 | 297.95 | 304.85 | 293.20 | 295.23 | 294.27 |
| control\|swap:Tavernier>Rudoni | Tavernier>Rudoni | 311.01 | 297.21 | 293.63 | 293.21 | 297.71 | 298.40 | 305.46 | 292.69 | 295.41 | 293.77 |
| control\|first:bb | roll | 311.65 | 297.01 | 293.24 | 292.91 | 297.30 | 296.75 | 304.48 | 291.70 | 295.04 | 293.52 |
| d4\|best1 | Gomez>Groß | 309.03 | 296.80 | 295.57 | 295.08 | 297.34 | 298.84 | 308.37 | 290.14 | 296.08 | 293.67 |
| d4\|swap:Gomez>Groß | Gomez>Groß | 309.03 | 296.80 | 295.57 | 295.08 | 297.34 | 298.84 | 308.37 | 290.14 | 296.08 | 293.67 |
| d4\|first:tc | roll | 310.77 | 296.60 | 295.69 | 295.22 | 297.22 | 298.69 | 308.91 | 289.73 | 296.04 | 293.34 |
| robust\|wc:control+retain-established | Diop>Rudoni, Thomas>Groß, Tavernier>Barry, Gomez>H | 311.47 | 296.54 | 292.35 | 291.92 | 297.15 | 297.26 | 303.03 | 293.44 | 294.40 | 293.54 |
| robust\|wc:struct | Kinsky>Tzolakis, Verbruggen>Hill, Diop>Muharemović | 325.33 | 296.47 | 294.99 | 294.65 | 296.32 | 298.50 | 310.08 | 287.75 | 295.55 | 292.47 |
| d4\|swap:Tavernier>Rudoni | Tavernier>Rudoni | 308.79 | 296.42 | 295.06 | 294.70 | 296.92 | 298.68 | 309.86 | 287.83 | 295.63 | 292.41 |
| robust\|best1:d5 | Tavernier>Rudoni | 307.91 | 296.30 | 294.47 | 294.05 | 296.80 | 297.87 | 307.82 | 290.44 | 295.29 | 292.79 |
| d4\|best0 | roll | 310.08 | 296.19 | 295.01 | 294.52 | 296.75 | 298.25 | 308.10 | 289.73 | 295.49 | 292.97 |
| d4\|swap:Thomas>Muharemović | Thomas>Muharemović | 308.51 | 296.19 | 295.01 | 294.53 | 296.75 | 298.31 | 308.46 | 289.73 | 295.49 | 292.97 |
| d4\|swap:Diop>Muharemović | Diop>Muharemović | 308.49 | 296.19 | 295.01 | 294.53 | 296.75 | 298.31 | 308.46 | 289.73 | 295.49 | 292.97 |
| d4\|first:none | roll | 310.08 | 296.19 | 295.01 | 294.52 | 296.75 | 298.25 | 308.10 | 289.73 | 295.49 | 292.97 |
| robust\|tc15:best1:ridge | Gomez>Groß | 308.35 | 295.99 | 289.81 | 289.33 | 296.60 | 295.33 | 299.16 | 295.18 | 292.73 | 293.50 |
| robust\|best1:ridge | Gomez>Groß | 308.35 | 295.59 | 289.12 | 288.63 | 296.13 | 294.88 | 298.35 | 295.18 | 292.18 | 293.13 |
| control\|best2 | Tavernier>Rudoni, Wirtz>B.Fernandes | 308.11 | 294.79 | 291.56 | 291.14 | 294.95 | 296.02 | 303.76 | 289.55 | 293.17 | 291.24 |
| d4\|best2 | Tavernier>Rudoni, Wirtz>B.Fernandes | 306.35 | 294.00 | 292.99 | 292.63 | 294.16 | 296.30 | 308.15 | 284.70 | 293.39 | 289.87 |
| robust\|tc15:best1:struct | Tavernier>Rudoni | 323.51 | 293.17 | 293.86 | 293.70 | 293.73 | 295.07 | 309.40 | 283.15 | 293.44 | 288.87 |
| robust\|best1:struct | Tavernier>Rudoni | 322.58 | 292.25 | 292.96 | 292.83 | 292.75 | 294.09 | 308.46 | 282.25 | 292.53 | 287.96 |
| control\|best3 | Kinsky>B.Fernandes, Tavernier>Dubravka, Evanilson> | 304.30 | 291.31 | 287.65 | 287.20 | 291.75 | 292.40 | 299.74 | 285.88 | 289.47 | 287.77 |
| d4\|best3 | Van Hecke>Thiaw, Tavernier>Rudoni, Wirtz>B.Fernand | 302.25 | 289.87 | 289.08 | 288.73 | 290.03 | 292.30 | 304.16 | 280.43 | 289.37 | 285.77 |

**Fixture-driven (structural) versus form-driven (ridge) recommendations: the best single transfers by five-week best-XI gain under each engine (deterministic, no free-transfer value):**

| Engine | 1st | 2nd | 3rd | 4th | 5th | 6th |
|---|---|---|---|---|---|---|
| control | Diop>Hill (+2.52) | Thomas>Hill (+2.52) | Van Hecke>Hill (+2.49) | Diop>Silva (+2.01) | Thomas>Silva (+2.01) | Gomez>Groß (+1.95) |
| d4 | Diop>Hill (+3.29) | Thomas>Hill (+3.29) | Diop>Silva (+3.15) | Thomas>Silva (+3.15) | Van Hecke>Hill (+2.91) | Diop>Muharemović (+2.89) |
| struct | Diop>Silva (+4.93) | Thomas>Silva (+4.93) | Diop>Muharemović (+4.70) | Thomas>Muharemović (+4.70) | Diop>Hill (+4.65) | Thomas>Hill (+4.65) |
| ridge | Gomez>Groß (+2.04) | Diop>Hill (+1.17) | Thomas>Hill (+1.17) | Van Hecke>Hill (+1.17) | Tavernier>Rogers (+0.69) | Kinsky>Raya (+0.42) |
| avg | Diop>Hill (+2.92) | Thomas>Hill (+2.92) | Van Hecke>Hill (+2.70) | Diop>Silva (+2.60) | Thomas>Silva (+2.60) | Diop>Muharemović (+2.39) |
| cons3 | Diop>Hill (+2.23) | Thomas>Hill (+2.23) | Van Hecke>Hill (+2.19) | Gomez>Groß (+1.94) | Diop>Silva (+1.57) | Thomas>Silva (+1.57) |
| d5 | Diop>Hill (+3.29) | Thomas>Hill (+3.29) | Diop>Silva (+3.16) | Thomas>Silva (+3.16) | Van Hecke>Hill (+2.94) | Diop>Muharemović (+2.91) |
| d6 | Diop>Hill (+2.52) | Thomas>Hill (+2.52) | Van Hecke>Hill (+2.19) | Diop>Silva (+2.01) | Thomas>Silva (+2.01) | Gomez>Groß (+1.93) |

Established players retained: Haaland, Verbruggen, Gabriel, Barnes, Van Hecke, Calvert-Lewin, Gibbs-White, Kinsky. gaps of a few tenths of a point over several gameweeks are not resolvable: RMSE 2.7 per player-gameweek, squads differing in four to five starters have a one-week SD of 6-9 points.

### Automatic substitutions, captaincy and bench (corrected GW14 implementation; calibrated on the archive; paired draws)

| Candidate | Generated on | Chip | Hits | control | D4 | control half-risk | D4 half-risk | control, minutes -10 | d vs roll (control, half-risk) | SE | per-GW SD of d |
|---|---|---|---|---|---|---|---|---|---|---|---|
| control\|tc15:best1 | control | tc | 0 | 66.70 | 68.33 | 64.08 | 64.74 | 69.47 | 7.15 | 0.008 | 0.6 |
| d4\|tc15:best1 | d4 | tc | 0 | 66.70 | 68.33 | 64.08 | 64.74 | 69.47 | 7.15 | 0.008 | 0.6 |
| robust\|tc15:best1:avg | control,d4 | tc | 0 | 66.70 | 68.33 | 64.08 | 64.74 | 69.47 | 7.15 | 0.008 | 0.6 |
| robust\|tc15:best1:cons3 | control,d4,ridge | tc | 0 | 66.70 | 68.33 | 64.08 | 64.74 | 69.47 | 7.15 | 0.008 | 0.6 |
| robust\|tc15:best1:ridge | ridge | tc | 0 | 66.70 | 68.33 | 64.08 | 64.74 | 69.47 | 7.15 | 0.008 | 0.6 |
| robust\|tc15:best1:struct | struct | tc | 0 | 66.38 | 68.29 | 63.73 | 64.73 | 68.95 | 6.79 | 0.008 | 0.6 |
| control\|tc15:best0 | control | tc | 0 | 66.26 | 67.77 | 63.59 | 64.20 | 68.87 | 6.65 | 0.006 | 0.5 |
| control\|first:tc | control | tc | 0 | 66.26 | 67.77 | 63.59 | 64.20 | 68.87 | 6.65 | 0.006 | 0.5 |
| d4\|tc15:best0 | d4 | tc | 0 | 66.26 | 67.77 | 63.59 | 64.20 | 68.87 | 6.65 | 0.006 | 0.5 |
| d4\|first:tc | d4 | tc | 0 | 66.26 | 67.77 | 63.59 | 64.20 | 68.87 | 6.65 | 0.006 | 0.5 |
| control\|tc15:best2 | control | tc | 1 | 63.97 | 66.40 | 61.32 | 62.79 | 70.83 | 4.38 | 0.015 | 1.1 |
| control\|best0 | control | - | 0 | 59.40 | 60.84 | 56.94 | 57.58 | 61.65 | 0.00 | 0.000 | 0.0 |

The team sheet above is the setup (XI, bench order, captain, vice) with the best mean across control/D4 at both no-play rates; alternatives: 65.44 C Haaland VC Barnes bench Kinsky, Evanilson, Thomas, Diop.

**XI and captaincy margins.** The substitution-aware sheet beats the plain-forecast XI that the standard pipeline would list (3-4-3: Verbruggen, Gabriel, De Cuyper, Van Hecke, Barnes, Gibbs-White, Wirtz, Gomez, Haaland, Calvert-Lewin, Evanilson; bench Kinsky, Tavernier, Thomas, Diop; captain Haaland, vice Gabriel) by +0.04 expected points (mean of control and D4 at both no-play rates). Choices between players with near-equal forecasts (for example the last midfield/forward slot, or the vice-captain) are coin flips: treat a difference of a few hundredths of a point as no difference.

### Plausible late team news

| Player ruled out | Control top (tc family) | Value | Control second | D4 top |
|---|---|---|---|---|
| (none: baseline) | control\|tc15:best0 | 303.84 | control\|first:tc | control\|tc15:best0 |
| Haaland | control\|tc15:best0 | 290.67 | control\|first:tc | control\|tc15:best0 |
| B.Fernandes | control\|tc15:best0 | 303.84 | control\|first:tc | control\|tc15:best0 |
| Gabriel | control\|tc15:best0 | 299.51 | control\|first:tc | control\|tc15:best0 |
| De Cuyper | control\|tc15:best0 | 300.35 | control\|first:tc | control\|tc15:best0 |
| Barnes | control\|tc15:best0 | 302.02 | control\|first:tc | control\|tc15:best0 |
| Gibbs-White | control\|tc15:best0 | 301.02 | control\|first:tc | control\|tc15:best0 |
| Groß | control\|tc15:best0 | 302.64 | control\|first:tc | control\|tc15:best0 |
| Wirtz | control\|tc15:best0 | 302.08 | control\|first:tc | control\|tc15:best0 |
| Calvert-Lewin | control\|tc15:best0 | 302.36 | control\|first:tc | control\|tc15:best0 |
| Rudoni | control\|tc15:best0 | 303.84 | control\|first:tc | control\|tc15:best0 |
| Gomez | control\|tc15:best0 | 303.69 | control\|first:tc | control\|tc15:best0 |
| Barry | control\|tc15:best0 | 303.40 | control\|first:tc | control\|tc15:best0 |
| Van Hecke | control\|tc15:best0 | 303.21 | control\|first:tc | control\|tc15:best0 |
| Hill | control\|tc15:best0 | 302.59 | control\|first:tc | robust\|tc15:best1:avg |

**Is the Triple Captain still best played now? (chip-level late-news test)**

| Player ruled out for the first gameweek | Captain then | Triple Captain value now (captain xP) | Best value in the next four gameweeks | When | Verdict |
|---|---|---|---|---|---|
| (none: baseline) | Haaland | 6.44 | 6.14 | GW16 | play now |
| Haaland | Gabriel | 4.71 | 6.14 | GW16 | WAIT |
| B.Fernandes | Haaland | 6.44 | 6.14 | GW16 | play now |
| Gabriel | Haaland | 6.44 | 6.14 | GW16 | play now |
| De Cuyper | Haaland | 6.44 | 6.14 | GW16 | play now |
| Barnes | Haaland | 6.44 | 6.14 | GW16 | play now |
| Gibbs-White | Haaland | 6.44 | 6.14 | GW16 | play now |
| Groß | Haaland | 6.44 | 6.14 | GW16 | play now |
| Wirtz | Haaland | 6.44 | 6.14 | GW16 | play now |
| Calvert-Lewin | Haaland | 6.44 | 6.14 | GW16 | play now |
| Rudoni | Haaland | 6.44 | 6.14 | GW16 | play now |
| Gomez | Haaland | 6.44 | 6.14 | GW16 | play now |
| Barry | Haaland | 6.44 | 6.14 | GW16 | play now |
| Van Hecke | Haaland | 6.44 | 6.14 | GW16 | play now |
| Hill | Haaland | 6.44 | 6.14 | GW16 | play now |

## 9. Regression audit: the GW14 discrepancy, and what every GW14 step contributed this week

Reproduce: `.venv/bin/python scripts/v8/gw14_regression.py` (results in `docs/v8/stage8/gw14_regression_audit.json`). Everything is rebuilt from the archived GW14 artefacts; nothing is hard-coded to V.

**What happened.** The first regression fed the pipeline only the H2 control plan's Free Hit squad (A) and it picked that. The final GW14 team was V (Verbruggen and Gibbs-White retained, B.Fernandes captain, Haaland vice, bench Dubravka, Justin, Diop, Hughes). Each possible cause was tested separately:

| Candidate cause | Test | Result |
|---|---|---|
| Archived inputs | the saved projections / candidate archive of the 23:26:40 UTC freeze (hashes in the JSON); every documented number is reproduced from them | **Not the cause.** |
| Substitution modelling | `AutoSub` on the archived V squad against the documented figures (60.20 / 63.36 at the archive no-play rate; 58.40 / 61.22 at half) | **Not the cause.** Reproduced to within 0.003 (and G, A to two decimals). |
| Team-sheet optimisation (XI, bench order, captain, vice) | given V's squad, return V's sheet | **Not the cause.** Identical XI, bench Dubravka / Justin / Diop / Hughes, captain B.Fernandes, vice Haaland, 3-4-3. |
| Candidate generation | what did the archived generation (`alt.py`, 10 jobs) produce, and what did the pipeline's decision step look at? | **Cause 1 (pipeline).** The generation did produce V (the optimum on control + D4 + ridge), but the pipeline's decision step looked only at the H2 control plan's squad. The consensus-engine candidates were never in front of it. Fixed: the robustness stage now generates and carries the consensus, retain-established and exclusion candidates into the decision. |
| Robustness analysis | were the generated candidates all scored with the substitution model? | **Cause 2 (process).** 6 of the 11 archived candidates were never scored with the substitution model in the GW14 review (D4 H2 optimum, control, structural, ridge, retain-four on the average, retain-four on the consensus). The review scored a hand-picked subset (A, G, V, D4 optimum, retain-four on control). The pipeline now scores every candidate. |
| Selection criteria | formalise the review's stated reasoning and apply it to all candidates | **Cause 3 (criteria).** The GW14 selection was a judgement, not a rule. The stated rules (consensus eligibility against the optimiser's curse, the conservative half no-play rate as the reference, ties within 0.5, broadest consensus first) select V from the full set, **but the pick is not unique and depends on the reference**: see below. |

**Selection result on all 11 candidates (Free Hit family).** Eligible = generated on control or on a consensus including it. Score = mean of control, D4, average and consensus window net with the first week substitution-aware.

| Candidate | Eligible | Substitution-aware first week: archive rate / half rate | Score (half rate) | Status |
|---|---|---|---|---|
| three-model consensus (V) | yes | 61.78 / 59.81 | 283.07 | best at the half rate; **picked** (tie-break: broadest consensus, then established retained, then score) |
| average of control and D4 | yes | 61.55 / 59.74 | 282.94 | tied (-0.13) |
| average, four players retained | yes | **63.24** / 59.73 | 282.91 | tied (-0.16); best at the archive rate |
| control optimum (A) | yes | 61.43 / 59.65 | 282.84 | tied |
| control optimum | yes | 61.48 / 59.50 | 282.79 | tied |
| consensus, four retained | yes | 62.17 / 59.31 | 282.71 | tied |
| control, four retained | yes | 62.11 / 59.30 | 282.69 | tied |
| D4 optimum, structural optimum, ridge optimum | no (sensitivity only) | 62.68 / 60.25, 62.33 / 60.00, 59.30 / 57.03 | 283.36, 283.08, 280.71 | the D4 and structural optima look best on the engine that selected them (optimiser's curse) |

**Honest reading.** Seven eligible squads are within 0.5 score points: they are statistically tied (the per-gameweek SD of a squad difference is 2-4 points; the paired standard error 0.03-0.05). V is a legitimate pick, not a unique optimum. Under the **archive** no-play rate the average-engine squad with four players retained would win outright by 1.4; the GW14 review had already noted that this rate "probably overstates" the substitution gain and rewards bench depth most, which is why the half rate is the stated reference; under plain forecasts the pick is again the consensus squad. The reference rate is an assumption, and the report shows the dependence rather than hiding it. The eligibility rule (single-challenger optima may not win) is also an assumption, motivated by the optimiser's curse; it is not validated here (the D4 optimum's edge over V on the control engine was +0.46 / +0.02 at the full / half rate).

**Corrections made.** (1) The decision step now takes every generated candidate of the chosen family, not only the chip study's plan. (2) Every candidate is scored with the substitution model at both rates, with an expected-minutes shock. (3) The selection rules are explicit and generic, with the sensitivity of the pick printed. (4) The Triple Captain family is enumerated with its own schedule, so transfers are evaluated with the chip that is actually played. (5) Hits, free-transfer carry and the Free Hit squad reversion are handled for each chip.

### The 22 GW14 steps: executed this week, and their influence on the selection

| # | GW14 step | GW15 stage | Stage status this run | Role in the selection | Influence |
|---|---|---|---|---|---|
| 1 | Hourly ledger snapshots | ledger job (continuous) | running hourly (ledger health: 0 consecutive failures) | input: squad/news snapshots, health | verified healthy (0 failures) |
| 2 | External capture (ep_next, odds) | ledger job (continuous) | running every 30 minutes | input to D6 only | sensitivity engine, never the decision |
| 3 | Frozen information + shadow run | frozen | executed earlier today, sealed result reused by signature | selection input | frozen set for every stage; its plans add Gomez>Groß and Tavernier>Rudoni to the candidates |
| 4 | Candidate archive (incl. D6) | engines | executed earlier today, sealed result reused by signature | cross-check | regenerated engines equal the archive exactly (D4 clip aside); D5/D6 are sensitivity engines |
| 5 | Pre-deadline orchestration | scheduled 11:25-12:30 UTC | NOT YET EXECUTED: first runs 11:25 UTC on deadline day (hook covered by unit tests only) | reassessment | optional hook added; runs after the deadline-day heavy phase |
| 6 | Production vs DEV/staging comparison | report section 4 | ran (report section 4: identical plans) | informational | confirms control = production (identical plans) |
| 7 | H2 chip study, control | chipstudy_control | executed earlier today, sealed result reused by signature | SELECTION INPUT | decides the chip |
| 8 | H2 chip study, D4 | chipstudy_d4 | executed earlier today, sealed result reused by signature | corroboration | sets agreement, confidence |
| 9 | Structural / ridge sensitivity | robust | executed earlier today, sealed result reused by signature | candidates + sensitivity | squads re-optimised on each; ineligible to win, scored and shown |
| 10 | Paired first-gameweek Monte Carlo | autosub (paired draws) | executed earlier today, sealed result reused by signature | replaced | FH-only original; paired substitution-aware draws give SEs |
| 11 | Chip decision rule | decision | executed earlier today, sealed result reused by signature | SELECTION INPUT | separation rule + least-restructuring tie-break |
| 12 | Final-recommendation formatter | (superseded) | not run: superseded by this report (still runs in the scheduled path) | informational | this report supersedes it |
| 13 | Alternative squads under every engine | robust | executed earlier today, sealed result reused by signature | SELECTION INPUT | candidate generation: consensus, retain-established, exclusions |
| 14 | Automatic-substitution scoring | autosub | executed earlier today, sealed result reused by signature | SELECTION INPUT | first-week term of the score (conservative half no-play rate primary) |
| 15 | Captaincy, vice, bench order | decision | executed earlier today, sealed result reused by signature | SELECTION INPUT | final team sheet |
| 16 | Forced inclusion / exclusion tests | actions + robust | executed earlier today, sealed result reused by signature | candidates + sensitivity | forced outs for all 15 players; locked/banned WC variants |
| 17 | Horizon analysis | horizons | executed earlier today, sealed result reused by signature | SELECTION INPUT | window mean in the score; cumulative tables |
| 18 | Archive model tests | (static archive) | NOT re-run: static archive inputs; AutoSub calibration reads the archive | calibration | AutoSub calibration uses the archive; conclusions reused, not re-run |
| 19 | Price / budget verification | state + verify | ran live at report time | legality gate | selling prices, affordability of the exact transfers |
| 20 | Free-transfer / chip-rule verification | state | ran live at report time | constraint | FT, chips, expiry validated; solver FT dynamics in every solve |
| 21 | Final live availability / legality check | verify | ran live at report time | legality gate | redone on every report |
| 22 | Report and ledger archive | report | ran (this report) | output | this document + sealed evidence |

## 10. Limitations

- Free transfers are derived from the public transfer history and selling prices from the official rule: the public API cannot show either; check the transfers page before confirming.
- Differences of a few tenths of a point over several gameweeks are not resolvable (RMSE 2.7 per player-gameweek; squads differing in four to five starters have a one-week SD of 6-9 points); the report calls such actions ties.
- The automatic-substitution model assumes independent appearances; its D4 column uses D4 minutes with the control calibration. It informs the first-week team sheet only, not the long-term ranking.
- D4 is trained through GW12 (two gameweeks stale) and D5/D6 are unvalidated challengers: sensitivity evidence, not decisions. No forecasts exist beyond GW25; GW25-38 is scenario-based.
- Forecasts are frozen at the stated time; later injury or line-up news is covered only by the late-news sensitivity and the live verification.

## 11. Evidence and reproduction

Ledger: `~/elite-fpl-ledger/decision/GW15/` (runs/20261211T192622Z/manifest.json lists every stage, its signature, inputs and seconds; stages/ holds the immutable results; evidence/20261211T192622Z/ the sealed copy). Reproduce: `ELITEFPL_LEDGER_DIR=~/elite-fpl-ledger .venv/bin/python -m elitefpl.decision run --event 15 --stamp 20261211T171200Z` (unchanged stages are reused by signature). Code: staging head 7f81769f27 plus uncommitted changes (diff hash 94c2b5db06df96ea); production head 204dcfffdf; core code hash fdb4da612f36ae9b.
