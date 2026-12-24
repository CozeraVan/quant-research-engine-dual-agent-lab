"""分钟级回测纯撮合内核（内测一期：batch 每股独立资金，真实分钟 bar 序列）。

口径（全部显式固定并披露）：
- 输入行情列为连续复权价（原始价 × adj_factor），消除除权跳空；
- 信号在 T 根分钟 bar 收盘判定，于 T+1 根分钟 bar 开盘价成交（滑点按买加卖减）；
- A 股 T+1：买入后仅当日（entry_day）禁止卖出，平仓信号/止盈止损/到期平仓只在
  交易日严格晚于 entry_day 的 bar 收盘触发；
- 持仓上限 max_holding_days 按「交易日序号差」计算（不是 bar 数！），满 N 个交易日后的
  下一分钟 bar 开盘卖出；
- 费率支持佣金率、每笔最低佣金、卖出印花税与买卖双向滑点（费率与页面 profile_overrides 同源）；
- 单笔收益净值率按闭合交易净盈亏 ÷ 买入总成本（含买佣金）计算；组合总收益为
  Σ期末账户权益 ÷ Σ初始投入现金 − 1（与平台 batch 口径同源），期末未平仓持仓按最后收盘价计入权益；
- 夏普比率按每日最后一根 bar 账户权益计算日收益均值/标准差 × √252（避免分钟不等间隔年化失真）。
"""

from __future__ import annotations

import ast
import math
from typing import Any

import numpy as np
import pandas as pd

from quant_research_engine.strategies.minute_rules import validate_minute_expr


def _boolify(v: Any) -> pd.Series:
    if isinstance(v, pd.Series):
        return v.fillna(False).astype(bool)
    if isinstance(v, (bool, np.bool_)):
        return pd.Series(bool(v))
    raise ValueError("分钟信号中间结果不是布尔序列")


def _series_val(v: Any) -> Any:
    if isinstance(v, pd.Series):
        return v.astype(float)
    if isinstance(v, (int, float, np.number)) and not isinstance(v, bool):
        return float(v)
    raise ValueError("分钟数值子表达式结果不是数值序列")


def _static_period_val(n_node: ast.AST, default: int) -> int:
    if n_node is None:
        return default
    v = _static_eval_int(n_node)
    return default if v is None else v


def _static_eval_int(node: ast.AST) -> int | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
        return int(node.value)
    return None


def _eval_numeric(node: ast.AST, df: pd.DataFrame) -> Any:
    if isinstance(node, ast.Name):
        return df[node.id].astype(float)
    if isinstance(node, ast.Constant):
        return float(node.value)
    if isinstance(node, ast.UnaryOp):
        v = _eval_numeric(node.operand, df)
        if isinstance(node.op, ast.USub):
            return -v
        if isinstance(node.op, ast.UAdd):
            return v
    if isinstance(node, ast.BinOp):
        a = _eval_numeric(node.left, df)
        b = _eval_numeric(node.right, df)
        if isinstance(node.op, ast.Add):
            return a + b
        if isinstance(node.op, ast.Sub):
            return a - b
        if isinstance(node.op, ast.Mult):
            return a * b
        if isinstance(node.op, ast.Div):
            return a / b
        if isinstance(node.op, ast.Pow):
            return a ** b
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        attr = node.func.attr
        if attr in ("shift", "diff"):
            base_ser = _eval_numeric(node.func.value, df)
            if attr == "shift":
                n_node = node.args[0] if node.args else (node.keywords[0].value if node.keywords else None)
                return base_ser.shift(_static_period_val(n_node, 1))
            n_node = node.args[0] if node.args else None
            return base_ser.diff(_static_period_val(n_node, 1))
        if attr in ("mean", "std"):
            base_call = node.func.value
            battr = base_call.func.attr
            series_in = _eval_numeric(base_call.func.value, df)
            if battr == "rolling":
                raw = base_call.args[0] if base_call.args else next(k.value for k in base_call.keywords if k.arg == "window")
                w = int(_static_eval_int(raw) or 1)
                r = series_in.rolling(w)
                return r.mean() if attr == "mean" else r.std()
            if battr == "ewm":
                raw = base_call.args[0] if base_call.args else next(k.value for k in base_call.keywords if k.arg == "span")
                sp = int(_static_eval_int(raw) or 1)
                return series_in.ewm(span=sp, adjust=False).mean()
    raise ValueError(f"数值表达式求值不支持节点 {type(node).__name__}")


