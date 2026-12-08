from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from quant_research_engine.strategies.chanlun import (  # noqa: E402
    _BOOL_COLUMNS,
    _INT_COLUMNS,
    _OUTPUT_COLUMNS,
    Bi,
    ChanLunConfig,
    Fractal,
    MergedBar,
    Pivot,
    _build_bis,
    _build_pivots,
    _build_segments,
    _buy_flags,
    _divergence,
    _merge_bars,
    allowed_buy_types,
    analyze_chanlun,
    analyze_chanlun_structure,
    generate_chanlun_signals,
)


def build(segments, start=100.0, atr=1.0):
    mids, hist, mid = [], [], start
    for delta, count, hv in segments:
        for _ in range(count):
            mid += delta
            mids.append(mid)
            hist.append(hv)
    n = len(mids)
    return pd.DataFrame(
        {
            "trade_date": pd.date_range("2024-01-01", periods=n, freq="D"),
            "open": mids,
            "high": [v + 1.0 for v in mids],
            "low": [v - 1.0 for v in mids],
            "close": mids,
            "macd_hist": hist,
            "atr": np.full(n, atr),
        }
    )


B1_SEGMENTS = [
    (1, 6, 10),
    (-1, 6, -10),
    (1, 6, 5),
    (-2, 6, -1),
    (1, 6, 5),
    (-1, 6, -1),
    (1, 6, 5),
    (-1, 6, -1),
]

B3_SEGMENTS = [
    (-1, 3, 0),
    (1, 14, 5),
    (-1, 8, 0),
    (1, 5, 5),
    (-1, 7, 0),
    (1, 12, 5),
    (-0.4, 5, 0),
    (1, 8, 5),
    (-0.5, 2, 0),
]

B3_CLOSED_SEGMENTS = [
    (1, 15, 5), (-1, 8, 0), (1, 11, 5), (-1, 4, 0), (1, 12, 5),
    (-1, 8, 0), (1, 8, 5), (-1, 8, 0), (1, 4, 5), (-1, 2, 0),
]


def b1_positive_frame():
    df = build(B1_SEGMENTS)
    df.loc[31, "close"] = 93.0
    return df


def make_pivot(zg, zd, bis, formed_pos=0, active=False, closed_pos=None):
    return Pivot(
        zg=float(zg),
        zd=float(zd),
        bis=tuple(bis),
        formed_pos=formed_pos,
        active=active,
        closed_pos=closed_pos,
    )


def flags(bis, pivots=(), hist=None, atr=0.6, close=0.0, config=None):
    items = tuple(bis)
    size = max(bi.end_pos for bi in items) + 1
    hist_array = np.zeros(size, dtype=float) if hist is None else np.asarray(hist, dtype=float)
    atr_array = np.full(size, float(atr))
    close_array = np.full(size, float(close))
    return _buy_flags(
        items,
        tuple(pivots),
        hist_array,
        atr_array,
        close_array,
        len(items) - 1,
        config or ChanLunConfig(),
    )


def make_bi(direction, start_price, end_price, finalized_pos,
            start_merged, end_merged):
    return Bi(
        direction=direction,
        start_merged=start_merged,
        end_merged=end_merged,
        start_pos=start_merged,
        end_pos=end_merged,
        start_price=float(start_price),
        end_price=float(end_price),
        confirm_pos=finalized_pos,
        finalized_pos=finalized_pos,
        high=float(max(start_price, end_price)),
        low=float(min(start_price, end_price)),
    )


def make_position_bi(direction, start_pos, end_pos, start_price, end_price):
    return Bi(
        direction=direction,
        start_merged=start_pos,
        end_merged=end_pos,
        start_pos=start_pos,
        end_pos=end_pos,
        start_price=float(start_price),
        end_price=float(end_price),
        confirm_pos=end_pos + 2,
        finalized_pos=end_pos + 2,
        high=float(max(start_price, end_price)),
        low=float(min(start_price, end_price)),
    )


