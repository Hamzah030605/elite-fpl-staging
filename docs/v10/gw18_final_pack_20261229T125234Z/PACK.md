# GW18 decision pack: FINAL (2026-12-29 12:52 UTC)

**Mechanical and challenger material only. Nothing was submitted to FPL. The final human judgement is recorded separately and is not part of this file.**

- Hours to the GW18 deadline: 5.1
- GW17 official status: {'finished': True, 'data_checked': True}
- Power: BATTERY
- Engine run now: {'exit': 0, 'attempts': 1, 'seconds': 100.6, 'stderr_tail': '', 'stdout_tail': 'oints": 55.849,\n "bank_after": 0.1,\n "run_dir": "/Users/malikyousufadem/elite-fpl-ledger/engine/GW18/20261229T125235Z-77310",\n "timings": {\n  "collect": 1.1,\n  "forecast": 4.2,\n  "screen": 6.0,\n  "confirm": 22.7,\n  "candidates": 43.6,\n  "d4": 8.6,\n  "evaluate": 8.9,\n  "review": 4.5,\n  "total_s": 99.6\n },\n "team": {\n  "xi": [\n   "Trafford",\n   "De Cuyper",\n   "Silva",\n   "Muharemovi\\u0107",\n   "B.Fernandes",\n   "Barnes",\n   "Gro\\u00df",\n   "Wirtz",\n   "Haaland",\n   "N.Jackson",\n   "Calvert-Lewin"\n  ],\n  "bench": [\n   "Kinsky",\n   "Gomez",\n   "Hume",\n   "O\'Nien"\n  ],\n  "captain": "Haaland"\n }\n}\n'}
- Page state: **verified** ['Complete, legal and current (0.0 h old, 5.1 h to the deadline).']
- Recommendation run 20261229T125235Z-77310 for GW18: status **verified**, legal True, data fetched 2026-12-29T12:52 UTC, confidence medium, close call True
- Bank £0.1m, free transfers 2 (derived: CONFIRM on the FPL transfers page), chips ['bb']

## Bench Boost GW18 vs GW19: decision summary (extracted from the full study below, same numbers)

```
DETERMINISTIC COMPARISON (control expected points; net BB value is substitution-aware: all fifteen minus the same squad's normal XI with automatic substitutions)
              strategy  BB week  hits  GW18 xP  GW19 xP  GW18-19  GW18-22  held to GW27  net BB value  gross bench xP  mean xMins (15)  min xMins  P(all 15 play)  at risk of ban flagged  FT at GW19  bank after GW18 (£m)
    BB18, no transfers       18     0    68.80    57.53   126.33   294.39        578.03          8.37           12.95             80.8       67.0           0.157               5       -           3                   0.1
      BB18, 1 transfer       18     0    69.18    56.93   126.11   293.21        576.74          8.67           12.95             81.9       76.0           0.173               5       -           2                   0.0
     BB18, 2 transfers       18     0    68.94    57.27   126.21   294.33        578.12          8.14           12.51             81.5       76.0           0.159               5       -           1                   0.0
BB18, 3 transfers (-4)       18     1    65.35    57.27   122.63   290.75        574.54          8.45           12.92             81.6       76.0           0.162               6       -           1                   0.0
            Roll, BB19       19     0    55.85    71.09   126.94   294.03        577.57          9.38           14.16             81.9       76.0           0.173               5       -           3                   0.1
      1 transfer, BB19       19     0    56.23    71.09   127.32   294.41        577.95          9.38           14.16             81.9       76.0           0.173               5       -           2                   0.0
     2 transfers, BB19       19     0    56.43    70.53   126.97   295.09        578.87          8.63           13.26             81.9       76.0           0.173               6       -           1                   0.0
3 transfers (-4), BB19       19     1    52.38    70.66   123.04   291.11        574.77          8.63           13.13             81.2       72.0           0.159               4       -           1                   0.2
```

```
RESPONSE-TREE SUMMARY, every strategy on the same footing (GW19 expected points of the squad after GW18 bookings, with and without the best legal response):
              strategy  at risk  P(nobody banned)  expected GW19 value with best response  without response  response gain
    BB18, no transfers        4             0.411                                   57.10             56.66           0.44
      BB18, 1 transfer        5             0.332                                   56.61             56.28           0.33
     BB18, 2 transfers        5             0.332                                   56.83             56.35           0.48
BB18, 3 transfers (-4)        6             0.264                                   56.82             56.26           0.55
            Roll, BB19        5             0.332                                   69.96             66.71           3.25
      1 transfer, BB19        5             0.332                                   69.93             66.71           3.22
     2 transfers, BB19        6             0.266                                   67.99             65.50           2.50
3 transfers (-4), BB19        4             0.411                                   69.09             67.02           2.07
  BB18, no transfers: GW18 moves none
  BB18, 1 transfer: GW18 moves Wirtz -> Gibbs-White
  BB18, 2 transfers: GW18 moves Muharemović -> Gabriel, Wirtz -> Rudoni
  BB18, 3 transfers (-4): GW18 moves O'Nien -> Egan, Muharemović -> Gabriel, Wirtz -> Rudoni
  Roll, BB19: GW18 moves none
  1 transfer, BB19: GW18 moves Wirtz -> Gibbs-White
  2 transfers, BB19: GW18 moves Muharemović -> Gabriel, Wirtz -> Janelt
  3 transfers (-4), BB19: GW18 moves Kinsky -> Gabriel, Silva -> Tzolakis, Wirtz -> Ahoka
  simulated BB18, no transfers: 504 distinct availability worlds, response memo 504 [9s]
  simulated BB18, 1 transfer: 627 distinct availability worlds, response memo 1131 [14s]
  simulated BB18, 2 transfers: 618 distinct availability worlds, response memo 1749 [15s]
  simulated BB18, 3 transfers (-4): 775 distinct availability worlds, response memo 2524 [17s]
  simulated Roll, BB19: 627 distinct availability worlds, response memo 3151 [21s]
  simulated 1 transfer, BB19: 627 distinct availability worlds, response memo 3778 [24s]
  simulated 2 transfers, BB19: 771 distinct availability worlds, response memo 4549 [25s]
  simulated 3 transfers (-4), BB19: 516 distinct availability worlds, response memo 5065 [26s]
```

