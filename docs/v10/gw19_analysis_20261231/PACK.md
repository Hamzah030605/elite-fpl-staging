# GW19 Bench Boost refresh: ANALYSIS (2026-12-31 12:01 UTC)

Mechanical, corrected-analysis and challenger material only. Nothing was submitted to FPL.

- Engine run 20261231T114911Z-36020 for GW19: status **verified**, legal True, data fetched 2026-12-31T11:49 UTC, confidence medium
- Mechanical: **Bench Boost, roll the transfer** (Bench Boost GW19); bank £0.1m; free transfers 3 (derived: confirm on the transfers page); chips ['bb']; deadline 2027-01-01T18:30:00+00:00
- Flags on squad: none
- Engine run now: {'skipped': True}
- Notes: none

## DECISION LINE

Highest forecast value through GW22 among the zero-hit strategies: **F|free|k0** (xP GW19 70.82, GW19-22 239.15); transfers: in - / out -; bank £0.1m; free transfers at GW20 4; captain Haaland, vice B.Fernandes.

## Best plan per player strategy (N neither, P Palmer only, J Pedro only, B both, F free optimum; k transfers; hits separately)

```
                    id  hits  xP_GW19  cum_GW22  cum_GW24  cum_GW27  net_BB_contribution  bank_after  FT_GW20     captain        vice                                               in                                                 out
             F|free|k0     0    70.82    239.15    353.19    522.81                 9.04         0.1        4     Haaland B.Fernandes                                                -                                                   -
          N|neither|k0     0    70.82    239.15    353.19    522.81                 9.04         0.1        4     Haaland B.Fernandes                                                -                                                   -
             P|free|k1     0    69.72    237.63    351.67    521.29                 8.82         2.3        3     Haaland       Wirtz                                     Palmer £9.5m                                  B.Fernandes £11.7m
   P|sell Fernandes|k1     0    69.72    237.63    351.67    521.29                 8.82         2.3        3     Haaland       Wirtz                                     Palmer £9.5m                                  B.Fernandes £11.7m
   P|keep Fernandes|k2     0    68.96    236.87    350.91    520.53                 8.86         3.3        2 B.Fernandes      Thiago                       Palmer £9.5m, Thiago £8.0m                         Gomez £5.0m, Haaland £15.7m
      J|for Jackson|k3     0    69.30    236.57    350.09    518.94                 8.33         0.0        1     Haaland B.Fernandes   Tzolakis £4.8m, Elvedi £4.5m, João Pedro £7.8m    Kinsky £4.5m, Muharemović £5.5m, N.Jackson £7.0m
             J|free|k3     0    69.30    236.57    350.09    518.94                 8.33         0.0        1     Haaland B.Fernandes   Tzolakis £4.8m, Elvedi £4.5m, João Pedro £7.8m    Kinsky £4.5m, Muharemović £5.5m, N.Jackson £7.0m
   B|sell Fernandes|k2     0    68.12    236.03    350.07    519.68                 7.82         1.5        2     Haaland       Wirtz                   Palmer £9.5m, João Pedro £7.8m                 B.Fernandes £11.7m, N.Jackson £7.0m
             B|free|k2     0    68.12    236.03    350.07    519.68                 7.82         1.5        2     Haaland       Wirtz                   Palmer £9.5m, João Pedro £7.8m                 B.Fernandes £11.7m, N.Jackson £7.0m
   B|keep Fernandes|k2     0    66.61    234.52    348.56    518.17                 7.85         3.5        2 B.Fernandes       Wirtz                   Palmer £9.5m, João Pedro £7.8m                         Gomez £5.0m, Haaland £15.7m
J|for Calvert-Lewin|k3     0    68.15    234.47    347.73    516.01                 7.79         0.3        1     Haaland B.Fernandes Justin £4.6m, Szoboszlai £6.9m, João Pedro £7.8m Muharemović £5.5m, Wirtz £7.7m, Calvert-Lewin £6.3m
```

