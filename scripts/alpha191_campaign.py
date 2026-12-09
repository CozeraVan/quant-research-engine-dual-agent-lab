#!/usr/bin/env python3
"""固定股票池的 Alpha191 训练期筛选与时间外回测。

示例：
  uv run python scripts/alpha191_campaign.py \
    --factors alpha014,alpha020 --codes-file .tmp/codes.txt \
    --train-start 2024-11-01 --train-end 2025-10-31 \
    --test-start 2025-11-01 --test-end 2026-10-30 \
    --output-dir .tmp/alpha191-campaign

只支持显式固定股票池。selection.json 在任何回测前落盘；测试期结果不参与
候选重选。review_only 也只表示值得人工复核，绝不自动放行全市场回测。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from quant_research_engine.data.postgres import PostgresDataStore  # noqa: E402
from quant_research_engine.data.settings import DatabaseSettings  # noqa: E402
from quant_research_engine.evaluation.alpha191 import (  # noqa: E402
    FORWARD_HORIZONS,
    PRIMARY_HORIZON,
    AlphaEvalConfig,
    evaluate_alpha_factors,
)
from quant_research_engine.evaluation.factor_research import evaluate_registered_factors  # noqa: E402
from quant_research_engine.gui.factor_registry import load_registry  # noqa: E402
from quant_research_engine.orchestration.batch_runner import (  # noqa: E402
    BatchRunConfig,
    run_single_strategy,
)
from quant_research_engine.strategies.alpha191 import (  # noqa: E402
    build_alpha191_rank_strategy,
    build_factor_rank_strategy,
)

METRICS = (
    "strategy_total_return", "benchmark_return", "excess_return_vs_benchmark",
    "max_drawdown", "win_rate", "total_trade_count", "traded_symbol_count",
    "sharpe", "positive_symbol_rate",
)


def validate_windows(train_start: date, train_end: date, test_start: date, test_end: date) -> None:
    if train_start >= train_end or test_start >= test_end:
        raise ValueError("每个窗口的开始日期必须早于结束日期")
    if train_end >= test_start:
        raise ValueError("训练期结束必须早于时间外测试期开始，且两窗口不得相接或重叠")


def select_candidates(
    rows: list[dict[str, Any]], *, min_abs_ic: float = 0.03, max_selected: int = 2,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """仅用训练期1/3/5日IC定方向和排序，结果与输入顺序无关。"""
    audited: dict[str, dict[str, Any]] = {}
    eligible: list[dict[str, Any]] = []
    for source in rows:
        item = dict(source)
        values = item.get("rank_ic_by_horizon") or {}
        early = [values.get(str(h)) for h in (1, 3, 5)]
        primary = values.get(str(PRIMARY_HORIZON), item.get("mean_rank_ic"))
        valid = primary is not None and math.isfinite(float(primary)) and all(
            value is not None and math.isfinite(float(value)) for value in early
        )
        direction = "high" if valid and float(primary) > 0 else "low" if valid else None
        consistent = bool(valid and all(float(value) * float(primary) > 0 for value in early))
        strength = abs(float(primary)) if valid else 0.0
        item.update({
            "direction": direction,
            "early_consistent": consistent,
            "eligible": bool(valid and consistent and strength >= min_abs_ic),
            "selected": False,
        })
        audited[item["factor"]] = item
        if item["eligible"]:
            eligible.append(item)
    eligible.sort(key=lambda item: (-abs(float(item["rank_ic_by_horizon"][str(PRIMARY_HORIZON)])), item["factor"]))
    selected = eligible[:max_selected]
    for item in selected:
        item["selected"] = True
        audited[item["factor"]]["selected"] = True
    return selected, audited


def create_store():
    return PostgresDataStore(DatabaseSettings.from_env())


def close_store(store) -> None:
    close = getattr(store, "close", None)
    if callable(close):
        close()


def _json_default(value):
    if hasattr(value, "item"):
        return value.item()
    if isinstance(value, (date, datetime, Path)):
        return str(value)
    raise TypeError(f"不可序列化类型：{type(value).__name__}")


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=_json_default) + "\n", encoding="utf-8")


def summarize_backtests(output_dir: Path, selected: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    summary: dict[str, dict[str, Any]] = {}
    for candidate in selected:
        key = f"{candidate['factor']}_{candidate['direction']}"
        result: dict[str, Any] = {"full_scale_allowed": False}
        for phase in ("train", "test"):
            perf_path = output_dir / key / phase / key / "backtest" / "strategy_performance.json"
            if not perf_path.exists():
                result[phase] = {"status": "missing"}
                continue
            perf = json.loads(perf_path.read_text(encoding="utf-8"))
            result[phase] = {name: perf.get(name) for name in METRICS}
            result[phase]["status"] = "ok"
        train, test = result.get("train", {}), result.get("test", {})
        passed = (
            train.get("status") == "ok"
            and (train.get("strategy_total_return") or 0) > 0
            and test.get("status") == "ok"
            and (test.get("total_trade_count") or 0) > 0
            and (test.get("strategy_total_return") or 0) > 0
            and test.get("excess_return_vs_benchmark") is not None
            and test["excess_return_vs_benchmark"] > 0
        )
        result["oos_gate"] = "review_only" if passed else "rejected"
        summary[key] = result
    return summary


def write_report(path: Path, summary: dict[str, dict[str, Any]]) -> None:
    lines = [
        "# 固定池因子时间外研究", "",
        "训练期IC只负责锁定候选；`review_only` 仍需人工复核，不代表全市场放行。", "",
        "| 候选 | 训练收益 | 训练超额 | 时间外收益 | 时间外超额 | 时间外交易 | 门禁 |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for key, result in summary.items():
        train, test = result.get("train", {}), result.get("test", {})
        def pct(value):
            return "—" if value is None else f"{100 * value:.2f}%"
        lines.append(
            f"| {key} | {pct(train.get('strategy_total_return'))} | "
            f"{pct(train.get('excess_return_vs_benchmark'))} | {pct(test.get('strategy_total_return'))} | "
            f"{pct(test.get('excess_return_vs_benchmark'))} | {test.get('total_trade_count', '—')} | {result['oos_gate']} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def resolve_factor_targets(specs: list[str]) -> dict[str, str]:
    """Alpha191短名走兼容路径；完整canonical必须在注册表中存在。"""
    registry = None
    targets: dict[str, str] = {}
    for spec in specs:
        if "." in spec:
            registry = registry or load_registry()
            if registry.entry(spec) is None:
                raise ValueError(f"canonical未注册，拒绝研究：{spec}")
            canonical = spec
        else:
            if not spec.startswith("alpha") or not spec[5:].isdigit() or not 1 <= int(spec[5:]) <= 191:
                raise ValueError(f"候选须为alpha001…alpha191或完整注册canonical：{spec}")
            canonical = f"factors.stock_daily_alpha191.{spec}"
        logical = canonical.rsplit(".", 1)[-1]
        if logical in targets and targets[logical] != canonical:
            raise ValueError(f"不同canonical的逻辑列名冲突：{logical}")
        targets[logical] = canonical
    return targets


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factors", required=True, help="逗号分隔，如alpha014,alpha020；禁止all")
    parser.add_argument("--codes-file", required=True, type=Path, help="每行一个ts_code的固定股票池")
    parser.add_argument("--train-start", required=True, type=date.fromisoformat)
    parser.add_argument("--train-end", required=True, type=date.fromisoformat)
    parser.add_argument("--test-start", required=True, type=date.fromisoformat)
    parser.add_argument("--test-end", required=True, type=date.fromisoformat)
    parser.add_argument("--output-dir", required=True, type=Path, help="新研究必须是不存在的新目录")
    parser.add_argument("--min-abs-ic", type=float, default=0.03)
    parser.add_argument("--max-selected", type=int, default=2)
    parser.add_argument("--holding-days", type=int, default=10)
    parser.add_argument("--stop-loss", type=float, default=0.08)
    parser.add_argument("--initial-cash", type=float, default=100_000)
    parser.add_argument("--resume", action="store_true", help="按已锁定selection安全续跑，不重算IC")
    return parser.parse_args(argv)


def build_request(args: argparse.Namespace, factors: list[str], codes: list[str]) -> dict[str, Any]:
    return {
        "schema_version": 2,
        "factors": factors,
        "codes": codes,
        "train": {"start": str(args.train_start), "end": str(args.train_end)},
        "test": {"start": str(args.test_start), "end": str(args.test_end)},
        "selection": {"min_abs_ic": args.min_abs_ic, "max_selected": args.max_selected, "horizons": [1, 3, 5]},
        "strategy": {
            "holding_days": args.holding_days, "stop_loss": args.stop_loss,
            "initial_cash": args.initial_cash, "engine_impl": "vectorized",
            "benchmark_code": "000001.SH", "apply_stops": True,
        },
    }


def selection_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def phase_complete(output_dir: Path, key: str, phase: str) -> bool:
    run_dir = output_dir / key / phase / key
    perf_path = run_dir / "backtest" / "strategy_performance.json"
    manifest_path = run_dir / "research_run_manifest.json"
    if not perf_path.is_file() or not manifest_path.is_file():
        return False
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        json.loads(perf_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    return manifest.get("stages", {}).get("backtest") == "ok"


def log(message: str) -> None:
    print(f"[campaign] {message}", flush=True)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    validate_windows(args.train_start, args.train_end, args.test_start, args.test_end)
    factors = [item.strip() for item in args.factors.split(",") if item.strip()]
    if not factors or len(set(factors)) != len(factors):
        raise ValueError("候选因子不得为空或重复")
    codes = [line.strip() for line in args.codes_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not codes or len(set(codes)) != len(codes):
        raise ValueError("固定股票池不得为空或包含重复代码")
    if args.max_selected < 1 or args.min_abs_ic < 0:
        raise ValueError("max-selected至少为1，min-abs-ic不得为负")
    if args.output_dir.exists() and not args.resume:
        raise ValueError(f"输出目录必须不存在，禁止覆盖：{args.output_dir}")
    if not args.output_dir.exists() and args.resume:
        raise ValueError(f"续跑目录不存在：{args.output_dir}")

    targets = resolve_factor_targets(factors)
    request = build_request(args, factors, codes)
    selection_path = args.output_dir / "selection.json"
    digest_path = args.output_dir / "selection.sha256"
    if args.resume:
        saved_request = json.loads((args.output_dir / "request.json").read_text(encoding="utf-8"))
        saved_request.pop("created_at", None)
        if saved_request != request:
            raise ValueError("续跑请求参数与request.json不一致，禁止改变固定池、窗口或策略参数")
        if not digest_path.is_file() or selection_digest(selection_path) != digest_path.read_text(encoding="utf-8").strip():
            raise ValueError("selection.json哈希校验失败，禁止续跑被修改的候选锁定文件")
        selected = json.loads(selection_path.read_text(encoding="utf-8"))["selected"]
        log(f"resume：请求与selection哈希校验通过，锁定{len(selected)}组，不重算IC")
    else:
        args.output_dir.mkdir(parents=True)
        write_json(args.output_dir / "request.json", {"created_at": datetime.now(timezone.utc).isoformat(), **request})
        log(f"训练期IC评估：{len(factors)}个候选，固定{len(codes)}股")
        store = create_store()
        try:
            eval_config = AlphaEvalConfig(start=args.train_start, end=args.train_end, ts_codes=codes)
            if all("." not in factor for factor in factors):
                rows = evaluate_alpha_factors(store, factors, eval_config)
            else:
                rows = evaluate_registered_factors(store, targets, eval_config)
        finally:
            close_store(store)
        selected, audited = select_candidates(rows, min_abs_ic=args.min_abs_ic, max_selected=args.max_selected)
        write_json(args.output_dir / "training_ic.json", rows)
        write_json(selection_path, {
            "selected": selected, "candidates": audited, "selection_locked_before_backtest": True,
        })
        digest_path.write_text(selection_digest(selection_path) + "\n", encoding="utf-8")
        log(f"候选已锁定：{len(selected)}组；selection.sha256已写入")
    if not selected:
        (args.output_dir / "report.md").write_text("# Alpha191 固定池时间外研究\n\n无训练期IC合格候选，未运行回测。\n", encoding="utf-8")
        log("无合格候选，未运行回测")
        return 0

    failures = []
    for candidate in selected:
        key = f"{candidate['factor']}_{candidate['direction']}"
        yaml_path = args.output_dir / f"{key}.yaml"
        canonical = targets[candidate["factor"]]
        thresholds = candidate.get("signal_thresholds", {}).get(candidate["direction"], {})
        if not canonical.startswith("factors.stock_daily_alpha191.") and not thresholds:
            raise ValueError(f"canonical候选缺少训练期锁定阈值：{key}")
        raw = build_factor_rank_strategy(
            candidate["factor"], canonical, direction=candidate["direction"],
            entry_threshold=thresholds.get("entry"), exit_threshold=thresholds.get("exit"),
            holding_days=args.holding_days, stop_loss_pct=args.stop_loss, name=f"{key}_rank",
        )
        strategy_text = yaml.safe_dump(raw, allow_unicode=True, sort_keys=False)
        if yaml_path.exists() and yaml_path.read_text(encoding="utf-8") != strategy_text:
            raise ValueError(f"策略YAML与锁定参数不一致：{yaml_path}")
        yaml_path.write_text(strategy_text, encoding="utf-8")
        for phase, start, end in (
            ("train", args.train_start, args.train_end),
            ("test", args.test_start, args.test_end),
        ):
            if args.resume and phase_complete(args.output_dir, key, phase):
                log(f"SKIP {key} {phase}：manifest=ok且绩效产物完整")
                continue
            log(f"START {key} {phase}：{start}～{end}，{len(codes)}股")
            started = time.perf_counter()
            result = run_single_strategy(yaml_path, BatchRunConfig(
                output_base=args.output_dir / key / phase, start=start, end=end,
                codes=codes, initial_cash=args.initial_cash, engine_impl="vectorized",
                include_full_market=True, benchmark_table="reference.index_daily",
                benchmark_code="000001.SH", apply_stops=True,
            ))
            elapsed = time.perf_counter() - started
            log(f"DONE {key} {phase}：status={result.status}，{elapsed:.1f}s")
            if result.status != "ok":
                failures.append({"candidate": key, "phase": phase, "status": result.status, "error": result.error_message})
    summary = summarize_backtests(args.output_dir, selected)
    write_json(args.output_dir / "summary.json", summary)
    write_json(args.output_dir / "failures.json", failures)
    write_report(args.output_dir / "report.md", summary)
    log(f"汇总完成：failures={len(failures)}，report={args.output_dir / 'report.md'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
