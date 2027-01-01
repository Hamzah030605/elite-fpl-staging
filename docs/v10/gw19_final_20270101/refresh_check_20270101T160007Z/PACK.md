# GW19 Bench Boost refresh: CHECK (2027-01-01 16:00 UTC)

Mechanical, corrected-analysis and challenger material only. Nothing was submitted to FPL.

- Engine run 20270101T160007Z-53586 for GW19: status **verified**, legal True, data fetched 2027-01-01T16:00 UTC, confidence medium
- Mechanical: **Bench Boost, roll the transfer** (Bench Boost GW19); bank £0.1m; free transfers 3 (derived: confirm on the transfers page); chips ['bb']; deadline 2027-01-01T18:30:00+00:00
- Flags on squad: none
- Engine run now: {'exit': 0, 'tail': '7\n },\n "team": {\n  "xi": [\n   "Trafford",\n   "De Cuyper",\n   "Muharemovi\\u0107",\n   "Silva",\n   "B.Fernandes",\n   "Wirtz",\n   "Gro\\u00df",\n   "Barnes",\n   "Haaland",\n   "Calvert-Lewin",\n   "N.Jackson"\n  ],\n  "bench": [\n   "Kinsky",\n   "Gomez",\n   "Hume",\n   "O\'Nien"\n  ],\n  "captain": "Haaland"\n }\n}\n'}
- Notes: ['LEAN REFRESH: the challenge solve groups (reinvest, retain, scale, engines, wc, ft, tight) were skipped to finish before the deadline; their results are in the 11:00 pack']

## DECISION LINE

Highest forecast value through GW22 among the zero-hit strategies: **F|free|k0** (xP GW19 70.84, GW19-22 239.25); transfers: in - / out -; bank £0.1m; free transfers at GW20 4; captain Haaland, vice B.Fernandes.

## Best plan per player strategy (N neither, P Palmer only, J Pedro only, B both, F free optimum; k transfers; hits separately)