## All strategies

```
                    id  hits  xP_GW19  cum_GW22  cum_GW24  cum_GW27  net_BB_contribution  bank_after  FT_GW20  P_all15_appear                                                               in                                                                  out
             F|free|k0     0    70.82    239.15    353.19    522.81                 9.04         0.1        4           0.158                                                                -                                                                    -
          N|neither|k0     0    70.82    239.15    353.19    522.81                 9.04         0.1        4           0.158                                                                -                                                                    -
             F|free|k1     0    70.73    238.64    352.68    522.29                 8.97         0.1        3           0.153                                                       Egan £3.9m                                                         O'Nien £3.9m
          N|neither|k1     0    70.73    238.64    352.68    522.29                 8.97         0.1        3           0.153                                                       Egan £3.9m                                                         O'Nien £3.9m
             F|free|k2     0    70.69    238.59    352.63    522.24                 9.07         0.0        2           0.149                                       Tzolakis £4.8m, Egan £3.9m                                             Kinsky £4.5m, Hume £4.1m
          N|neither|k2     0    70.69    238.59    352.63    522.24                 9.07         0.0        2           0.149                                       Tzolakis £4.8m, Egan £3.9m                                             Kinsky £4.5m, Hume £4.1m
             F|free|k3     0    70.38    238.27    352.39    520.99                 9.18         0.2        1           0.151                      Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m                        Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m
          N|neither|k3     0    70.38    238.27    352.39    520.99                 9.18         0.2        1           0.151                      Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m                        Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m
   P|sell Fernandes|k1     0    69.72    237.63    351.67    521.29                 8.82         2.3        3           0.145                                                     Palmer £9.5m                                                   B.Fernandes £11.7m
             P|free|k1     0    69.72    237.63    351.67    521.29                 8.82         2.3        3           0.145                                                     Palmer £9.5m                                                   B.Fernandes £11.7m
             P|free|k2     0    69.60    237.51    351.55    521.17                 8.71         2.3        2           0.145                                     Petrović £4.5m, Palmer £9.5m                                     Kinsky £4.5m, B.Fernandes £11.7m
   P|sell Fernandes|k2     0    69.60    237.51    351.55    521.17                 8.71         2.3        2           0.145                                     Petrović £4.5m, Palmer £9.5m                                     Kinsky £4.5m, B.Fernandes £11.7m
   P|sell Fernandes|k3     0    69.51    237.42    351.46    521.07                 8.65         2.3        1           0.141                         Petrović £4.5m, Egan £3.9m, Palmer £9.5m                       Kinsky £4.5m, O'Nien £3.9m, B.Fernandes £11.7m
             P|free|k3     0    69.51    237.42    351.46    521.07                 8.65         2.3        1           0.141                         Petrović £4.5m, Egan £3.9m, Palmer £9.5m                       Kinsky £4.5m, O'Nien £3.9m, B.Fernandes £11.7m
   P|keep Fernandes|k2     0    68.96    236.87    350.91    520.53                 8.86         3.3        2           0.147                                       Palmer £9.5m, Thiago £8.0m                                          Gomez £5.0m, Haaland £15.7m
      J|for Jackson|k3     0    69.30    236.57    350.09    518.94                 8.33         0.0        1           0.123                   Tzolakis £4.8m, Elvedi £4.5m, João Pedro £7.8m                     Kinsky £4.5m, Muharemović £5.5m, N.Jackson £7.0m
             J|free|k3     0    69.30    236.57    350.09    518.94                 8.33         0.0        1           0.123                   Tzolakis £4.8m, Elvedi £4.5m, João Pedro £7.8m                     Kinsky £4.5m, Muharemović £5.5m, N.Jackson £7.0m
      J|for Jackson|k2     0    68.99    236.33    349.96    518.94                 7.77         0.2        2           0.114                                   Justin £4.6m, João Pedro £7.8m                                   Muharemović £5.5m, N.Jackson £7.0m
             J|free|k2     0    68.95    236.22    349.75    518.60                 8.01         0.3        2           0.123                                   Elvedi £4.5m, João Pedro £7.8m                                   Muharemović £5.5m, N.Jackson £7.0m
             B|free|k2     0    68.12    236.03    350.07    519.68                 7.82         1.5        2           0.114                                   Palmer £9.5m, João Pedro £7.8m                                  B.Fernandes £11.7m, N.Jackson £7.0m
   B|sell Fernandes|k2     0    68.12    236.03    350.07    519.68                 7.82         1.5        2           0.114                                   Palmer £9.5m, João Pedro £7.8m                                  B.Fernandes £11.7m, N.Jackson £7.0m
   P|keep Fernandes|k3     0    69.21    235.32    348.16    515.35                 9.00         0.0        1           0.157                       Petrović £4.5m, Elvedi £4.5m, Palmer £9.5m                       Trafford £5.2m, Muharemović £5.5m, Wirtz £7.7m
   B|sell Fernandes|k3     0    67.90    234.90    348.52    517.51                 7.59         2.4        1           0.105                     Justin £4.6m, Palmer £9.5m, João Pedro £7.8m               Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
             B|free|k3     0    67.90    234.90    348.52    517.51                 7.59         2.4        1           0.105                     Justin £4.6m, Palmer £9.5m, João Pedro £7.8m               Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
   B|keep Fernandes|k2     0    66.61    234.52    348.56    518.17                 7.85         3.5        2           0.114                                   Palmer £9.5m, João Pedro £7.8m                                          Gomez £5.0m, Haaland £15.7m
J|for Calvert-Lewin|k3     0    68.15    234.47    347.73    516.01                 7.79         0.3        1           0.113                 Justin £4.6m, Szoboszlai £6.9m, João Pedro £7.8m                  Muharemović £5.5m, Wirtz £7.7m, Calvert-Lewin £6.3m
             J|free|k1     0    66.41    234.30    348.42    517.02                 7.83         8.0        3           0.114                                                 João Pedro £7.8m                                                       Haaland £15.7m
J|for Calvert-Lewin|k2     0    67.79    234.26    347.12    515.42                 7.69         0.2        2           0.111                                     Egan £3.9m, João Pedro £7.8m                               Muharemović £5.5m, Calvert-Lewin £6.3m
             F|free|k4     1    66.18    234.15    348.27    517.25                 8.52         0.0        1           0.139        Petrović £4.5m, Egan £3.9m, Van Hecke £5.1m, Justin £4.6m            Kinsky £4.5m, O'Nien £3.9m, Hume £4.1m, Muharemović £5.5m
          N|neither|k4     1    66.18    234.15    348.27    517.25                 8.52         0.0        1           0.139        Petrović £4.5m, Egan £3.9m, Van Hecke £5.1m, Justin £4.6m            Kinsky £4.5m, O'Nien £3.9m, Hume £4.1m, Muharemović £5.5m
   B|keep Fernandes|k3     0    67.11    233.61    347.76    517.45                 8.23         3.0        1           0.114                 Verbruggen £5.0m, Palmer £9.5m, João Pedro £7.8m                            Kinsky £4.5m, Gomez £5.0m, Haaland £15.7m
   P|sell Fernandes|k4     1    65.28    233.17    347.29    515.89                 8.95         2.4        1           0.139        Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m, Palmer £9.5m    Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m
             P|free|k4     1    65.28    233.17    347.29    515.89                 8.95         2.4        1           0.139        Tzolakis £4.8m, Egan £3.9m, Van Hecke £5.1m, Palmer £9.5m    Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m
      J|for Jackson|k4     1    65.20    232.47    346.00    514.85                 8.27         0.0        1           0.120       Tzolakis £4.8m, Egan £3.9m, Elvedi £4.5m, João Pedro £7.8m       Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
             J|free|k4     1    65.20    232.47    346.00    514.85                 8.27         0.0        1           0.120       Tzolakis £4.8m, Egan £3.9m, Elvedi £4.5m, João Pedro £7.8m       Kinsky £4.5m, O'Nien £3.9m, Muharemović £5.5m, N.Jackson £7.0m
   P|keep Fernandes|k4     1    65.12    231.23    344.07    511.26                 8.93         0.0        1           0.153           Petrović £4.5m, Egan £3.9m, Elvedi £4.5m, Palmer £9.5m         Trafford £5.2m, O'Nien £3.9m, Muharemović £5.5m, Wirtz £7.7m
J|for Calvert-Lewin|k4     1    64.49    230.82    344.07    512.35                 8.10         0.0        1           0.113 Tzolakis £4.8m, Justin £4.6m, Szoboszlai £6.9m, João Pedro £7.8m    Kinsky £4.5m, Muharemović £5.5m, Wirtz £7.7m, Calvert-Lewin £6.3m
             B|free|k4     1    63.80    230.81    344.43    513.41                 7.53         2.4        1           0.102         Egan £3.9m, Justin £4.6m, Palmer £9.5m, João Pedro £7.8m O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
   B|sell Fernandes|k4     1    63.80    230.81    344.43    513.41                 7.53         2.4        1           0.102         Egan £3.9m, Justin £4.6m, Palmer £9.5m, João Pedro £7.8m O'Nien £3.9m, Muharemović £5.5m, B.Fernandes £11.7m, N.Jackson £7.0m
   B|keep Fernandes|k4     1    63.01    229.51    343.67    513.36                 8.17         3.0        1           0.111     Verbruggen £5.0m, Egan £3.9m, Palmer £9.5m, João Pedro £7.8m              Kinsky £4.5m, O'Nien £3.9m, Gomez £5.0m, Haaland £15.7m
```

