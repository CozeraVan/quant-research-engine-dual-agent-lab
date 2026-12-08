from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "video_package.py"
SPEC = importlib.util.spec_from_file_location("video_package", SCRIPT)
assert SPEC and SPEC.loader
video_package = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(video_package)
build_video_package = video_package.build_video_package
locate_artifacts = video_package.locate_artifacts


def _make_run(root: Path, run_id: str, *, nested: bool = True) -> Path:
    run = root / run_id
    artifacts = run / "artifacts"
    target = artifacts / run_id if nested else artifacts
    target.mkdir(parents=True)
    (run / "strategy.yaml").write_text("experiment:\n  name: demo\n", encoding="utf-8")
    (run / "request.json").write_text('{"cli_command":"secret"}', encoding="utf-8")
    (run / "stdout.log").write_text("internal", encoding="utf-8")
    (target / "strategy_performance.json").write_text(json.dumps({
        "date_start": "2009-01-05", "date_end": "2026-11-20",
        "strategy_total_return": 0.41, "benchmark_return": 0.88,
        "excess_return_vs_benchmark": -0.47, "total_trade_count": 12,
        "best_symbols": [{"symbol": "000001.SZ"}],
        "worst_symbols": [{"symbol": "000002.SZ"}],
    }), encoding="utf-8")
    for name in ("summary_metrics.json", "trade_analysis.json"):
        (target / name).write_text("{}", encoding="utf-8")
    for name in ("equity_curve.csv", "drawdown_curve.csv", "window_summary_Y.csv"):
        (target / name).write_text("trade_date\n2026-01-01\n", encoding="utf-8")
    (target / "summary.md").write_text("demo", encoding="utf-8")
    (target / "equity_curve_chart.png").write_bytes(b"png")
    for symbol in ("000001.SZ", "000002.SZ"):
        directory = target / symbol
        directory.mkdir()
        for name in ("orders.csv", "trades.csv", "equity_curve.csv", "summary.json"):
            (directory / name).write_text("symbol\n" + symbol, encoding="utf-8")
    return run


def test_locate_artifacts_supports_nested_and_flat(tmp_path: Path) -> None:
    nested = _make_run(tmp_path, "nested", nested=True)
    flat = _make_run(tmp_path, "flat", nested=False)
    assert locate_artifacts(nested) == nested / "artifacts" / "nested"
    assert locate_artifacts(flat) == flat / "artifacts"


def test_build_video_package_has_safe_manifest_and_symbol_files(tmp_path: Path) -> None:
    run = _make_run(tmp_path, "run-demo")
    output = tmp_path / "out"
    manifest = build_video_package(run, output, job_id=400)

    assert manifest["job_id"] == 400
    assert manifest["run_id"] == "run-demo"
    assert manifest["symbols"] == ["000001.SZ", "000002.SZ"]
    assert (output / "video_package.json").is_file()
    assert (output / "FILES.csv").is_file()
    assert (output / "strategy.yaml").is_file()
    assert (output / "000001.SZ" / "orders.csv").is_file()
    assert (output / "000002.SZ" / "trades.csv").is_file()
    assert not (output / "request.json").exists()
    assert not (output / "stdout.log").exists()
    text = (output / "FILES.csv").read_text(encoding="utf-8")
    assert "strategy_performance.json" in text and "orders.csv" in text


def test_build_video_package_rejects_nonempty_output(tmp_path: Path) -> None:
    run = _make_run(tmp_path, "run-demo")
    output = tmp_path / "out"
    output.mkdir()
    (output / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError):
        build_video_package(run, output)