def test_config_defaults_and_valid_custom():
    config = ChanLunConfig()
    assert config.scan_bars == 1500
    assert config.min_bi_bars == 5
    assert config.pivot_bi_count == 3
    assert config.divergence_area_ratio == 0.85
    assert config.b1_price_tolerance == 3.0
    assert config.b2_atr_tolerance == 0.6
    assert config.risk_level == 30

    custom = ChanLunConfig(
        scan_bars=120,
        min_bi_bars=4,
        pivot_bi_count=5,
        divergence_area_ratio=0.5,
        b1_price_tolerance=0.0,
        b2_atr_tolerance=0.0,
        risk_level=0,
    )
    assert custom.scan_bars == 120
    assert custom.min_bi_bars == 4
    assert custom.pivot_bi_count == 5
    assert custom.risk_level == 0


@pytest.mark.parametrize(
    "kwargs",
    [
        {"scan_bars": 9},
        {"scan_bars": 10.0},
        {"scan_bars": True},
        {"min_bi_bars": 2},
        {"min_bi_bars": 1501},
        {"pivot_bi_count": 2},
        {"pivot_bi_count": 1501},
        {"risk_level": -1},
        {"risk_level": 31},
        {"risk_level": False},
        {"divergence_area_ratio": 0.0},
        {"divergence_area_ratio": 1.0},
        {"divergence_area_ratio": float("nan")},
        {"b1_price_tolerance": -0.1},
        {"b1_price_tolerance": float("inf")},
        {"b1_price_tolerance": True},
        {"b2_atr_tolerance": -1.0},
    ],
)
def test_config_rejects_invalid_values(kwargs):
    with pytest.raises(ValueError):
        ChanLunConfig(**kwargs)


@pytest.mark.parametrize(
    ("risk_level", "expected"),
    [
        (0, {"B1"}),
        (9, {"B1"}),
        (10, {"B1", "B2"}),
        (19, {"B1", "B2"}),
        (20, {"B1", "B2", "B3"}),
        (30, {"B1", "B2", "B3"}),
    ],
)
def test_allowed_buy_types(risk_level, expected):
    assert allowed_buy_types(risk_level) == frozenset(expected)


@pytest.mark.parametrize("risk_level", [-1, 31, 1.0, True, "10"])
def test_allowed_buy_types_rejects_invalid(risk_level):
    with pytest.raises(ValueError):
        allowed_buy_types(risk_level)


def test_up_containment_merge():
    open_ = np.array([10.0, 10.0, 10.5, 11.5])
    high = np.array([10.0, 11.0, 10.5, 12.0])
    low = np.array([9.0, 9.5, 9.5, 11.0])
    close = np.array([10.0, 10.2, 10.1, 11.5])
    valid = np.ones(4, dtype=bool)

    merged = _merge_bars(open_, high, low, close, valid, 0)

    assert len(merged) == 3
    assert merged[1] == MergedBar(1, 2, 2, 10.0, 11.0, 9.5, 10.1, 1, 1)
    assert merged[1].open == 10.0
    assert merged[1].close == 10.1


def test_down_containment_merge():
    open_ = np.array([10.0, 10.0, 9.5, 9.4])
    high = np.array([10.0, 9.8, 9.7, 9.6])
    low = np.array([9.0, 8.8, 9.0, 8.6])
    close = np.array([10.0, 9.0, 9.1, 8.7])
    valid = np.ones(4, dtype=bool)

    merged = _merge_bars(open_, high, low, close, valid, 0)

    assert len(merged) == 3
    assert merged[1] == MergedBar(1, 2, 2, 10.0, 9.7, 8.8, 9.1, 2, 1)


def test_fractal_confirmation_lags_right_side():
    df = build([(-1, 2, 0), (1, 4, 0)])

    structure = analyze_chanlun_structure(df)

    assert [
        (item.kind, item.merged_index, item.raw_pos, item.confirm_pos, item.price)
        for item in structure.fractals
    ] == [("bottom", 1, 1, 3, 97.0)]
    assert structure.fractals[0].confirm_pos > structure.fractals[0].raw_pos

    truncated = analyze_chanlun_structure(df.iloc[:3])
    assert truncated.fractals == ()