## GW19-only objective (the right target if the Wildcard is played at GW20)

```
             id  xP_GW19_only                  in    optimal
   H1:F|free|k3         71.82       [572, 4, 368] within_gap
H1:N|neither|k3         71.82       [572, 4, 368] within_gap
   H1:F|free|k2         71.48            [4, 368] within_gap
H1:N|neither|k2         71.48            [4, 368] within_gap
   H1:F|free|k0         70.82                  []    optimal
H1:N|neither|k0         70.82                  []    optimal
   H1:P|free|k3         70.81     [572, 154, 106] within_gap
   H1:F|free|k1         70.76               [533]    optimal
H1:N|neither|k1         70.76               [533] within_gap
   H1:P|free|k2         70.47          [154, 106]    optimal
   H1:P|free|k1         69.72               [154]    optimal
   H1:J|free|k3         69.60       [4, 480, 165] within_gap
   H1:J|free|k2         68.99          [332, 165]    optimal
   H1:B|free|k3         68.70     [533, 154, 165]    optimal
   H1:B|free|k2         68.12          [154, 165]    optimal
   H1:F|free|k4         68.00  [332, 4, 368, 106] within_gap
H1:N|neither|k4         68.00  [332, 4, 368, 106] within_gap
   H1:P|free|k4         67.17 [572, 87, 154, 106] within_gap
   H1:J|free|k1         66.41               [165]    optimal
   H1:J|free|k4         65.77  [1, 533, 480, 165] within_gap
   H1:B|free|k4         64.82 [572, 87, 154, 165] within_gap
```

