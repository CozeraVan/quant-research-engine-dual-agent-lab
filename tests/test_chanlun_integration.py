from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from quant_research_engine.markets.ashare import AShareMarketProfile
from quant_research_engine.orchestration.incremental_state import SymbolState
from quant_research_engine.portfolio.single_symbol_vectorized import SingleSymbolVectorizedEngine
from quant_research_engine.security.yaml_guard import validate_strategy_yaml
from quant_research_engine.strategies.spec import StrategySpec


SAMPLE = Path("strategies/structural/chanlun_b1_b2_b3_daily.yaml")


def test_chanlun_yaml_uses_structural_contract():
    spec = StrategySpec.from_yaml(SAMPLE)
    assert spec.strategy_type == "chanlun_structure"
    assert spec.signal_expression == ""
    assert spec.chanlun["min_bi_bars"] == 5
    assert {f.logical_name for f in spec.factor_fields} == {"macd_hist", "atr"}
    verdict = validate_strategy_yaml(SAMPLE.read_text(encoding="utf-8"))
    assert verdict["ok"], verdict["issues"]


def test_expression_strategy_contract_unchanged():
    spec = StrategySpec.from_yaml("strategies/classic/classic_macd_12_26_9_golden_cross.yaml")
    assert spec.strategy_type == "expression"
    assert spec.chanlun is None


def _frame(closes: list[float]) -> pd.DataFrame:
    n = len(closes)
    return pd.DataFrame({
        "ts_code": ["000001.SZ"] * n,
        "trade_date": pd.bdate_range("2024-01-01", periods=n),
        "open": [10.0] * n,
        "high": np.maximum(closes, 10.0),
        "low": np.minimum(closes, 10.0),
        "close": closes,
        "macd_hist": [0.0] * n,
        "atr": [1.0] * n,
    })


def _patch_signals(monkeypatch, stop: float = 9.0):
    import quant_research_engine.strategies.chanlun as chanlun

    def fake_signals(frame, config):
        out = pd.DataFrame(index=frame.index)
        out["entry_signal"] = np.arange(len(frame)) == 0
        out["exit_signal"] = False
        out["stop_price"] = stop
        return out

    monkeypatch.setattr(chanlun, "generate_chanlun_signals", fake_signals)


def _run_structural(monkeypatch, closes: list[float]):
    _patch_signals(monkeypatch)
    from quant_research_engine.portfolio.single_symbol import SingleSymbolBacktestRequest

    request = SingleSymbolBacktestRequest(
        symbol="000001.SZ",
        initial_cash=100_000.0,
        entry_signal="",
        exit_signal=None,
        holding_days=0,
        chanlun_config={},
    )
    return SingleSymbolVectorizedEngine(AShareMarketProfile()).run(_frame(closes), request)


def test_structural_two_r_take_profit_uses_actual_entry_price(monkeypatch):
    result = _run_structural(monkeypatch, [10.0, 10.0, 12.0, 13.0])
    assert result.trades["exit_reason"].tolist() == ["structural_take_profit"]
    # 信号止损 9，T+1 实际入场 10，因此 2R 目标为 12，而非信号收盘价的 2R。
    assert result.trades.iloc[0]["entry_price"] == 10.0
    assert result.trades.iloc[0]["exit_date"] == pd.Timestamp("2024-01-04")


def test_structural_stop_is_caused_by_signal_and_executed_next_bar(monkeypatch):
    result = _run_structural(monkeypatch, [10.0, 10.0, 9.0, 8.0])
    assert result.trades["exit_reason"].tolist() == ["structural_stop"]
    assert result.trades.iloc[0]["exit_date"] == pd.Timestamp("2024-01-04")


def test_checkpoint_round_trip_preserves_structural_levels():
    state = SymbolState(
        cash=50.0,
        quantity=100,
        structural_stop_price=9.0,
        structural_take_profit_price=12.0,
    )
    restored = SymbolState.from_dict(state.to_dict())
    assert restored.structural_stop_price == 9.0
    assert restored.structural_take_profit_price == 12.0