def test_bi_requires_min_spacing():
    fractals = [
        Fractal("bottom", 0, 0, 2, 100.0),
        Fractal("top", 3, 3, 5, 110.0),
        Fractal("bottom", 7, 7, 9, 102.0),
    ]

    confirmed, pending = _build_bis(fractals, ChanLunConfig())

    assert confirmed == []
    assert pending is None


def test_bi_confirmation_and_pending_alignment():
    fractals = [
        Fractal("bottom", 0, 0, 2, 100.0),
        Fractal("top", 4, 4, 6, 110.0),
        Fractal("bottom", 8, 8, 10, 104.0),
    ]

    confirmed, pending = _build_bis(fractals, ChanLunConfig())

    assert len(confirmed) == 1
    assert confirmed[0].direction == "up"
    assert confirmed[0].start_merged == 0
    assert confirmed[0].end_merged == 4
    assert confirmed[0].start_price == 100.0
    assert confirmed[0].end_price == 110.0
    assert confirmed[0].finalized_pos == 10
    assert pending is not None
    assert pending.direction == "down"
    assert pending.end_merged == 8
    assert pending.end_price == 104.0
    assert pending.finalized_pos is None


def test_bi_extends_same_direction_endpoint():
    fractals = [
        Fractal("bottom", 0, 0, 2, 100.0),
        Fractal("top", 4, 4, 6, 110.0),
        Fractal("top", 7, 7, 9, 112.0),
        Fractal("bottom", 11, 11, 13, 104.0),
    ]

    confirmed, pending = _build_bis(fractals, ChanLunConfig())

    assert len(confirmed) == 1
    assert confirmed[0].end_merged == 7
    assert confirmed[0].end_pos == 7
    assert confirmed[0].end_price == 112.0
    assert confirmed[0].finalized_pos == 13
    assert pending is not None
    assert pending.start_merged == 7
    assert pending.start_price == 112.0
    assert pending.end_price == 104.0


def test_bi_ignores_less_extreme_same_direction_fractal():
    fractals = [
        Fractal("bottom", 0, 0, 2, 100.0),
        Fractal("top", 4, 4, 6, 110.0),
        Fractal("top", 7, 7, 9, 108.0),
        Fractal("bottom", 11, 11, 13, 104.0),
    ]

    confirmed, pending = _build_bis(fractals, ChanLunConfig())

    assert len(confirmed) == 1
    assert confirmed[0].end_merged == 4
    assert confirmed[0].end_price == 110.0
    assert pending is not None
    assert pending.start_merged == 4


def test_pivot_forms_and_extends_without_tightening():
    bis = [
        make_bi("up", 100.0, 110.0, 10, 0, 4),
        make_bi("down", 110.0, 104.0, 14, 4, 8),
        make_bi("up", 104.0, 108.0, 18, 8, 12),
        make_bi("down", 108.0, 105.0, 22, 12, 16),
        make_bi("up", 105.0, 112.0, 26, 16, 20),
        make_bi("down", 112.0, 109.2, 30, 20, 24),
    ]

    pivots = _build_pivots(bis, ChanLunConfig())

    assert len(pivots) == 1
    pivot = pivots[0]
    assert pivot.zg == pytest.approx(108.0)
    assert pivot.zd == pytest.approx(104.0)
    assert pivot.formed_pos == 18
    assert len(pivot.bis) == 5
    assert not pivot.active
    assert pivot.closed_pos == 30


def test_pivot_rejects_non_overlapping_window():
    bis = [
        make_bi("up", 100.0, 110.0, 10, 0, 4),
        make_bi("down", 110.0, 90.0, 14, 4, 8),
        make_bi("up", 90.0, 95.0, 18, 8, 12),
    ]

    assert _build_pivots(bis, ChanLunConfig()) == []


