from __future__ import annotations

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_return_curve_consistency.py"
SPEC = importlib.util.spec_from_file_location("audit_return_curve_consistency", SCRIPT)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def make_run(root: Path, *, curve_return: float, nested: bool = True) -> Path:
    run = root / "run-1"
    artifacts = run / "artifacts" / "run-1" if nested else run / "artifacts"
    artifacts.mkdir(parents=True)
    (artifacts / "strategy_performance.json").write_text(json.dumps({
        "strategy_total_return": 0.2,
        "benchmark_return": 0.1,
        "excess_return_vs_benchmark": 0.1,
    }), encoding="utf-8")
    (artifacts / "equity_curve.csv").write_text(
        "trade_date,total_equity,daily_return,cumulative_return\n"
        f"2026-01-01,100000,0,0\n2026-01-02,{100000 * (1 + curve_return)},0,{curve_return}\n",
        encoding="utf-8",
    )
    return run


def test_audit_run_detects_terminal_mismatch(tmp_path: Path):
    result = module.audit_run(make_run(tmp_path, curve_return=0.1))
    assert result["issues"] == ["terminal_return_mismatch"]


def test_audit_run_accepts_matching_curve(tmp_path: Path):
    result = module.audit_run(make_run(tmp_path, curve_return=0.2, nested=False))
    assert result["issues"] == []


def test_audit_run_detects_missing_cumulative_column(tmp_path: Path):
    run = make_run(tmp_path, curve_return=0.2)
    curve = run / "artifacts" / "run-1" / "equity_curve.csv"
    curve.write_text("trade_date,total_equity\n2026-01-01,100000\n", encoding="utf-8")
    result = module.audit_run(run)
    assert result["issues"] == ["missing_cumulative_return"]