```
PAIRED MONTE CARLO (n=20000, common random player outcomes; bookings -> bans -> best response with the free transfers left; GW18 + GW19 points, hits charged)
              strategy  mean 2-week total    sd   P10   P50   P90  expected regret  P(best)  P(nobody out in GW19)  mean response gain  P(hit to respond)
      BB18, 1 transfer             125.95 18.03 102.8 126.0 149.0             7.03    0.201                  0.226                0.56              0.000
    BB18, no transfers             125.81 17.99 102.5 125.8 148.9             7.16    0.168                  0.279                0.64              0.005
     BB18, 2 transfers             125.77 17.98 102.7 125.7 148.8             7.20    0.171                  0.226                0.61              0.004
      1 transfer, BB19             125.21 18.31 101.6 125.4 148.7             7.77    0.135                  0.226                3.58              0.068
            Roll, BB19             124.86 18.26 101.3 125.0 148.4             8.11    0.127                  0.226                3.61              0.068
     2 transfers, BB19             123.25 18.30  99.8 123.3 146.8             9.73    0.101                  0.183                2.55              0.275
BB18, 3 transfers (-4)             122.12 18.03  99.0 122.1 145.3            10.85    0.047                  0.180                0.71              0.007
3 transfers (-4), BB19             120.14 18.21  96.6 120.1 143.4            12.84    0.052                  0.278                2.14              0.212
```

```
PAIRED DIFFERENCES vs 'Roll, BB19' (standard error from the simulation only; it does NOT include forecast error, which the model's own variances already put in the spread)
  BB18, no transfers          +0.95  (se 0.06; P(better than roll) 0.54; sd of difference 8.7)
  BB18, 1 transfer            +1.08  (se 0.06; P(better than roll) 0.55; sd of difference 8.6)
  BB18, 2 transfers           +0.91  (se 0.07; P(better than roll) 0.53; sd of difference 10.5)
  BB18, 3 transfers (-4)      -2.74  (se 0.07; P(better than roll) 0.40; sd of difference 10.6)
  Roll, BB19                  +0.00  (se 0.00; P(better than roll) 0.00; sd of difference 0.0)
  1 transfer, BB19            +0.35  (se 0.03; P(better than roll) 0.52; sd of difference 4.5)
  2 transfers, BB19           -1.62  (se 0.06; P(better than roll) 0.42; sd of difference 8.7)
  3 transfers (-4), BB19      -4.72  (se 0.06; P(better than roll) 0.30; sd of difference 9.1)
```

```
WAITING, three ways to measure the forecast advantage that the validated shrinkage applies to (the 0.37 slope was measured on the weekly net Bench Boost value, basis A; B and C are the plan-level gaps):
        pair                   basis  forecast advantage of waiting  risk side of waiting           break-even s  worth at s=0  worth at s=0.37 (validated)  worth at s=1 (bound)
no transfers A net Bench Boost value                           1.01                 -1.56                   1.54         -1.56                        -1.18                 -0.55
no transfers  B two-week plan points                           0.61                 -1.56                   2.55         -1.56                        -1.33                 -0.95
no transfers C five-week plan points                          -0.36                 -1.56 never (advantage <= 0)         -1.56                        -1.69                 -1.92
  1 transfer A net Bench Boost value                           0.71                 -1.95                   2.74         -1.95                        -1.68                 -1.24
  1 transfer  B two-week plan points                           1.21                 -1.95                   1.61         -1.95                        -1.50                 -0.74
  1 transfer C five-week plan points                           1.20                 -1.95                   1.62         -1.95                        -1.50                 -0.75
 2 transfers A net Bench Boost value                           0.49                 -3.29                   6.71         -3.29                        -3.11                 -2.80
 2 transfers  B two-week plan points                           0.76                 -3.29                   4.33         -3.29                        -3.01                 -2.53
 2 transfers C five-week plan points                           0.76                 -3.29                   4.33         -3.29                        -3.01                 -2.53
VERDICT (mechanical): waiting is worth a positive amount at s=1 on 0 of 9 pair/basis combinations; at the validated s=0.37 on 0 of 9. Simulation noise on each figure is about 0.15-0.5 points at n=3,000.
```

## Mechanical recommendation

**No chip, roll the transfer** (Bench Boost GW19). Expected GW points 55.849; cumulative {'GW18': 55.849, 'GW18-19': 126.94, 'GW18-20': 182.05, 'GW18-22': 294.034, 'GW18-27 (squad held)': 577.57}.
Captain Haaland, vice B.Fernandes. Bench ['Kinsky', 'Gomez', 'Hume', "O'Nien"].

Counterargument: Across the 4 independent forecast units (structural, ridge, D4/D5/D6 (one design), A1), each judged only over the weeks it forecasts natively, the recommendation beats control:best bb in 3, loses in 1 (ridge), ties 0. The engines are not independent evidence: D4/D5 share a design, average and consensus are blends of the others, A1/D6 share inputs, and ridge has no fixture signal. Agreement means the finding does not depend on one model's quirk, not that nine judges agree. 5 squad player(s) are one booking from a one-match ban: Hume (21% a match), B.Fernandes (20% a match), De Cuyper (19% a match), Groß (19% a match), Silva (19% a match). Chance that at least one is booked in the next gameweek: 67%; a ban lands in the following gameweek (the Bench Boost week if it is next), so a free transfer should stay available. Running on battery (100%): 3 workers to protect the charge.

Checks:
- [ok] solver_uncertainty: Leads the strongest alternative (control:best bb) by +0.72 objective points, +0.64 beyond the solvers' proven gaps.
- [warn] model_agreement: Across the 4 independent forecast units (structural, ridge, D4/D5/D6 (one design), A1), each judged only over the weeks it forecasts natively, the recommendation beats control:best bb in 3, loses in 1 (ridge), ties 0. The engines are not independent evidence: D4/D5 share a design, average and consensus are blends of the others, A1/D6 share inputs, and ridge has no fixture signal. Agreement means the finding does not depend on one model's quirk, not that nine judges agree.
- [ok] optimisers_curse: Pure-points lead +0.83. 0.00 points of it rest on newly bought players; historically only 83% of such forecast advantage is realised, leaving +0.83.
- [ok] minutes_stress: With ten fewer expected minutes for everyone, this week's substitution-aware gap to control:best bb moves from -10.74 to -6.63.
- [warn] suspension_exposure: 5 squad player(s) are one booking from a one-match ban: Hume (21% a match), B.Fernandes (20% a match), De Cuyper (19% a match), Groß (19% a match), Silva (19% a match). Chance that at least one is booked in the next gameweek: 67%; a ban lands in the following gameweek (the Bench Boost week if it is next), so a free transfer should stay available.
- [ok] xi_independent_check: Exhaustive enumeration of every legal XI (independent code) finds the published XI and captain within 0.00 expected points of the optimum (control 0.00, d4 0.00); legal: True. The team sheet is chosen for substitution-aware value, so a small gap is by design.
- [info] statistical_resolution: Against its closest alternatives the recommendation is no chip, 3 transfers: lean (P 0.58, +2.9 ± 15.3), no chip, 2 transfers: indistinguishable (P 0.47, -1.1 ± 14.2), Bench Boost with 1 transfer (BB18): indistinguishable (P 0.54, +0.8 ± 8.9). At least one close alternative is separable from the recommendation; see the table for how strongly.
- [info] suspension_response: If the at-risk players are booked, the best response with 3 free transfer(s) in GW19 recovers expected value from 66.7 to 70.1 (P(nobody banned) 33%; banned: {'0': 0.3321, '1': 0.4097, '2': 0.202, '3': 0.0498, '4': 0.0061, '5': 0.0003}).
- [warn] data: Running on battery (100%): 3 workers to protect the charge.