## Corrected paired simulation (autosubs and vice cover, calibrated bookings, affordability-first response)

```
                    id  mean_2wk  mean_5wk  sd_2wk  diff_vs_ref_2wk    se  diff_vs_ref_5wk  P_better_than_ref_2wk  sd_diff_2wk
             F|free|k0    131.29    317.15   17.10            0.000 0.000            0.000                    NaN         0.00
          N|neither|k0    131.29    317.15   17.10            0.000 0.000            0.000                  0.000         0.00
   P|sell Fernandes|k1    129.63    315.49   17.15           -1.664 0.047           -1.664                  0.400         6.65
             P|free|k1    129.63    315.49   17.15           -1.664 0.047           -1.664                  0.400         6.65
   P|keep Fernandes|k2    125.80    309.15   17.64           -5.490 0.079           -8.000                  0.317        11.18
      J|for Jackson|k3    127.57    312.84   17.28           -3.715 0.062           -4.313                  0.342         8.79
             J|free|k3    127.57    312.84   17.28           -3.715 0.062           -4.313                  0.342         8.79
             B|free|k2    126.63    312.49   17.28           -4.664 0.059           -4.664                  0.291         8.29
   B|sell Fernandes|k2    126.63    312.49   17.28           -4.664 0.059           -4.664                  0.291         8.29
   B|keep Fernandes|k2    123.46    306.81   17.39           -7.832 0.074          -10.342                  0.233        10.53
J|for Calvert-Lewin|k3    126.20    310.62   17.10           -5.094 0.073           -6.530                  0.313        10.28
             F|free|k1    130.80    316.90   17.14           -0.494 0.041           -0.252                  0.464         5.85
          N|neither|k1    130.80    316.90   17.14           -0.494 0.041           -0.252                  0.464         5.85
             F|free|k2    130.63    316.50   17.13           -0.660 0.048           -0.656                  0.465         6.80
          N|neither|k2    130.63    316.50   17.13           -0.660 0.048           -0.656                  0.465         6.80
```

