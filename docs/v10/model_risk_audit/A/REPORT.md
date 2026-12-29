# Workstream A — final GW17 retrospective (audit §1) and mini-league objective (audit §13)

Written 2026-12-29 (preliminary, read-only, timeboxed). Status tags: **CONFIRMED** (measured, uncertainty stated) / **HYPOTHETICAL** (plausible, not shown) / **UNSUPPORTED** (claim in circulation that the data do not support).
Data: official GW17 files fetched 2026-12-28T16:16:16Z with `data_checked=true` (`.../s10/gw17pm/official_20261228T161616Z/`), final re-scored candidate tables `.../gw17pm/out/*.csv`, frozen 09:31 pre-deadline run (`engines.parquet`, control/struct/ridge/D4 for all 686 players), walk-forward `forecasts_all.parquet` (3 seasons), `wf_struct_gw3_16.parquet` (structural xP and variance, 2026-27 GW3-16), rival picks GW3-17. Nothing tuned to GW17; all noise parameters are calibrated on GW3-16 or the 3 seasons, never on GW17.
Scripts/results in this folder: `a1_gw17_retro.py`→`a1_results.txt`, `a2_context_decomp.py`→`a2_results.txt`, `a3_league.py`→`a3_league_results.txt`, `a4_human_vs_model_xi.py`→`a4_results.txt`, `a5_prospective_weekly_rank.txt`, CSVs (`a1_candidates_final_realised.csv`, `a1_gw17_population_forecast_vs_actual.csv`, `a2_*`, `a3_overlay_table.csv`, `a4_human_vs_model_manager_weeks.csv`).

---
## 0. Important correction to the provisional numbers
`docs/v10/gw17_postmortem/results/*` and `GW17_POSTMORTEM.md` were built on provisional data (Fernandes, Gabriel, Gibbs-White, Thomas, Verbruggen... pending, "projected" at forecast). Final values differ and every "regret against alternatives" shrinks:

| Item | Provisional (post-mortem) | FINAL |
|---|---|---|
| Submitted S9 (Wildcard) | 49 so far / 54.7 projected | **55** (= official; scorer reproduces it) |
| Unchanged squad, no transfers | 54 / 63.2 | **58** (+3, z +0.41) |
| Best ex-ante no-chip leader (`PUREN2`) | 53 / 67.9 | **63** (+8, z +0.84) |
| Best Bench-Boost-now by xP (`d4|BB17`) | 69 / 78.3 | **73** (+18, expected +13.0, z +0.52) |
| Hindsight XI of S9 | 82.7 | **83** (XI 55 + bench 34 unused) |
| Hindsight 1-/2-transfer, Wildcard (HYPOTHETICAL) | 83.3 / 103.3 / 146.2 | 78 / 98 / 147 |

Regret against genuine pre-deadline alternatives is therefore **3-8 points (no-chip/Wildcard variants) and 18 (Bench Boost now)**, not the 9-13 / 24-27 quoted on 27 Dec. Paired z for all 10 alternatives: |z| ≤ 0.88 (0 of 10 beyond 2). Official: S9 **55** vs average 60 (highest 136); GW rank **7,669,020** (percentile 70, i.e. bottom ~30%); overall rank 462,572 → **642,483**; league 2nd, **2 behind Steve (1067 v 1065)**; 6 of the 7 rivals beat us (Steve 89, Louis 78, Daniel 73, Cliff 71 on Bench Boost, Mark 70, Mason 66; only Chris 31 was lower).
Context of one week: owner's own GW1-16 mean 63.4 (sd 14.7), so 55 is −0.57 sd of the owner's own weekly distribution; league-average margin GW1-16 was +9.8 pts/wk.

---
## 1. Final GW17 retrospective

