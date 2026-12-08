#!/usr/bin/env python3
"""Audit strategy-level return consistency without modifying backtest artifacts."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

TOLERANCE = 1e-6


def _artifacts(run_dir: Path) -> Path | None:
    artifacts = run_dir / "artifacts"
    nested = artifacts / run_dir.name
    if (nested / "strategy_performance.json").is_file():
        return nested
    if (artifacts / "strategy_performance.json").is_file():
        return artifacts
    if (run_dir / "strategy_performance.json").is_file():
        return run_dir
    return None


def _last_curve_row(path: Path) -> dict[str, str]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("empty equity curve")
    return rows[-1]


def audit_run(run_dir: Path) -> dict[str, Any]:
    artifacts = _artifacts(run_dir)
    result: dict[str, Any] = {"run_id": run_dir.name, "issues": []}
    if artifacts is None:
        result["issues"].append("missing_strategy_performance")
        return result
    performance = json.loads((artifacts / "strategy_performance.json").read_text(encoding="utf-8"))
    curve_path = artifacts / "equity_curve.csv"
    if not curve_path.is_file():
        result["issues"].append("missing_equity_curve")
        return result
    try:
        last = _last_curve_row(curve_path)
    except (OSError, ValueError):
        result["issues"].append("invalid_equity_curve")
        return result
    if "cumulative_return" not in last:
        result["issues"].append("missing_cumulative_return")
        return result

    expected = performance.get("strategy_total_return")
    try:
        curve_return = float(last["cumulative_return"])
    except (TypeError, ValueError):
        result["issues"].append("invalid_cumulative_return")
        return result
    result["performance_return"] = expected
    result["curve_return"] = curve_return
    if not isinstance(expected, (int, float)) or abs(curve_return - expected) > TOLERANCE:
        result["issues"].append("terminal_return_mismatch")

    benchmark = performance.get("benchmark_return")
    excess = performance.get("excess_return_vs_benchmark")
    if all(isinstance(value, (int, float)) for value in (expected, benchmark, excess)):
        if abs((expected - benchmark) - excess) > TOLERANCE:
            result["issues"].append("excess_return_mismatch")
    return result


def audit_roots(roots: list[Path]) -> dict[str, Any]:
    runs = []
    for root in roots:
        if not root.is_dir():
            continue
        for run_dir in sorted(root.iterdir()):
            if run_dir.is_dir() and _artifacts(run_dir) is not None:
                runs.append(audit_run(run_dir))
    failures = [item for item in runs if item["issues"]]
    return {
        "checked": len(runs),
        "failed": len(failures),
        "failures": failures,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="*", type=Path, default=[
        Path("/home/van/qre-outputs/gui-console/runs"),
        Path("/home/van/qre-outputs/gui-run"),
    ])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--strict", action="store_true", help="存在问题项时退出码为1")
    args = parser.parse_args(argv)
    report = audit_roots(args.roots)
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")
    return 1 if args.strict and report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
