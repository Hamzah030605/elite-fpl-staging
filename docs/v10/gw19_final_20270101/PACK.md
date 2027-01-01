# GW19 Bench Boost refresh: FINAL (2027-01-01 11:06 UTC)

Mechanical, corrected-analysis and challenger material only. Nothing was submitted to FPL.

- Engine run 20270101T110621Z-48556 for GW19: status **verified**, legal True, data fetched 2027-01-01T11:06 UTC, confidence medium
- Mechanical: **Bench Boost, roll the transfer** (Bench Boost GW19); bank £0.1m; free transfers 3 (derived: confirm on the transfers page); chips ['bb']; deadline 2027-01-01T18:30:00+00:00
- Flags on squad: none
- Engine run now: {'exit': 0, 'tail': '1\n },\n "team": {\n  "xi": [\n   "Trafford",\n   "De Cuyper",\n   "Muharemovi\\u0107",\n   "Silva",\n   "B.Fernandes",\n   "Wirtz",\n   "Gro\\u00df",\n   "Barnes",\n   "Haaland",\n   "Calvert-Lewin",\n   "N.Jackson"\n  ],\n  "bench": [\n   "Kinsky",\n   "Gomez",\n   "Hume",\n   "O\'Nien"\n  ],\n  "captain": "Haaland"\n }\n}\n'}
- Notes: ['ON BATTERY: -InternalBattery-0 (id=20381795)\t20%; discharging; (no estimate) present: true']

## DECISION LINE

Highest forecast value through GW22 among the zero-hit strategies: **F|free|k0** (xP GW19 70.84, GW19-22 239.25); transfers: in - / out -; bank £0.1m; free transfers at GW20 4; captain Haaland, vice B.Fernandes.

## Best plan per player strategy (N neither, P Palmer only, J Pedro only, B both, F free optimum; k transfers; hits separately)

```
                    id  hits  xP_GW19  cum_GW22  cum_GW24  cum_GW27  net_BB_contribution  bank_after  FT_GW20     captain        vice                             in                                 out
             F|free|k0     0    70.84    239.25    353.34    523.03                 9.04         0.1        4     Haaland B.Fernandes                              -                                   -
          N|neither|k0     0    70.84    239.25    353.34    523.03                 9.04         0.1        4     Haaland B.Fernandes                              -                                   -
   P|sell Fernandes|k1     0    69.75    237.73    351.82    521.51                 8.82         2.3        3     Haaland       Wirtz                   Palmer £9.5m                  B.Fernandes £11.7m
             P|free|k1     0    69.75    237.73    351.82    521.51                 8.82         2.3        3     Haaland       Wirtz                   Palmer £9.5m                  B.Fernandes £11.7m
             J|free|k2     0    69.00    236.38    350.02    519.04                 7.77         0.2        2     Haaland B.Fernandes Justin £4.6m, João Pedro £7.8m  Muharemović £5.5m, N.Jackson £7.0m
      J|for Jackson|k2     0    69.00    236.38    350.02    519.04                 7.77         0.2        2     Haaland B.Fernandes Justin £4.6m, João Pedro £7.8m  Muharemović £5.5m, N.Jackson £7.0m
             B|free|k2     0    68.14    236.13    350.22    519.90                 7.82         1.5        2     Haaland       Wirtz Palmer £9.5m, João Pedro £7.8m B.Fernandes £11.7m, N.Jackson £7.0m
   B|sell Fernandes|k2     0    68.14    236.13    350.22    519.90                 7.82         1.5        2     Haaland       Wirtz Palmer £9.5m, João Pedro £7.8m B.Fernandes £11.7m, N.Jackson £7.0m
J|for Calvert-Lewin|k2     0    68.04    236.01    350.09    519.78                 7.70         0.0        2     Haaland B.Fernandes   Egan £3.9m, João Pedro £7.8m    Silva £5.3m, Calvert-Lewin £6.3m
   P|keep Fernandes|k2     0    69.36    235.85    348.74    517.07                 8.79         0.0        2     Haaland B.Fernandes       Egan £3.9m, Palmer £9.5m      Muharemović £5.5m, Wirtz £7.8m
   B|keep Fernandes|k2     0    66.64    234.62    348.71    518.40                 7.85         3.5        2 B.Fernandes       Wirtz Palmer £9.5m, João Pedro £7.8m         Gomez £5.0m, Haaland £15.7m
```

## All strategies