Runner-up: Bench Boost with 1 transfer (BB18) (pure margin -0.826, cumulative {'GW18': 69.183, 'GW18-19': 126.114, 'GW18-20': 181.224, 'GW18-22': 293.208, 'GW18-27 (squad held)': 576.744})

## Challenger (curse-adjusted policy v2, shadow)

No chip, roll the transfer: The curse-adjusted policy only questions Wildcard and Free Hit rebuilds; this week it has no separate view.

## Statistical resolution

```
{
 "rows": [
  {
   "alternative": "no chip, 3 transfers",
   "chip": null,
   "transfers": 3,
   "delta_pure": 2.926,
   "sd": 15.254,
   "p_pick_better": 0.576,
   "category": "lean",
   "weeks": [
    18,
    19,
    20,
    21,
    22
   ]
  },
  {
   "alternative": "no chip, 2 transfers",
   "chip": null,
   "transfers": 2,
   "delta_pure": -1.051,
   "sd": 14.198,
   "p_pick_better": 0.47,
   "category": "indistinguishable",
   "weeks": [
    18,
    19,
    20,
    21,
    22
   ]
  },
  {
   "alternative": "Bench Boost with 1 transfer (BB18)",
   "chip": "bb",
   "transfers": 1,
   "delta_pure": 0.826,
   "sd": 8.922,
   "p_pick_better": 0.537,
   "category": "indistinguishable",
   "weeks": [
    18,
    19,
    20,
    21,
    22
   ]
  },
  {
   "alternative": "no chip, 1 transfer",
   "chip": null,
   "transfers": 1,
   "delta_pure": -0.379,
   "sd": 4.465,
   "p_pick_better": 0.466,
   "category": "indistinguishable",
   "weeks": [
    18,
    19,
    20,
    21,
    22
   ]
  },
  {
   "alternative": "Bench Boost with 0 transfers (BB18)",
   "chip": "bb",
   "transfers": 0,
   "delta_pure": -0.358,
   "sd": 14.774,
   "p_pick_better": 0.49,
   "category": "indistinguishable",
   "weeks": [
    18,
    19,
    20,
    21,
    22
   ]
  },
  {
   "alternative": "Bench Boost with 2 transfers (BB18)",
   "chip": "bb",
   "transfers": 2,
   "delta_pure": -0.298,
   "sd": 15.699,
   "p_pick_better": 0.492,
   "category": "indistinguishable",
   "weeks": [
    18,
    19,
    20,
    21,
    22
   ]
  }
 ],
 "stop": false,
 "advice": "At least one close alternative is separable from the recommendation; see the table for how strongly.",
 "cuts": [
  0.55,
  0.65
 ],
 "inflation": 1.07
}
```

## Independent XI verification

```
{
 "legal": true,
 "engines": {
  "control": {
   "chosen": 55.8492,
   "best": 55.8492,
   "gap": 0.0,
   "same_xi": true,
   "best_captain": 411,
   "subsets": 550
  },
  "d4": {
   "chosen": 55.0177,
   "best": 55.0177,
   "gap": 0.0,
   "same_xi": true,
   "best_captain": 411,
   "subsets": 550
  }
 },
 "chip": null,
 "max_gap": 0.0,
 "ok": true
}
```

## Suspension response

```
{
 "scenarios": [
  {
   "banned": [],
   "banned_names": [],
   "probability": 0.33211549971763205,
   "moves": [],
   "hits": 0,
   "value_with_response": 71.09083561284098,
   "value_no_response": 71.09083561284098,
   "gain": 0.0,
   "move_names": []
  },
  {
   "banned": [
    534
   ],
   "banned_names": [
    "Hume"
   ],
   "probability": 0.090423303994368,
   "moves": [],
   "hits": 0,
   "value_with_response": 67.42645550988587,
   "value_no_response": 67.42645550988587,
   "gain": 0.0,
   "move_names": []
  },
  {
   "banned": [
    426
   ],
   "banned_names": [
    "B.Fernandes"
   ],
   "probability": 0.08251059231436803,
   "moves": [
    [
     426,
     366
    ]
   ],
   "hits": 0,
   "value_with_response": 70.30794247124513,
   "value_no_response": 65.95210593550688,
   "gain": 4.3558365357382485,
   "move_names": [
    [
     "B.Fernandes",
     "Wirtz"
    ]
   ]
  },
  {
   "banned": [
    124
   ],
   "banned_names": [
    "Gro\u00df"
   ],
   "probability": 0.07891853458636802,
   "moves": [
    [
     124,
     95
    ]
   ],
   "hits": 0,
   "value_with_response": 70.38645812978031,
   "value_no_response": 66.42793427132727,
   "gain": 3.9585238584530344,
   "move_names": [
    [
     "Gro\u00df",
     "O.Dango"
    ]
   ]
  },
  {
   "banned": [
    566
   ],
   "banned_names": [
    "Silva"
   ],
   "probability": 0.07891853458636801,
   "moves": [
    [
     566,
     533
    ]
   ],
   "hits": 0,
   "value_with_response": 71.10964991315244,
   "value_no_response": 67.21505940925668,
   "gain": 3.8945905038957562,
   "move_names": [
    [
     "Silva",
     "Mukiele"
    ]
   ]
  },
  {
   "banned": [
    115
   ],
   "banned_names": [
    "De Cuyper"
   ],
   "probability": 0.07891853458636801,
   "moves": [
    [
     115,
     504
    ]
   ],
   "hits": 0,
   "value_with_response": 70.30651055767636,
   "value_no_response": 66.23027457166502,
   "gain": 4.076235986011341,
   "move_names": [
    [
     "De Cuyper",
     "Vuskovic"
    ]
   ]
  },
  {
   "banned": [
    426,
    534
   ],
   "banned_names": [
    "B.Fernandes",
    "Hume"
   ],
   "probability": 0.022464715973632005,
   "moves": [
    [
     426,
     15
    ],
    [
     534,
     4
    ]
   ],
   "hits": 0,
   "value_with_response": 71.53216471794897,
   "value_no_response": 62.28772583255177,
   "gain": 9.244438885397201,
   "move_names": [
    [
     "B.Fernandes",
     "\u00d8degaard"
    ],
    [
     "Hume",
     "Gabriel"
    ]
   ]
  },
  {
   "banned": [
    534,
    566
   ],
   "banned_names": [
    "Hume",
    "Silva"
   ],
   "probability": 0.021486725701632,
   "moves": [
    [
     566,
     533
    ]
   ],
   "hits": 0,
   "value_with_response": 67.44526981019733,
   "value_no_response": 63.55067930630157,
   "gain": 3.8945905038957633,
   "move_names": [
    [
     "Silva",
     "Mukiele"
    ]
   ]
  },
  {
   "banned": [
    124,
    534
   ],
   "banned_names": [
    "Gro\u00df",
    "Hume"
   ],
   "probability": 0.021486725701632,
   "moves": [
    [
     124,
     95
    ]
   ],
   "hits": 0,
   "value_with_response": 66.72207802682519,
   "value_no_response": 62.76355416837216,
   "gain": 3.9585238584530273,
   "move_names": [
    [
     "Gro\u00df",
     "O.Dango"
    ]
   ]
  },
  {
   "banned": [
    115,
    534
   ],
   "banned_names": [
    "De Cuyper",
    "Hume"
   ],
   "probability": 0.021486725701632,
   "moves": [
    [
     115,
     504
    ]
   ],
   "hits": 0,
   "value_with_response": 66.64213045472
```

