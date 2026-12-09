"""注册canonical因子的通用固定池时间外研究合同。"""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research_engine.evaluation.alpha191 import AlphaEvalConfig
from quant_research_engine.strategies.alpha191 import build_factor_rank_strategy
from quant_research_engine.strategies.spec import StrategySpec

ROOT = Path(__file__).resolve().parent.parent


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_generic_rank_builder_uses_registered_canonical():
    canonical = "factors.stock_daily_momentum_close.alpha_125d_000300"
    raw = build_factor_rank_strategy("alpha_125d_000300", canonical, direction="low")
    assert raw["data"]["factor_fields"] == {"alpha_125d_000300": canonical}
    assert raw["signal"] == {"entry": "alpha_125d_000300 < 0.2", "exit": "alpha_125d_000300 > 0.5"}
    assert StrategySpec.from_mapping(raw).holding_days == 10


def test_registered_factor_evaluation_honors_fixed_pool():
    from quant_research_engine.evaluation.factor_research import evaluate_registered_factors

    dates = pd.bdate_range("2025-01-01", periods=40)
    rows = []
    for index, code in enumerate(("000001.SZ", "600000.SH", "000002.SZ")):
        values = np.linspace(-1, 1, len(dates)) + index * 0.01
        close = 10 * np.cumprod(1 + np.roll(values, 1) * 0.01)
        close[0] = 10
        rows.extend({"ts_code": code, "trade_date": d, "close": c, "factor_x": v} for d, c, v in zip(dates, close, values))
    panel = pd.DataFrame(rows)

    class Store:
        seen_codes = None
        def load_daily_bars(self, *, ts_codes, start, end, fields):
            self.seen_codes = ts_codes
            return panel[["ts_code", "trade_date", *fields]].copy()
        def load_factor_history(self, *, ts_codes, field_requests, start, end):
            return panel[["ts_code", "trade_date", "factor_x"]].copy()

    store = Store()
    result = evaluate_registered_factors(
        store, {"factor_x": "factors.stock_daily_momentum_close.factor_x"},
        AlphaEvalConfig(date(2025, 1, 1), date(2025, 3, 1), ts_codes=["000001.SZ", "600000.SH", "000002.SZ"]),
    )
    assert store.seen_codes == ["000001.SZ", "600000.SH", "000002.SZ"]
    assert result[0]["factor"] == "factor_x"
    assert result[0]["canonical"] == "factors.stock_daily_momentum_close.factor_x"
    assert set(result[0]["rank_ic_by_horizon"]) == {"1", "3", "5", "10", "20"}
    assert result[0]["signal_thresholds"]["method"] == "train_pooled_q20_q50_q80"
    assert result[0]["signal_thresholds"]["high"]["entry"] > result[0]["signal_thresholds"]["high"]["exit"]


def test_campaign_accepts_canonical_without_alpha191_evaluator(tmp_path, monkeypatch):
    module = load_script("alpha191_campaign")
    codes = tmp_path / "codes.txt"
    codes.write_text("000001.SZ\n600000.SH\n", encoding="utf-8")
    canonical = "factors.stock_daily_momentum_close.alpha_125d_000300"
    monkeypatch.setattr(module, "create_store", lambda: object())
    monkeypatch.setattr(module, "close_store", lambda store: None)
    monkeypatch.setattr(module, "evaluate_alpha_factors", lambda *args: (_ for _ in ()).throw(AssertionError("不得走Alpha191专用评估")))
    monkeypatch.setattr(module, "evaluate_registered_factors", lambda store, factors, config: [{
        "factor": "alpha_125d_000300", "canonical": canonical, "mean_rank_ic": 0.06,
        "rank_ic_by_horizon": {"1": 0.04, "3": 0.05, "5": 0.06},
        "signal_thresholds": {"high": {"entry": 0.8, "exit": 0.5}, "low": {"entry": 0.2, "exit": 0.5}},
    }])

    class Result:
        status = "ok"
        error_message = ""

    def fake_run(yaml_path, config):
        target = config.output_base / yaml_path.stem
        (target / "backtest").mkdir(parents=True)
        (target / "research_run_manifest.json").write_text(json.dumps({"stages": {"backtest": "ok"}}))
        (target / "backtest" / "strategy_performance.json").write_text(json.dumps({"total_trade_count": 1}))
        return Result()

    monkeypatch.setattr(module, "run_single_strategy", fake_run)
    output = tmp_path / "campaign"
    rc = module.main([
        "--factors", canonical, "--codes-file", str(codes),
        "--train-start", "2024-01-01", "--train-end", "2024-12-31",
        "--test-start", "2025-01-01", "--test-end", "2025-12-31",
        "--output-dir", str(output),
    ])
    assert rc == 0
    assert json.loads((output / "request.json").read_text())["factors"] == [canonical]
    assert "alpha_125d_000300_low" not in json.loads((output / "summary.json").read_text())
    assert "alpha_125d_000300_high" in json.loads((output / "summary.json").read_text())
