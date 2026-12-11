# GW14 regression audit: why the first regression returned squad A, not the final squad V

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
