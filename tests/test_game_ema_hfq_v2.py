from __future__ import annotations

import pytest

from quant_research_engine.game.factors import (
    DEFAULT_CANONICALS, default_canonicals, price_scaled_canonicals,
)


LEGACY = "factors.stock_daily_overlap_close.ema_250"
VERSIONED = "factors.stock_daily_overlap_close.ema_250_hfq_v2"


def test_game_ema250_defaults_to_legacy_for_historical_compatibility(monkeypatch):
    monkeypatch.delenv("QRE_GAME_EMA250_CANONICAL", raising=False)
    assert default_canonicals() == DEFAULT_CANONICALS
    assert LEGACY in default_canonicals()
    assert VERSIONED not in default_canonicals()


def test_game_ema250_explicit_gray_switch_uses_versioned_column(monkeypatch):
    monkeypatch.setenv("QRE_GAME_EMA250_CANONICAL", VERSIONED)
    selected = default_canonicals()
    assert VERSIONED in selected
    assert LEGACY not in selected
    assert price_scaled_canonicals([VERSIONED]) == {VERSIONED: True}


def test_game_ema250_rejects_arbitrary_gray_column(monkeypatch):
    monkeypatch.setenv("QRE_GAME_EMA250_CANONICAL", "factors.untrusted.value")
    with pytest.raises(ValueError, match="QRE_GAME_EMA250_CANONICAL"):
        default_canonicals()
