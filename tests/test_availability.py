import numpy as np

from elitefpl.experiments import availability as AV


def test_flag_levels():
    assert AV.flag_level("a", 100) == "available" and AV.flag_level("a", None) == "available"
    assert AV.flag_level("i", 0) == "out" and AV.flag_level("d", 75) == "doubt_75" and AV.flag_level("d", 25) == "doubt_25"


def test_only_verified_official_items_are_admissible():
    base = {"player_id": 1, "source": "fpl", "source_class": "official_flag", "published_at": "2026-12-01T10:00:00Z", "collected_at": "2026-12-01T11:00:00Z", "verified": True,
            "claim": "knock", "interpretation": "doubtful", "confidence": "verified fact"}
    assert AV.admissible(AV.InfoItem(**base))
    assert not AV.admissible(AV.InfoItem(**{**base, "source_class": "rumour", "confidence": "rumour", "verified": False}))
    assert not AV.admissible(AV.InfoItem(**{**base, "source_class": "named_journalist", "confidence": "report"}))
    assert not AV.admissible(AV.InfoItem(**{**base, "published_at": "2026-12-02T10:00:00Z"}))  # published after it was collected: inconsistent
    assert not AV.admissible(AV.InfoItem(**{**base, "verified": False}))


def test_fit_recovers_known_shifts_and_shrinks_with_little_data():
    rng = np.random.default_rng(0)
    n = 20000
    prior = rng.uniform(0.3, 0.9, n)
    level = rng.choice(np.array(["available", "doubt_50", "out"]), n, p=[0.8, 0.15, 0.05])
    true = {"available": 0.0, "doubt_50": -1.0, "out": -4.0}
    eta = np.log(prior / (1 - prior)) + np.array([true[x] for x in level])
    y = (rng.uniform(size=n) < 1 / (1 + np.exp(-eta))).astype(float)
    beta = AV.fit(prior, level, y)
    assert abs(beta["doubt_50"] + 1.0) < 0.15 and abs(beta["out"] + 4.0) < 0.6 and abs(beta["available"]) < 0.1
    small = AV.fit(prior[:40], level[:40], y[:40], ridge=5.0)
    assert all(abs(small[k]) <= abs(beta[k]) + 1.0 for k in small)  # a tiny sample is shrunk toward the prior, not blown up
    post = AV.apply(prior, level, beta)
    assert post[level == "out"].mean() < 0.1 and abs(post[level == "available"].mean() - prior[level == "available"].mean()) < 0.03
