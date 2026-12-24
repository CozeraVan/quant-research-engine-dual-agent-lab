"""分钟回测规则、信号白名单与撮合内核测试（A股 T+1 / 交易日持仓 / 费率 / 无前视）。"""

from __future__ import annotations

import pandas as pd
import pytest

from quant_research_engine.portfolio.minute_engine import (
    evaluate_minute_signal, simulate_minute_batch, simulate_minute_symbol,
)
from quant_research_engine.security.yaml_guard import validate_strategy_yaml
from quant_research_engine.strategies.minute_rules import (
    MINUTE_ALLOWED_FIELDS, minute_yaml_signal_exprs, validate_minute_expr,
)


def _mk_df(rows):
    """rows: [(time_str, open, close), ...]，附加固定高低与量额/复权列。"""
    df = pd.DataFrame(rows, columns=["trade_time", "open", "close"])
    df["high"] = df[["open", "close"]].max(axis=1)
    df["low"] = df[["open", "close"]].min(axis=1)
    df["vol"] = 1000.0
    df["amount"] = 10000.0
    return df


SAMPLE_MA_YAML = """experiment:
  name: minute_ma_cross
data:
  market_fields: [open, high, low, close, vol, amount]
signal:
  entry: "close.rolling(5).mean() > close.rolling(20).mean() and close.rolling(5).mean().shift(1) <= close.rolling(20).mean().shift(1)"
  exit: "close.rolling(5).mean() < close.rolling(20).mean()"
holding:
  max_holding_days: 3
evaluation:
  forward_return_horizons: [1]
"""


def test_minute_expr_whitelist_and_lookahead_guards():
    assert validate_minute_expr("close.rolling(5).mean() > close.rolling(20).mean()")
    assert validate_minute_expr("close.ewm(span=12).mean() > close.ewm(span=26).mean() and vol > 1000")
    for bad in (
        "close.shift(-1) > open",
        "close.ewm(span=-5).mean() > open",
        "close.rolling(0).mean() > open",
        "close.bfill() > open",
        "close.mean() > 10",
        "ema_5 > ema_20",
        "rsi_14 < 30",
        "__import__('os').system('ls')",
        "close.tz_convert(None) > 0",
        "close",
    ):
        with pytest.raises(ValueError):
            validate_minute_expr(bad)


def test_sample_yaml_passes_platform_guard_and_minute_rules():
    import yaml

    verdict = validate_strategy_yaml(SAMPLE_MA_YAML)
    assert verdict["ok"], verdict
    entry, exit_ = minute_yaml_signal_exprs(yaml.safe_load(SAMPLE_MA_YAML))
    validate_minute_expr(entry)
    validate_minute_expr(exit_)


def test_signal_evaluates_ma_chain_exactly():
    df = _mk_df([(f"2026-12-0{d} 09:30", 10.0 + d, 10.0 + d) for d in range(1, 6)])
    ser = evaluate_minute_signal(df, "close.rolling(2).mean() > close")
    # 递增价格序列：2 日均线永远低于当日收盘 → 全 False；大于当日开盘（=收盘）也 False；翻转测试：
    ser2 = evaluate_minute_signal(df, "close.rolling(2).mean() < close")
    assert list(ser) == [False] * 5
    assert list(ser2) == [False, True, True, True, True]


def test_a_share_t_plus_one_forbids_same_day_exit_even_on_exit_signal():
    # 2 个交易日，每天 3 根 bar；第 1 天 09:30 触发买入（09:31 bar 开盘买），第 1 天 09:31 立即触发卖出信号
    rows = [
        ("2026-12-07 09:30", 10.0, 10.0),
        ("2026-12-07 09:31", 11.0, 11.0),
        ("2026-12-07 09:32", 12.0, 12.0),
        ("2026-12-08 09:30", 13.0, 13.0),
        ("2026-12-08 09:31", 13.5, 13.5),
        ("2026-12-08 09:32", 14.0, 14.0),
    ]
    df = _mk_df(rows)
    entry_ser = pd.Series([True, False, False, False, False, False])
    exit_ser = pd.Series([False, True, True, True, False, False])  # 第 1 天就想卖 + 第 2 天首根 09:30 收盘再次触发卖出
    out = simulate_minute_symbol(
        df, "000001.SZ", entry_ser, exit_ser, initial_cash=100000,
        comm_rate=0.0003, min_commission=5.0, stamp_tax=0.0005,
    )
    assert len(out["trades"]) == 1
    t = out["trades"][0]
    assert t["entry_label"] == "2026-12-07 09:31"  # T bar 信号，T+1 bar（09:31）开盘价 11.0 成交
    assert t["entry_price"] == 11.0
    # 卖出绝不能发生在 2026-12-07（当日 T+0 回转），只能在下一交易日 2026-12-08 执行
    assert t["exit_label"] == "2026-12-08 09:31"  # 第 2 天 09:30 收盘才允许发平仓信号 → 09:31 bar 开盘成交


