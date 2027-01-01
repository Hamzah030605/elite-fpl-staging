# GW19 latest decision (auto-published)

**Published 2027-01-01 15:09:20 UTC** by `scripts/v11/gw19_publish.py` (no Claude session needed). Repository `Hamzah030605/elite-fpl-staging` (private), branch `staging-2`. GW19 deadline **Fri 1 Jan 2027 18:30 UTC** (official).

## STATUS: INITIAL - pack `final_20270101T110621Z`

Pack integrity: 18 files, checksums ALL MATCH; created 2027-01-01T11:06:21.295931+00:00.

- **CHIP:** Bench Boost (GW19)
- **TRANSFERS IN:** -
- **TRANSFERS OUT:** -
- **BANK AFTER:** £0.1m
- **FREE TRANSFERS:** 3 now (derived from public history, NOT confirmed by official data), 4 expected at GW20
- **CAPTAIN:** Haaland  |  **VICE-CAPTAIN:** B.Fernandes
- **STARTING XI (cosmetic under Bench Boost, all 15 score):** Trafford, De Cuyper, Muharemović, Silva, B.Fernandes, Wirtz, Groß, Barnes, Haaland, Calvert-Lewin, N.Jackson
- **BENCH:** Kinsky, Gomez, Hume, O'Nien
- **GW19 EXPECTED POINTS:** 70.84; to GW22 239.25, GW24 353.34, GW27 523.03; net Bench Boost value 9.04
- **DEADLINE:** 2027-01-01T18:30:00+00:00
- **Engine run:** 20270101T110621Z-48556 status verified, legal True, data fetched 2027-01-01T11:06:21.531544+00:00, confidence medium
- **Flags on squad:** none

## Alternatives (expected points, control forecast; same horizon)

| plan | hits | GW19 | to GW22 | to GW27 | in | out |
|---|---|---|---|---|---|---|
| F|free|k0 | 0 | 70.84 | 239.25 | 523.03 | - | - |
| N|neither|k0 | 0 | 70.84 | 239.25 | 523.03 | - | - |
| P|sell Fernandes|k1 | 0 | 69.75 | 237.73 | 521.51 | Palmer £9.5m | B.Fernandes £11.7m |
| P|free|k1 | 0 | 69.75 | 237.73 | 521.51 | Palmer £9.5m | B.Fernandes £11.7m |
| J|free|k2 | 0 | 69.0 | 236.38 | 519.04 | Justin £4.6m, João Pedro £7.8m | Muharemović £5.5m, N.Jackson £7.0m |
| J|for Jackson|k2 | 0 | 69.0 | 236.38 | 519.04 | Justin £4.6m, João Pedro £7.8m | Muharemović £5.5m, N.Jackson £7.0m |
| B|free|k2 | 0 | 68.14 | 236.13 | 519.9 | Palmer £9.5m, João Pedro £7.8m | B.Fernandes £11.7m, N.Jackson £7.0m |
| B|sell Fernandes|k2 | 0 | 68.14 | 236.13 | 519.9 | Palmer £9.5m, João Pedro £7.8m | B.Fernandes £11.7m, N.Jackson £7.0m |
| J|for Calvert-Lewin|k2 | 0 | 68.04 | 236.01 | 519.78 | Egan £3.9m, João Pedro £7.8m | Silva £5.3m, Calvert-Lewin £6.3m |
| P|keep Fernandes|k2 | 0 | 69.36 | 235.85 | 517.07 | Egan £3.9m, Palmer £9.5m | Muharemović £5.5m, Wirtz £7.8m |


Note: Independent adversarial review (own optimiser, raw API) could not falsify the roll; all 15 sell prices verified; Palmer and Pedro lose 4 to 8 points over GW19-22 in its held-squad objective; the free-transfer count is unconfirmed and does not affect a roll. Full text in docs/v10/GW19_FINAL_INDEPENDENT_DECISION.md.

## Unresolved mathematical defects

- affordability applied after the top-n cut in the engine's suspension response (corrected only in independent analysis; affects GW20 response values, not the GW19 ranking)
- first-week-only autosub credit in the squad score (no effect: all Bench Boost candidates share the first week)
- review comparator mismatch, stop-rule sort and confidence label reacting to battery warnings (labels only)
- booking rate 0.20 vs calibrated 0.158 per appearance (affects GW20 exposure only)
- predictive spread about 30% too narrow, so simulated probabilities are orderings, not calibrated
- nine-engine wording: the engines are one correlated error process (participation ratio 1.008)
- displayed start probability is uncalibrated and not coherent with the calibrated appearance probability (handled by sensitivity)
- free-transfer count is derived from public history, not confirmed (3 under the empirically supported rule; 5 or 2 under alternatives)

Full investigation: `docs/v10/GW19_FINAL_INDEPENDENT_DECISION.md`, `docs/v10/GW19_CHALLENGE.md`. Nothing here was submitted to FPL; the owner submits manually. Stage 10 is not complete.