def test_divergence_requires_new_extreme_and_smaller_area():
    config = ChanLunConfig()
    hist = np.zeros(40, dtype=float)
    hist[2:11] = -2.0
    hist[12:21] = -0.5

    bis = (
        make_position_bi("down", 0, 10, 110.0, 100.0),
        make_position_bi("down", 11, 20, 105.0, 99.0),
    )
    diverged, ratio = _divergence(bis, 1, hist, config)
    assert diverged is True
    assert ratio == pytest.approx(0.25)

    bis = (
        make_position_bi("down", 0, 10, 110.0, 100.0),
        make_position_bi("down", 11, 20, 105.0, 101.0),
    )
    diverged, ratio = _divergence(bis, 1, hist, config)
    assert diverged is False
    assert ratio == pytest.approx(0.25)

    bis = (
        make_position_bi("down", 0, 10, 110.0, 100.0),
        make_position_bi("down", 11, 20, 105.0, 99.0),
    )
    flat = np.zeros(40, dtype=float)
    flat[12:21] = -1.0
    diverged, ratio = _divergence(bis, 1, flat, config)
    assert diverged is False
    assert ratio is None


def test_b1_fixture_without_close_confirmation_has_no_entry():
    out = generate_chanlun_signals(build(B1_SEGMENTS))

    assert out.index[out["entry_signal"]].tolist() == []
    assert out.loc[31, "b1_signal"] is np.False_
    assert not out.loc[31, "entry_signal"]
    assert out.loc[31, "divergence"]
    assert out.loc[31, "divergence_ratio"] == pytest.approx(0.1)
    assert out.loc[31, "confirmed_bi_end"] == 23

    assert not out.loc[43, "b2_signal"]
    assert not out.loc[43, "divergence"]
    assert out.loc[43, "divergence_ratio"] == pytest.approx(1.0)

    assert not out.loc[37, "divergence"]
    assert out.loc[37, "divergence_ratio"] == pytest.approx(1.0)
    assert not out.loc[23, "entry_signal"]
    assert not out.loc[23, "signal_type"]
    assert math.isnan(out.loc[19, "divergence_ratio"])


def test_b1_requires_close_near_current_down_bi_end():
    out = generate_chanlun_signals(b1_positive_frame())

    assert out.index[out["entry_signal"]].tolist() == [31]
    assert out.loc[31, "signal_type"] == "B1"
    assert out.loc[31, "b1_signal"]
    assert out.loc[31, "divergence"]
    assert out.loc[31, "stop_price"] == pytest.approx(92.7)
    assert out.loc[31, "take_profit_price"] == pytest.approx(93.6)
    assert not out.loc[43, "b2_signal"]
    assert not out.loc[43, "entry_signal"]

    boundary = b1_positive_frame()
    boundary.loc[31, "close"] = 96.0
    assert generate_chanlun_signals(boundary).loc[31, "b1_signal"]

    too_far = b1_positive_frame()
    too_far.loc[31, "close"] = 96.01
    out = generate_chanlun_signals(too_far)
    assert not out.loc[31, "b1_signal"]
    assert out.index[out["entry_signal"]].tolist() == []


def test_b2_requires_no_new_low_and_close_near_end_without_divergence():
    bis = [
        make_position_bi("down", 0, 10, 110.0, 100.0),
        make_position_bi("up", 11, 20, 100.0, 106.0),
        make_position_bi("down", 21, 30, 106.0, 101.0),
    ]

    result = flags(bis, close=101.3)
    assert result[1] is True
    assert result[0] is False
    assert result[6] is False

    assert flags(bis, close=101.36)[1] is True
    assert flags(bis, close=101.4)[1] is False

    equal_low = [
        make_position_bi("down", 0, 10, 110.0, 100.0),
        make_position_bi("up", 11, 20, 100.0, 106.0),
        make_position_bi("down", 21, 30, 106.0, 100.0),
    ]
    assert flags(equal_low, atr=10.0, close=100.0)[1] is False


def test_s2_requires_lower_high_and_close_near_end():
    bis = [
        make_position_bi("up", 0, 10, 100.0, 110.0),
        make_position_bi("down", 11, 20, 110.0, 102.0),
        make_position_bi("up", 21, 30, 102.0, 108.0),
    ]

    result = flags(bis, close=108.2)
    assert result[4] is True
    assert result[3] is False

    assert flags(bis, close=108.4)[4] is False


