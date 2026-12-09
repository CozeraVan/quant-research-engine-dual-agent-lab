"""固定池训练筛选与时间外研究驱动的合同测试。"""

from __future__ import annotations

import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

from quant_research_engine.evaluation.alpha191 import AlphaEvalConfig

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "alpha191_campaign.py"


def load_module():
    spec = importlib.util.spec_from_file_location("alpha191_campaign", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def row(factor: str, values: list[float]) -> dict:
    return {
        "factor": factor,
        "mean_rank_ic": values[2],
        "rank_ic_by_horizon": {str(h): value for h, value in zip((1, 3, 5), values)},
    }


def test_eval_config_accepts_fixed_universe():
    config = AlphaEvalConfig(date(2024, 1, 1), date(2024, 12, 31), ts_codes=["000001.SZ"])
    assert config.ts_codes == ["000001.SZ"]


def test_select_candidates_uses_training_ic_only_and_stable_tiebreak():
    module = load_module()
    rows = [
        row("alpha020", [-0.04, -0.05, -0.06]),
        row("alpha014", [-0.05, -0.06, -0.07]),
        row("alpha015", [0.04, -0.05, 0.06]),
        row("alpha016", [0.01, 0.02, 0.02]),
        row("alpha017", [0.09, 0.08, 0.08]),
    ]
    selected, audited = module.select_candidates(rows, min_abs_ic=0.03, max_selected=2)
    assert [item["factor"] for item in selected] == ["alpha017", "alpha014"]
    assert [item["direction"] for item in selected] == ["high", "low"]
    assert audited["alpha015"]["eligible"] is False
    assert audited["alpha016"]["eligible"] is False
    assert all("test" not in item for item in selected)


def test_validate_windows_rejects_overlap():
    module = load_module()
    with pytest.raises(ValueError, match="训练期结束必须早于"):
        module.validate_windows(date(2025, 1, 1), date(2025, 12, 31), date(2025, 12, 31), date(2026, 6, 1))


def test_summarize_backtests_marks_oos_gate_without_promoting_full_scale(tmp_path):
    module = load_module()
    for phase, total, excess, trades in (("train", 0.2, 0.1, 30), ("test", -0.05, -0.08, 20)):
        target = tmp_path / "alpha001_low" / phase / "backtest"
        target.mkdir(parents=True)
        (target / "strategy_performance.json").write_text(json.dumps({
            "strategy_total_return": total,
            "excess_return_vs_benchmark": excess,
            "total_trade_count": trades,
        }), encoding="utf-8")
    results = module.summarize_backtests(tmp_path, [{"factor": "alpha001", "direction": "low"}])
    assert results["alpha001_low"]["oos_gate"] == "rejected"
    assert results["alpha001_low"]["full_scale_allowed"] is False


def test_cli_writes_selection_before_running_any_backtest(tmp_path, monkeypatch):
    module = load_module()
    codes = tmp_path / "codes.txt"
    codes.write_text("000001.SZ\n600000.SH\n", encoding="utf-8")
    events = []
    monkeypatch.setattr(module, "create_store", lambda: object())
    monkeypatch.setattr(module, "close_store", lambda store: None)
    monkeypatch.setattr(module, "evaluate_alpha_factors", lambda store, factors, config: [row("alpha001", [0.04, 0.05, 0.06])])

    class Result:
        status = "ok"
        error_message = ""

    def fake_run(yaml_path, config):
        assert (config.output_base.parents[1] / "selection.json").exists()
        events.append((yaml_path.stem, config.start, config.end))
        target = config.output_base / yaml_path.stem / "backtest"
        target.mkdir(parents=True)
        (target / "strategy_performance.json").write_text(json.dumps({
            "strategy_total_return": 0.1,
            "excess_return_vs_benchmark": 0.02,
            "total_trade_count": 10,
        }), encoding="utf-8")
        return Result()

    monkeypatch.setattr(module, "run_single_strategy", fake_run)
    output = tmp_path / "campaign"
    rc = module.main([
        "--factors", "alpha001", "--codes-file", str(codes),
        "--train-start", "2024-01-01", "--train-end", "2024-12-31",
        "--test-start", "2025-01-01", "--test-end", "2025-12-31",
        "--output-dir", str(output),
    ])
    assert rc == 0
    assert len(events) == 2
    assert json.loads((output / "summary.json").read_text())["alpha001_high"]["oos_gate"] == "review_only"
    assert (output / "report.md").exists()


def _initial_campaign(module, tmp_path, monkeypatch, *, selected=True):
    codes = tmp_path / "codes.txt"
    codes.write_text("000001.SZ\n600000.SH\n", encoding="utf-8")
    monkeypatch.setattr(module, "create_store", lambda: object())
    monkeypatch.setattr(module, "close_store", lambda store: None)
    rows = [row("alpha001", [0.04, 0.05, 0.06])] if selected else []
    monkeypatch.setattr(module, "evaluate_alpha_factors", lambda store, factors, config: rows)

    class Result:
        status = "ok"
        error_message = ""

    def fake_run(yaml_path, config):
        target = config.output_base / yaml_path.stem
        (target / "backtest").mkdir(parents=True, exist_ok=True)
        (target / "research_run_manifest.json").write_text(json.dumps({"stages": {"backtest": "ok"}}), encoding="utf-8")
        (target / "backtest" / "strategy_performance.json").write_text(json.dumps({
            "strategy_total_return": 0.1, "excess_return_vs_benchmark": 0.02, "total_trade_count": 10,
        }), encoding="utf-8")
        return Result()

    monkeypatch.setattr(module, "run_single_strategy", fake_run)
    output = tmp_path / "campaign"
    argv = [
        "--factors", "alpha001", "--codes-file", str(codes),
        "--train-start", "2024-01-01", "--train-end", "2024-12-31",
        "--test-start", "2025-01-01", "--test-end", "2025-12-31",
        "--output-dir", str(output),
    ]
    assert module.main(argv) == 0
    return output, argv


def test_resume_reuses_locked_selection_and_skips_completed(tmp_path, monkeypatch, capsys):
    module = load_module()
    output, argv = _initial_campaign(module, tmp_path, monkeypatch)
    monkeypatch.setattr(module, "evaluate_alpha_factors", lambda *args: (_ for _ in ()).throw(AssertionError("不得重算IC")))
    monkeypatch.setattr(module, "create_store", lambda: (_ for _ in ()).throw(AssertionError("不得连接DB")))
    monkeypatch.setattr(module, "run_single_strategy", lambda *args: (_ for _ in ()).throw(AssertionError("完成阶段不得重跑")))
    assert module.main([*argv, "--resume"]) == 0
    logs = capsys.readouterr().out
    assert "SKIP" in logs
    assert "resume" in logs.lower()


def test_resume_rejects_changed_fixed_universe_before_db(tmp_path, monkeypatch):
    module = load_module()
    output, argv = _initial_campaign(module, tmp_path, monkeypatch, selected=False)
    monkeypatch.setattr(module, "create_store", lambda: (_ for _ in ()).throw(AssertionError("不得连接DB")))
    (tmp_path / "codes.txt").write_text("000001.SZ\n", encoding="utf-8")
    with pytest.raises(ValueError, match="请求参数与request.json不一致"):
        module.main([*argv, "--resume"])


def test_resume_rejects_tampered_selection(tmp_path, monkeypatch):
    module = load_module()
    output, argv = _initial_campaign(module, tmp_path, monkeypatch, selected=False)
    selection = json.loads((output / "selection.json").read_text())
    selection["selected"] = [{"factor": "alpha191", "direction": "high"}]
    (output / "selection.json").write_text(json.dumps(selection), encoding="utf-8")
    with pytest.raises(ValueError, match="selection.json哈希"):
        module.main([*argv, "--resume"])


def test_oos_gate_rejects_negative_absolute_return_despite_positive_excess(tmp_path):
    module = load_module()
    key = "alpha001_high"
    for phase, total, excess in (("train", 0.2, 0.1), ("test", -0.05, 0.08)):
        target = tmp_path / key / phase / key / "backtest"
        target.mkdir(parents=True)
        (target / "strategy_performance.json").write_text(json.dumps({
            "strategy_total_return": total, "excess_return_vs_benchmark": excess, "total_trade_count": 20,
        }), encoding="utf-8")
    result = module.summarize_backtests(tmp_path, [{"factor": "alpha001", "direction": "high"}])
    assert result[key]["oos_gate"] == "rejected"
