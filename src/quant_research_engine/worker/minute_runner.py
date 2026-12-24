"""Worker 分钟级回测执行适配（读 stock_minute_1m 连续复权行情 → minute_engine → 标准结果回传）。"""

from __future__ import annotations

import datetime as dt
import os
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, text

from quant_research_engine.portfolio.benchmark import fetch_sse_return
from quant_research_engine.portfolio.minute_engine import simulate_minute_batch
from quant_research_engine.strategies.minute_rules import (
    MINUTE_ALLOWED_FIELDS,
    MINUTE_MAX_BARS_TOTAL,
    MINUTE_MAX_CODES,
    MINUTE_MAX_DAYS,
    minute_yaml_signal_exprs,
    validate_minute_expr,
)

import yaml


def _to_codes(raw: Any) -> list[str]:
    if isinstance(raw, str):
        items = [s.strip() for s in raw.split(",") if s.strip()]
    elif isinstance(raw, (list, tuple)):
        items = [str(s).strip() for s in raw if str(s).strip()]
    else:
        items = []
    return list(dict.fromkeys(items))


def execute_minute_job(job: dict[str, Any], params: dict[str, Any], *, db_url: str | None = None) -> dict[str, Any]:
    """在 Worker 本地执行受限 1m 回测；不信任云端传 DB URL，二次硬校验边界防绕过。"""
    if params.get("all_market") or params.get("universe") or params.get("whole_market") or params.get("random_n"):
        raise RuntimeError("分钟级回测仅支持显式指定 1~10 只股票代码，不支持全市场/板块/随机股票池")
    codes = _to_codes(params.get("codes"))
    if not (1 <= len(codes) <= MINUTE_MAX_CODES):
        raise RuntimeError(f"分钟级回测单次标的数须为 1~{MINUTE_MAX_CODES} 只（当前 {len(codes)} 只）")
    mode = str(params.get("mode") or "batch")
    if mode != "batch":
        raise RuntimeError("分钟级回测内测一期仅支持批量模式（mode=batch，每股独立初始资金）")

    today = dt.date.today()
    try:
        d0 = dt.date.fromisoformat(str(params.get("start") or (today - dt.timedelta(days=20)).isoformat())[:10])
        d1 = dt.date.fromisoformat(str(params.get("end") or today.isoformat())[:10])
    except ValueError as exc:
        raise RuntimeError("分钟回测日期格式非法（须为 YYYY-MM-DD）") from exc
    if d0 > d1 or (d1 - d0).days + 1 > MINUTE_MAX_DAYS:
        raise RuntimeError(f"分钟级回测区间须满足起止先后且自然日跨度 ≤ {MINUTE_MAX_DAYS} 天")

    yaml_text = str((job.get("strategy") or {}).get("yaml") or params.get("yaml") or "")
    try:
        raw_yaml = yaml.safe_load(yaml_text) or {}
        entry_expr, exit_expr = minute_yaml_signal_exprs(raw_yaml)
    except Exception as exc:
        raise RuntimeError(f"分钟策略 YAML 解析失败：{exc}") from exc
    try:
        entry_fields = validate_minute_expr(entry_expr)
        exit_fields = validate_minute_expr(exit_expr)
    except ValueError as exc:
        raise RuntimeError(f"分钟信号表达式未通过规则校验：{exc}") from exc
    if (entry_fields | exit_fields) - MINUTE_ALLOWED_FIELDS:
        raise RuntimeError("分钟信号只能引用分钟 K 线量价基础字段")

    url = db_url or os.environ.get("QRE_MARKET_DB_URL") or "postgresql+psycopg:///tushare_data"
    eng = create_engine(url, pool_pre_ping=True)
    t0 = pd.Timestamp(d0.isoformat() + " 00:00:00")
    t1_next = pd.Timestamp((d1 + dt.timedelta(days=1)).isoformat() + " 00:00:00")
    try:
        with eng.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT ts_code, trade_time, open, high, low, close, vol, amount, adj_factor "
                    "FROM public.stock_minute_1m WHERE ts_code = ANY(:codes) "
                    "AND trade_time >= :t0 AND trade_time < :t1 ORDER BY ts_code, trade_time"
                ),
                {"codes": codes, "t0": t0, "t1": t1_next},
            ).fetchall()
            if not rows:
                max_t = conn.execute(text("SELECT max(trade_time) FROM public.stock_minute_1m")).scalar()
                raise RuntimeError(
                    f"所选区间 {d0}~{d1} 没有 1 分钟行情数据。本机分钟库最新数据至 {max_t}，"
                    "分钟数据更新与日线相互独立，请将回测结束日期调整到分钟数据已覆盖的范围内。"
                )
    finally:
        eng.dispose()

    if len(rows) > MINUTE_MAX_BARS_TOTAL:
        raise RuntimeError(f"分钟 K 线根数 {len(rows):,} 超出单次硬上限 {MINUTE_MAX_BARS_TOTAL:,}，请减少股票数或缩短区间")

    frame_all = pd.DataFrame(
        rows,
        columns=["ts_code", "trade_time", "open", "high", "low", "close", "vol", "amount", "adj_factor"],
    )
    frames: dict[str, pd.DataFrame] = {}
    names_map: dict[str, str] = {}
    for code, sub in frame_all.groupby("ts_code"):
        sub = sub.copy()
        # 前复权锚定该标的窗口末根 bar 的真实价格尺度：避免后复权把茅台放大至上万元/股导致整手买不起
        adj = pd.to_numeric(sub["adj_factor"], errors="coerce")
        adj_last = float(adj.dropna().iloc[-1]) if adj.notna().any() else 1.0
        scale = (adj / adj_last).fillna(1.0) if adj_last > 0 else 1.0
        for col in ("open", "high", "low", "close"):
            sub[col] = pd.to_numeric(sub[col], errors="coerce") * scale
        sub = sub.dropna(subset=["trade_time", "open", "close"])
        sub = sub[(sub["open"] > 0) & (sub["close"] > 0)]
        if len(sub):
            frames[str(code)] = sub[["trade_time", "open", "high", "low", "close", "vol", "amount"]]

    if not frames:
        raise RuntimeError(f"所选区间 {d0}~{d1} 的分钟行情无有效正价格 bar")

    fees = dict(params.get("profile_overrides") or {})
    def _opt_pos(key: str) -> float | None:
        v = params.get(key)
        try:
            fv = float(v)
            return fv if fv > 0 else None
        except (TypeError, ValueError):
            return None

    init_cash = float(params.get("initial_cash") or 100_000)
    hold = int(params.get("max_holding_days") or 0)
    all_bars_times = pd.concat([f["trade_time"] for f in frames.values()], ignore_index=True)
    actual_d0 = str(all_bars_times.min().date())
    actual_d1 = str(all_bars_times.max().date())
    bench_ret = fetch_sse_return(actual_d0, actual_d1, db_url=url)

    out = simulate_minute_batch(
        frames,
        entry_expr=entry_expr, exit_expr=exit_expr,
        initial_cash=init_cash, max_holding_days=hold,
        stop_loss_pct=_opt_pos("stop_loss_pct"), take_profit_pct=_opt_pos("take_profit_pct"),
        trailing_stop_pct=_opt_pos("trailing_stop_pct"),
        fees=fees, benchmark_return=bench_ret,
    )
    summary = out["summary"]
    missing_codes = sorted(set(codes) - set(frames.keys()))
    for st in summary["symbol_stats"]:
        st["name"] = ""
    summary.update({
        "kind": job.get("kind"),
        "strategy_name": str((job.get("strategy") or {}).get("name") or (raw_yaml.get("experiment") or {}).get("name") or "分钟策略"),
        "strategy_id": str((raw_yaml.get("experiment") or {}).get("name") or ""),
        "date_start": d0.isoformat(),
        "date_end": d1.isoformat(),
        "missing_codes": missing_codes,
        "minute_rules_note": "批量模式（每股独立初始资金）、前复权连续价（锚定区间末根 bar 真实市价尺度）记账，整手手数与最低佣金对应真实市价量级；信号于 T 分钟收盘产生、T+1 分钟开盘价成交；A股 T+1 当日买入禁当日卖出，持仓天数按交易日计；夏普按日末权益年化",
    })
    cd = out["chart_data"]
    cd["timeframe"] = "1m"
    cd["run_id"] = f"minute-job-{job.get('id')}"
    cd["meta"] = dict(cd.get("meta") or {}, run_id=cd["run_id"], strategy_name=summary["strategy_name"],
                      date_end=actual_d1, actual_start=actual_d0, data_until=str(all_bars_times.max()))

    return {
        "summary": summary,
        "chart_data": cd,
        "artifacts": [],
        "files": [],
        "result_files": {
            "truncated": False, "max_total_bytes": 0, "included_count": 0, "included_bytes": 0,
            "skipped_count": 0, "skipped_bytes": 0, "total_local_bytes": 0, "missing_count": 0,
            "skipped_files": [],
        },
        "data_until": str(all_bars_times.max().strftime("%Y-%m-%d %H:%M")),
        "symbol_details": {"count": 0, "bytes": 0, "truncated": False, "skipped": "minute_phase1"},
    }