```
                    id  hits  xP_GW19  cum_GW22  cum_GW24  cum_GW27  net_BB_contribution  bank_after  FT_GW20     captain        vice                                               in                                                 out
             F|free|k0     0    70.84    239.25    353.34    523.03                 9.04         0.1        4     Haaland B.Fernandes                                                -                                                   -
          N|neither|k0     0    70.84    239.25    353.34    523.03                 9.04         0.1        4     Haaland B.Fernandes                                                -                                                   -
             P|free|k1     0    69.75    237.73    351.82    521.51                 8.82         2.3        3     Haaland       Wirtz                                     Palmer £9.5m                                  B.Fernandes £11.7m
   P|sell Fernandes|k1     0    69.75    237.73    351.82    521.51                 8.82         2.3        3     Haaland       Wirtz                                     Palmer £9.5m                                  B.Fernandes £11.7m
   P|keep Fernandes|k2     0    69.36    237.28    351.42    520.05                 8.79         0.0        2     Haaland B.Fernandes                         Egan £3.9m, Palmer £9.5m                      Muharemović £5.5m, Wirtz £7.8m
             J|free|k2     0    69.00    236.38    350.02    519.04                 7.77         0.2        2     Haaland B.Fernandes                   Justin £4.6m, João Pedro £7.8m                  Muharemović £5.5m, N.Jackson £7.0m
      J|for Jackson|k2     0    69.00    236.38    350.02    519.04                 7.77         0.2        2     Haaland B.Fernandes                   Justin £4.6m, João Pedro £7.8m                  Muharemović £5.5m, N.Jackson £7.0m
   B|sell Fernandes|k2     0    68.14    236.13    350.22    519.90                 7.82         1.5        2     Haaland       Wirtz                   Palmer £9.5m, João Pedro £7.8m                 B.Fernandes £11.7m, N.Jackson £7.0m
             B|free|k2     0    68.14    236.13    350.22    519.90                 7.82         1.5        2     Haaland       Wirtz                   Palmer £9.5m, João Pedro £7.8m                 B.Fernandes £11.7m, N.Jackson £7.0m
   B|keep Fernandes|k2     0    66.64    234.62    348.71    518.40                 7.85         3.5        2 B.Fernandes       Wirtz                   Palmer £9.5m, João Pedro £7.8m                         Gomez £5.0m, Haaland £15.7m
J|for Calvert-Lewin|k3     0    68.15    234.47    347.72    516.00                 7.79         0.4        1     Haaland B.Fernandes Justin £4.6m, Szoboszlai £6.9m, João Pedro £7.8m Muharemović £5.5m, Wirtz £7.8m, Calvert-Lewin £6.3m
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
             F|free|k3     0    70.39    238.31    352.45    521.09                 9.18         0.2        1           0.151                      Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m                        Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m
          N|neither|k3     0    70.39    238.31    352.45    521.09                 9.18         0.2        1           0.151                      Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m                        Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m
   P|sell Fernandes|k1     0    69.75    237.73    351.82    521.51                 8.82         2.3        3           0.145                                                     Palmer £9.5m                                                   B.Fernandes £11.7m
             P|free|k1     0    69.75    237.73    351.82    521.51                 8.82         2.3        3           0.145                                                     Palmer £9.5m                                                   B.Fernandes £11.7m
             P|free|k2     0    69.66    237.64    351.73    521.42                 8.76         2.3        2           0.141                                         Egan £3.9m, Palmer £9.5m                                     O'Nien £3.9m, B.Fernandes £11.7m
   P|sell Fernandes|k2     0    69.66    237.64    351.73    521.42                 8.76         2.3        2           0.141                                         Egan £3.9m, Palmer £9.5m                                     O'Nien £3.9m, B.Fernandes £11.7m
   P|sell Fernandes|k3     0    69.54    237.52    351.61    521.30                 8.65         2.3        1           0.141                         Petrović £4.5m, Egan £3.9m, Palmer £9.5m                       Kinsky £4.5m, O'Nien £3.9m, B.Fernandes £11.7m
             P|free|k3     0    69.54    237.52    351.61    521.30                 8.65         2.3        1           0.141                         Petrović £4.5m, Egan £3.9m, Palmer £9.5m                       Kinsky £4.5m, O'Nien £3.9m, B.Fernandes £11.7m
   P|keep Fernandes|k2     0    69.36    237.28    351.42    520.05                 8.79         0.0        2           0.149                                         Egan £3.9m, Palmer £9.5m                                       Muharemović £5.5m, Wirtz £7.8m
             J|free|k2     0    69.00    236.38    350.02    519.04                 7.77         0.2        2           0.114                                   Justin £4.6m, João Pedro £7.8m                                   Muharemović £5.5m, N.Jackson £7.0m
      J|for Jackson|k2     0    69.00    236.38    350.02    519.04                 7.77         0.2        2           0.114                                   Justin £4.6m, João Pedro £7.8m                                   Muharemović £5.5m, N.Jackson £7.0m
      J|for Jackson|k3     0    68.91    236.29    349.93    518.95                 7.70         0.2        1           0.111                       Egan £3.9m, Justin £4.6m, João Pedro £7.8m                     O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
             J|free|k3     0    68.91    236.29    349.93    518.95                 7.70         0.2        1           0.111                       Egan £3.9m, Justin £4.6m, João Pedro £7.8m                     O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
             B|free|k2     0    68.14    236.13    350.22    519.90                 7.82         1.5        2           0.114                                   Palmer £9.5m, João Pedro £7.8m                                  B.Fernandes £11.7m, N.Jackson £7.0m
   B|sell Fernandes|k2     0    68.14    236.13    350.22    519.90                 7.82         1.5        2           0.114                                   Palmer £9.5m, João Pedro £7.8m                                  B.Fernandes £11.7m, N.Jackson £7.0m
   P|keep Fernandes|k3     0    69.23    235.73    348.62    516.95                 8.68         0.0        1           0.149                         Petrović £4.5m, Egan £3.9m, Palmer £9.5m                         Kinsky £4.5m, Muharemović £5.5m, Wirtz £7.8m
   B|sell Fernandes|k3     0    67.91    234.95    348.59    517.61                 7.59         2.4        1           0.105                     Justin £4.6m, Palmer £9.5m, João Pedro £7.8m               Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
             B|free|k3     0    67.91    234.95    348.59    517.61                 7.59         2.4        1           0.105                     Justin £4.6m, Palmer £9.5m, João Pedro £7.8m               Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
   B|keep Fernandes|k2     0    66.64    234.62    348.71    518.40                 7.85         3.5        2           0.114                                   Palmer £9.5m, João Pedro £7.8m                                          Gomez £5.0m, Haaland £15.7m
J|for Calvert-Lewin|k3     0    68.15    234.47    347.72    516.00                 7.79         0.4        1           0.113                 Justin £4.6m, Szoboszlai £6.9m, João Pedro £7.8m                  Muharemović £5.5m, Wirtz £7.8m, Calvert-Lewin £6.3m
             J|free|k1     0    66.44    234.41    348.50    518.18                 7.83         8.0        3           0.114                                                 João Pedro £7.8m                                                       Haaland £15.7m
J|for Calvert-Lewin|k2     0    67.80    234.30    347.19    515.52                 7.69         0.2        2           0.111                                     Egan £3.9m, João Pedro £7.8m                               Muharemović £5.5m, Calvert-Lewin £6.3m
             F|free|k4     1    66.20    234.19    348.33    517.35                 8.52         0.0        1           0.139        Petrović £4.5m, Egan £3.9m, Van Hecke £5.1m, Justin £4.6m            Kinsky £4.5m, O'Nien £3.9m, Hume £4.1m, Muharemović £5.5m
          N|neither|k4     1    66.20    234.19    348.33    517.35                 8.52         0.0        1           0.139        Petrović £4.5m, Egan £3.9m, Van Hecke £5.1m, Justin £4.6m            Kinsky £4.5m, O'Nien £3.9m, Hume £4.1m, Muharemović £5.5m
   B|keep Fernandes|k3     0    66.98    233.55    347.64    517.33                 8.16         3.2        1           0.114                   Tzolakis £4.8m, Palmer £9.5m, João Pedro £7.8m                            Kinsky £4.5m, Gomez £5.0m, Haaland £15.7m
   P|sell Fernandes|k4     1    65.30    233.22    347.36    516.00                 8.95         2.4        1           0.139        Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m, Palmer £9.5m    Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m
             P|free|k4     1    65.30    233.22    347.36    516.00                 8.95         2.4        1           0.139        Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m, Palmer £9.5m    Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m
      J|for Jackson|k4     1    64.79    232.17    345.81    514.83                 7.59         0.2        1           0.111       Petrović £4.5m, Egan £3.9m, Justin £4.6m, João Pedro £7.8m       Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
             J|free|k4     1    64.79    232.17    345.81    514.83                 7.59         0.2        1           0.111       Petrović £4.5m, Egan £3.9m, Justin £4.6m, João Pedro £7.8m       Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
   P|keep Fernandes|k4     1    64.06    231.44    345.09    514.10                 7.48         0.0        1           0.141             Egan £3.9m, Justin £4.6m, Crooks £4.3m, Palmer £9.5m            O'Nien £3.9m, Muharemović £5.5m, Gomez £5.0m, Wirtz £7.8m
             B|free|k4     1    63.82    230.86    344.50    513.52                 7.53         2.4        1           0.102         Egan £3.9m, Justin £4.6m, Palmer £9.5m, João Pedro £7.8m O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
   B|sell Fernandes|k4     1    63.82    230.86    344.50    513.52                 7.53         2.4        1           0.102         Egan £3.9m, Justin £4.6m, Palmer £9.5m, João Pedro £7.8m O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
J|for Calvert-Lewin|k4     1    64.49    230.81    344.07    512.34                 8.10         0.1        1           0.113 Tzolakis £4.8m, Justin £4.6m, Szoboszlai £6.9m, João Pedro £7.8m    Kinsky £4.5m, Muharemović £5.5m, Wirtz £7.8m, Calvert-Lewin £6.3m
   B|keep Fernandes|k4     1    63.04    229.61    343.82    513.58                 8.17         3.0        1           0.111     Verbruggen £5.0m, Egan £3.9m, Palmer £9.5m, João Pedro £7.8m              Kinsky £4.5m, O'Nien £3.9m, Gomez £5.0m, Haaland £15.7m
```

