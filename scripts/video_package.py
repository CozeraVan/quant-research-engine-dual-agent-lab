#!/usr/bin/env python3
"""Build a compact, video-oriented package from an existing full backtest.

The source result is never modified. Internal requests, logs and database
connection details are deliberately excluded from the generated package.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_RUNS_ROOT = Path("/home/van/qre-outputs/gui-console/runs")
DEFAULT_OUTPUT_ROOT = Path("/home/van/qre-outputs/video_packages")

AGGREGATE_FILES = {
    "strategy_performance.json": ("策略指标", "总收益、基准、超额、回撤、胜率、成本及最佳/最差股票"),
    "summary_metrics.json": ("横截面指标", "逐股收益分布、盈亏股票比例与交易计数"),
    "trade_analysis.json": ("交易分析", "平均盈亏、盈亏比、极值和交易分布"),
    "summary.md": ("文字报告", "回测结果文字摘要"),
    "equity_curve.csv": ("组合曲线", "逐日组合权益、日收益与累计收益"),
    "drawdown_curve.csv": ("组合曲线", "逐日回撤序列"),
    "equity_curve_chart.png": ("现成图片", "策略收益曲线"),
    "drawdown_curve_chart.png": ("现成图片", "策略回撤曲线"),
    "window_summary_Y.csv": ("区间统计", "年度收益汇总"),
    "window_summary_Q.csv": ("区间统计", "季度收益汇总"),
    "window_summary_M.csv": ("区间统计", "月度收益汇总"),
    "symbol_performance.csv": ("逐股排名", "逐股收益、交易、胜率与行业表现"),
    "summary.csv": ("逐股排名", "逐股回测摘要"),
}
SYMBOL_FILES = {
    "summary.json": "个股最终权益、收益、成本、交易数与胜率",
    "equity_curve.csv": "个股逐日权益曲线",
    "orders.csv": "个股委托成交记录，用于标注买卖点",
    "trades.csv": "个股已平仓交易与逐笔盈亏",
    "failed_orders.csv": "个股未成交订单及原因",
}
METRIC_KEYS = (
    "date_start", "date_end", "strategy_total_return", "benchmark_code",
    "benchmark_name", "benchmark_return", "excess_return_vs_benchmark",
    "max_drawdown", "win_rate", "total_trade_count", "traded_symbol_count",
    "symbol_count", "total_cost", "return_curve_basis",
)


def locate_artifacts(run_dir: Path) -> Path:
    """Return the aggregate artifact directory for nested or legacy flat runs."""
    artifacts = run_dir / "artifacts"
    nested = artifacts / run_dir.name
    if (nested / "equity_curve.csv").is_file():
        return nested
    if (artifacts / "equity_curve.csv").is_file():
        return artifacts
    raise FileNotFoundError(f"未找到组合 equity_curve.csv：{run_dir}")


def build_video_package(
    run_dir: Path,
    output_dir: Path,
    *,
    job_id: int | None = None,
    symbols: list[str] | None = None,
) -> dict[str, Any]:
    """Copy video-relevant data and write a safe manifest plus file guide."""
    run_dir = run_dir.resolve()
    output_dir = output_dir.resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"输出目录非空，拒绝覆盖：{output_dir}")
    artifacts = locate_artifacts(run_dir)
    performance = json.loads((artifacts / "strategy_performance.json").read_text(encoding="utf-8"))
    selected = list(symbols or [])
    if not selected:
        for key in ("best_symbols", "worst_symbols"):
            for item in performance.get(key) or []:
                symbol = str(item.get("symbol") or "")
                if symbol and symbol not in selected:
                    selected.append(symbol)
    output_dir.mkdir(parents=True, exist_ok=True)

    files: list[dict[str, str]] = []

    def copy(source: Path, relative: str, category: str, description: str) -> None:
        if not source.is_file():
            return
        destination = output_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        files.append({"path": relative, "category": category, "description": description})

    for name, (category, description) in AGGREGATE_FILES.items():
        copy(artifacts / name, name, category, description)
    copy(run_dir / "strategy.yaml", "strategy.yaml", "策略定义", "实际执行的策略表达式与参数")
    for symbol in selected:
        for name, description in SYMBOL_FILES.items():
            copy(artifacts / symbol / name, f"{symbol}/{name}", "个股明细", f"{symbol}：{description}")

    manifest = {
        "schema_version": "qre-video-package-v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "job_id": job_id,
        "run_id": run_dir.name,
        "metrics": {key: performance.get(key) for key in METRIC_KEYS},
        "symbols": selected,
        "files": files,
        "notes": [
            "收益率字段为小数，0.412014表示41.2014%。",
            "未包含request.json、运行日志、数据库连接信息或内部执行路径。",
            "完整原始回测产物未被修改；本目录是视频制作精选副本。",
        ],
    }
    (output_dir / "video_package.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    with (output_dir / "FILES.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["path", "category", "description"])
        writer.writeheader()
        writer.writerows(files)
    return manifest


def _resolve_job_run_id(job_id: int, base_url: str) -> str:
    url = f"{base_url.rstrip('/')}/api/results/{job_id}/chart-data"
    with urllib.request.urlopen(url, timeout=60) as response:
        payload = json.load(response)
    run_id = str(payload.get("run_id") or "").strip()
    if not run_id:
        raise RuntimeError(f"Job {job_id} 未返回 run_id")
    return run_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--run-id", help="本地完整回测Run ID")
    source.add_argument("--job-id", type=int, help="公网Job ID，用于解析本地Run ID")
    parser.add_argument("--runs-root", type=Path, default=DEFAULT_RUNS_ROOT)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT_ROOT)
    parser.add_argument("--output", type=Path, help="显式输出目录；必须为空或不存在")
    parser.add_argument("--symbols", nargs="*", help="个股代码；缺省包含最佳/最差股票")
    parser.add_argument("--base-url", default="https://aguhuice.com")
    args = parser.parse_args(argv)

    run_id = args.run_id or _resolve_job_run_id(args.job_id, args.base_url)
    output = args.output or args.output_root / (f"job-{args.job_id}" if args.job_id else run_id)
    manifest = build_video_package(
        args.runs_root / run_id, output, job_id=args.job_id, symbols=args.symbols,
    )
    print(json.dumps({"ok": True, "output": str(output), "files": len(manifest["files"]),
                      "symbols": manifest["symbols"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
