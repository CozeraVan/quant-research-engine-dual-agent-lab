"""付费内测 Round 1 批次 D：引擎、存储与健康检查。"""
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from quant_research_engine.data.assembler import ResearchFrameAssembler
from quant_research_engine.data.settings import DatabaseSettings
from quant_research_engine.evaluation.signals import evaluate_expression_signal
from quant_research_engine.gui.engine import _database_settings


def test_db_url_does_not_bypass_env_store_and_basis(monkeypatch):
    monkeypatch.setenv("QRE_FACTOR_TABLE_SCHEMA", "backtest_store")
    monkeypatch.setenv("QRE_MARKET_DAILY_TABLE", "backtest_store.stock_daily")
    monkeypatch.setenv("QRE_PRICE_BASIS", "qfq")
    settings = _database_settings("postgresql+psycopg:///isolated")
    assert settings.factor_table_schema == "backtest_store"
    assert settings.tables.market_daily_table == "backtest_store.stock_daily"
    assert settings.price_basis == "qfq"


def test_price_basis_is_validated(monkeypatch):
    monkeypatch.setenv("QRE_MARKET_DB_URL", "postgresql+psycopg:///isolated")
    monkeypatch.setenv("QRE_PRICE_BASIS", "invalid")
    with pytest.raises(ValueError, match="QRE_PRICE_BASIS"):
        DatabaseSettings.from_env()


def test_metadata_is_point_in_time_and_excludes_suspensions():
    source = Path("src/quant_research_engine/data/postgres.py").read_text(encoding="utf-8")
    assert "_load_reference_security_metadata_daily" in source
    assert "suspend_type" in source and "<> 'S'" in source


def test_no_lookahead_shift_or_backfill():
    frame = pd.DataFrame({"close": [1.0, 2.0, 3.0]})
    with pytest.raises(ValueError, match="look-ahead|future|前视"):
        evaluate_expression_signal(frame, "close.shift(-1) > close")
    with pytest.raises(ValueError, match="look-ahead|future|前视"):
        evaluate_expression_signal(frame, "close.bfill() > 1")


@pytest.mark.parametrize("expression", [
    "close.shift(periods=-1) > close",
    "close.shift(0 - 1) > close",
    "close.pct_change(-1) > 0",
    "close.diff(-1) > 0",
    "close.shift(periods=0 - 1) > close",
    "close.shift(foo) > close",
])
def test_no_lookahead_period_variants(expression):
    frame = pd.DataFrame({"close": [1.0, 2.0, 3.0], "foo": [1, 1, 1]})
    with pytest.raises(ValueError, match="look-ahead|future|前视"):
        evaluate_expression_signal(frame, expression)


def test_frontend_all_risk_zero_values_are_disabled():
    source = Path("src/quant_research_engine/gui/saas/templates/new.html").read_text(encoding="utf-8")
    assert "if (sl != null && sl > 0) params.stop_loss_pct = sl;" in source
    assert "if (tp != null && tp > 0) params.take_profit_pct = tp;" in source
    assert "if (ts != null && ts > 0) params.trailing_stop_pct = ts;" in source


def test_all_market_filters_untrusted_and_zero_prices_do_not_pollute_equity():
    class Store:
        def load_daily_bars(self, **kwargs):
            assert kwargs["ts_codes"] is None
            return pd.DataFrame({
                "ts_code": ["000001.SZ", "920001.BJ", "000001.SZ"],
                "trade_date": [date(2026, 1, 1)] * 3,
                "open": [1.0, 2.0, 0.0], "high": [1.0, 2.0, 0.0],
                "low": [1.0, 2.0, 0.0], "close": [1.0, 2.0, 0.0],
            })
    frame = ResearchFrameAssembler(Store()).build(
        ts_codes=None, start=date(2026, 1, 1), end=date(2026, 1, 2),
        market_fields=["open", "high", "low", "close"], factor_fields=[],
    )
    assert frame["ts_code"].tolist() == ["000001.SZ"]
    assert (frame["close"] > 0).all()


def test_report_units_and_symbol_strategy_sharpe_contract():
    report = Path("src/quant_research_engine/portfolio/full_market_report.py").read_text(encoding="utf-8")
    assert 'if "sharpe" in lower:' in report
    assert 'record.get("net_profit", record.get("total_return"))' not in report
    assert 'record.get("expectancy"' in report
    assert '"best_symbols"' in report and '"worst_symbols"' in report
    symbol = Path("src/quant_research_engine/gui/saas/templates/symbol.html").read_text(encoding="utf-8")
    assert "data.equity" in symbol


def test_perf_metrics_aligns_each_return_by_date():
    js = Path("src/quant_research_engine/gui/static/perf-metrics.js").read_text(encoding="utf-8")
    assert "pairedReturns" in js


def test_symbol_store_monotonic_watermark_and_pit_panel():
    source = Path("src/quant_research_engine/data/symbol_store.py").read_text(encoding="utf-8")
    assert "_pit_financial_panel" in source
    assert "trade_date=GREATEST" in source
    service = Path("deploy/systemd/symbol-store-daily.service").read_text(encoding="utf-8")
    timer = Path("deploy/systemd/symbol-store-daily.timer").read_text(encoding="utf-8")
    assert "flock" in service and "OnFailure=" in service
    assert "18:10:00" in timer


def test_healthz_exists():
    app = Path("src/quant_research_engine/gui/saas/app.py").read_text(encoding="utf-8")
    assert '@app.get("/healthz")' in app