## GW19-only objective (the right target if the Wildcard is played at GW20)

```
             id  xP_GW19_only                  in    optimal
   H1:F|free|k3         71.85       [572, 4, 368] within_gap
H1:N|neither|k3         71.85       [572, 4, 368] within_gap
   H1:F|free|k2         71.51            [4, 368] within_gap
H1:N|neither|k2         71.51            [4, 368] within_gap
   H1:F|free|k0         70.84                  []    optimal
H1:N|neither|k0         70.84                  []    optimal
   H1:P|free|k3         70.84     [572, 154, 106] within_gap
   H1:F|free|k1         70.83               [480] within_gap
H1:N|neither|k1         70.83               [480] within_gap
   H1:P|free|k2         70.50          [154, 106]    optimal
   H1:P|free|k1         69.75               [154]    optimal
   H1:J|free|k3         69.63       [4, 480, 165] within_gap
   H1:J|free|k2         69.00          [332, 165] within_gap
   H1:B|free|k3         68.73     [533, 154, 165]    optimal
   H1:B|free|k2         68.14          [154, 165]    optimal
   H1:F|free|k4         68.02  [332, 4, 368, 106] within_gap
H1:N|neither|k4         68.02  [332, 4, 368, 106] within_gap
   H1:P|free|k4         67.20 [572, 87, 154, 106] within_gap
   H1:J|free|k1         66.44               [165]    optimal
   H1:J|free|k4         65.79  [1, 533, 480, 165] within_gap
   H1:B|free|k4         64.85 [572, 87, 154, 165]    optimal
```