```
                    id  hits  xP_GW19  cum_GW22  cum_GW24  cum_GW27  net_BB_contribution  bank_after  FT_GW20  P_all15_appear                                                               in                                                                  out
             F|free|k0     0    70.84    239.25    353.34    523.03                 9.04         0.1        4           0.158                                                                -                                                                    -
          N|neither|k0     0    70.84    239.25    353.34    523.03                 9.04         0.1        4           0.158                                                                -                                                                    -
             F|free|k1     0    70.75    238.74    352.83    522.51                 8.97         0.1        3           0.153                                                       Egan £3.9m                                                         O'Nien £3.9m
          N|neither|k1     0    70.75    238.74    352.83    522.51                 8.97         0.1        3           0.153                                                       Egan £3.9m                                                         O'Nien £3.9m
             F|free|k2     0    70.72    238.69    352.78    522.46                 9.08         0.0        2           0.149                                       Tzolakis £4.8m, Egan £3.9m                                             Kinsky £4.5m, Hume £4.1m
          N|neither|k2     0    70.72    238.69    352.78    522.46                 9.08         0.0        2           0.149                                       Tzolakis £4.8m, Egan £3.9m                                             Kinsky £4.5m, Hume £4.1m
          N|neither|k3     0    70.39    238.31    352.45    521.09                 9.18         0.2        1           0.151                      Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m                        Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m
             F|free|k3     0    70.86    238.24    351.88    520.90                 9.04         0.7        1           0.141                         Tzolakis £4.8m, Egan £3.9m, Justin £4.6m                        Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m
             P|free|k1     0    69.75    237.73    351.82    521.51                 8.82         2.3        3           0.145                                                     Palmer £9.5m                                                   B.Fernandes £11.7m
   P|sell Fernandes|k1     0    69.75    237.73    351.82    521.51                 8.82         2.3        3           0.145                                                     Palmer £9.5m                                                   B.Fernandes £11.7m
             P|free|k2     0    69.66    237.64    351.73    521.42                 8.76         2.3        2           0.141                                         Egan £3.9m, Palmer £9.5m                                     O'Nien £3.9m, B.Fernandes £11.7m
   P|sell Fernandes|k2     0    69.66    237.64    351.73    521.42                 8.76         2.3        2           0.141                                         Egan £3.9m, Palmer £9.5m                                     O'Nien £3.9m, B.Fernandes £11.7m
   P|sell Fernandes|k3     0    69.54    237.52    351.61    521.30                 8.65         2.3        1           0.141                         Petrović £4.5m, Egan £3.9m, Palmer £9.5m                       Kinsky £4.5m, O'Nien £3.9m, B.Fernandes £11.7m
             P|free|k3     0    69.54    237.52    351.61    521.30                 8.65         2.3        1           0.141                         Petrović £4.5m, Egan £3.9m, Palmer £9.5m                       Kinsky £4.5m, O'Nien £3.9m, B.Fernandes £11.7m
             J|free|k2     0    69.00    236.38    350.02    519.04                 7.77         0.2        2           0.114                                   Justin £4.6m, João Pedro £7.8m                                   Muharemović £5.5m, N.Jackson £7.0m
      J|for Jackson|k2     0    69.00    236.38    350.02    519.04                 7.77         0.2        2           0.114                                   Justin £4.6m, João Pedro £7.8m                                   Muharemović £5.5m, N.Jackson £7.0m
             J|free|k3     0    68.91    236.29    349.93    518.95                 7.70         0.2        1           0.111                       Egan £3.9m, Justin £4.6m, João Pedro £7.8m                     O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
      J|for Jackson|k3     0    68.91    236.29    349.93    518.95                 7.70         0.2        1           0.111                       Egan £3.9m, Justin £4.6m, João Pedro £7.8m                     O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
   B|sell Fernandes|k2     0    68.14    236.13    350.22    519.90                 7.82         1.5        2           0.114                                   Palmer £9.5m, João Pedro £7.8m                                  B.Fernandes £11.7m, N.Jackson £7.0m
             B|free|k2     0    68.14    236.13    350.22    519.90                 7.82         1.5        2           0.114                                   Palmer £9.5m, João Pedro £7.8m                                  B.Fernandes £11.7m, N.Jackson £7.0m
J|for Calvert-Lewin|k2     0    68.04    236.01    350.09    519.78                 7.70         0.0        2           0.111                                     Egan £3.9m, João Pedro £7.8m                                     Silva £5.3m, Calvert-Lewin £6.3m
   P|keep Fernandes|k2     0    69.36    235.85    348.74    517.07                 8.79         0.0        2           0.149                                         Egan £3.9m, Palmer £9.5m                                       Muharemović £5.5m, Wirtz £7.8m
   P|keep Fernandes|k3     0    69.23    235.73    348.62    516.95                 8.68         0.0        1           0.149                         Petrović £4.5m, Egan £3.9m, Palmer £9.5m                         Kinsky £4.5m, Muharemović £5.5m, Wirtz £7.8m
   B|sell Fernandes|k3     0    67.91    234.95    348.59    517.61                 7.59         2.4        1           0.105                     Justin £4.6m, Palmer £9.5m, João Pedro £7.8m               Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
             B|free|k3     0    67.91    234.95    348.59    517.61                 7.59         2.4        1           0.105                     Justin £4.6m, Palmer £9.5m, João Pedro £7.8m               Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
   B|keep Fernandes|k2     0    66.64    234.62    348.71    518.40                 7.85         3.5        2           0.114                                   Palmer £9.5m, João Pedro £7.8m                                          Gomez £5.0m, Haaland £15.7m
J|for Calvert-Lewin|k3     0    68.15    234.47    347.72    516.00                 7.79         0.4        1           0.113                 Justin £4.6m, Szoboszlai £6.9m, João Pedro £7.8m                  Muharemović £5.5m, Wirtz £7.8m, Calvert-Lewin £6.3m
             J|free|k1     0    66.44    234.42    348.51    518.20                 7.83         8.0        3           0.114                                                 João Pedro £7.8m                                                       Haaland £15.7m
             F|free|k4     1    66.20    234.19    348.33    517.35                 8.52         0.0        1           0.139        Petrović £4.5m, Egan £3.9m, Van Hecke £5.1m, Justin £4.6m            Kinsky £4.5m, O'Nien £3.9m, Hume £4.1m, Muharemović £5.5m
          N|neither|k4     1    66.20    234.19    348.33    517.35                 8.52         0.0        1           0.139        Petrović £4.5m, Egan £3.9m, Van Hecke £5.1m, Justin £4.6m            Kinsky £4.5m, O'Nien £3.9m, Hume £4.1m, Muharemović £5.5m
   B|keep Fernandes|k3     0    67.13    233.70    347.91    517.67                 8.23         3.0        1           0.114                 Verbruggen £5.0m, Palmer £9.5m, João Pedro £7.8m                            Kinsky £4.5m, Gomez £5.0m, Haaland £15.7m
             P|free|k4     1    65.30    233.22    347.36    516.00                 8.95         2.4        1           0.139        Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m, Palmer £9.5m    Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m
   P|sell Fernandes|k4     1    65.30    233.22    347.36    516.00                 8.95         2.4        1           0.139        Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m, Palmer £9.5m    Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m
             J|free|k4     1    64.79    232.17    345.81    514.83                 7.59         0.2        1           0.111       Petrović £4.5m, Egan £3.9m, Justin £4.6m, João Pedro £7.8m       Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
      J|for Jackson|k4     1    64.79    232.17    345.81    514.83                 7.59         0.2        1           0.111       Petrović £4.5m, Egan £3.9m, Justin £4.6m, João Pedro £7.8m       Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
   P|keep Fernandes|k4     1    65.16    231.47    344.43    511.79                 8.66         0.0        1           0.141           Petrović £4.5m, Egan £3.9m, Justin £4.6m, Palmer £9.5m         Trafford £5.2m, O'Nien £3.9m, Muharemović £5.5m, Wirtz £7.8m
             B|free|k4     1    63.82    230.86    344.50    513.52                 7.53         2.4        1           0.102         Egan £3.9m, Justin £4.6m, Palmer £9.5m, João Pedro £7.8m O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
J|for Calvert-Lewin|k4     1    64.49    230.81    344.07    512.34                 8.10         0.1        1           0.113 Tzolakis £4.8m, Justin £4.6m, Szoboszlai £6.9m, João Pedro £7.8m    Kinsky £4.5m, Muharemović £5.5m, Wirtz £7.8m, Calvert-Lewin £6.3m
   B|sell Fernandes|k4     1    60.42    215.64    324.37    492.70                 5.00         2.6        1           0.000  Dubravka £3.8m, Van Hecke £5.1m, Palmer £9.5m, João Pedro £7.8m Kinsky £4.5m, Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
```

