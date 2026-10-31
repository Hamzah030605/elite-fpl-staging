"""Dashboard startup check: execute the whole Streamlit script headlessly and require no exceptions."""

from __future__ import annotations

import pytest

from elitefpl import config

APP = config.PROJECT_ROOT / "src" / "elitefpl" / "app" / "dashboard.py"


@pytest.mark.skipif(not (config.PROCESSED_DIR / "latest" / "summary.json").exists(),
                    reason="needs a pipeline run (elitefpl run)")
def test_dashboard_renders_without_exceptions():
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
    labels = [t.label for t in at.tabs]
    for expected in ("Overview", "Optimal XI", "Transfers", "Player rankings", "Captaincy", "5-GW planner",
                     "Backtesting", "Data quality"):
        assert expected in labels
    assert any("Elite FPL" in t.value for t in at.title)
    assert len(at.metric) >= 6