def test_s1_requires_close_near_current_up_bi_end():
    bis = [
        make_position_bi("up", 0, 10, 100.0, 110.0),
        make_position_bi("down", 11, 20, 110.0, 105.0),
        make_position_bi("up", 21, 30, 105.0, 115.0),
    ]
    hist = np.zeros(31, dtype=float)
    hist[1:11] = 2.0
    hist[22:31] = 0.5

    result = flags(bis, hist=hist, close=113.0)
    assert result[3] is True
    assert result[6] is True

    assert flags(bis, hist=hist, close=118.1)[3] is False


def test_b3_uses_last_closed_pivot_and_ignores_atr_breakout_buffer():
    bis = [
        make_position_bi("down", 0, 10, 112.0, 106.0),
        make_position_bi("up", 11, 20, 106.0, 112.0),
        make_position_bi("down", 21, 30, 112.0, 107.0),
        make_position_bi("up", 31, 40, 107.0, 120.0),
        make_position_bi("down", 41, 50, 120.0, 112.0),
    ]
    pivot = make_pivot(108.0, 105.0, bis[:3], formed_pos=30, closed_pos=41)

    result = flags(bis, pivots=[pivot], atr=100.0, close=113.0)
    assert result[2] is True

    active = make_pivot(108.0, 105.0, bis[:3], formed_pos=30, active=True)
    assert flags(bis, pivots=[active], atr=100.0, close=113.0)[2] is False

    includes_current = make_pivot(
        108.0, 105.0, bis, formed_pos=30, closed_pos=51
    )
    assert flags(bis, pivots=[includes_current], atr=100.0, close=113.0)[2] is False

    assert flags(bis, pivots=[pivot], atr=100.0, close=107.0)[2] is False

    breaks_below = [
        make_position_bi("down", 0, 10, 112.0, 106.0),
        make_position_bi("up", 11, 20, 106.0, 112.0),
        make_position_bi("down", 21, 30, 112.0, 107.0),
        make_position_bi("up", 31, 40, 107.0, 120.0),
        make_position_bi("down", 41, 50, 120.0, 105.0),
    ]
    assert flags(breaks_below, pivots=[pivot], atr=100.0, close=113.0)[2] is False


def test_s3_uses_last_closed_pivot():
    bis = [
        make_position_bi("up", 0, 10, 100.0, 108.0),
        make_position_bi("down", 11, 20, 108.0, 102.0),
        make_position_bi("up", 21, 30, 102.0, 106.0),
        make_position_bi("down", 31, 40, 106.0, 90.0),
        make_position_bi("up", 41, 50, 90.0, 98.0),
    ]
    pivot = make_pivot(108.0, 104.0, bis[:3], formed_pos=30, closed_pos=41)

    result = flags(bis, pivots=[pivot], atr=100.0, close=95.0)
    assert result[5] is True

    assert flags(bis, pivots=[pivot], atr=100.0, close=105.0)[5] is False


