"""IC分组向量化与旧逐日corr口径对账。"""

import numpy as np
import pandas as pd

from quant_research_engine.evaluation.engine import EvaluationEngine


def test_vectorized_ic_matches_daily_corr_reference():
    rng = np.random.default_rng(19)
    frame = pd.DataFrame({
        "trade_date": np.repeat(pd.date_range("2026-01-01", periods=30), 12),
        "factor": rng.normal(size=360),
        "forward_return_3": rng.normal(size=360),
    })
    frame.loc[::17, "factor"] = np.nan
    frame.loc[3::23, "forward_return_3"] = np.nan
    actual = EvaluationEngine()._build_ic_summary(frame, ["factor"], [3])
    rows = []
    for day, group in frame.groupby("trade_date", sort=True):
        pair = group[["factor", "forward_return_3"]].dropna()
        if len(pair) < 2:
            continue
        ic = pair["factor"].corr(pair["forward_return_3"])
        rank_ic = pair["factor"].rank(method="average").corr(pair["forward_return_3"].rank(method="average"))
        if pd.notna(ic) or pd.notna(rank_ic):
            rows.append({"trade_date": day, "ic": ic, "rank_ic": rank_ic})
    daily = pd.DataFrame(rows)
    row = actual.iloc[0]
    assert row["observation_dates"] == len(daily)
    assert np.isclose(row["mean_ic"], daily["ic"].mean(), rtol=0, atol=1e-14)
    assert np.isclose(row["mean_rank_ic"], daily["rank_ic"].mean(), rtol=0, atol=1e-14)
    assert row["ic_positive_rate"] == (daily["ic"] > 0).mean()
    assert row["rank_ic_positive_rate"] == (daily["rank_ic"] > 0).mean()
