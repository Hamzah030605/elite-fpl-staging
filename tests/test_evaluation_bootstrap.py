"""Statistical tooling: coverage, dependence handling and power arithmetic."""

import numpy as np
import pytest

from elitefpl.evaluation.bootstrap import (
    circular_block_bootstrap,
    cluster_bootstrap,
    effective_sample_size,
    minimum_detectable_effect,
    paired_difference,
    power_at,
    required_n,
    summarise_power,
)


def test_block_bootstrap_interval_covers_the_true_mean_about_95_percent():
    rng = np.random.default_rng(1)
    hits = 0
    for i in range(300):
        x = rng.normal(2.0, 5.0, 120)
        hits += circular_block_bootstrap(x, block=4, n_boot=400, seed=i).contains(2.0)
    assert 0.90 <= hits / 300 <= 0.99


def test_block_bootstrap_is_wider_than_iid_for_autocorrelated_series():
    rng = np.random.default_rng(2)
    e = rng.normal(size=400)
    x = np.zeros(400)
    for t in range(1, 400):
        x[t] = 0.8 * x[t - 1] + e[t]
    iid = circular_block_bootstrap(x, block=1, n_boot=2000, seed=0).se
    blk = circular_block_bootstrap(x, block=20, n_boot=2000, seed=0).se
    assert blk > 1.5 * iid


def test_effective_sample_size_detects_dependence():
    rng = np.random.default_rng(3)
    white = rng.normal(size=500)
    ar = np.zeros(500)
    for t in range(1, 500):
        ar[t] = 0.9 * ar[t - 1] + rng.normal()
    assert effective_sample_size(white) > 0.7 * 500
    assert effective_sample_size(ar) < 0.2 * 500


def test_cluster_bootstrap_resamples_whole_gameweeks():
    rng = np.random.default_rng(4)
    clusters = np.repeat(np.arange(40), 25)
    shock = rng.normal(0, 3, 40)[clusters]  # shared within a gameweek
    v = shock + rng.normal(0, 1, len(clusters))
    wide = cluster_bootstrap(v, clusters, n_boot=2000, seed=0)
    naive = circular_block_bootstrap(v, block=1, n_boot=2000, seed=0)
    assert wide.se > 2 * naive.se  # ignoring the clustering badly overstates precision


def test_paired_difference_and_point_estimate():
    a, b = np.arange(50) + 1.0, np.arange(50) * 1.0
    r = paired_difference(a, b, block=3, n_boot=500)
    assert r.mean == pytest.approx(1.0) and r.lo <= 1.0 <= r.hi


def test_power_arithmetic():
    assert minimum_detectable_effect(1.0) == pytest.approx(2.8, abs=0.01)
    assert power_at(2.8, 1.0) == pytest.approx(0.80, abs=0.01)
    assert power_at(0.0, 1.0) == pytest.approx(0.05, abs=0.001)
    assert required_n(15.0, 1.0) == pytest.approx((2.8 * 15) ** 2, rel=0.01)


def test_summarise_power_reports_what_is_detectable():
    rng = np.random.default_rng(5)
    s = summarise_power(rng.normal(0.2, 15, 204), effect_of_interest=1.0)
    assert s["mde_80pct_power"] > 2 and s["power_to_detect_effect_of_interest"] < 0.2