def test_b1_fixture_structure():
    df = build(B1_SEGMENTS)

    structure = analyze_chanlun_structure(df)

    assert [
        (item.kind, item.merged_index, item.raw_pos, item.confirm_pos, item.price)
        for item in structure.fractals
    ] == [
        ("top", 5, 5, 7, 107.0),
        ("bottom", 11, 11, 13, 99.0),
        ("top", 17, 17, 19, 107.0),
        ("bottom", 23, 23, 25, 93.0),
        ("top", 29, 29, 31, 101.0),
        ("bottom", 35, 35, 37, 93.0),
        ("top", 41, 41, 43, 101.0),
    ]
    assert [
        (item.direction, item.start_merged, item.end_merged, item.start_price,
         item.end_price)
        for item in structure.bis
    ] == [
        ("down", 5, 11, 107.0, 99.0),
        ("up", 11, 17, 99.0, 107.0),
        ("down", 17, 23, 107.0, 93.0),
        ("up", 23, 29, 93.0, 101.0),
        ("down", 29, 35, 101.0, 93.0),
    ]
    assert [
        (item.start_pos, item.end_pos, item.finalized_pos)
        for item in structure.bis
    ] == [(5, 11, 19), (11, 17, 25), (17, 23, 31), (23, 29, 37), (29, 35, 43)]
    for left, right in zip(structure.bis, structure.bis[1:]):
        assert left.direction != right.direction
        assert left.end_merged == right.start_merged
        assert right.end_merged - right.start_merged >= 4
        assert right.finalized_pos >= right.confirm_pos

    assert len(structure.pivots) == 1
    pivot = structure.pivots[0]
    assert pivot.zg == pytest.approx(107.0)
    assert pivot.zd == pytest.approx(99.0)
    assert pivot.formed_pos == 31
    assert pivot.active
    assert pivot.closed_pos is None
    assert len(pivot.bis) == 5

    pending = structure.pending_bi
    assert pending is not None
    assert pending.direction == "up"
    assert (pending.start_merged, pending.end_merged) == (35, 41)
    assert pending.end_price == pytest.approx(101.0)
    assert pending.finalized_pos is None


def test_b3_fixture_requires_post_pivot_up_breakout():
    df = build(B3_SEGMENTS)
    out = generate_chanlun_signals(df)
    structure = analyze_chanlun_structure(df)

    pivot = structure.pivots[-1]
    assert pivot.zg == pytest.approx(109.0)
    assert pivot.zd == pytest.approx(102.0)
    assert not pivot.active
    assert pivot.closed_pos == 63
    assert pivot.bis[-1].direction == "up"
    assert (pivot.bis[-1].start_merged, pivot.bis[-1].end_merged) == (36, 48)

    last_bi = structure.bis[-1]
    assert last_bi.direction == "down"
    assert (last_bi.start_merged, last_bi.end_merged) == (48, 53)
    assert last_bi.finalized_pos == 63
    assert last_bi.low == pytest.approx(pivot.zg + 1.0)

    assert not out.loc[63, "b3_signal"]
    assert out.index[out["entry_signal"]].tolist() == []


def test_b3_closed_pivot_fixture_skips_active_pivot():
    df = build(B3_CLOSED_SEGMENTS)
    out = generate_chanlun_signals(df)
    structure = analyze_chanlun_structure(df)

    assert len(df) == 80
    closed = structure.pivots[0]
    assert closed.zg == pytest.approx(116.0)
    assert closed.zd == pytest.approx(113.0)
    assert not closed.active
    active = structure.pivots[-1]
    assert active.zg == pytest.approx(127.0)
    assert active.zd == pytest.approx(117.0)
    assert active.active

    last_bi = structure.bis[-1]
    assert last_bi.direction == "down"
    assert last_bi.finalized_pos == 79
    assert last_bi.low == pytest.approx(117.0)
    assert last_bi.low > closed.zg

    assert out.index[out["entry_signal"]].tolist() == [79]
    assert out.loc[79, "signal_type"] == "B3"
    assert out.loc[79, "b3_signal"]
    assert out.loc[79, "stop_price"] == pytest.approx(116.7)
    assert out.loc[79, "take_profit_price"] == pytest.approx(126.6)
    close = float(df["close"].iloc[79])
    assert float(out.loc[79, "stop_price"]) < close < float(out.loc[79, "take_profit_price"])


def test_segment_requires_initial_three_bi_progression():
    up = [
        make_position_bi("up", 0, 5, 90.0, 110.0),
        make_position_bi("down", 6, 10, 110.0, 105.0),
        make_position_bi("up", 11, 15, 105.0, 108.0),
    ]
    assert _build_segments(up, ChanLunConfig()) == []

    down = [
        make_position_bi("down", 0, 5, 90.0, 70.0),
        make_position_bi("up", 6, 10, 70.0, 80.0),
        make_position_bi("down", 11, 15, 80.0, 75.0),
    ]
    assert _build_segments(down, ChanLunConfig()) == []