## GW19-only objective (the right target if the Wildcard is played at GW20)

```
             id  xP_GW19_only                   in    optimal
   H1:F|free|k3         71.85        [572, 4, 368] within_gap
H1:N|neither|k3         71.85        [572, 4, 368] within_gap
   H1:F|free|k2         71.51             [4, 368] within_gap
H1:N|neither|k2         71.51             [4, 368] within_gap
   H1:F|free|k0         70.84                   []    optimal
H1:N|neither|k0         70.84                   []    optimal
   H1:P|free|k3         70.84      [572, 154, 106]    optimal
H1:N|neither|k1         70.83                [480]    optimal
   H1:F|free|k1         70.79                [533] within_gap
   H1:P|free|k2         70.50           [154, 106]    optimal
   H1:P|free|k1         69.75                [154]    optimal
   H1:J|free|k3         69.63        [4, 480, 165] within_gap
   H1:J|free|k2         69.00           [332, 165]    optimal
   H1:B|free|k3         68.73      [533, 154, 165]    optimal
   H1:B|free|k2         68.14           [154, 165]    optimal
H1:N|neither|k4         68.02   [332, 4, 368, 106] within_gap
   H1:F|free|k4         67.93 [572, 533, 480, 106] within_gap
   H1:P|free|k4         67.20  [572, 87, 154, 106] within_gap
   H1:J|free|k1         66.44                [165]    optimal
   H1:J|free|k4         65.79   [1, 533, 480, 165] within_gap
   H1:B|free|k4         64.85  [572, 87, 154, 165] within_gap
```