## Equal review of leading strategies

```
[
 {
  "label": "roll the transfer, no chip",
  "recommended": true,
  "family": "none",
  "chip": null,
  "transfers": 0,
  "hits": 0,
  "legal": true,
  "bank_after": 0.1,
  "pure_net_points": 294.033,
  "xi_ok": true,
  "xi_gap": 0.0,
  "checks": {
   "solver_uncertainty": "ok",
   "model_agreement": "fail",
   "optimisers_curse": "fail",
   "minutes_stress": "ok",
   "suspension_exposure": "warn",
   "xi_independent_check": "ok",
   "statistical_resolution": "info",
   "data": "warn"
  },
  "confidence": "low",
  "close_call": true,
  "vs_others": [
   {
    "alternative": "no chip, 2 transfers",
    "delta_pure": -1.051,
    "p_pick_better": 0.47,
    "category": "indistinguishable"
   },
   {
    "alternative": "no chip, 1 transfer",
    "delta_pure": -0.379,
    "p_pick_better": 0.466,
    "category": "indistinguishable"
   },
   {
    "alternative": "Bench Boost with 0 transfers (BB18)",
    "delta_pure": -0.358,
    "p_pick_better": 0.49,
    "category": "indistinguishable"
   },
   {
    "alternative": "Bench Boost with 2 transfers (BB18)",
    "delta_pure": -0.298,
    "p_pick_better": 0.492,
    "category": "indistinguishable"
   }
  ]
 },
 {
  "label": "no chip, 2 transfers",
  "recommended": false,
  "family": "none",
  "chip": null,
  "transfers": 2,
  "hits": 0,
  "legal": true,
  "bank_after": 0.0,
  "pure_net_points": 295.085,
  "xi_ok": true,
  "xi_gap": 0.0,
  "checks": {
   "solver_uncertainty": "warn",
   "model_agreement": "warn",
   "optimisers_curse": "ok",
   "minutes_stress": "warn",
   "funding_moves": "warn",
   "price_knife_edge": "warn",
   "suspension_exposure": "warn",
   "xi_independent_check": "ok",
   "statistical_resolution": "info",
   "data": "warn"
  },
  "confidence": "low",
  "close_call": true,
  "vs_others": [
   {
    "alternative": "roll the transfer, no chip",
    "delta_pure": 1.051,
    "p_pick_better": 0.53,
    "category": "indistinguishable"
   },
   {
    "alternative": "Bench Boost with 2 transfers (BB18)",
    "delta_pure": 0.754,
    "p_pick_better": 0.54,
    "category": "indistinguishable"
   },
   {
    "alternative": "Bench Boost with 0 transfers (BB18)",
    "delta_pure": 0.693,
    "p_pick_better": 0.522,
    "category": "indistinguishable"
   },
   {
    "alternative": "no chip, 1 transfer",
    "delta_pure": 0.672,
    "p_pick_better": 0.519,
    "category": "indistinguishable"
   }
  ]
 },
 {
  "label": "no chip, 1 transfer",
  "recommended": false,
  "family": "none",
  "chip": null,
  "transfers": 1,
  "hits": 0,
  "legal": true,
  "bank_after": 0.0,
  "pure_net_points": 294.413,
  "xi_ok": true,
  "xi_gap": 0.0,
  "checks": {
   "solver_uncertainty": "ok",
   "model_agreement": "fail",
   "optimisers_curse": "fail",
   "minutes_stress": "warn",
   "price_knife_edge": "warn",
   "suspension_exposure": "warn",
   "xi_independent_check": "ok",
   "statistical_resolution": "info",
   "data": "warn"
  },
  "confidence": "low",
  "close_call": true,
  "vs_others": [
   {
    "alternative": "no chip, 2 transfers",
    "delta_pure": -0.672,
    "p_pick_better": 0.481,
    "category": "indistinguishable"
   },
   {
    "alternative": "roll the transfer, no chip",
    "delta_pure": 0.379,
    "p_pick_better": 0.534,
    "category": "indistinguishable"
   },
   {
    "alternative": "Bench Boost with 2 transfers (BB18)",
    "delta_pure": 0.082,
    "p_pick_better": 0.502,
    "category": "indistinguishable"
   },
   {
    "alternative": "Bench Boost with 0 transfers (BB18)",
    "
```

## Shadow minutes challenger