def test_segment_breaks_on_opposite_bi_and_shares_vertex():
    bis = [
        make_position_bi("up", 0, 5, 90.0, 110.0),
        make_position_bi("down", 6, 10, 110.0, 105.0),
        make_position_bi("up", 11, 15, 105.0, 120.0),
        make_position_bi("down", 16, 20, 120.0, 100.0),
        make_position_bi("up", 21, 25, 100.0, 108.0),
        make_position_bi("down", 26, 30, 108.0, 95.0),
    ]

    segments = _build_segments(bis, ChanLunConfig())

    assert [(item.direction, item.start_bi_index, item.end_bi_index) for item in segments] == [
        ("up", 0, 2),
        ("down", 3, 5),
    ]
    assert segments[0].end_pos == 15
    assert segments[1].start_pos == 16


def test_segment_ends_when_same_direction_bi_fails_to_extend():
    bis = [
        make_position_bi("up", 0, 5, 90.0, 110.0),
        make_position_bi("down", 6, 10, 110.0, 105.0),
        make_position_bi("up", 11, 15, 105.0, 120.0),
        make_position_bi("down", 16, 20, 120.0, 108.0),
        make_position_bi("up", 21, 25, 108.0, 115.0),
    ]

    segments = _build_segments(bis, ChanLunConfig())

    assert [(item.direction, item.start_bi_index, item.end_bi_index) for item in segments] == [
        ("up", 0, 2),
    ]


def test_risk_level_gates_entry_not_diagnostics():
    b3 = generate_chanlun_signals(build(B3_CLOSED_SEGMENTS), ChanLunConfig(risk_level=10))
    assert b3.loc[79, "b3_signal"]
    assert not b3.loc[79, "entry_signal"]
    assert not b3.loc[79, "signal_type"]
    assert math.isnan(b3.loc[79, "stop_price"])
    assert math.isnan(b3.loc[79, "take_profit_price"])

    b1 = generate_chanlun_signals(b1_positive_frame(), ChanLunConfig(risk_level=0))
    assert b1.loc[31, "b1_signal"]
    assert b1.loc[31, "signal_type"] == "B1"
    assert b1.loc[31, "entry_signal"]


@pytest.mark.parametrize("frame", [b1_positive_frame(), build(B3_CLOSED_SEGMENTS)])
def test_entry_prices_satisfy_stop_take_profit(frame):
    out = generate_chanlun_signals(frame)

    entries = out[out["entry_signal"]]
    assert not entries.empty
    for pos in entries.index:
        close = float(frame.loc[pos, "close"])
        stop = float(entries.loc[pos, "stop_price"])
        take_profit = float(entries.loc[pos, "take_profit_price"])
        assert math.isfinite(stop)
        assert math.isfinite(take_profit)
        assert stop < close < take_profit
        assert take_profit == pytest.approx(close + 2.0 * (close - stop))
        assert entries.loc[pos, "signal_type"] in {"B1", "B2", "B3"}


def test_output_schema_and_dtypes():
    out = generate_chanlun_signals(build(B1_SEGMENTS))

    assert list(out.columns) == list(_OUTPUT_COLUMNS)
    for column in _BOOL_COLUMNS:
        assert out[column].dtype == bool
    for column in _INT_COLUMNS:
        assert out[column].dtype == np.dtype("int64")
    for column in (
        "stop_price",
        "take_profit_price",
        "confirmed_bi_price",
        "confirmed_fractal_price",
        "pivot_zg",
        "pivot_zd",
        "divergence_ratio",
    ):
        assert out[column].dtype == np.dtype("float64")
    assert out.iloc[0]["confirmed_bi_end"] == -1
    assert out.iloc[0]["risk_level"] == 30


@pytest.mark.parametrize("length", [0, 1, 2, 3])
def test_short_inputs(length):
    df = build([(1, 3, 0)]).iloc[:length]
    out = generate_chanlun_signals(df)

    assert len(out) == length
    assert list(out.columns) == list(_OUTPUT_COLUMNS)
    assert not out["entry_signal"].any()
    assert out["confirmed_bi_end"].tolist() == [-1] * length