## Corrected paired simulation (autosubs and vice cover, calibrated bookings, affordability-first response)

```
                    id  mean_2wk  mean_5wk  sd_2wk  diff_vs_ref_2wk    se  diff_vs_ref_5wk  P_better_than_ref_2wk  sd_diff_2wk
             F|free|k0    131.36    317.41   17.03            0.000 0.000            0.000                    NaN         0.00
          N|neither|k0    131.36    317.41   17.03            0.000 0.000            0.000                  0.000         0.00
             P|free|k1    129.72    315.77   17.06           -1.642 0.047           -1.642                  0.398         6.64
   P|sell Fernandes|k1    129.72    315.77   17.06           -1.642 0.047           -1.642                  0.398         6.64
             J|free|k2    128.79    314.64   17.02           -2.576 0.056           -2.772                  0.373         7.87
      J|for Jackson|k2    128.79    314.64   17.02           -2.576 0.056           -2.772                  0.373         7.87
   B|sell Fernandes|k2    126.68    312.73   17.15           -4.683 0.059           -4.683                  0.291         8.33
             B|free|k2    126.68    312.73   17.15           -4.683 0.059           -4.683                  0.291         8.33
J|for Calvert-Lewin|k2    126.57    312.53   17.02           -4.790 0.057           -4.875                  0.279         8.04
   P|keep Fernandes|k2    128.59    313.05   17.12           -2.775 0.059           -4.361                  0.374         8.39
   B|keep Fernandes|k2    123.50    307.01   17.28           -7.863 0.074          -10.396                  0.231        10.50
             F|free|k1    130.84    317.08   17.06           -0.522 0.041           -0.331                  0.466         5.82
          N|neither|k1    130.84    317.08   17.06           -0.522 0.041           -0.331                  0.466         5.82
             F|free|k2    130.73    316.72   17.06           -0.630 0.048           -0.684                  0.467         6.81
          N|neither|k2    130.73    316.72   17.06           -0.630 0.048           -0.684                  0.467         6.81
```

## The fifteen: availability, suspensions, minutes, prices, fixtures

```
       player club    GW fixture (UTC) status  chance  news  price  sell  xMins  P(start) model  P(start) M1 (shadow)  P(appears)   xP  yellows  suspended now  one booking from a ban
     Trafford  LEE EVE (H) 01-01T20:00      a     NaN   NaN    5.3   5.2   84.0            0.95                  0.92       0.904 3.74        0          False                   False
        Silva  BOU AVL (H) 01-02T17:30      a     NaN   NaN    5.3   5.3   84.0            0.95                  0.91       0.908 3.92        4          False                    True
    De Cuyper  BHA MUN (H) 01-02T12:30      a     NaN   NaN    5.9   5.6   76.9            0.95                  0.94       0.836 4.56        4          False                    True
  Muharemović  LEE EVE (H) 01-01T20:00      a     NaN   NaN    5.6   5.5   84.0            0.95                  0.93       0.908 4.16        1          False                   False
        Wirtz  LIV COV (H) 01-02T15:00      a   100.0   NaN    8.1   7.8   71.9            0.83                  0.89       0.835 4.82        1          False                   False
         Groß  BHA MUN (H) 01-02T12:30      a     NaN   NaN    6.4   6.4   83.4            0.95                  0.96       0.908 4.64        4          False                    True
  B.Fernandes  MUN BHA (A) 01-02T12:30      a   100.0   NaN   11.8  11.7   83.8            0.95                  0.92       0.908 5.39        4          False                    True
       Barnes  NEW CHE (A) 01-03T14:00      a     NaN   NaN    6.8   6.4   82.2            0.95                  0.94       0.906 4.50        1          False                   False
    N.Jackson  AVL BOU (A) 01-02T17:30      a     NaN   NaN    7.0   7.0   76.1            0.95                  0.87       0.836 4.14        2          False                   False
Calvert-Lewin  LEE EVE (H) 01-01T20:00      a   100.0   NaN    6.6   6.3   80.7            0.95                  0.93       0.881 4.60        3          False                   False
      Haaland  MCI TOT (H) 01-03T16:30      a   100.0   NaN   15.9  15.7   83.7            0.95                  0.95       0.908 6.16        0          False                   False
       Kinsky  TOT MCI (A) 01-03T16:30      a     NaN   NaN    4.5   4.5   84.0            0.95                  0.93       0.904 3.02        0          False                   False
        Gomez  BHA MUN (H) 01-02T12:30      a     NaN   NaN    5.1   5.0   77.4            0.95                  0.85       0.836 4.10        2          False                   False
         Hume  SUN HUL (H) 01-02T15:00      a     NaN   NaN    4.2   4.1   83.2            0.95                  0.90       0.908 3.65        4          False                    True
       O'Nien  SUN HUL (H) 01-02T15:00      a     NaN   NaN    3.9   3.9   80.6            0.92                  0.85       0.880 3.28        4          False                    True
```

