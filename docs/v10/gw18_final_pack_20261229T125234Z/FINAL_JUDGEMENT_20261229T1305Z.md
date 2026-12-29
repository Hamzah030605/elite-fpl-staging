# GW18 three-way decision record (written 2026-12-29 ~13:05 UTC, before the 18:00 UTC deadline; write-once)

Source pack: `final_20261229T125234Z` (engine run 20261229T125235Z-77310, data fetched 12:52 UTC, verified, legal). Nothing was submitted to FPL by this system.

| Record | Decision | Basis |
|---|---|---|
| **Mechanical** (engine, verified) | No chip now, roll the transfers, Bench Boost in GW19; captain Haaland, vice B.Fernandes. Engine label "medium confidence, close call". | control objective 309.4 vs 308.5 for Bench Boost now (a 0.7-0.9 objective lead that contains heuristic terms); pure GW18-22 points 294.03 |
| **Challenger, curse-adjusted policy v2** (shadow) | Same as mechanical ("only questions Wildcard / Free Hit rebuilds; no separate view") | no separate view |
| **Challenger, minutes M1** (shadow) | Same XI and captain (Haaland). Bench value 12.96 -> 12.23. Disagrees on one player: Wirtz start probability 0.77 (model) vs 0.88 (M1). Never used. | `shadow_minutes` in the record |
| **Final judgement** | **Bench Boost in GW18, no transfers; captain Haaland, vice B.Fernandes; keep both free transfers (three at GW19).** | paired Monte Carlo (n=20,000): BB18 no transfers +0.95 vs roll + BB19 (P better 0.54); five-week pure points +0.36; waiting's risk side -1.56 vs forecast advantage +0.61 to +1.01 before shrinkage, worth a positive amount on 0 of 9 pair/basis combinations at s = 0.37 and at s = 1; M1 disputes the Wirtz premise behind the one-transfer plans |

Confidence: LOW. Every strategy's equal review says low confidence and close call; all leading strategies are statistically indistinguishable (win rates 0.52-0.55). Expected edge about +1 point over two weeks against a two-week sd of about 18 (paired-difference sd about 8.7).

Known deficiency at the time of writing: the main review's optimiser's-curse check (+0.83, "ok", confidence medium) uses the objective runner-up as comparator, whereas the equal review of the same plan compares with the best pure-points alternative (2 transfers, no chip, 295.09: curse fail, confidence low). The conservative reading (low) is used.
