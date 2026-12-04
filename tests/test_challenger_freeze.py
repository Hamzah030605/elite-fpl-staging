"""D4 is frozen (Stage 5): the bundle cannot be overwritten or silently altered; a different model is a new version."""

from __future__ import annotations

import json

import pytest

from elitefpl.experiments import challenger as CH


def bundle(**kw):
    d = dict(version=CH.VERSION, definition_hash=CH.definition_hash(), trained_at="2026-11-30T22:40:43+00:00", training_rows=10, minutes_rows=8, trained_through_event=12,
             consts={}, minutes=None, d4=None, a1=None)
    d.update(kw)
    return CH.FittedChallenger(**d)


def test_freeze_writes_manifest_and_blocks_overwrite(tmp_path):
    p = tmp_path / "challenger_D4-ens-v1.pkl"
    CH.save(bundle(), p)
    man = CH.freeze(p)
    assert man["version"] == CH.VERSION and man["trained_through_event"] == 12 and len(man["sha256"]) == 64
    assert json.loads((tmp_path / "challenger_D4-ens-v1.pkl.frozen.json").read_text())["definition_hash"] == CH.definition_hash()
    assert (p.stat().st_mode & 0o222) == 0  # read-only
    with pytest.raises(PermissionError, match="frozen"):
        CH.save(bundle(training_rows=11), p)  # a retrain in place is refused
    assert CH.load(p).training_rows == 10


def test_altered_bundle_is_detected_on_load(tmp_path):
    p = tmp_path / "challenger_D4-ens-v1.pkl"
    CH.save(bundle(), p)
    CH.freeze(p)
    p.chmod(0o644)
    p.write_bytes(p.read_bytes() + b"x")
    with pytest.raises(RuntimeError, match="altered"):
        CH.load(p)


def test_unfrozen_bundle_can_still_be_saved(tmp_path):
    p = tmp_path / "other.pkl"
    CH.save(bundle(), p)
    CH.save(bundle(training_rows=12), p)
    assert CH.load(p).training_rows == 12