### 1.1 Regret ladder (final points; every number from `a1_results.txt`)
| Regret | Value | Kind |
|---|---|---|
| Expected (pre-deadline control, XI+C) vs actual | 55.49 vs 55 → −0.49 | outcome luck on the aggregate (**not evidence of player accuracy**, §1.3) |
| Starting-XI, vs hindsight-best XI of S9 | 83 − 55 = **28** | HYPOTHETICAL oracle |
| Starting-XI, vs the 29 XIs within 1.0 xP of the chosen | best 71 (+16); mean 64.1 (**+9.1**) | genuine alternatives (indistinguishable ex ante) |
| Optimisation error (XI = exact argmax of control xP) | **0.00** | exhaustive check on 550 XIs / 1,365 subsets |
| Captaincy vs hindsight best in XI | **0** (Haaland 12 = best in XI); ex-ante alternatives scored Fernandes 6, De Cuyper 10, Calvert-Lewin 2 | no regret |
| Squad/transfer vs unchanged squad (same XI rule) | 58 − 55 = **+3** (expected −0.76) | genuine |
| Squad/transfer vs best ex-ante 1-2 transfer / no-chip leader | **+8** | genuine |
| Squad vs hindsight 1-transfer / 2-transfer / Wildcard | +23 / +43 / +92 | HYPOTHETICAL, unreachable |
| Chip: Bench Boost now vs Wildcard (GW17 only) | **+18 realised**, +13.0 expected, z 0.52 | genuine but only 1 of the weeks that matter |
| Chip: engine's own 5-week objective | WC17+BB19 311.88 vs WC18+BB17 310.00 (BB-now −1.9) | tie within solver noise |

**Chip-strategy and Wildcard regret are not computable today**: they need realised GW18-21 (Bench Boost GW19 net expected 10.35, sd ≈5.6). Their GW17 component is within noise (z 0.52). The claim "waiting for a better Bench Boost week loses" rests on two consecutive draws; **UNSUPPORTED**.

### 1.2 Archived candidates (368 rows, 198 control-XI protocol rows, final realised)
| Family (control-XI) | n | mean xP | mean realised | realised−expected | Spearman(xP, realised) | ex-ante leader realised | best in hindsight |
|---|---|---|---|---|---|---|---|
| Wildcard variants | 125 | 55.5 | 56.5 | +1.0 | +0.49 | 63 | 67 |
| No chip (1-2 transfers) | 54 | 54.7 | 58.7 | +4.0 | +0.65 | 63 | 65 |
| Bench Boost now | 19 | 66.5 | 77.2 | **+10.6** | **−0.39** | 73 | 86 |

S9 (55) sits at the 19th percentile of the 108 distinct candidates (25th at-or-below), 1.4 below the Wildcard-family mean, 3.3 below the no-chip mean. Candidates share most players, so these are **one draw, not independent** (effective n small); the Spearman values carry no inference. The Bench-Boost family realised +10.6 over expectation (bench weighted to the cheap-defender clean-sheet shock: DEF bias +0.45, ≤£4.5m +0.88, GK +1.01 per player). Top-5 Wildcard variants by xP realised 58.0 vs 56.4 family mean: no winner's-curse signature in this week (**UNSUPPORTED either way**).

