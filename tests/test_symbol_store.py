from datetime import date

import pytest

from quant_research_engine.data.symbol_store import SymbolStoreSynchronizer, qualified


def test_qualified_identifiers_fail_closed():
    assert qualified("backtest_store", "stock_daily") == "backtest_store.stock_daily"
    with pytest.raises(ValueError, match="unsafe SQL identifier"):
        qualified("factors;drop", "stock_daily")


def test_target_schema_cannot_overwrite_source():
    with pytest.raises(ValueError, match="isolated"):
        SymbolStoreSynchronizer("postgresql+psycopg:///tushare_data", "factors")


def test_unknown_dataset_rejected():
    with pytest.raises(ValueError, match="unsupported dataset"):
        SymbolStoreSynchronizer._source("factors.stock_daily_momentum_close")


def test_all_public_factor_catalog_tables_are_covered():
    import re
    from pathlib import Path
    from quant_research_engine.data.symbol_store import FACTOR_TABLES

    catalog = Path(__file__).resolve().parents[1] / "configs" / "factor_catalog_llm.txt"
    catalog_text = catalog.read_text(encoding="utf-8")
    tables = set(re.findall(r"factors\.(stock_daily_[a-z0-9_]+)", catalog_text))
    tables.update(re.findall(r"factors\.(_pit_financial_panel)\b", catalog_text))

    assert tables <= set(FACTOR_TABLES)