## Corrected paired simulation (autosubs and vice cover, calibrated bookings, affordability-first response)

```
                    id  mean_2wk  mean_5wk  sd_2wk  diff_vs_ref_2wk    se  diff_vs_ref_5wk  P_better_than_ref_2wk  sd_diff_2wk
             F|free|k0    131.07    317.11   17.19            0.000 0.000            0.000                    NaN         0.00
          N|neither|k0    131.07    317.11   17.19            0.000 0.000            0.000                  0.000         0.00
   P|sell Fernandes|k1    129.38    315.43   17.22           -1.685 0.046           -1.685                  0.396         6.57
             P|free|k1    129.38    315.43   17.22           -1.685 0.046           -1.685                  0.396         6.57
   P|keep Fernandes|k2    127.79    313.91   17.30           -3.275 0.059           -3.205                  0.351         8.34
             J|free|k2    128.50    314.35   17.09           -2.568 0.055           -2.764                  0.373         7.78
      J|for Jackson|k2    128.50    314.35   17.09           -2.568 0.055           -2.764                  0.373         7.78
             B|free|k2    126.33    312.38   17.25           -4.735 0.058           -4.735                  0.285         8.25
   B|sell Fernandes|k2    126.33    312.38   17.25           -4.735 0.058           -4.735                  0.285         8.25
   B|keep Fernandes|k2    123.20    306.71   17.33           -7.868 0.074          -10.402                  0.230        10.43
J|for Calvert-Lewin|k3    125.89    310.41   17.04           -5.174 0.073           -6.698                  0.313        10.36
             F|free|k1    130.55    316.79   17.21           -0.511 0.041           -0.321                  0.466         5.83
          N|neither|k1    130.55    316.79   17.21           -0.511 0.041           -0.321                  0.466         5.83
             F|free|k2    130.40    316.39   17.16           -0.669 0.048           -0.723                  0.459         6.76
          N|neither|k2    130.40    316.39   17.16           -0.669 0.048           -0.723                  0.459         6.76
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
  B.Fernandes  MUN BHA (A) 01-02T12:30      a   100.0   NaN   11.8  11.7   83.8            0.95                  0.91       0.908 5.39        4          False                    True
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
Lean refresh: challenge groups skipped; see the 11:00 pack for the reinvestment, retain, break-even scale, engine, Wildcard and free-transfer analyses.

```

Total pack time 289 s.