## If a player is ruled out before the deadline (best response with the free transfers left)

```
     plan   unavailable  pts_lost_no_response                                    response  recovered
F|free|k0        Kinsky                  3.02         Kinsky -> Petrović (£4.5m, xP 2.90)       2.90
F|free|k0      Trafford                  3.74       Trafford -> Tzolakis (£4.8m, xP 3.36)       3.36
F|free|k0        O'Nien                  3.28             O'Nien -> Egan (£3.9m, xP 3.19)       3.19
F|free|k0          Hume                  3.65               Hume -> Egan (£3.9m, xP 3.19)       3.19
F|free|k0         Silva                  3.92           Silva -> Mukiele (£5.3m, xP 3.87)       3.87
F|free|k0   Muharemović                  4.16       Muharemović -> Bogle (£5.0m, xP 3.95)       3.95
F|free|k0     De Cuyper                  4.56      De Cuyper -> Vuskovic (£5.7m, xP 3.99)       3.99
F|free|k0         Gomez                  4.10            Gomez -> Janelt (£5.0m, xP 3.36)       3.36
F|free|k0        Barnes                  4.50          Barnes -> Anthony (£5.9m, xP 3.71)       3.71
F|free|k0          Groß                  4.64            Groß -> Anthony (£5.9m, xP 3.71)       3.71
F|free|k0         Wirtz                  4.82       Wirtz -> Gibbs-White (£7.9m, xP 4.80)       4.80
F|free|k0   B.Fernandes                  5.39 B.Fernandes -> Gibbs-White (£7.9m, xP 4.80)       4.80
F|free|k0     N.Jackson                  4.14         N.Jackson -> Delap (£5.3m, xP 3.61)       3.61
F|free|k0 Calvert-Lewin                  4.60     Calvert-Lewin -> Delap (£5.3m, xP 3.61)       3.61
F|free|k0       Haaland                  6.93          Haaland -> Thiago (£8.0m, xP 4.88)       4.88
```

## Changes since the previous refresh

- previous top strategy F|free|k0 -> now F|free|k0
- squad flag/news changes: none

## Challenge analyses (reinvestment, retaining Fernandes+Haaland+Palmer, break-even forecast scales, other forecast engines, Wildcard timing, free-transfer value, tight-gap re-solves)