def _eval_bool(node: ast.AST, df: pd.DataFrame) -> pd.Series:
    if isinstance(node, ast.BoolOp):
        vals = [_eval_bool(v, df) for v in node.values]
        out = vals[0]
        for v in vals[1:]:
            out = (out & v) if isinstance(node.op, ast.And) else (out | v)
        return out
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return ~_eval_bool(node.operand, df)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.BitAnd, ast.BitOr)):
        a = _eval_bool(node.left, df)
        b = _eval_bool(node.right, df)
        return (a & b) if isinstance(node.op, ast.BitAnd) else (a | b)
    if isinstance(node, ast.Compare):
        left = _eval_numeric(node.left, df)
        out = None
        for op, cnode in zip(node.ops, node.comparators, strict=True):
            right = _eval_numeric(cnode, df)
            cmp_ser = _compare_series(left, op, right)
            out = cmp_ser if out is None else (out & cmp_ser)
            left = right
        return _boolify(out)
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return pd.Series(bool(node.value), index=df.index)
    raise ValueError("布尔表达式求值失败")


def _compare_series(left: Any, op: ast.cmpop, right: Any) -> pd.Series:
    ops = {
        ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
        ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b,
        ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b,
    }
    fn = ops.get(type(op))
    if fn is None:
        raise ValueError("比较符不支持")
    return pd.Series(fn(left, right), index=left.index if isinstance(left, pd.Series) else (right.index if isinstance(right, pd.Series) else None)).fillna(False).astype(bool)


def evaluate_minute_signal(df: pd.DataFrame, expression: str) -> pd.Series:
    validate_minute_expr(expression)
    tree = ast.parse(expression.strip(), mode="eval")
    return _eval_bool(tree.body, df).reindex(df.index).fillna(False).astype(bool)


def _prepare_frame(raw: pd.DataFrame) -> dict[str, Any]:
    df = raw.sort_values("trade_time").reset_index(drop=True).copy()
    ts = pd.to_datetime(df["trade_time"])
    labels = ts.dt.strftime("%Y-%m-%d %H:%M").tolist()
    dates = [t.date() for t in ts]
    return {
        "index": ts,
        "labels": labels,
        "dates": dates,
        "open": df["open"].to_numpy(dtype=float),
        "close": df["close"].to_numpy(dtype=float),
        "n": len(df),
    }


