import numpy as np
import pandas as pd

from elitefpl.forward.leaderboard import score


def test_score_ranks_a_better_forecast_better_and_uses_identical_rows():
    rng = np.random.default_rng(0)
    n = 300
    truth = rng.gamma(1.2, 2.0, n)
    df = pd.DataFrame({"player_id": range(n), "element_type": rng.integers(1, 5, n), "price": rng.uniform(4, 12, n), "actual": truth + rng.normal(0, 2, n),
                       "good": truth + rng.normal(0, 0.5, n), "bad": rng.gamma(1.2, 2.0, n), "partial": np.where(np.arange(n) < 250, truth, np.nan)})
    df["actual_minutes"] = rng.integers(0, 90, n)
    df["d_emin"] = df["actual_minutes"] + rng.normal(0, 5, n)
    df["ens_D4_stacked"] = df["good"]
    res = score(df, ["good", "bad", "partial", "ens_D4_stacked"])
    assert res["n"] == 250  # every model scored on the rows where all have a value
    m = res["models"]
    assert m["good"]["rmse"] < m["bad"]["rmse"] and m["good"]["spearman"] > m["bad"]["spearman"]
    assert m["good"]["top20_actual"] > m["bad"]["top20_actual"]
    assert set(m["good"]["rmse_by_position"]) == {1, 2, 3, 4}
    assert m["ens_D4_stacked"]["minutes_rmse"] < 8 and "minutes_rmse" not in m["good"]