def test_holding_days_counts_trading_days_not_bars_and_next_bar_open():
    # 10 根 bar 全在买入后连续 2 个交易日；max_holding_days=1 表示满 1 个交易日后下一分钟 bar 卖
    rows = []
    for d in ("2026-12-07", "2026-12-08"):
        for hhmm in ("09:30", "09:31", "09:32", "09:33", "09:34"):
            rows.append((f"{d} {hhmm}", 10.0, 10.0))
    df = _mk_df(rows)
    es = pd.Series([True] + [False] * 9)
    xs = pd.Series([False] * 10)
    out = simulate_minute_symbol(df, "000001.SZ", es, xs, initial_cash=100000, max_holding_days=1,
                                 comm_rate=0.0, min_commission=0.0, stamp_tax=0.0)
    t = out["trades"][0]
    assert t["entry_label"] == "2026-12-07 09:31"
    # 持有满 1 个交易日后在第 2 天首根可判定 bar（09:30）收盘生成卖单 → 09:31 开盘价卖出，绝不可能是 5 根 bar 就卖
    assert t["exit_label"] == "2026-12-08 09:31"


def test_min_commission_stamp_tax_and_batch_payload_alignment():
    rows = []
    for d in ("2026-12-07", "2026-12-08"):
        for hhmm in ("09:30", "09:31", "09:32"):
            rows.append((f"{d} {hhmm}", 10.0, 10.0))
    df = _mk_df(rows)
    # 手工构造 1 笔固定 100 股买入（价格 10 元→成交额 1000，佣金率万 3 = 0.3 元 <5 元，应按 5 元最低佣金收）
    es = pd.Series([True] + [False] * 5)
    xs = pd.Series([False] * 5)
    # 强制 qty 为 100：设置 initial_cash=1000+ 并限制？默认全仓会买约 99 手（9900/10=9900股？1000元只买1手100股）
    out = simulate_minute_symbol(df, "000001.SZ", es, xs, initial_cash=1050.0, comm_rate=0.0003,
                                 min_commission=5.0, stamp_tax=0.001, stop_loss_pct=0.01, max_holding_days=1)
    assert len(out["trades"]) == 1
    t = out["trades"][0]
    assert t["quantity"] == 100  # 1050 元按 10 元/股买 1 手，其余现金留存
    # 买：1000 + 5 佣金 = 1005；卖价：次日 10 元（stop_loss 或到期）→ 卖毛 1000，卖佣金 5，印花税 1 元 → 回款 994；净亏 11 元
    assert t["net_pnl"] == pytest.approx(-11.0, abs=1e-3)

    batch = simulate_minute_batch({"000001.SZ": df, "600000.SH": df}, entry_expr="close > 9 and close.shift(1) < 10",
                                  exit_expr="close < 9", initial_cash=100000, max_holding_days=1, benchmark_return=0.02)
    s = batch["summary"]
    cd = batch["chart_data"]
    assert s["timeframe"] == "1m" and s["symbol_count"] == 2
    assert cd["metrics"]["timeframe"] == "1m"
    assert len(cd["dates"]) == len(cd["cumret"]) == len(cd["equity"]) == len(cd["drawdown_pct"])
    assert cd["dates"][-1].endswith("09:32") or len(cd["dates"][0]) == 16
    assert s["benchmark_return"] == 0.02 and s["excess_return_vs_benchmark"] is not None
    assert isinstance(s["symbol_stats"], list) and len(s["symbol_stats"]) == 2
    # trades.points 的 entry_date/exit_date 都能在曲线 dates 找到（保证结果页区间掩码不丢数据）
    idx = set(cd["dates"])
    for p in cd["trades"]["points"]:
        assert p["entry_date"] in idx and p["exit_date"] in idx