### 1.3 Forecast vs actual **player** rankings (control xP, pre-deadline frozen run)
Aggregate squad accuracy is **not** used as evidence. XI+C expected 55.49 → actual 55, yet the sum of absolute player residuals in the XI is 29.4 (sum of model sds 33.1).
* S9's 15 players: Spearman **+0.06** (struct −0.02, ridge +0.01, D4 +0.03), pairwise concordance 0.516 (105 pairs), top-5 overlap 2/5 (chance 1.7), top-3 2/3 (chance 0.6). Largest misses: Kinsky (3.0→10), O'Nien (2.9→10), Jackson (3.9→9) all benched; Calvert-Lewin, Barnes, Wirtz (19 min) −2.5 to −3.3.
* Whole population: all 686 rows Spearman 0.765 / pairwise 0.875 is an **artefact of minutes** (zero-minute players) and is not evidence of selection accuracy. Pool expected to play (xmins ≥ 30, n=254): Spearman **+0.276**, pairwise 0.607, top-20 mean actual 4.50 vs pool 3.06 (lift +1.44), top-10 overlap 2/10 (chance 0.4). xmins ≥ 60 (n=170): Spearman **+0.078**, pairwise 0.530. By position (n=19/89/122/24): GK +0.06, DEF +0.21, MID +0.26, FWD +0.71. Bias (actual − control) in pool +0.32 (se 0.18).
* Like-for-like affordable swaps (same position, |price gap| ≤ £1.0m, both xmins ≥ 45; n=5,057 pairs, ~250 players so the pairs are heavily dependent): the forecast-preferred player scored more in **52.5%**; gap <0.5 xP 51.3%, 0.5-1.0 51.0%, 1-2 59.4%. Transfers valued under ~1 xP are coin-flips in this week, consistent with the 3-season curve (52% → 74.5% as the gap grows).
* Context (3 seasons, 108 gameweeks, lead 0): weekly pool Spearman mean 0.325 (sd 0.073); GW17's 0.276 is the 23rd percentile; top-20 lift mean 2.02 (sd 0.99), GW17 27th percentile; xmins≥60 Spearman mean 0.310, GW17 **1st percentile** (0.078). Prospectively archived weeks GW13-17: Spearman 0.295/0.295/0.399/0.426/0.306 (xmins≥30) and 0.017/0.219/0.317/0.271/0.104 (xmins≥60): GW13 was as low as GW17. Within-squad Spearman for random plausible squads: mean +0.216 (sd 0.263), P(≤0.06)=0.27: S9's 0.06 is ordinary.
* Selection check (n=8, no inference): players bought forecast 31.5 → actual 38, sold 28.4 → 33; mean residual bought +0.82, sold +0.57, pool +0.32.