```

===== reinvest =====
            id                                  variant   pure  GW19  bank  FT@next  hits   gap        opt                                                                           GW19 transfers (in <- out)
       R5|N|k0                                  neither 296.43 70.84   0.1      4.0     0  0.04 within_gap                                                                                             -  <-  -
R5|P sell F|k1 Palmer for Fernandes + free reinvestment 294.91 69.75   2.3      3.0     0  0.00    optimal                                                                 Palmer £9.5m  <-  B.Fernandes £11.7m
  R5|P free|k1                       Palmer, anyone out 294.91 69.75   2.3      3.0     0  0.00    optimal                                                                 Palmer £9.5m  <-  B.Fernandes £11.7m
  R5|J free|k1                        Pedro, anyone out 291.60 66.44   8.0      3.0     0  0.60 within_gap                                                                 João Pedro £7.8m  <-  Haaland £15.7m
       R5|N|k1                                  neither 295.91 70.75   0.1      3.0     0  0.34 within_gap                                                                         Egan £3.9m  <-  O'Nien £3.9m
R5|P sell F|k2 Palmer for Fernandes + free reinvestment 294.82 69.66   2.3      2.0     0  0.11 within_gap                                       Egan £3.9m, Palmer £9.5m  <-  O'Nien £3.9m, B.Fernandes £11.7m
  R5|P free|k2                       Palmer, anyone out 294.82 69.66   2.3      2.0     0  0.09 within_gap                                       Egan £3.9m, Palmer £9.5m  <-  O'Nien £3.9m, B.Fernandes £11.7m
  R5|J free|k2                        Pedro, anyone out 293.34 69.00   0.2      2.0     0  0.59 within_gap                               Justin £4.6m, João Pedro £7.8m  <-  Muharemović £5.5m, N.Jackson £7.0m
  R5|B free|k2                         both, anyone out 293.30 68.14   1.5      2.0     0  0.08 within_gap                              Palmer £9.5m, João Pedro £7.8m  <-  B.Fernandes £11.7m, N.Jackson £7.0m
       R5|N|k2                                  neither 295.86 70.72   0.0      2.0     0  0.22 within_gap                                             Tzolakis £4.8m, Egan £3.9m  <-  Kinsky £4.5m, Hume £4.1m
R5|P sell F|k3 Palmer for Fernandes + free reinvestment 294.70 69.54   2.3      1.0     0  0.18 within_gap         Petrović £4.5m, Egan £3.9m, Palmer £9.5m  <-  Kinsky £4.5m, O'Nien £3.9m, B.Fernandes £11.7m
  R5|P free|k3                       Palmer, anyone out 294.70 69.54   2.3      1.0     0  0.33 within_gap         Petrović £4.5m, Egan £3.9m, Palmer £9.5m  <-  Kinsky £4.5m, O'Nien £3.9m, B.Fernandes £11.7m
  R5|J free|k3                        Pedro, anyone out 293.25 68.91   0.2      1.0     0  0.59 within_gap     Egan £3.9m, Justin £4.6m, João Pedro £7.8m  <-  O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
  R5|B free|k3                         both, anyone out 291.90 67.91   2.4      1.0     0  0.60 within_gap Justin £4.6m, Palmer £9.5m, João Pedro £7.8m  <-  Muharemović £5.5m, B.Fernandes £11.7m, N.Jackso...
       R5|N|k3                                  neither 295.41 70.39   0.2      1.0     0  0.27 within_gap       Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m  <-  Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m
       R1|N|k0                                  neither  70.84 70.84   0.1      NaN     0  0.00    optimal                                                                                             -  <-  -
R1|P sell F|k1 Palmer for Fernandes + free reinvestment  69.75 69.75   2.3      NaN     0  0.00    optimal                                                                 Palmer £9.5m  <-  B.Fernandes £11.7m
  R1|P free|k1                       Palmer, anyone out  69.75 69.75   2.3      NaN     0  0.00    optimal                                                                 Palmer £9.5m  <-  B.Fernandes £11.7m
  R1|J free|k1                        Pedro, anyone out  66.44 66.44   8.0      NaN     0  0.00    optimal                                                                 João Pedro £7.8m  <-  Haaland £15.7m
       R1|N|k1                                  neither  70.83 70.83   0.0      NaN     0  0.00    optimal                                                                   Gibbs-White £7.9m  <-  Wirtz £7.8m
R1|P sell F|k2 Palmer for Fernandes + free reinvestment  70.50 70.50   1.3      NaN     0  0.00    optimal                                  Palmer £9.5m, Thiago £8.0m  <-  B.Fernandes £11.7m, N.Jackson £7.0m
  R1|P free|k2                       Palmer, anyone out  70.50 70.50   1.3      NaN     0  0.00    optimal                                  Palmer £9.5m, Thiago £8.0m  <-  B.Fernandes £11.7m, N.Jackson £7.0m
  R1|J free|k2                        Pedro, anyone out  69.00 69.00   0.2      NaN     0  0.00    optimal                               Justin £4.6m, João Pedro £7.8m  <-  Muharemović £5.5m, N.Jackson £7.0m
  R1|B free|k2                         both, anyone out  68.14 68.14   1.5      NaN     0  0.00    optimal                              Palmer £9.5m, João Pedro £7.8m  <-  B.Fernandes £11.7m, N.Jackson £7.0m
       R1|N|k2                                  neither  71.51 71.51   0.4      NaN     0  0.06 within_gap                                Gabriel £8.4m, Szoboszlai £6.9m  <-  O'Nien £3.9m, B.Fernandes £11.7m
R1|P sell F|k3 Palmer for Fernandes + free reinvestment  70.84 70.84   1.0      NaN     0 -0.00    optimal    Tzolakis £4.8m, Palmer £9.5m, Thiago £8.0m  <-  Kinsky £4.5m, B.Fernandes £11.7m, N.Jackson £7.0m
  R1|P free|k3                       Palmer, anyone out  70.84 70.84   1.0      NaN     0  0.00    optimal    Tzolakis £4.8m, Palmer £9.5m, Thiago £8.0m  <-  Kinsky £4.5m, B.Fernandes £11.7m, N.Jackson £7.0m
  R1|J free|k3                        Pedro, anyone out  69.63 69.63   0.0      NaN     0  0.03 within_gap Gabriel £8.4m, Gibbs-White £7.9m, João Pedro £7.8m  <-  Silva £5.3m, B.Fernandes £11.7m, N.Jackso...
  R1|B free|k3                         both, anyone out  68.73 68.73   0.1      NaN     0  0.00    optimal Mukiele £5.3m, Palmer £9.5m, João Pedro £7.8m  <-  O'Nien £3.9m, B.Fernandes £11.7m, N.Jackson £7.0m
       R1|N|k3                                  neither  71.85 71.85   0.1      NaN     0  0.07 within_gap  Tzolakis £4.8m, Gabriel £8.4m, Szoboszlai £6.9m  <-  Kinsky £4.5m, O'Nien £3.9m, B.Fernandes £11.7m

===== retain =====
              id                                         variant   pure  GW19  bank  FT@next  hits  gap        opt                                                                           GW19 transfers (in <- out)                                                           error
T5|P keep F+H|k2           Palmer in, Fernandes and Haaland kept 294.38 69.36   0.0      2.0   0.0 0.49 within_gap                                         Egan £3.9m, Palmer £9.5m  <-  Muharemović £5.5m, Wirtz £7.8m                                                             NaN
T5|B keep F+H|k2                                             NaN    NaN   NaN   NaN      NaN   NaN  NaN        NaN                                                                                                  NaN SolverError: T5|B keep F+H|k2: no feasible solution within 150s
T5|P keep F+H|k3           Palmer in, Fernandes and Haaland kept 292.25 69.23   0.0      1.0   0.0 0.58 within_gap           Petrović £4.5m, Egan £3.9m, Palmer £9.5m  <-  Kinsky £4.5m, Muharemović £5.5m, Wirtz £7.8m                                                             NaN
T5|B keep F+H|k3                                             NaN    NaN   NaN   NaN      NaN   NaN  NaN        NaN                                                                                                  NaN SolverError: T5|B keep F+H|k3: no feasible solution within 150s
T5|P keep F+H|k4 Palmer in, Fernandes and Haaland kept (one hit) 287.95 69.16   0.0      1.0   1.0 0.60 within_gap Petrović £4.5m, Egan £3.9m, Justin £4.6m, Palmer £9.5m  <-  Trafford £5.2m, O'Nien £3.9m, Muharem...                                                             NaN
T1|P keep F+H|k2           Palmer in, Fernandes and Haaland kept  69.79 69.79   0.1      NaN   0.0 0.00    optimal                                          Palmer £9.5m, Delap £5.3m  <-  Wirtz £7.8m, N.Jackson £7.0m                                                             NaN
T1|B keep F+H|k2                                             NaN    NaN   NaN   NaN      NaN   NaN  NaN        NaN                                                                                                  NaN SolverError: T1|B keep F+H|k2: no feasible solution within 150s
T1|P keep F+H|k3           Palmer in, Fernandes and Haaland kept  69.74 69.74   0.1      NaN   0.0 0.14 within_gap              Mukiele £5.3m, Palmer £9.5m, Delap £5.3m  <-  Silva £5.3m, Wirtz £7.8m, N.Jackson £7.0m                                                             NaN
T1|B keep F+H|k3                                             NaN    NaN   NaN   NaN      NaN   NaN  NaN        NaN                                                                                                  NaN SolverError: T1|B keep F+H|k3: no feasible solution within 150s
T1|P keep F+H|k4 Palmer in, Fernandes and Haaland kept (one hit)  65.90 69.90   0.7      NaN   1.0 0.12 within_gap Tzolakis £4.8m, Justin £4.6m, Palmer £9.5m, Delap £5.3m  <-  Kinsky £4.5m, Muharemović £5.5m, Wir...                                                             NaN

===== scale =====
Each player's xP is multiplied by s in every gameweek; the optimiser then chooses freely (any transfers, up to one hit, Bench Boost forced). 'in' = the player is bought this week.
  Palmer (GW19-23): first chosen at s = 1.5; x1.0: out (296.43); x1.1: out (296.43); x1.2: out (296.43); x1.3: out (297.59); x1.5: IN (302.34); x1.75: IN (312.45); x2.0: IN (322.94); x2.5: IN (343.91)
  Palmer (GW19 only): first chosen at s = 1.3; x1.0: out (71.85); x1.1: out (71.85); x1.2: out (71.85); x1.3: IN (72.13); x1.5: IN (73.42); x1.75: IN (75.57); x2.0: IN (77.71); x2.5: IN (82.01)
  Pedro (GW19-23): first chosen at s = 2.0; x1.0: out (296.43); x1.1: out (296.43); x1.2: out (296.43); x1.3: out (296.43); x1.5: out (296.43); x1.75: out (296.43); x2.0: IN (297.72); x2.5: IN (304.64)
  Pedro (GW19 only): first chosen at s = 2.0; x1.0: out (71.85); x1.1: out (71.85); x1.2: out (71.85); x1.3: out (71.85); x1.5: out (71.85); x1.75: out (71.85); x2.0: IN (72.16); x2.5: IN (73.54)

===== engines =====
engine    roll 5wk  free k3  Palmer for Fernandes  Pedro k3   (differences vs the roll under that engine's own forecast; ONE correlated error process, not independent corroboration)
control     296.43    -1.24                 -1.52     -3.19
struct      298.49    +3.25                 -2.17     -0.47
ridge       298.04    +0.63                 -2.76     -1.82
d4          291.56    +0.23                 -1.35     -4.06
a1          295.18    -1.47                 -1.47     -3.24
d5          290.78    +0.65                 -1.47     -3.77
ppg         305.73    -0.67                 -6.06     -5.87

===== wc =====
Bench Boost GW19 + the fresh Wildcard at GW t, horizon GW19-23, pure points; no-Wildcard roll = 296.43
  WC20|k0     296.41 (-0.02) gap 0.32  GW19 in [] out []  FT by week [3, 4, 4, 4, 5]
  WC20|k1     296.48 (+0.05) gap 0.38  GW19 in ['Mukiele'] out ['Silva']  FT by week [3, 3, 3, 4, 5]
  WC20|k2     297.20 (+0.77) gap 0.18  GW19 in ['Gabriel', 'Szoboszlai'] out ["O'Nien", 'B.Fernandes']  FT by week [3, 2, 2, 3, 4]
  WC20|k3     297.54 (+1.11) gap 0.35  GW19 in ['Tzolakis', 'Gabriel', 'Szoboszlai'] out ['Kinsky', "O'Nien", 'B.Fernandes']  FT by week [3, 1, 1, 2, 3]
  WC21|k0     296.54 (+0.10) gap 0.07  GW19 in [] out []  FT by week [3, 4, 4, 4, 5]
  WC21|k1     296.25 (-0.19) gap 0.15  GW19 in ['Gibbs-White'] out ['Wirtz']  FT by week [3, 3, 4, 4, 5]
  WC21|k2     296.41 (-0.02) gap 0.16  GW19 in ['Tzolakis', 'Van Hecke'] out ['Kinsky', 'Silva']  FT by week [3, 2, 3, 3, 4]
  WC21|k3     296.32 (-0.11) gap 0.37  GW19 in ['Tzolakis', 'Egan', 'Van Hecke'] out ['Kinsky', "O'Nien", 'Silva']  FT by week [3, 1, 2, 2, 3]
  WC22|k0     296.11 (-0.32) gap 0.03  GW19 in [] out []  FT by week [3, 4, 5, 5, 5]
  WC22|k1     296.02 (-0.41) gap 0.22  GW19 in ['Egan'] out ["O'Nien"]  FT by week [3, 3, 4, 5, 5]
  WC22|k2     295.99 (-0.45) gap 0.31  GW19 in ['Tzolakis', 'Egan'] out ['Kinsky', 'Hume']  FT by week [3, 2, 3, 4, 4]
  WC22|k3     295.66 (-0.77) gap 0.35  GW19 in ['Tzolakis', 'Egan', 'Justin'] out ['Kinsky', "O'Nien", 'Muharemović']  FT by week [3, 1, 2, 3, 3]
  WC23|k0     296.43 (+0.00) gap 0.00  GW19 in [] out []  FT by week [3, 4, 4, 4, 5]
  WC23|k1     295.91 (-0.52) gap 0.36  GW19 in ['Egan'] out ["O'Nien"]  FT by week [3, 3, 4, 5, 5]
  WC23|k2     295.86 (-0.57) gap 0.34  GW19 in ['Tzolakis', 'Egan'] out ['Kinsky', 'Hume']  FT by week [3, 2, 3, 4, 5]
  WC23|k3     294.95 (-1.48) gap 0.82  GW19 in ['Tzolakis', 'Egan', 'Justin'] out ['Kinsky', "O'Nien", 'Muharemović']  FT by week [3, 1, 2, 3, 4]

===== ft =====
Traceback (most recent call last):
  File "/Users/malikyousufadem/elite-fpl-staging-2/scripts/v11/gw19_challenge_report.py", line 75, in <module>
    special(grp, res)
    ~~~~~~~^^^^^^^^^^
  File "/Users/malikyousufadem/elite-fpl-staging-2/scripts/v11/gw19_challenge_report.py", line 58, in special
    b0 = rs[0]["pure"]
         ~~^^^
IndexError: list index out of range

```

Total pack time 12553 s.