## The fifteen: availability, suspensions, minutes, prices, fixtures

```
       player club    GW fixture (UTC) status  chance  news  price  sell  xMins  P(start) model  P(start) M1 (shadow)  P(appears)   xP  yellows  suspended now  one booking from a ban
     Trafford  LEE EVE (H) 01-01T20:00      a     NaN   NaN    5.3   5.2   84.0            0.95                  0.92       0.904 3.74        0          False                   False
        Silva  BOU AVL (H) 01-02T17:30      a     NaN   NaN    5.3   5.3   84.0            0.95                  0.91       0.908 3.92        4          False                    True
    De Cuyper  BHA MUN (H) 01-02T12:30      a     NaN   NaN    5.9   5.6   76.9            0.95                  0.94       0.836 4.56        4          False                    True
  Muharemović  LEE EVE (H) 01-01T20:00      a     NaN   NaN    5.5   5.5   84.0            0.95                  0.93       0.908 4.14        1          False                   False
        Wirtz  LIV COV (H) 01-02T15:00      a   100.0   NaN    8.0   7.7   71.9            0.83                  0.89       0.835 4.81        1          False                   False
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
F|free|k0   Muharemović                  4.14       Muharemović -> Bogle (£4.9m, xP 3.94)       3.94
F|free|k0     De Cuyper                  4.56      De Cuyper -> Vuskovic (£5.7m, xP 3.99)       3.99
F|free|k0         Gomez                  4.10            Gomez -> Janelt (£5.0m, xP 3.36)       3.36
F|free|k0        Barnes                  4.50          Barnes -> Anthony (£5.9m, xP 3.71)       3.71
F|free|k0          Groß                  4.64            Groß -> Anthony (£5.9m, xP 3.71)       3.71
F|free|k0         Wirtz                  4.81        Wirtz -> Szoboszlai (£6.9m, xP 4.43)       4.43
F|free|k0   B.Fernandes                  5.39 B.Fernandes -> Gibbs-White (£7.9m, xP 4.80)       4.80
F|free|k0     N.Jackson                  4.14         N.Jackson -> Delap (£5.3m, xP 3.61)       3.61
F|free|k0 Calvert-Lewin                  4.60     Calvert-Lewin -> Delap (£5.3m, xP 3.61)       3.61
F|free|k0       Haaland                  6.93          Haaland -> Thiago (£8.0m, xP 4.88)       4.88
```

Total pack time 299 s.