def test_empty_input_preserves_index():
    df = build([(1, 3, 0)]).iloc[:0]
    df.index = pd.Index([], dtype=object, name="tag")

    out = generate_chanlun_signals(df)

    assert out.shape == (0, len(_OUTPUT_COLUMNS))
    assert out.index.equals(df.index)
    assert list(out.columns) == list(_OUTPUT_COLUMNS)
    for column in _BOOL_COLUMNS:
        assert out[column].dtype == bool
    for column in _INT_COLUMNS:
        assert out[column].dtype == np.dtype("int64")


@pytest.mark.parametrize("column", ["trade_date", "open", "high", "low", "close"])
def test_missing_required_column_raises(column):
    df = build(B1_SEGMENTS).drop(columns=[column])

    with pytest.raises(ValueError, match="缺少必需列"):
        generate_chanlun_signals(df)


def test_nan_bar_is_skipped_without_crash():
    df = build(B1_SEGMENTS)
    df.loc[5, "high"] = np.nan

    out = generate_chanlun_signals(df)

    assert len(out) == len(df)
    assert out.loc[5, "confirmed_bi_end"] == -1
    assert not out.loc[5, "signal_type"]
    assert not out[list(_BOOL_COLUMNS)].isna().any().any()


def test_signal_generation_is_deterministic():
    df = build(B3_SEGMENTS)

    first = generate_chanlun_signals(df)
    second = generate_chanlun_signals(df)

    pd.testing.assert_frame_equal(first, second)


@pytest.mark.parametrize("length", [12, 20, 31, 40])
def test_future_bars_do_not_change_past_output(length):
    df = build(B1_SEGMENTS)
    full = generate_chanlun_signals(df)
    prefix = generate_chanlun_signals(df.iloc[:length])

    pd.testing.assert_frame_equal(prefix, full.iloc[:length])


def test_input_sorted_by_trade_date_and_index_labels_preserved():
    df = build(B3_SEGMENTS).sample(frac=1.0, random_state=7)
    sorted_df = df.sort_values("trade_date", kind="mergesort")

    out = generate_chanlun_signals(df)
    expected = generate_chanlun_signals(sorted_df)

    assert out.index.equals(sorted_df.index)
    pd.testing.assert_frame_equal(out, expected)


def test_input_frame_is_not_mutated():
    df = build(B1_SEGMENTS)
    before = df.copy(deep=True)

    generate_chanlun_signals(df)

    pd.testing.assert_frame_equal(df, before)


def test_scan_bars_limits_structure_window():
    df = build(B1_SEGMENTS)

    structure = analyze_chanlun_structure(df, ChanLunConfig(scan_bars=20))

    assert len(structure.merged_bars) == 20
    assert structure.merged_bars[0].start_pos == 28
    assert structure.merged_bars[-1].start_pos == 47

    full = generate_chanlun_signals(df)
    truncated = generate_chanlun_signals(df.iloc[:20])
    pd.testing.assert_frame_equal(truncated, full.iloc[:20])


def test_exit_signal_matches_diagnostic_or():
    frames = [
        b1_positive_frame(),
        build(B1_SEGMENTS),
        build(B3_CLOSED_SEGMENTS),
        build(B3_SEGMENTS),
    ]
    for frame in frames:
        out = generate_chanlun_signals(frame)
        expected = out["s1_signal"] | out["s2_signal"] | out["s3_signal"]
        assert (out["exit_signal"] == expected).all()
        entries = out[out["entry_signal"]]
        assert (entries["b1_signal"] | entries["b2_signal"] | entries["b3_signal"]).all()


def test_analyze_chanlun_matches_component_calls():
    df = build(B3_SEGMENTS)

    result = analyze_chanlun(df)
    signals = generate_chanlun_signals(df)
    structure = analyze_chanlun_structure(df)

    pd.testing.assert_frame_equal(result.signals, signals)
    assert result.structure == structure