```
{
 "ok": true,
 "model": "M1-minutes-v1",
 "sha256": "83dc396731bd13a864102a8f2d7f5ba1e7af994d524f21bc2102f1b2603fd314",
 "rows": 691,
 "impact": {
  "players": [
   {
    "id": 115,
    "p_model": 0.95,
    "p_challenger": 0.957,
    "ratio": 1.007
   },
   {
    "id": 124,
    "p_model": 0.95,
    "p_challenger": 0.962,
    "ratio": 1.013
   },
   {
    "id": 127,
    "p_model": 0.95,
    "p_challenger": 0.875,
    "ratio": 0.921
   },
   {
    "id": 166,
    "p_model": 0.95,
    "p_challenger": 0.885,
    "ratio": 0.932
   },
   {
    "id": 334,
    "p_model": 0.95,
    "p_challenger": 0.927,
    "ratio": 0.976
   },
   {
    "id": 346,
    "p_model": 0.95,
    "p_challenger": 0.945,
    "ratio": 0.995
   },
   {
    "id": 366,
    "p_model": 0.767,
    "p_challenger": 0.884,
    "ratio": 1.153
   },
   {
    "id": 385,
    "p_model": 0.95,
    "p_challenger": 0.922,
    "ratio": 0.97
   },
   {
    "id": 411,
    "p_model": 0.95,
    "p_challenger": 0.952,
    "ratio": 1.002
   },
   {
    "id": 426,
    "p_model": 0.95,
    "p_challenger": 0.917,
    "ratio": 0.965
   },
   {
    "id": 453,
    "p_model": 0.95,
    "p_challenger": 0.925,
    "ratio": 0.973
   },
   {
    "id": 496,
    "p_model": 0.95,
    "p_challenger": 0.933,
    "ratio": 0.982
   },
   {
    "id": 534,
    "p_model": 0.95,
    "p_challenger": 0.898,
    "ratio": 0.946
   },
   {
    "id": 539,
    "p_model": 0.906,
    "p_challenger": 0.843,
    "ratio": 0.931
   },
   {
    "id": 566,
    "p_model": 0.95,
    "p_challenger": 0.914,
    "ratio": 0.962
   }
  ],
  "xi_changes": [],
  "captain_model": 411,
  "captain_challenger": 411,
  "xi_value_model": 55.849,
  "xi_value_challenger": 55.564,
  "bench_total_model": 12.955,
  "bench_total_challenger": 12.226,
  "p_all_xi_start_model": 0.459,
  "p_all_xi_start_challenger": 0.429
 },
 "note": "shadow only: no forecast, XI or recommendation uses it"
}
```

## Bench Boost GW18 vs GW19: full study output (nothing truncated)