### 1.4 Decomposition of the XI shortfall (28 points, S9) — method and honest limits
Identity: hindsight regret R = H(y) − Y(XI_f; y), with XI_f the exact argmax of the forecast (optimisation error 0). R is simulated under three noise worlds for S9's own forecasts (`a2_context_decomp.py`; 20,000 draws; z pools from 2026-27 GW3-16 only):
* **M** (the model's own per-player variance, z standardised, independent): E[R] = **11.5** (sd 6.6) — "irreducible by the model's own account"; P(R ≥ 28) = 1.8%.
* **E** (empirical error scale: actual MSE is 1.65× the model's variance; z sd 1.316, GK 1.61): E[R] = **16.2** (sd 8.8): the *error-scale* component is **+4.7**; P(R ≥ 28) = **10.0%**.
* **C** (E + within-gameweek common shock estimated from 108 GWs: tau ≈ 0.2 pt/player for defenders, 0 elsewhere): +0.03 (no detectable common-shock term; GK-DEF GW-mean residual correlation +0.51 is real but the simulation, which adds shocks by position independently, cannot carry it — **HYPOTHETICAL** that a joint GK/DEF clean-sheet shock would add more).
| Component of GW17 XI regret | Points | Identification |
|---|---|---|
| Optimisation error | 0.0 | exact |
| Irreducible outcome uncertainty (model variance) | 11.5 | assumption: model variance is the irreducible part |
| Forecast-error **scale** beyond model variance | +4.7 | identified (MSE ratio 1.65 on 3,831 player-weeks) |
| Common shock | +0.0 | not detectable at 108 GWs |
| Unexplained single-draw excess over E[R] | **+11.8** | luck of the tail and/or misranking; **not separable in one week** |
| **Observed** | **28** | |
Forecast error that changes *which* players rank high (misranking) is indistinguishable from irreducible noise within one gameweek; only the scale term is identified. **Decision-policy error** at the XI level is nil (mechanical rule); at the squad/chip level it is the model's own GW17-only expected cost of S9 vs the GW17-xP-maximising plan (BB-now +13.0, no-chip +0.6 to +0.8) deliberately given up for multi-week value (+0.76 GW17, +5.45 GW17-21 for the Wildcard under control, **+2.9 (ridge) to +8.7 (struct)** across models): a policy trade the data cannot yet judge.

### 1.5 One week in the 3-season distribution
* Random plausible squads (6,420 squad-weeks, 107 GWs): hindsight XI+captain regret of the forecast XI **9.53 ± 6.72**, P(≥28) = 1.4%, P(≥20) = 8.3%. Real league squads, model XI rule, non-chip weeks GW3-16 (n=99): **11.9 ± 7.1**, 95th pct 23.2, max 41; 2 of 99 ≥ 28 (2.0%). GW17's eight real squads averaged **14.4** vs weekly mean 11.8 (sd across GWs 2.9; +0.9 sd): Steve 28, Louis 31, ours 28, Chris 14, Cliff 7, Mason 7, Mark 0, Daniel 0 — a week-level bench/clean-sheet shock hit the top squads together. The post-mortem's "typical hindsight regret 13.9 ± 7.5, P = 0.048" is the same order as these (population differs).
* **Contradiction with an earlier script**: `scripts/v10/xi_selection_history.py::realised()` returns `sum(pts[xi]) + max(pts[xi])`, i.e. credits the **hindsight-best captain** to every rule. Re-computed that way I reproduce its 4.60 (log: 4.64); with the forecast captain the regret is **9.53**: captaincy regret **4.94 pts/week** was excluded from "forecast XI beats random by 1.76". CONFIRMED (code read + reproduction).

### 1.6 Does the model XI beat what managers actually field? (`a4_human_vs_model_xi.py`)
Same 15 players, non-chip weeks GW3-16, 99 manager-weeks (owner 12 + 7 rivals 87), GW-block bootstrap (14 GWs), model = as-of walk-forward structural xP:
* With automatic substitutions for both sides: model − human = **−0.21 [−1.31, +0.99] pts/wk** (no demonstrated advantage). Without autosubs −1.99 [−3.43, −0.50] (owner only −3.00 [−5.42, −0.67]).
* Mechanism: the model starts **0.65 non-playing starters per week vs 0.06** for managers (they see deadline news; as-of walk-forward excludes the live availability matrix); players that differ (1.5/wk) average 49 minutes (model) vs 71 (human). XI-only effect −1.75 [−2.92, −0.28]; captain-only −0.18 [−0.79, +0.27].
* Forecast captain vs "captain the highest-ownership player in the XI" (random plausible squads, 6,420, 107 GWs): 4.98 vs 4.84 pts, **+0.14 [−0.03, +0.31]**. Forecast-driven captaincy has no demonstrated value over a popularity rule.
* GW17 on the 6 comparable squads (frozen control): human − model: Steve +19, Louis +7, Mason +6, Daniel −1, Chris +1, Mark −4 (n=6, one GW; no inference). Status: CONFIRMED for the as-of data; the live system (with availability) is **HYPOTHETICAL**; prospective test needed.

---
## 2. Weakness register for §1 (ranked by expected practical impact on the owner's points)
| # | Weakness | Formulation | Evidence | Severity / est. effect | Status | Fix and cost | Overfit risk | Promotion criterion |
|---|---|---|---|---|---|---|---|---|
| A1 | XI rule has no edge over manager choice and starts non-playing players | E[Y_model − Y_human \| same squad] = −0.21; #zero-minute starters 0.65 vs 0.06 | §1.6 (n=99, 14 GWs) | up to ~0.2-2 pts/wk if availability/minutes risk is mis-priced; 0 if live news already fixes it | CONFIRMED (as-of); live HYPOTHETICAL | availability-aware, autosub-aware XI (the engine's `score_candidate` already adds an autosub-aware first-week term); uses existing data, trivial compute | low (structure, not fitted) | live archives ≥10 GWs: paired model − actual-owner XI ≥ 0, CI excludes −0.5 |
| A2 | Forecast captaincy shows no value over popularity | E[cap_f − cap_ownership] = +0.14 [−0.03, +0.31] | 6,420 squad-weeks; human 5.64 v model 5.45 | ≤0.3 pts/wk; but 4.9 pts/wk captain regret is irreducible-looking | CONFIRMED (null) | keep forecast captain only as a tie rule; remove captain-specific machinery that is not validated | none | any captain-specific engine must beat ownership-captain by >0.3/wk over ≥20 GWs |
| A3 | Per-player variance is understated | MSE/σ²_model = 1.65, z sd 1.316 (GK 1.61), n=3,831 | `a2_results.txt` | false confidence in every sd-based z, tie label and probability (tail regret 1.8% vs 10%); no direct points | CONFIRMED | scale σ by 1.3 (GK 1.6) or fit heteroskedastic residual model; trivial | low | walk-forward z sd within 1.0 ± 0.1 by position |
| A4 | Hindsight-regret yardstick excluded captaincy | R_reported = 4.64 vs R_true = 9.53 | code + reproduction | measurement; hides 4.9 pts/wk | CONFIRMED | fix `realised()` to use the rule's own captain | none | re-run `xi_selection_history` |
| A5 | Provisional "projected" regrets overstated by ~5 | final vs provisional table §0 | files | changes narrative (alternatives +3..+8, BB +18), not the decision | CONFIRMED | never score alternatives while any starter is pending | none | — |
| A6 | Chip/Wildcard value unproven | one-week gaps z ≤ 0.9; models disagree 3× on WC value (+2.9..+8.7 over GW17-21) | §1.1, post-mortem §I | unknown; the Wildcard's expected GW17-21 gain is only ~+5 pts | HYPOTHETICAL | track GW17-21 as pre-registered (already in place) | — | cumulative realised GW17-21 vs hold within model band |
| A7 | Transfer valuations below ~1 xP are coin flips | forecast-favoured wins 51% for gap<1.0 xP | §1.3 | S9's 8 Wildcard transfers carry +0.76 expected GW17 (0.1 each) | CONFIRMED (GW17), HYPOTHETICAL generally (3-season curve agrees) | require gap ≥ ~1.5 xP/week for a transfer or hold | low | prospective paired transfer ledger ≥10 GWs |

Largest weakness *within §1 scope*: **A1/A3 together — the forecasts are over-confident (by ~30% in sd) and the XI rule's only demonstrated edge is over random/ppg, not over human choice**; GW17 itself does not falsify the system (all candidate gaps are inside noise, XI regret 28 is a 2-10% tail) but also supplies no positive evidence.

---
## 3. Mini-league objective (audit §13)

League 1866928 "GR Storage FPL", 8 managers. **The league is decided at GW38: 21 gameweeks remain after GW17**, so the earlier "P(ahead of Steve after GW22)" (0.79-0.81 static; post-mortem 0.55-0.75 after caveats) covers only 5 of 21 remaining weeks.

### 3.1 State (final GW17)
Totals: Steve 1067, **owner 1065**, Louis 1060, Cliff 1047, Mark 984, Mason 955, Daniel 950, Chris 789 (gap 2). Weekly mean GW1-17: Steve 62.8, owner 62.9, Louis 62.4, Cliff 61.6, Mark 57.9, Mason 56.2, Daniel 57.1, Chris 46.4; weekly sd: Steve 21.9, owner 14.7, Louis 18.5. Gap path (owner − Steve, official totals): −75 after GW2, −1 after GW13, +34 after GW14, +32 after GW16, **−2 after GW17** (a 34-point swing in GW17 alone: 55 v 89). The owner paid one 4-point hit (GW2); weekly `points` in the API are gross of hits, so the Monte Carlo starts from the official net totals. Weeks owner > Steve 10 of 17, mean diff +0.12. Weekly-points correlation owner v Steve **0.20**, Louis 0.39, others 0.17-0.34; sd of weekly owner−Steve difference 23.7 vs 26.4 if independent (shared players remove ~10%).
Squads (GW17 picks): overlap with owner Steve 6, Louis 7, Mark 6, Cliff 5, Mason 5, Daniel 5, Chris 0. Shared with Steve: Haaland, Groß, De Cuyper, Wirtz, Calvert-Lewin, Muharemović. Owner holds 5 players nobody else owns (Silva, Fernandes, Gomez, Hume, O'Nien) and 2 held by one other; Steve-only: Ajer, Hill, João Pedro, Madueke, Manzambi, Tavernier, Tzolakis, Van Hecke, Verbruggen. **Captaincy: 7 of 8 captained Haaland in GW17** (Chris Isak): the captain is a shared bet, so it cancels in the owner−Steve difference.
Chips: first-half set must be used by the GW19 deadline (fresh set from GW20, as stated by the owner). Left: owner **Bench Boost** only; Steve, Louis, Cliff, Mason **Free Hit** only; Mark TC+BB+FH; Daniel BB+FH+WC; Chris all four. Free-Hit uplift for rivals from a one-week MILP on control xP: +3 to +6 pts for the contenders (Steve +4.4-4.6; Chris +15) before a 0.85 realisation haircut (ASSUMPTION; curse study realised ≈0.90 of forecast gain): small relative to our Bench Boost (net 10.35 expected, sd ≈5.6) — an asymmetry in our favour that only exists if rivals' first-half chips lapse unplayed; if they play them the edge shrinks (scenario A→B below).

### 3.2 Calibration actually possible (`a3_league_results.txt`)
* **392 is 28 pairs × 14 GWs = 392 pair-weeks from 112 manager-weeks**, not 392 independent observations (earlier wording "392 manager-weeks" is wrong).
* `league_calibration.py` computes the pair-difference sd as √(var_a + var_b), **ignoring shared players**. Correct covariance (Σ (w_a−w_b)² σ²) gives variance ratio independent/correct = 2.17 (mean 3.5 shared players per pair); the standardised difference then has sd **1.42** (not 1.07). The earlier "calibrated" 1.07 is a cancellation of two errors (player variance understated 1.65×, covariance ignored). With the κ fitted on GW3-9 (1.29) the held-out GW10-16 z sd is **1.55** (κ unstable), held-out Brier 0.2318 vs 0.2474 for 50% (skill +0.016, GW-block 95% CI [−0.018, +0.045], 7 GWs) and the ignore-covariance method is no worse (0.2263). Cumulative z sd falls with window length (1 GW 1.42, 3 GW 1.33, 5 GW 1.20, 7 GW 1.05): weekly deviations are not independent increments (heavy tails/chip weeks and/or negative serial dependence). Mean z is positive but the manager order is current rank (ex post), so it is mechanical.
* Persistent manager skill: between-manager variance 12.5 (sd 3.5 pts/wk) vs within-manager weekly variance 311; shrinkage factor 0.41; split-half correlation of manager means +0.29 (n=8). Skill can add ~±1.8 pts/wk at most for the contenders.
* **Cannot be calibrated**: a title probability (one season, one realisation), chip timing by rivals, rival transfers, second-half chip values. **Any P(win) below is ILLUSTRATIVE.**

### 3.3 Illustrative Monte Carlo (20,000 paths; `a3_league.py`)
Return model: GW18-21 player-level with static GW17 squads, XI/captain re-chosen weekly by control xP, y = μ + κ·σ·z with z a standardised empirical pool by position (κ = 1.42), independent across players so shared-player covariance appears automatically (owner BB GW19 at 0.77× gross bench = net; rivals' unused first-half chips played in GW18/19 as BB 0.77×bench, TC double captain, FH uplift × 0.85 + N(0, 6²)). GW22-38: bootstrap of the 17 historical weekly 8-manager vectors (centred by manager; keeps cross-manager covariance and chip-week variance) + shrunk skill. No hits, rival transfers, injuries or price changes.
| Scenario | After GW22: P(top) / P(>Steve) | **GW38: P(win)** / P(>Steve) | P(top-3) |
|---|---|---|---|
| A rivals' chips unplayed (earlier assumption) | 0.689 / 0.797 | 0.470 / 0.605 | 0.831 |
| **B base (rivals play chips)** | 0.624 / 0.748 | **0.438 / 0.576** | 0.804 |
| C base, owner model-edge shrunk 50% | 0.517 / 0.659 | 0.405 / 0.548 | 0.778 |
| D base, owner model-edge removed | 0.408 / 0.560 | 0.371 / 0.519 | 0.747 |
| E base, no persistent skill after GW21 | 0.624 / 0.748 | 0.414 / 0.573 | 0.753 |
| F C + no persistent skill | 0.517 / 0.659 | 0.380 / 0.545 | 0.722 |
Sd of the final owner − Steve difference ≈ 99 points. Base title probabilities: owner 0.44, Steve 0.30, Louis 0.16, Cliff 0.09. **The post-mortem's framing overstates the title chance by ~20-30 pp** because it stops at GW22 and ignores rivals' chips; scenario D (owner has *no* model edge) still gives P(win)≈0.37 because of the Bench Boost and shrunk skill. These are **illustrative**: the 4-week static-squad assumption, κ, and chip values are assumptions.

### 3.4 Do maximising expected points and maximising P(win) conflict? (`a3_overlay_table.csv`)
Overlay on the owner for GW18-38: independent extra weekly sd s (a stylised differential, zero covariance with the field), expected-points cost c per week. Base B, P(win):
| s \ c (pts/wk) | 0 | 0.5 | 1.0 | 2.0 |
|---|---|---|---|---|
| 0 | 0.438 | – | – | – |
| 3 | 0.438 | 0.391 | 0.344 | 0.259 |
| 6 | 0.441 | 0.396 | 0.348 | 0.265 |
| 10 | 0.447 | 0.402 | 0.360 | 0.279 |
Each point of expected total points is worth ≈ 0.0045 of P(win) (0.5/wk × 21 wk ≈ 10.5 pts ≈ −4.7 pp). Free extra variance of sd 10/wk (a very large overlay) adds only +0.9 pp (≈ 2 expected points); sd 3 adds nothing. **In this state the two objectives are practically aligned: the owner is a modest favourite with a positive expected edge (≈ +18 pts), so variance is nearly worthless and any differential costing more than ~0.1 pt/wk lowers P(win).** Differentials, aggressive captain swaps, or chip gambles are therefore **UNSUPPORTED**; the sole exception worth modelling later is the end-game (when trailing by more than ~1.5 sd of the remaining-weeks difference with ≤4 weeks to go), which depends on a dynamic policy I did not model. This holds for scenarios B and C; scenario D (no edge) was not run for the overlay.

---
## 4. Evidence unavailable / unsupported conclusions
* GW18-21 realised points (Bench Boost GW19, Wildcard tracking): not available — chip/Wildcard regret and the policy trade are **open**.
* Pre-deadline *news/availability* in the 3-season walk-forward: not in the as-of data; A1 may overstate the live system's XI problem (HYPOTHETICAL for live; needs live archives).
* Rivals' GW18 transfers/chips, true FH/TC/BB values for the second half, the engine's multi-week plan values for every candidate (only GW17 xP is in the candidates file), and any title-probability calibration (n=1 season) — unavailable.
* The 3-season forecast file has no model variance, so noise worlds M and C for GW17 use 2026-27 GW3-16 calibration (14 GWs).
* Unsupported claims to retire: "waiting for a better Bench Boost loses" (two draws); "9-13 / 24-27 point regret against alternatives" (provisional); "league calibrated, z sd 1.07"; "P(ahead of Steve) 0.79-0.81" as a league-win proxy; forecast captaincy adds value (null vs ownership).

## 5. What would complete this after the deadline (concrete plan)
1. Re-run `a4` on the live ledger archives (GW13-17+ with availability) paired against the owner's actual XI; ≥10 GWs, GW-block CI (no new compute).
2. After GW19/21: score the Wildcard vs hold, BB-now vs BB19 with final data; add model-variance-scaled paired z.
3. League: rebuild the Monte Carlo with weekly rival squads + estimated transfer rates (transfers GW13-17: Steve 0-2, Louis 1-2/wk), a second-half chip model from the 7 rivals' first-half chip timing, and a dynamic end-game policy comparison; run after GW19 when chips lapse.
