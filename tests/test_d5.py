"""D5 (Stage 5): a separate frozen challenger that differs from D4 only by the layoff features."""

from __future__ import annotations

import pytest

from elitefpl.experiments import challenger as CH
from elitefpl.experiments import d5 as D5
from elitefpl.experiments import models as MD
from elitefpl.experiments import returner as RET


def test_d5_differs_from_d4_only_by_the_layoff_features():
    assert D5.FEATURES == MD.BASE + MD.SUSP + RET.LAYOFF
    assert set(D5.FEATURES) - set(MD.BASE + MD.SUSP) == set(RET.LAYOFF)
    assert D5.HORIZON == CH.HORIZON and D5.BLEND_STRUCTURAL == CH.BLEND_STRUCTURAL


def test_identities_are_distinct_and_stable():
    assert D5.VERSION != CH.VERSION and D5.definition_hash() != CH.definition_hash()
    assert D5.definition_hash() == D5.definition_hash()
    assert CH.definition_hash() == "b4e9dda62bbc0ab8"  # D4 is frozen: its identity must never change
    assert D5.BUNDLE != CH.BUNDLE


def bundle(**kw):
    d = dict(version=D5.VERSION, definition_hash=D5.definition_hash(), trained_at="2026-12-04T18:47:00+00:00", training_rows=5, minutes_rows=4, trained_through_event=12, consts={}, minutes=None, stack=None)
    d.update(kw)
    return D5.FittedD5(**d)


def test_frozen_bundle_cannot_be_replaced_and_loads_back(tmp_path):
    p = tmp_path / "challenger_D5-layoff-v1.pkl"
    D5.save(bundle(), p)
    D5.freeze(p)
    with pytest.raises(PermissionError, match="frozen"):
        D5.save(bundle(training_rows=6), p)
    assert D5.load(p).training_rows == 5


def test_bundle_fitted_under_another_definition_is_refused(tmp_path):
    p = tmp_path / "x.pkl"
    D5.save(bundle(definition_hash="0000000000000000"), p)
    with pytest.raises(RuntimeError, match="different definition"):
        D5.load(p)
