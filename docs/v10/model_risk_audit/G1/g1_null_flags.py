#!/usr/bin/env python3
"""G1 part 5 (ILLUSTRATIVE, assumption-based): how often do forecast gaps that are pure noise (all candidate plans truly equal) trigger 'lean'/'clear'/'not stop'?  Plan values are iid N(0, sig^2)
(sig = observed sd of 5-week forecast plan gaps, 2.9 for 1 swap, 4.1 for 2 swaps: an UPPER bound for the noise share, since part of that spread is real); the pick is the best of N and is compared
with the next five, exactly as sufficiency.assess does, with sd of the difference = 12 (median observed, includes INFLATION).  Plus Monte-Carlo label distribution for the review rule under independent
check flags with archive-derived rates (descriptive only: 10 archived runs, 4 independent gameweeks)."""
import numpy as np, pandas as pd
rng = np.random.default_rng(5)
SD = 12.0
rows = []
for sig in (2.9, 4.1):
    for N in (6, 30, 300, 3000):
        x = np.sort(rng.normal(0, sig, (20000, N)), 1)[:, ::-1]
        d = x[:, :1] - x[:, 1:6]                     # pick vs next five
        P = 0.5 * (1 + __import__('scipy.special').special.erf(d / SD / np.sqrt(2)))
        top3 = P[:, :3]
        rows.append({"sigma_plan_noise": sig, "N_candidates": N, "P_top2_ge_0.55 (lean+)": (P[:, 0] >= .55).mean(), "P_top2_ge_0.65 (clear)": (P[:, 0] >= .65).mean(), "any_of_5_alt_lean+": (P >= .55).any(1).mean(),
                     "any_of_5_alt_clear": (P >= .65).any(1).mean(), "stop (top3 all <0.55)": (top3 < .55).all(1).mean(), "median_delta_pick_vs_2nd": np.median(d[:, 0])})
T = pd.DataFrame(rows)
T.round(3).to_csv("null_false_flags.csv", index=False)
print(T.round(3).to_string(index=False))