def simulate_minute_symbol(
    raw_df: pd.DataFrame,
    ts_code: str,
    entry_ser: pd.Series,
    exit_ser: pd.Series,
    *,
    initial_cash: float = 100_000.0,
    max_holding_days: int = 0,
    stop_loss_pct: float | None = None,
    take_profit_pct: float | None = None,
    trailing_stop_pct: float | None = None,
    comm_rate: float = 0.0003,
    min_commission: float = 5.0,
    stamp_tax: float = 0.0005,
    slip_buy: float = 0.0,
    slip_sell: float = 0.0,
) -> dict[str, Any]:
    meta = _prepare_frame(raw_df)
    n = meta["n"]
    opens, closes = meta["open"], meta["close"]
    dates, labels = meta["dates"], meta["labels"]
    sig_e = entry_ser.to_numpy(dtype=bool)
    sig_x = exit_ser.to_numpy(dtype=bool)
    day_order = {d: i for i, d in enumerate(sorted(set(dates)))}

    cash = float(initial_cash)
    qty = 0
    entry_px = 0.0
    entry_cost = 0.0
    entry_day = None
    entry_exec_label = ""
    peak_close = 0.0
    pending: str | None = None
    fee_total = 0.0
    skipped_buys_cash = 0
    closed: list[dict[str, Any]] = []
    eq_values = np.empty(n, dtype=float)

    for i in range(n):
        o = float(opens[i])
        c = float(closes[i])
        # 1) 执行上一根 bar 收盘产生的待执行单（本根 bar 开盘价成交）
        if pending == "buy" and qty == 0:
            px = o * (1.0 + slip_buy)
            q = int(cash // (px * 100.0)) * 100 if px > 0 else 0
            while q > 0 and (q * px + max(min_commission, q * px * comm_rate)) > cash + 1e-9:
                q -= 100
            if q == 0:
                skipped_buys_cash += 1
            if q > 0:
                gross = q * px
                comm = max(min_commission, gross * comm_rate)
                cash -= (gross + comm)
                qty = q
                entry_px = px
                entry_cost = gross + comm
                entry_day = dates[i]
                entry_exec_label = labels[i]
                peak_close = c
                fee_total += comm
        elif pending == "sell" and qty > 0:
            # A 股 T+1 硬闸：成交日必须严格晚于买入交易日
            if entry_day is not None and dates[i] > entry_day:
                px = o * (1.0 - slip_sell)
                gross = qty * px
                comm = max(min_commission, gross * comm_rate)
                tax = gross * stamp_tax
                proceeds = gross - comm - tax
                cash += proceeds
                pnl = proceeds - entry_cost
                net_ret = pnl / entry_cost if entry_cost > 0 else 0.0
                fee_total += comm + tax
                closed.append({
                    "entry_label": entry_exec_label,
                    "exit_label": labels[i],
                    "symbol": ts_code,
                    "quantity": qty,
                    "entry_price": round(entry_px, 6),
                    "exit_price": round(px, 6),
                    "net_return": round(net_ret, 8),
                    "net_pnl": round(pnl, 4),
                    "hold_days": max(1, (dates[i] - entry_day).days),
                })
                qty = 0
                entry_cost = 0.0
                entry_day = None
        pending = None

        # 2) 收盘更新持仓最高收盘价与当前账户权益（未平仓按收盘市值计入）
        if qty > 0:
            peak_close = max(peak_close, c)
        eq_values[i] = cash + qty * c

        # 3) 生成下一根 bar 执行的信号（最后一根不产生无法成交的新单）
        if i < n - 1:
            if qty == 0:
                if bool(sig_e[i]):
                    pending = "buy"
            elif entry_day is not None and dates[i] > entry_day:
                trig = bool(sig_x[i])
                if stop_loss_pct and closes[i] <= entry_px * (1.0 - stop_loss_pct):
                    trig = True
                if take_profit_pct and closes[i] >= entry_px * (1.0 + take_profit_pct):
                    trig = True
                if trailing_stop_pct and closes[i] <= peak_close * (1.0 - trailing_stop_pct):
                    trig = True
                if max_holding_days and (day_order[dates[i]] - day_order[entry_day]) >= max_holding_days:
                    trig = True
                if trig:
                    pending = "sell"

    returns_list = [t["net_return"] for t in closed]
    pnls = [t["net_pnl"] for t in closed]
    holds = [t["hold_days"] for t in closed]
    wins = sum(1 for p in pnls if p > 0)
    cnt = len(closed)
    open_count = 1 if qty > 0 else 0
    symbol_stats = {
        "ts_code": ts_code,
        "name": "",
        "trades": cnt,
        "win_rate": (wins / cnt) if cnt else 0.0,
        "total_pnl": round(sum(pnls), 2),
        "avg_ret": round(sum(returns_list) / len(returns_list), 6) if returns_list else None,
        "best_ret": round(max(returns_list), 6) if returns_list else None,
        "worst_ret": round(min(returns_list), 6) if returns_list else None,
        "avg_hold_days": round(sum(holds) / len(holds), 2) if holds else None,
        "percentile": None,
        "open_position": open_count,
        "skipped_buys_cash": skipped_buys_cash,
    }
    eq_series = pd.Series(eq_values, index=meta["index"])
    return {"equity": eq_series, "trades": closed, "stats": symbol_stats, "open_positions": open_count, "fee_total": fee_total}


def simulate_minute_batch(
    frames: dict[str, pd.DataFrame],
    *,
    entry_expr: str,
    exit_expr: str,
    initial_cash: float = 100_000.0,
    max_holding_days: int = 0,
    stop_loss_pct: float | None = None,
    take_profit_pct: float | None = None,
    trailing_stop_pct: float | None = None,
    fees: dict[str, Any] | None = None,
    benchmark_return: float | None = None,
) -> dict[str, Any]:
    """多标的独立资金 batch 模拟并合成组合净值曲线与 chart_data 兼容结构。"""
    if not frames:
        raise ValueError("分钟回测没有可模拟的股票行情数据")
    f = dict(fees or {})
    per_symbol = {}
    series = []
    for code, df in sorted(frames.items()):
        if df is None or len(df) == 0:
            continue
        es = evaluate_minute_signal(df, entry_expr)
        xs = evaluate_minute_signal(df, exit_expr)
        res = simulate_minute_symbol(
            df, code, es, xs,
            initial_cash=initial_cash, max_holding_days=max_holding_days,
            stop_loss_pct=stop_loss_pct, take_profit_pct=take_profit_pct, trailing_stop_pct=trailing_stop_pct,
            comm_rate=float(f.get("commission_rate", 0.0003) or 0.0),
            min_commission=float(f.get("min_commission", 5.0) or 0.0),
            stamp_tax=float(f.get("stamp_tax_sell", f.get("stamp_tax", 0.0005)) or 0.0),
            slip_buy=float(f.get("slippage_buy_rate", 0.0) or 0.0),
            slip_sell=float(f.get("slippage_sell_rate", 0.0) or 0.0),
        )
        per_symbol[code] = res
        series.append(res["equity"])

    if not per_symbol:
        raise ValueError("所选区间无分钟行情数据，无法计算收益")

    eq_df = pd.concat(series, axis=1).sort_index().ffill().fillna(float(initial_cash))
    port_eq = eq_df.sum(axis=1)
    init_total = float(initial_cash) * len(per_symbol)
    total_return = float(port_eq.iloc[-1]) / init_total - 1.0 if init_total > 0 else 0.0
    running_max = port_eq.cummax()
    dd_series = (port_eq / running_max - 1.0).fillna(0.0)
    max_dd = float(dd_series.min()) if len(dd_series) else 0.0

    # 夏普按日末权益计算日收益（与日线夏普口径一致可比）
    daily_eq = port_eq.groupby(port_eq.index.date).last()
    dret = daily_eq.pct_change().dropna()
    sharpe = None
    if len(dret) >= 2 and float(dret.std(ddof=1)) > 1e-12:
        sharpe = float(dret.mean()) / float(dret.std(ddof=1)) * math.sqrt(252.0)

    first_t, last_t = port_eq.index[0], port_eq.index[-1]
    span_days = max(1, (last_t.date() - first_t.date()).days)
    years = max(span_days / 365.25, 1.0 / 365.25)
    base = 1.0 + total_return
    annual = round(base ** (1.0 / years) - 1.0, 6) if base > 0 else None

    all_pts = [(str(t.strftime("%Y-%m-%d %H:%M")), float(v / init_total - 1.0), float(v), float(dv))
               for t, v, dv in zip(port_eq.index, port_eq.values, dd_series.values)]
    max_points = 2500
    sampled = len(all_pts) > max_points
    if sampled:
        last_i = len(all_pts) - 1
        idxs = sorted({round(i * last_i / (max_points - 1)) for i in range(max_points)})
        pts = [all_pts[i] for i in idxs]
    else:
        pts = all_pts

    trades_points = []
    all_closed = []
    stats_list = []
    for code, r in per_symbol.items():
        for t in r["trades"]:
            trades_points.append({
                "symbol": t["symbol"],
                "entry_date": t["entry_label"],
                "exit_date": t["exit_label"],
                "quantity": t["quantity"],
                "entry_price": t["entry_price"],
                "exit_price": t["exit_price"],
                "net_return": t["net_return"],
                "net_pnl": t["net_pnl"],
            })
            all_closed.append(t)
        st = dict(r["stats"])
        st["percentile"] = None
        stats_list.append(st)
    stats_list.sort(key=lambda s: s["total_pnl"], reverse=True)
    # 赚钱效应分位（与既有 symbols 列表“前 X%”格式兼容）
    ranked = sorted(stats_list, key=lambda s: s["total_pnl"], reverse=True)
    n_st = max(1, len(ranked))
    for idx, st in enumerate(ranked):
        st["percentile"] = round((idx + 1) / n_st, 4)

    total_closed = len(all_closed)
    win_cnt = sum(1 for t in all_closed if t["net_pnl"] > 0)
    win_rate = (win_cnt / total_closed) if total_closed else 0.0
    trades_points.sort(key=lambda t: t["exit_date"])
    trades_sampled = len(trades_points) > 500
    if trades_sampled:
        trades_points = trades_points[:500]

    metrics = {
        "total_return": total_return,
        "excess_return": (total_return - float(benchmark_return)) if benchmark_return is not None else None,
        "excess_return_vs_benchmark": (total_return - float(benchmark_return)) if benchmark_return is not None else None,
        "benchmark_return": benchmark_return,
        "benchmark_code": "000001.SH",
        "benchmark_name": "上证指数（同区间日线收盘）",
        "annual_return": annual,
        "sharpe": round(sharpe, 4) if sharpe is not None else None,
        "max_drawdown": max_dd,
        "win_rate": win_rate,
        "date_start": str(first_t.date()),
        "date_end": str(last_t.date()),
        "timeframe": "1m",
    }
    summary = {
        **metrics,
        "strategy_total_return": total_return,
        "excess_return_vs_benchmark": metrics["excess_return_vs_benchmark"],
        "total_trade_count": total_closed,
        "closed_trade_count": total_closed,
        "open_trade_count": sum(r["open_positions"] for r in per_symbol.values()),
        "skipped_buys_cash": sum(r["stats"]["skipped_buys_cash"] for r in per_symbol.values()),
        "total_cost": round(sum(r["fee_total"] for r in per_symbol.values()), 2),
        "symbol_count": len(per_symbol),
        "initial_cash_per_symbol": float(initial_cash),
        "symbol_stats": stats_list,
        "return_curve_basis": "Σ各标的独立账户权益（复权连续价，含期末未平仓市值）/ Σ初始投入 − 1",
        "timeframe": "1m",
    }
    chart_data = {
        "ok": True,
        "dates": [p[0] for p in pts],
        "cumret": [round(p[1], 8) for p in pts],
        "equity": [round(p[2], 2) for p in pts],
        "drawdown_pct": [round(p[3], 8) for p in pts],
        "benchmarks": None,
        "benchmark_note": "分钟级内测一期曲线不叠加指数分钟线；超额收益按上证指数同区间日线收盘首末涨幅计算",
        "metrics": metrics,
        "trades": {"points": trades_points, "sampled": trades_sampled, "total": total_closed},
        "tag_analysis": None,
        "brief": [],
        "meta": {"mode": "batch", "timeframe": "1m", "n_codes": len(per_symbol), "date_start": metrics["date_start"], "date_end": metrics["date_end"]},
    }
    return {
        "summary": summary, "chart_data": chart_data,
        "curve_sampled": sampled, "curve_total_points": len(all_pts),
    }