```
run 20261229T125235Z-77310: GW18, data fetched 2026-12-29T12:52 UTC, bank £0.1m, free transfers 2, chips ['bb']
strategies available in the run: 8 of 8: ['BB18, no transfers', 'BB18, 1 transfer', 'BB18, 2 transfers', 'BB18, 3 transfers (-4)', 'Roll, BB19', '1 transfer, BB19', '2 transfers, BB19', '3 transfers (-4), BB19']

YELLOW-CARD CUTOFF, club by club (five cautions up to and including the club's 19th league match = a one-match ban; Premier League handbook 2026-27)
     player club  yellows  club_matches_played  GW18 is match  GW19 is match  a booking in GW18 counts (<=19) ban would fall in  p_booked_per_match
       Hume  SUN        4                   17             18             19                             True              GW19               0.214
       Egan  HUL        4                   17             18             19                             True              GW19               0.206
     Janelt  BRE        4                   17             18             19                             True              GW19               0.199
B.Fernandes  MUN        4                   17             18             19                             True              GW19               0.199
  De Cuyper  BHA        4                   17             18             19                             True              GW19               0.192
       Groß  BHA        4                   17             18             19                             True              GW19               0.192
      Silva  BOU        4                   17             18             19                             True              GW19               0.192

DETERMINISTIC COMPARISON (control expected points; net BB value is substitution-aware: all fifteen minus the same squad's normal XI with automatic substitutions)
              strategy  BB week  hits  GW18 xP  GW19 xP  GW18-19  GW18-22  held to GW27  net BB value  gross bench xP  mean xMins (15)  min xMins  P(all 15 play)  at risk of ban flagged  FT at GW19  bank after GW18 (£m)
    BB18, no transfers       18     0    68.80    57.53   126.33   294.39        578.03          8.37           12.95             80.8       67.0           0.157               5       -           3                   0.1
      BB18, 1 transfer       18     0    69.18    56.93   126.11   293.21        576.74          8.67           12.95             81.9       76.0           0.173               5       -           2                   0.0
     BB18, 2 transfers       18     0    68.94    57.27   126.21   294.33        578.12          8.14           12.51             81.5       76.0           0.159               5       -           1                   0.0
BB18, 3 transfers (-4)       18     1    65.35    57.27   122.63   290.75        574.54          8.45           12.92             81.6       76.0           0.162               6       -           1                   0.0
            Roll, BB19       19     0    55.85    71.09   126.94   294.03        577.57          9.38           14.16             81.9       76.0           0.173               5       -           3                   0.1
      1 transfer, BB19       19     0    56.23    71.09   127.32   294.41        577.95          9.38           14.16             81.9       76.0           0.173               5       -           2                   0.0
     2 transfers, BB19       19     0    56.43    70.53   126.97   295.09        578.87          8.63           13.26             81.9       76.0           0.173               6       -           1                   0.0
3 transfers (-4), BB19       19     1    52.38    70.66   123.04   291.11        574.77          8.63           13.13             81.2       72.0           0.159               4       -           1                   0.2

EXPECTED MINUTES AND AVAILABILITY OF ALL FIFTEEN in the Bench Boost week, for the two reference strategies (P(plays) = calibrated chance of at least one minute at the expected minutes; yellows = season total)
  BB18, no transfers (Bench Boost in GW18): P(all fifteen play) = 0.157; expected number not playing = 1.73
       player pos club  xMins   xP  P(plays)  P(start) model  P(start) M1 (shadow)  yellows flag
     Trafford  GK  LEE   84.0 3.57      0.90            0.95                  0.92        0     
       Kinsky  GK  TOT   84.0 3.05      0.90            0.95                  0.93        0     
    De Cuyper DEF  BHA   78.0 4.49      0.84            0.95                  0.96        4     
        Silva DEF  BOU   84.0 3.96      0.91            0.95                  0.91        4     
  Muharemović DEF  LEE   84.0 3.91      0.91            0.95                  0.93        1     
         Hume DEF  SUN   83.0 3.24      0.91            0.95                  0.90        4     
       O'Nien DEF  SUN   79.0 2.91      0.86            0.91                  0.84        3     
  B.Fernandes MID  MUN   84.0 5.83      0.91            0.95                  0.92        4     
       Barnes MID  NEW   82.0 4.45      0.90            0.95                  0.92        1     
         Groß MID  BHA   83.0 4.09      0.91            0.95                  0.96        4     
        Wirtz MID  LIV   67.0 3.87      0.83            0.77                  0.88        1     
        Gomez MID  BHA   78.0 3.76      0.84            0.95                  0.87        1     
      Haaland FWD  MCI   84.0 6.54      0.91            0.95                  0.95        0     
    N.Jackson FWD  AVL   76.0 4.31      0.84            0.95                  0.89        2     
Calvert-Lewin FWD  LEE   82.0 4.30      0.91            0.95                  0.94        3     
  Roll, BB19 (Bench Boost in GW19): P(all fifteen play) = 0.173; expected number not playing = 1.65
       player pos club  xMins   xP  P(plays)  P(start) model  P(start) M1 (shadow)  yellows flag
     Trafford  GK  LEE   84.0 3.66      0.90            0.95                  0.92        0     
       Kinsky  GK  TOT   84.0 2.98      0.90            0.95                  0.93        0     
    De Cuyper DEF  BHA   78.0 4.86      0.84            0.95                  0.96        4     
  Muharemović DEF  LEE   84.0 4.13      0.91            0.95                  0.93        1     
        Silva DEF  BOU   84.0 3.88      0.91            0.95                  0.91        4     
         Hume DEF  SUN   83.0 3.66      0.91            0.95                  0.90        4     
       O'Nien DEF  SUN   79.0 3.31      0.86            0.91                  0.84        3     
  B.Fernandes MID  MUN   84.0 5.14      0.91            0.95                  0.92        4     
  Gibbs-White MID  NFO   84.0 4.67      0.91            0.95                  0.92        0     
         Groß MID  BHA   83.0 4.66      0.91            0.95                  0.96        4     
       Barnes MID  NEW   82.0 4.40      0.90            0.95                  0.92        1     
        Gomez MID  BHA   78.0 4.20      0.84            0.95                  0.87        1     
      Haaland FWD  MCI   84.0 6.34      0.91            0.95                  0.95        0     
Calvert-Lewin FWD  LEE   82.0 4.64      0.91            0.95                  0.94        3     
    N.Jackson FWD  AVL   76.0 4.20      0.84            0.95                  0.89        2     

GW19 RESPONSE TREES (every combination of the at-risk players being booked in GW18; best response with the free transfers left; value = that week's expected points)
  BB18, no transfers: at risk [('Hume', 0.214), ('B.Fernandes', 0.199), ('De Cuyper', 0.192), ('Groß', 0.192)]; P(nobody banned) 0.41; by number banned {'0': 0.411, '1': 0.4094, '2': 0.1527, '3': 0.0253, '4': 0.0016}; expected week value 57.10 with the best response vs 56.66 without
     banned nobody                             p=0.411  response none                                     hit 0  value 57.5 (without 57.5)
     banned Hume                               p=0.112  response none                                     hit 0  value 57.5 (without 57.5)
     banned B.Fernandes                        p=0.102  response B.Fernandes -> Gibbs-White               hit 0  value 57.1 (without 56.1)
     banned Groß                               p=0.098  response Groß -> O.Dango                          hit 0  value 56.8 (without 56.5)
     banned De Cuyper                          p=0.098  response De Cuyper -> Vuskovic                    hit 0  value 56.7 (without 56.3)
     banned B.Fernandes, Hume                  p=0.028  response B.Fernandes -> Gibbs-White               hit 0  value 57.1 (without 55.7)
     banned Groß, Hume                         p=0.027  response Groß -> O.Dango                          hit 0  value 56.8 (without 56.2)
  BB18, 1 transfer: at risk [('Hume', 0.214), ('B.Fernandes', 0.199), ('De Cuyper', 0.192), ('Groß', 0.192), ('Silva', 0.192)]; P(nobody banned) 0.33; by number banned {'0': 0.3321, '1': 0.4097, '2': 0.202, '3': 0.0498, '4': 0.0061, '5': 0.0003}; expected week value 56.61 with the best response vs 56.28 without
     banned nobody                             p=0.332  response none                                     hit 0  value 56.9 (without 56.9)
     banned Hume                               p=0.090  response none                                     hit 0  value 56.9 (without 56.9)
     banned B.Fernandes                        p=0.083  response B.Fernandes -> Wirtz                     hit 0  value 56.1 (without 56.0)
     banned Groß                               p=0.079  response none                                     hit 0  value 56.5 (without 56.5)
     banned Silva                              p=0.079  response Silva -> Mukiele                         hit 0  value 56.9 (without 56.7)
     banned De Cuyper                          p=0.079  response De Cuyper -> Mukiele                     hit 0  value 56.0 (without 55.7)
     banned B.Fernandes, Hume                  p=0.022  response B.Fernandes -> Ødegaard; Hume -> Gabriel hit 0  value 57.2 (without 56.0)
  BB18, 2 transfers: at risk [('Hume', 0.214), ('B.Fernandes', 0.199), ('De Cuyper', 0.192), ('Groß', 0.192), ('Silva', 0.192)]; P(nobody banned) 0.33; by number banned {'0': 0.3321, '1': 0.4097, '2': 0.202, '3': 0.0498, '4': 0.0061, '5': 0.0003}; expected week value 56.83 with the best response vs 56.35 without
     banned nobody                             p=0.332  response none                                     hit 0  value 57.3 (without 57.3)
     banned Hume                               p=0.090  response none                                     hit 0  value 57.3 (without 57.3)
     banned B.Fernandes                        p=0.083  response B.Fernandes -> Gibbs-White               hit 0  value 56.8 (without 55.8)
     banned Groß                               p=0.079  response Groß -> O.Dango                          hit 0  value 56.6 (without 56.3)
     banned Silva                              p=0.079  response Silva -> Bogle                           hit 0  value 57.3 (without 57.1)
     banned De Cuyper                          p=0.079  response De Cuyper -> Muharemović                 hit 0  value 56.5 (without 56.1)
     banned B.Fernandes, Hume                  p=0.022  response B.Fernandes -> Gibbs-White               hit 0  value 56.8 (without 55.4)
  BB18, 3 transfers (-4): at risk [('Hume', 0.214), ('Egan', 0.206), ('B.Fernandes', 0.199), ('De Cuyper', 0.192), ('Groß', 0.192), ('Silva', 0.192)]; P(nobody banned) 0.26; by number banned {'0': 0.2637, '1': 0.3937, '2': 0.2448, '3': 0.0811, '4': 0.0151, '5': 0.0015, '6': 0.0001}; expected week value 56.82 with the best response vs 56.26 without
     banned nobody                             p=0.264  response none                                     hit 0  value 57.3 (without 57.3)
     banned Hume                               p=0.072  response none                                     hit 0  value 57.3 (without 57.3)
     banned Egan                               p=0.068  response none                                     hit 0  value 57.3 (without 57.3)
     banned B.Fernandes                        p=0.066  response B.Fernandes -> Gibbs-White               hit 0  value 56.8 (without 55.8)
     banned De Cuyper                          p=0.063  response De Cuyper -> Muharemović                 hit 0  value 56.5 (without 56.1)
     banned Silva                              p=0.063  response Silva -> Bogle                           hit 0  value 57.3 (without 57.1)
     banned Groß                               p=0.063  response Groß -> O.Dango                          hit 0  value 56.6 (without 56.3)
  Roll, BB19: at risk [('Hume', 0.214), ('B.Fernandes', 0.199), ('De Cuyper', 0.192), ('Groß', 0.192), ('Silva', 0.192)]; P(nobody banned) 0.33; by number banned {'0': 0.3321, '1': 0.4097, '2': 0.202, '3': 0.0498, '4': 0.0061, '5': 0.0003}; expected week value 69.96 with the best response vs 66.71 without
     banned nobody                             p=0.332  response none                                     hit 0  value 71.1 (without 71.1)
     banned Hume                               p=0.090  response none                                     hit 0  value 67.4 (without 67.4)
     banned B.Fernandes                        p=0.083  response B.Fernandes -> Wirtz                     hit 0  value 70.3 (without 66.0)
     banned Groß                               p=0.079  response Groß -> O.Dango                          hit 0  value 70.4 (without 66.4)
     banned Silva                              p=0.079  response Silva -> Mukiele                         hit 0  value 71.1 (without 67.2)
     banned De Cuyper                          p=0.079  response De Cuyper -> Vuskovic                    hit 0  value 70.3 (without 66.2)
     banned B.Fernandes, Hume                  p=0.022  response B.Fernandes -> Ødegaard; Hume -> Gabriel hit 0  value 71.5 (without 62.3)
  1 transfer, BB19: at risk [('Hume', 0.214), ('B.Fernandes', 0.199), ('De Cuyper', 0.192), ('Groß', 0.192), ('Silva', 0.192)]; P(nobody banned) 0.33; by number banned {'0': 0.3321, '1': 0.4097, '2': 0.202, '3': 0.0498, '4': 0.0061, '5': 0.0003}; expected week value 69.93 with the best response vs 66.71 without
     banned nobody                             p=0.332  response none                                     hit 0  value 71.1 (without 71.1)
     banned Hume                               p=0.090  response none                                     hit 0  value 67.4 (without 67.4)
     banned B.Fernandes                        p=0.083  response B.Fernandes -> Wirtz                     hit 0  value 70.3 (without 66.0)
     banned Groß                               p=0.079  response Groß -> O.Dango                          hit 0  value 70.4 (without 66.4)
     banned Silva                              p=0.079  response Silva -> Mukiele                         hit 0  value 71.1 (without 67.2)
     banned De Cuyper                          p=0.079  response De Cuyper -> Mukiele                     hit 0  value 70.1 (without 66.2)
     banned B.Fernandes, Hume                  p=0.022  response B.Fernandes -> Ødegaard; Hume -> Gabriel hit 0  value 71.5 (without 62.3)
  2 transfers, BB19: at risk [('Hume', 0.214), ('Janelt', 0.199), ('B.Fernandes', 0.199), ('De Cuyper', 0.192), ('Groß', 0.192), ('Silva', 0.192)]; P(nobody banned) 0.27; by number banned {'0': 0.266, '1': 0.3943, '2': 0.2433, '3': 0.0801, '4': 0.0148, '5': 0.0015, '6': 0.0001}; expected week value 67.99 with the best response vs 65.50 without
     banned nobody                             p=0.266  response none                                     hit 0  value 70.5 (without 70.5)
     banned Hume                               p=0.072  response none                                     hit 0  value 66.9 (without 66.9)
     banned Janelt                             p=0.066  response none                                     hit 0  value 67.2 (without 67.2)
     banned B.Fernandes                        p=0.066  response B.Fernandes -> Gibbs-White               hit 0  value 70.1 (without 65.4)
     banned Silva                              p=0.063  response Silva -> Bogle                           hit 0  value 70.6 (without 66.7)
     banned Groß                               p=0.063  response Groß -> O.Dango                          hit 0  value 69.8 (without 65.9)
     banned De Cuyper                          p=0.063  response De Cuyper -> Muharemović                 hit 0  value 69.8 (without 65.7)
  3 transfers (-4), BB19: at risk [('Hume', 0.214), ('B.Fernandes', 0.199), ('De Cuyper', 0.192), ('Groß', 0.192)]; P(nobody banned) 0.41; by number banned {'0': 0.411, '1': 0.4094, '2': 0.1527, '3': 0.0253, '4': 0.0016}; expected week value 69.09 with the best response vs 67.02 without
     banned nobody                             p=0.411  response none                                     hit 0  value 70.7 (without 70.7)
     banned Hume                               p=0.112  response none                                     hit 0  value 67.0 (without 67.0)
     banned B.Fernandes                        p=0.102  response B.Fernandes -> Gibbs-White               hit 0  value 70.2 (without 65.5)
     banned Groß                               p=0.098  response Groß -> O.Dango                          hit 0  value 70.0 (without 66.0)
     banned De Cuyper                          p=0.098  response De Cuyper -> Vuskovic                    hit 0  value 69.9 (without 65.8)
     banned B.Fernandes, Hume                  p=0.028  response B.Fernandes -> Gibbs-White; Hume -> Hill hit 1  value 66.5 (without 61.9)
     banned Groß, Hume                         p=0.027  response Groß -> O.Dango                          hit 0  value 66.3 (without 62.3)

RESPONSE-TREE SUMMARY, every strategy on the same footing (GW19 expected points of the squad after GW18 bookings, with and without the best legal response):
              strategy  at risk  P(nobody banned)  expected GW19 value with best response  without response  response gain
    BB18, no transfers        4             0.411                                   57.10             56.66           0.44
      BB18, 1 transfer        5             0.332                                   56.61             56.28           0.33
     BB18, 2 transfers        5             0.332                                   56.83             56.35           0.48
BB18, 3 transfers (-4)        6             0.264                                   56.82             56.26           0.55
            Roll, BB19        5             0.332                                   69.96             66.71           3.25
      1 transfer, BB19        5             0.332                                   69.93             66.71           3.22
     2 transfers, BB19        6             0.266                                   67.99             65.50           2.50
3 transfers (-4), BB19        4             0.411                                   69.09             67.02           2.07
  BB18, no transfers: GW18 moves none
  BB18, 1 transfer: GW18 moves Wirtz -> Gibbs-White
  BB18, 2 transfers: GW18 moves Muharemović -> Gabriel, Wirtz -> Rudoni
  BB18, 3 transfers (-4): GW18 moves O'Nien -> Egan, Muharemović -> Gabriel, Wirtz -> Rudoni
  Roll, BB19: GW18 moves none
  1 transfer, BB19: GW18 moves Wirtz -> Gibbs-White
  2 transfers, BB19: GW18 moves Muharemović -> Gabriel, Wirtz -> Janelt
  3 transfers (-4), BB19: GW18 moves Kinsky -> Gabriel, Silva -> Tzolakis, Wirtz -> Ahoka
  simulated BB18, no transfers: 504 distinct availability worlds, response memo 504 [9s]
  simulated BB18, 1 transfer: 627 distinct availability worlds, response memo 1131 [14s]
  simulated BB18, 2 transfers: 618 distinct availability worlds, response memo 1749 [15s]
  simulated BB18, 3 transfers (-4): 775 distinct availability worlds, response memo 2524 [17s]
  simulated Roll, BB19: 627 distinct availability worlds, response memo 3151 [21s]
  simulated 1 transfer, BB19: 627 distinct availability worlds, response memo 3778 [24s]
  simulated 2 transfers, BB19: 771 distinct availability worlds, response memo 4549 [25s]
  simulated 3 transfers (-4), BB19: 516 distinct availability worlds, response memo 5065 [26s]

PAIRED MONTE CARLO (n=20000, common random player outcomes; bookings -> bans -> best response with the free transfers left; GW18 + GW19 points, hits charged)
              strategy  mean 2-week total    sd   P10   P50   P90  expected regret  P(best)  P(nobody out in GW19)  mean response gain  P(hit to respond)
      BB18, 1 transfer             125.95 18.03 102.8 126.0 149.0             7.03    0.201                  0.226                0.56              0.000
    BB18, no transfers             125.81 17.99 102.5 125.8 148.9             7.16    0.168                  0.279                0.64              0.005
     BB18, 2 transfers             125.77 17.98 102.7 125.7 148.8             7.20    0.171                  0.226                0.61              0.004
      1 transfer, BB19             125.21 18.31 101.6 125.4 148.7             7.77    0.135                  0.226                3.58              0.068
            Roll, BB19             124.86 18.26 101.3 125.0 148.4             8.11    0.127                  0.226                3.61              0.068
     2 transfers, BB19             123.25 18.30  99.8 123.3 146.8             9.73    0.101                  0.183                2.55              0.275
BB18, 3 transfers (-4)             122.12 18.03  99.0 122.1 145.3            10.85    0.047                  0.180                0.71              0.007
3 transfers (-4), BB19             120.14 18.21  96.6 120.1 143.4            12.84    0.052                  0.278                2.14              0.212

PAIRED DIFFERENCES vs 'Roll, BB19' (standard error from the simulation only; it does NOT include forecast error, which the model's own variances already put in the spread)
  BB18, no transfers          +0.95  (se 0.06; P(better than roll) 0.54; sd of difference 8.7)
  BB18, 1 transfer            +1.08  (se 0.06; P(better than roll) 0.55; sd of difference 8.6)
  BB18, 2 transfers           +0.91  (se 0.07; P(better than roll) 0.53; sd of difference 10.5)
  BB18, 3 transfers (-4)      -2.74  (se 0.07; P(better than roll) 0.40; sd of difference 10.6)
  Roll, BB19                  +0.00  (se 0.00; P(better than roll) 0.00; sd of difference 0.0)
  1 transfer, BB19            +0.35  (se 0.03; P(better than roll) 0.52; sd of difference 4.5)
  2 transfers, BB19           -1.62  (se 0.06; P(better than roll) 0.42; sd of difference 8.7)
  3 transfers (-4), BB19      -4.72  (se 0.06; P(better than roll) 0.30; sd of difference 9.1)

THE CASE FOR WAITING: forecast advantage of BB19 over BB18 (same number of transfers), shrunk by the historically measured fraction, against the extra risk it carries
        pair  forecast advantage of waiting (GW18-22)  paired MC advantage of waiting (2 weeks, incl. bookings/injuries/response)  P(BB19 beats BB18) P(nobody out) BB18/BB19  advantage x 0.0  advantage x 0.2  advantage x 0.37  advantage x 0.6  advantage x 1.0
no transfers                                    -0.36                                                                       -0.95               0.456               0.28/0.23             -0.0            -0.07             -0.13            -0.22            -0.36
  1 transfer                                     1.20                                                                       -0.74               0.459               0.23/0.23              0.0             0.24              0.44             0.72             1.20
 2 transfers                                     0.76                                                                       -2.53               0.366               0.23/0.18              0.0             0.15              0.28             0.46             0.76
Evidence status: the historical slope of realised on forecast Bench Boost gaps between weeks is 0.37 (95% interval -0.21 to 1.07, three seasons): 0.37 is the VALIDATED point estimate, 0 and 1 are the bounds the data cannot rule out; 0.2 and 0.6 are experimental sensitivities. The paired Monte Carlo above already contains the BANK/BAN/INJURY side of waiting but is built on the SAME forecasts, so it does not discount the forecast gap itself: apply the shrink to its advantage.
WAITING, three ways to measure the forecast advantage that the validated shrinkage applies to (the 0.37 slope was measured on the weekly net Bench Boost value, basis A; B and C are the plan-level gaps):
        pair                   basis  forecast advantage of waiting  risk side of waiting           break-even s  worth at s=0  worth at s=0.37 (validated)  worth at s=1 (bound)
no transfers A net Bench Boost value                           1.01                 -1.56                   1.54         -1.56                        -1.18                 -0.55
no transfers  B two-week plan points                           0.61                 -1.56                   2.55         -1.56                        -1.33                 -0.95
no transfers C five-week plan points                          -0.36                 -1.56 never (advantage <= 0)         -1.56                        -1.69                 -1.92
  1 transfer A net Bench Boost value                           0.71                 -1.95                   2.74         -1.95                        -1.68                 -1.24
  1 transfer  B two-week plan points                           1.21                 -1.95                   1.61         -1.95                        -1.50                 -0.74
  1 transfer C five-week plan points                           1.20                 -1.95                   1.62         -1.95                        -1.50                 -0.75
 2 transfers A net Bench Boost value                           0.49                 -3.29                   6.71         -3.29                        -3.11                 -2.80
 2 transfers  B two-week plan points                           0.76                 -3.29                   4.33         -3.29                        -3.01                 -2.53
 2 transfers C five-week plan points                           0.76                 -3.29                   4.33         -3.29                        -3.01                 -2.53
VERDICT (mechanical): waiting is worth a positive amount at s=1 on 0 of 9 pair/basis combinations; at the validated s=0.37 on 0 of 9. Simulation noise on each figure is about 0.15-0.5 points at n=3,000.
```

## Limitations detected by the pack

- ON BATTERY: the engine uses 3 workers and the run may be slower; connect power.