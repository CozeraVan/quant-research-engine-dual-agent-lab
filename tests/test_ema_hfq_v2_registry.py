from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("gen_factor_registry", ROOT / "scripts" / "gen_factor_registry.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_ema_hfq_v2_registry_is_distinct_price_scaled_overlay():
    registry = MODULE.build_registry({
        "stock_daily_overlap_close": ["ema_250", "ema_250_hfq_v2"],
    })
    entries = {item["column"]: item for item in registry["factors"]}
    legacy = entries["ema_250"]
    versioned = entries["ema_250_hfq_v2"]

    assert versioned["canonical"] == "factors.stock_daily_overlap_close.ema_250_hfq_v2"
    assert versioned["zh"] == "指数移动均线·HFQv2"
    assert versioned["params"] == {"period": 250}
    assert versioned["family"] == "ema_hfq_v2"
    assert versioned["display"]["chart_type"] == "overlay"
    assert versioned["display"]["axis"] == "price"
    assert versioned["aliases"] == ["ema_250_hfq_v2", "250日指数移动均线·HFQv2"]
    assert legacy["canonical"] == "factors.stock_daily_overlap_close.ema_250"
    assert "HFQv2" not in legacy["zh"]
