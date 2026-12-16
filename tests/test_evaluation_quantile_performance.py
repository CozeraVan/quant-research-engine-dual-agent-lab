"""NumPy分位标签与pandas.qcut逐值对账。"""

import numpy as np
import pandas as pd

from quant_research_engine.evaluation.engine import _qcut_labels


def test_qcut_labels_match_pandas_with_ties_and_duplicate_edges():
    rng = np.random.default_rng(51)
    samples = [
        np.array([1.0, 1.0, 1.0, 2.0, 2.0, 3.0]),
        np.arange(10, dtype=float),
        np.array([1.0, 2.0, 3.0, 4.0, 5.0, 100.0]),
        *[rng.normal(size=37) for _ in range(5)],
        *[np.round(rng.normal(size=40), 1) for _ in range(5)],
    ]
    for values in samples:
        for quantiles in (2, 3, 5, 10):
            expected = pd.qcut(pd.Series(values), q=quantiles, labels=False, duplicates="drop").to_numpy() + 1
            actual = _qcut_labels(values, quantiles)
            np.testing.assert_array_equal(actual, expected)
