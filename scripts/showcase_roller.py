#!/usr/bin/env python
"""经典策略展示页增量日更滚动器（QRE-SAAS-SHOWCASE 阶段二 worker 侧）。

冻结的全市场全期 batch 回测（showcase 基线 job）之后，每个交易日只推进
「当日组合日收益」并推送 ECS showcase_daily 表：

- 冻结点组合状态从本机 run 产物重建（每股 equity_curve.csv 末行现金/持仓
  + orders.csv 入场信息 + failed_orders.csv 未决出场），不重跑历史；
- 每股用与引擎同一装配器（ResearchFrameAssembler.build）加载冻结日前后短
  窗口的行情+因子，信号用引擎同一 evaluate_expression_signal 求值；
- 逐日推进严格复刻 SingleSymbolBacktestEngine 的行处理顺序与费用模型
  （T 日收盘出信号 → T+1 开盘价成交，佣金/印花税/过户费同 AShareMarketProfile）；
- 组合日收益用「预留初始资金账户口径」：固定基线宇宙，无新 bar 账户沿用最近权益，与冻结基线曲线连贯；
- 推送幂等（ECS 端 ON CONFLICT upsert；本地只送 last_daily 之后的行）。

机密（QRE_SAAS_BASE_URL / QRE_WORKER_TOKEN）从 /etc/qre-saas-worker.env
解析注入环境，绝不打印 token。

用法：
    uv run python scripts/showcase_roller.py [--date YYYY-MM-DD] [--dry-run]
    uv run python scripts/showcase_roller.py --push [--job 74]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import pandas as pd  # noqa: E402

from quant_research_engine.core.models import Order, OrderSide, OrderType  # noqa: E402
from quant_research_engine.evaluation.signals import evaluate_expression_signal  # noqa: E402
from quant_research_engine.markets.ashare import AShareMarketProfile  # noqa: E402

WORKER_ENV_PATH = Path("/etc/qre-saas-worker.env")
RUNS_ROOT = Path("/home/van/qre-outputs/gui-console/runs")

PRICE_COLUMN_CHOICES = ("open", "close", "vwap")
#: 状态日前向缓冲（日历日）：保证冻结日行与其 shift(1) 上下文进入窗口
SIGNAL_WARMUP_DAYS = 15
PUSH_CHUNK_SIZE = 500  # ECS 端单次上限


# ---------------------------------------------------------------------------
# 配置与 ECS 通道
# ---------------------------------------------------------------------------


def load_worker_env(path: Path = WORKER_ENV_PATH) -> dict[str, str]:
    """解析 KEY=VALUE env 文件并注入 os.environ（与 systemd EnvironmentFile
    同语义：无条件覆盖，尤其代理变量必须按文件显式置空生效）。"""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            values[key] = value
            os.environ[key] = value
            if not value:
                # 显式置空（如 HTTP_PROXY=）：urllib 会忽略空串，但部分库
                # 读 os.environ 存在性，直接删除最贴近 EnvironmentFile 语义
                os.environ.pop(key, None)
    return values


def _http_json(method: str, url: str, token: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("X-Worker-Token", token)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:300]
            if exc.code not in (429, 502, 503, 504) or attempt == 2:
                raise RuntimeError(f"ECS {method} {url} -> HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt == 2:
                raise RuntimeError(f"ECS {method} {url} 网络请求失败: {exc}") from exc
        time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def fetch_showcase_jobs(base_url: str, token: str) -> list[dict[str, Any]]:
    data = _http_json("GET", f"{base_url}/api/worker/showcase/jobs", token)
    if not data.get("ok"):
        raise RuntimeError(f"ECS showcase jobs 拉取失败: {data}")
    return list(data.get("jobs") or [])


def push_daily_rows(base_url: str, token: str, job_id: int, rows: list[dict[str, Any]]) -> int:
    pushed = 0
    for offset in range(0, len(rows), PUSH_CHUNK_SIZE):
        chunk = rows[offset:offset + PUSH_CHUNK_SIZE]
        data = _http_json(
            "POST", f"{base_url}/api/worker/showcase/jobs/{job_id}/daily", token,
            {"rows": chunk},
        )
        if not data.get("ok"):
            raise RuntimeError(f"job {job_id} 日更推送失败: {data}")
        pushed += len(chunk)
    return pushed


# ---------------------------------------------------------------------------
# 冻结点状态重建
# ---------------------------------------------------------------------------


@dataclass
class SymbolState:
    symbol: str
    state_date: pd.Timestamp          # 全期回测中该股最后一根 bar 日期
    cash: float
    quantity: int
    total_equity: float               # state_date 当日的组合权益（该股）
    entry_date: pd.Timestamp | None   # 当前持仓的入场日（无持仓为 None）
    entry_price: float | None
    bars_held: int                    # state_date 时 entry_index 起算的 bar 偏移
    pending_sell: bool                # state_date 出场校验失败重排到下一 bar
    fresh: bool = False               # True = 基线窗口内无该行（新股），从零起步


@dataclass
class FreezeState:
    freeze_date: pd.Timestamp
    states: dict[str, SymbolState]
    equity_at_freeze: dict[str, float]
    symbols: set[str]
    portfolio_total_equity: float


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.is_file():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def resolve_run_dir(job: dict[str, Any], runs_root: Path = RUNS_ROOT) -> Path:
    """按 ECS 下发的 `run_id` 定位本地冻结基线 run 的 artifacts 目录。

    `run_id` 来自 worker 回传的 `summary.run_id`（由 `/api/worker/showcase/jobs`
    透出）；不再使用 job_id → run_id 硬编码表，避免旧 job 删除后滚动器失效。
    ECS 同时下发策略 YAML 时，忽略展示用 `experiment.name` 后逐字段校验策略内容；
    旧调用未提供 YAML 时才回退到名称精确校验。
    """
    run_id = str(job.get("run_id") or "").strip()
    if not run_id:
        raise RuntimeError(
            f"job {job.get('job_id')} 未提供 run_id（summary.run_id）；"
            "请确认 worker 回传摘要包含 run_id"
        )
    run_dir = runs_root / run_id
    yaml_path = run_dir / "strategy.yaml"
    if not yaml_path.is_file():
        raise RuntimeError(f"基线 run 缺少 strategy.yaml: {run_dir}")
    import yaml as _yaml

    local_doc = _yaml.safe_load(yaml_path.read_text(encoding="utf-8")) or {}
    remote_yaml = str(job.get("yaml") or "").strip()
    if remote_yaml:
        remote_doc = _yaml.safe_load(remote_yaml) or {}

        def without_display_name(document: dict[str, Any]) -> dict[str, Any]:
            normalized = dict(document)
            experiment = dict(normalized.get("experiment") or {})
            experiment.pop("name", None)
            normalized["experiment"] = experiment
            return normalized

        if without_display_name(local_doc) != without_display_name(remote_doc):
            raise RuntimeError(f"job {job.get('job_id')} 策略内容校验失败：run {run_id} 与 ECS YAML 不一致")
    else:
        name = str(local_doc.get("experiment", {}).get("name", ""))
        if name != str(job.get("strategy_name") or ""):
            raise RuntimeError(
                f"job {job.get('job_id')} 映射校验失败：run {run_id} experiment.name={name!r} "
                f"!= ECS strategy_name={job.get('strategy_name')!r}"
            )
    artifacts = run_dir / "artifacts"
    if not artifacts.is_dir():
        raise RuntimeError(f"基线 run 缺少 artifacts/: {run_dir}")
    nested = artifacts / run_id
    if (nested / "equity_curve.csv").is_file():
        return nested
    return artifacts


def reconstruct_states(artifacts_dir: Path) -> FreezeState:
    """从基线 run 产物重建冻结点每股状态。

    - 冻结日 = 组合级 equity_curve.csv 末行日期；
    - 每股状态 = 该股 equity_curve.csv 末行（cash/持仓/权益）+ orders.csv
      最近一笔买入（入场日/价）+ failed_orders.csv 末日未决卖出；
    - equity_at_freeze：每股在冻结日当日的权益（交集口径首日的分母来源；
      仅冻结日当日有 bar 的股票有值）。
    """
    portfolio_curve = _read_csv(artifacts_dir / "equity_curve.csv")
    if portfolio_curve.empty:
        raise RuntimeError(f"组合级 equity_curve.csv 为空: {artifacts_dir}")
    freeze_date = pd.Timestamp(str(portfolio_curve.iloc[-1]["trade_date"]))

    states: dict[str, SymbolState] = {}
    equity_at_freeze: dict[str, float] = {}
    symbols: set[str] = set()
    for child in sorted(artifacts_dir.iterdir()):
        if not child.is_dir() or child.name.startswith("_"):
            continue
        symbol = child.name
        symbols.add(symbol)
        curve = _read_csv(child / "equity_curve.csv")
        if curve.empty:
            continue  # 基线窗口无 bar 的股票（新股占位目录）
        curve["trade_date"] = pd.to_datetime(curve["trade_date"])
        last = curve.iloc[-1]
        state_date = pd.Timestamp(last["trade_date"])
        cash = float(last["cash"])
        quantity = int(last["position_quantity"])
        total_equity = float(last["total_equity"])

        at_freeze = curve.loc[curve["trade_date"] == freeze_date]
        if not at_freeze.empty:
            equity_at_freeze[symbol] = float(at_freeze.iloc[0]["total_equity"])

        entry_date: pd.Timestamp | None = None
        entry_price: float | None = None
        bars_held = 0
        if quantity > 0:
            orders = _read_csv(child / "orders.csv")
            if not orders.empty and "side" in orders.columns:
                buys = orders.loc[orders["side"] == "buy"]
                if not buys.empty:
                    last_buy = buys.iloc[-1]
                    entry_date = pd.Timestamp(str(last_buy["trade_date"]))
                    entry_price = float(last_buy["price"])
                    bars_held = int(
                        ((curve["trade_date"] > entry_date)
                         & (curve["trade_date"] <= state_date)).sum()
                    )
            if entry_date is None:
                raise RuntimeError(f"{symbol} 持仓 {quantity} 但 orders.csv 无买入记录")

        pending_sell = False
        failed = _read_csv(child / "failed_orders.csv")
        if not failed.empty and "side" in failed.columns:
            failed["trade_date"] = pd.to_datetime(failed["trade_date"])
            sells = failed.loc[
                (failed["side"] == "sell") & (failed["trade_date"] == state_date)
            ]
            pending_sell = not sells.empty

        states[symbol] = SymbolState(
            symbol=symbol,
            state_date=state_date,
            cash=cash,
            quantity=quantity,
            total_equity=total_equity,
            entry_date=entry_date,
            entry_price=entry_price,
            bars_held=bars_held,
            pending_sell=pending_sell,
        )
    return FreezeState(
        freeze_date=freeze_date,
        states=states,
        equity_at_freeze=equity_at_freeze,
        symbols=symbols,
        portfolio_total_equity=float(portfolio_curve.iloc[-1]["total_equity"]),
    )


# ---------------------------------------------------------------------------
# 每股逐日推进（严格复刻 SingleSymbolBacktestEngine 行处理语义）
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RollParams:
    initial_cash: float
    entry_signal: str
    exit_signal: str | None
    holding_days: int                  # 0 = 不限
    entry_price_column: str = "open"
    exit_price_column: str = "open"
    mark_price_column: str = "close"
    stop_loss_pct: float | None = None
    take_profit_pct: float | None = None
    trailing_stop_pct: float | None = None


@dataclass
class RolledDay:
    trade_date: pd.Timestamp
    cash: float
    quantity: int
    market_value: float
    total_equity: float
    entries: int = 0
    exits: int = 0
    entry_date: pd.Timestamp | None = None
    entry_price: float | None = None
    bars_held: int = 0
    pending_sell: bool = False
    events: list[dict[str, Any]] = field(default_factory=list)


def _row_flag(row: Any, column: str, profile: AShareMarketProfile) -> bool:
    """与 SingleSymbolBacktestEngine._row_flag 同口径（含 ``or`` 回退语义）。"""
    value = getattr(row, column, None)
    if value is not None and pd.notna(value):
        return bool(value)
    if column in ("limit_up", "limit_down"):
        def _opt(col: str) -> float | None:
            v = getattr(row, col, None)
            if v is None or pd.isna(v):
                return None
            return float(v)

        pre_close = _opt("raw_pre_close") or _opt("pre_close")
        price = _opt("raw_open") or float(row["open"])
        is_st = _row_flag(row, "is_st", profile)
        if column == "limit_up":
            return profile.is_limit_up(str(row.ts_code), pre_close=pre_close, price=price, is_st=is_st)
        return profile.is_limit_down(str(row.ts_code), pre_close=pre_close, price=price, is_st=is_st)
    return False


def roll_symbol(
    state: SymbolState | None,
    working: pd.DataFrame,
    params: RollParams,
    profile: AShareMarketProfile,
) -> list[RolledDay]:
    """从冻结点状态（或新股零状态）逐 bar 推进到窗口末。

    ``working`` 为装配器输出的该股 frame（含信号求值所需的全部历史上下文行）。
    正常应覆盖 state.state_date；若后续行情修订删除冻结日，则只从下一有效
    bar 续跑，不虚构冻结日信号。行处理顺序/费用/校验与引擎逐语句对应。
    """
    if params.trailing_stop_pct is not None:
        raise NotImplementedError("trailing_stop 滚动暂不支持（showcase 三 job 均未启用）")
    if working.empty:
        return []

    working = working.sort_values("trade_date").reset_index(drop=True)
    working["trade_date"] = pd.to_datetime(working["trade_date"])
    # 新股窗口内因子列全 NULL 时 psycopg 给 object dtype 的 None 列，比较会
    # TypeError；转数值（None→NaN，比较结果 False）与 evaluate_expression_signal
    # 的 fillna(False) 口径一致——全期引擎遇到 float64 NaN 列时行为相同。
    from quant_research_engine.evaluation.signals import referenced_fields

    for column in referenced_fields(params.entry_signal) | referenced_fields(params.exit_signal):
        if column in working.columns:
            working[column] = pd.to_numeric(working[column], errors="coerce")
    working["entry_signal"] = evaluate_expression_signal(working, params.entry_signal)
    if params.exit_signal is not None:
        working["exit_signal"] = evaluate_expression_signal(working, params.exit_signal)
    n_rows = len(working)

    missing_freeze_bar = False
    if state is None or state.fresh:
        start_idx = 0
        cash = params.initial_cash
        quantity = 0
        entry_pos: int | None = None
        entry_price: float | None = None
        pending_sell_index: int | None = None
        pending_sell_reason: str | None = None
    else:
        matches = working.index[working["trade_date"] == state.state_date]
        missing_freeze_bar = len(matches) == 0
        if missing_freeze_bar:
            working = working.loc[working["trade_date"] > state.state_date].reset_index(drop=True)
            if working.empty:
                return []
            n_rows = len(working)
            start_idx = 0
        else:
            start_idx = int(matches[0])
        cash = state.cash
        quantity = state.quantity
        entry_pos = (start_idx - state.bars_held) if quantity > 0 else None
        entry_price = state.entry_price if quantity > 0 else None
        pending_sell_index = (
            (0 if missing_freeze_bar else start_idx + 1) if state.pending_sell else None
        )
        pending_sell_reason = "exit_signal" if state.pending_sell else None

    pending_buy_index: int | None = None
    day_rows: list[tuple[Any, ...]] = []
    fills: dict[pd.Timestamp, list[int]] = {}  # trade_date -> [n_entries, n_exits]
    fill_events: dict[pd.Timestamp, list[dict[str, Any]]] = {}

    def _fill(ts: pd.Timestamp, slot: int, order: Order) -> None:
        entry = fills.setdefault(ts, [0, 0])
        entry[slot] += 1
        fill_events.setdefault(ts, []).append({
            "ts_code": order.symbol, "side": order.side.value,
            "price": float(order.price), "quantity": int(order.quantity),
        })

    def _schedule_exit(index: int, row: Any) -> None:
        """出场信号/风控调度到下一 bar（与引擎 elif 链优先级一致）。"""
        nonlocal pending_sell_index, pending_sell_reason
        if (
            params.stop_loss_pct is not None
            and float(row[params.mark_price_column]) <= float(entry_price) * (1 - params.stop_loss_pct)
            and index + 1 < n_rows
        ):
            if pending_sell_index is None or index + 1 < pending_sell_index:
                pending_sell_index = index + 1
                pending_sell_reason = "stop_loss"
        elif (
            params.take_profit_pct is not None
            and float(row[params.mark_price_column]) >= float(entry_price) * (1 + params.take_profit_pct)
            and index + 1 < n_rows
        ):
            if pending_sell_index is None or index + 1 < pending_sell_index:
                pending_sell_index = index + 1
                pending_sell_reason = "take_profit"
        elif (
            params.exit_signal is not None
            and bool(row.get("exit_signal", False))
            and index + 1 < n_rows
        ):
            if pending_sell_index is None or index + 1 < pending_sell_index:
                pending_sell_index = index + 1
                pending_sell_reason = "exit_signal"

    for index in range(start_idx, n_rows):
        row = working.iloc[index]
        trade_date = row["trade_date"]

        if index == start_idx and state is not None and not state.fresh and not missing_freeze_bar:
            # 冻结日行：状态已是该日收盘后结果，只补做「末日信号调度」——
            # 全期回测在此日为止（index+1 == len），未调度的入场/出场信号
            # 在延展窗口中等价于调度到下一 bar。持仓期出场若应在冻结日触发，
            # 基线产物中必然已经成交（不可能仍持仓），无需补。
            if quantity > 0:
                if pending_sell_index is None:
                    _schedule_exit(index, row)
            elif bool(row["entry_signal"]):
                pending_buy_index = index + 1
            continue

        # 1. 待定买入执行
        if pending_buy_index == index and quantity == 0:
            price_raw = float(row[params.entry_price_column])
            price = profile.apply_slippage(OrderSide.BUY, price_raw)
            raw_quantity = int(cash // price)
            buy_quantity = profile.round_order_quantity(OrderSide.BUY, raw_quantity)
            if buy_quantity <= 0:
                pending_buy_index = None
            else:
                order = Order(
                    symbol=str(row["ts_code"]),
                    trade_date=trade_date.date(),
                    side=OrderSide.BUY,
                    order_type=OrderType.MARKET,
                    quantity=buy_quantity,
                    price=price,
                )
                validation = profile.validate_order(
                    order,
                    is_suspended=_row_flag(row, "is_suspended", profile),
                    limit_up=_row_flag(row, "limit_up", profile),
                    limit_down=_row_flag(row, "limit_down", profile),
                )
                if not validation.allowed:
                    pending_buy_index = None
                else:
                    cost = profile.calculate_cost(OrderSide.BUY, order.notional)
                    if order.notional + cost > cash:
                        shrunk = profile.fit_buy_quantity_to_cash(buy_quantity, price, cash)
                        if shrunk > 0:
                            buy_quantity = shrunk
                            order = Order(
                                symbol=str(row["ts_code"]),
                                trade_date=trade_date.date(),
                                side=OrderSide.BUY,
                                order_type=OrderType.MARKET,
                                quantity=buy_quantity,
                                price=price,
                            )
                            cost = profile.calculate_cost(OrderSide.BUY, order.notional)
                        else:
                            pending_buy_index = None
                            order = None
                    if order is not None:
                        cash -= order.notional + cost
                        quantity = buy_quantity
                        entry_pos = index
                        entry_price = price
                        _fill(trade_date, 0, order)
                        pending_buy_index = None

        # 2. 持仓管理（待定出场执行 / 新出场调度）
        if quantity > 0 and entry_pos is not None:
            sell_reason: str | None = None
            if pending_sell_index is not None and index == pending_sell_index:
                sell_reason = pending_sell_reason or "exit_signal"
            elif params.holding_days > 0 and index == entry_pos + params.holding_days:
                sell_reason = "holding_period"
            else:
                _schedule_exit(index, row)

            if sell_reason is not None:
                price_raw = float(row[params.exit_price_column])
                price = profile.apply_slippage(OrderSide.SELL, price_raw)
                order = Order(
                    symbol=str(row["ts_code"]),
                    trade_date=trade_date.date(),
                    side=OrderSide.SELL,
                    order_type=OrderType.MARKET,
                    quantity=quantity,
                    price=price,
                )
                validation = profile.validate_order(
                    order,
                    is_suspended=_row_flag(row, "is_suspended", profile),
                    limit_up=_row_flag(row, "limit_up", profile),
                    limit_down=_row_flag(row, "limit_down", profile),
                )
                if not validation.allowed:
                    pending_sell_index = index + 1
                    pending_sell_reason = sell_reason
                else:
                    cost = profile.calculate_cost(OrderSide.SELL, order.notional)
                    cash += order.notional - cost
                    quantity = 0
                    entry_pos = None
                    entry_price = None
                    pending_sell_index = None
                    pending_sell_reason = None
                    _fill(trade_date, 1, order)

        # 3. 入场信号调度
        if quantity == 0 and pending_buy_index is None and bool(row["entry_signal"]) and index + 1 < n_rows:
            pending_buy_index = index + 1

        # 4. 收盘估值
        mark_price = float(row[params.mark_price_column])
        market_value = quantity * mark_price
        cur_entry_date = working.iloc[entry_pos]["trade_date"] if entry_pos is not None else None
        cur_bars_held = (index - entry_pos) if (entry_pos is not None and quantity > 0) else 0
        day_rows.append((
            trade_date, cash, quantity, market_value, cash + market_value,
            cur_entry_date, entry_price, cur_bars_held, pending_sell_index is not None,
        ))

    days: list[RolledDay] = []
    for trade_date, cash_v, qty_v, mv_v, eq_v, ed_v, ep_v, held_v, ps_v in day_rows:
        n_entries, n_exits = fills.get(trade_date, [0, 0])
        days.append(RolledDay(
            trade_date=trade_date, cash=cash_v, quantity=qty_v,
            market_value=mv_v, total_equity=eq_v,
            entries=n_entries, exits=n_exits,
            entry_date=pd.Timestamp(ed_v) if ed_v is not None else None,
            entry_price=float(ep_v) if ep_v is not None else None,
            bars_held=int(held_v), pending_sell=bool(ps_v),
            events=list(fill_events.get(trade_date, [])),
        ))
    return days


# ---------------------------------------------------------------------------
# 组合级聚合（预留初始资金账户口径）
# ---------------------------------------------------------------------------


def aggregate_portfolio(
    new_rows: dict[str, list[RolledDay]],
    freeze: FreezeState,
    initial_cash: float,
) -> list[dict[str, Any]]:
    """聚合为与全期引擎一致的预留初始资金账户净值。

    没有当日新 bar 的账户沿用最近权益；尚未上市账户以 initial_cash 计现金。
    新出现账户同时进入前后期权益，不会被误认为当日新增收益。
    """
    by_date: dict[pd.Timestamp, dict[str, RolledDay]] = {}
    for symbol, days in new_rows.items():
        for day in days:
            by_date.setdefault(day.trade_date, {})[symbol] = day
    if not by_date:
        return []

    equities = {symbol: state.total_equity for symbol, state in freeze.states.items()}
    cash_values = {symbol: state.cash for symbol, state in freeze.states.items()}
    quantities = {symbol: state.quantity for symbol, state in freeze.states.items()}
    market_values = {
        symbol: state.total_equity - state.cash for symbol, state in freeze.states.items()
    }
    for symbol in freeze.symbols - equities.keys():
        equities[symbol] = initial_cash
        cash_values[symbol] = initial_cash
        quantities[symbol] = 0
        market_values[symbol] = 0.0

    rows: list[dict[str, Any]] = []
    previous_total = freeze.portfolio_total_equity
    for trade_date in sorted(by_date):
        today = by_date[trade_date]
        for symbol, day in today.items():
            if symbol not in equities:
                previous_total += initial_cash
            equities[symbol] = day.total_equity
            cash_values[symbol] = day.cash
            quantities[symbol] = day.quantity
            market_values[symbol] = day.market_value
        total_equity = sum(equities.values())
        daily_return = total_equity / previous_total - 1.0 if previous_total > 0 else 0.0
        rows.append({
            "trade_date": trade_date.date().isoformat(),
            "daily_return": daily_return,
            "equity": total_equity,
            "cash": sum(cash_values.values()),
            "market_value": sum(market_values.values()),
            "n_positions": sum(quantity > 0 for quantity in quantities.values()),
            "n_entries": sum(day.entries for day in today.values()),
            "n_exits": sum(day.exits for day in today.values()),
            "events": [ev for day in today.values() for ev in day.events],
        })
        previous_total = total_equity
    return rows


# ---------------------------------------------------------------------------
# 任务级滚动
# ---------------------------------------------------------------------------


def freeze_state_to_dict(state: FreezeState) -> dict[str, Any]:
    return {
        "freeze_date": pd.Timestamp(state.freeze_date).isoformat(),
        "portfolio_total_equity": float(state.portfolio_total_equity),
        "symbols": sorted(str(s) for s in state.symbols),
        "equity_at_freeze": {k: float(v) for k, v in state.equity_at_freeze.items()},
        "states": {
            symbol: {
                "symbol": s.symbol, "state_date": pd.Timestamp(s.state_date).isoformat(),
                "cash": float(s.cash), "quantity": int(s.quantity),
                "total_equity": float(s.total_equity),
                "entry_date": pd.Timestamp(s.entry_date).isoformat() if s.entry_date is not None else None,
                "entry_price": float(s.entry_price) if s.entry_price is not None else None,
                "bars_held": int(s.bars_held), "pending_sell": bool(s.pending_sell),
                "fresh": bool(s.fresh),
            }
            for symbol, s in sorted(state.states.items())
        },
    }


def freeze_state_from_dict(data: dict[str, Any]) -> FreezeState:
    states = {}
    for symbol, raw in (data.get("states") or {}).items():
        states[symbol] = SymbolState(
            symbol=str(raw["symbol"]), state_date=pd.Timestamp(raw["state_date"]),
            cash=float(raw["cash"]), quantity=int(raw["quantity"]),
            total_equity=float(raw["total_equity"]),
            entry_date=pd.Timestamp(raw["entry_date"]) if raw.get("entry_date") else None,
            entry_price=float(raw["entry_price"]) if raw.get("entry_price") is not None else None,
            bars_held=int(raw.get("bars_held") or 0),
            pending_sell=bool(raw.get("pending_sell")), fresh=bool(raw.get("fresh", False)),
        )
    return FreezeState(
        freeze_date=pd.Timestamp(data["freeze_date"]), states=states,
        equity_at_freeze={k: float(v) for k, v in (data.get("equity_at_freeze") or {}).items()},
        symbols={str(s) for s in (data.get("symbols") or list(states))},
        portfolio_total_equity=float(data["portfolio_total_equity"]),
    )


def advance_freeze_state(
    job: dict[str, Any],
    store: Any,
    state: FreezeState,
    target_date: date,
    *,
    log: Any = print,
    symbols: list[str] | None = None,
) -> tuple[list[dict[str, Any]], FreezeState, dict[str, Any]]:
    """从已提交的FreezeState推进到target_date，返回增量行与推进后的完整状态。"""
    from quant_research_engine.data.assembler import ResearchFrameAssembler

    after_date = pd.Timestamp(state.freeze_date).date()
    if target_date <= after_date:
        return [], state, {"job_id": job.get("job_id"), "note": "目标日期无需推进"}

    roll_params, market_fields, spec, profile = build_roll_params(job)
    assembler = ResearchFrameAssembler(store)
    metadata = store.load_security_metadata(ts_codes=None)
    meta_flags = metadata[["ts_code", "is_st", "is_suspended"]].copy()
    if symbols is None:
        active = _symbols_with_new_bars(store, after_date, target_date)
        todo_symbols = sorted(active & state.symbols)
    else:
        todo_symbols = list(symbols)

    new_days: dict[str, list[RolledDay]] = {}
    new_states = dict(state.states)
    for symbol in todo_symbols:
        prev = state.states.get(symbol)
        if prev is None:
            win_start = state.freeze_date.date() + timedelta(days=1)
            roll_state = None
        else:
            win_start = (prev.state_date - pd.Timedelta(days=SIGNAL_WARMUP_DAYS)).date()
            roll_state = prev
        frame = assembler.build(
            ts_codes=[symbol], start=win_start, end=target_date,
            market_fields=market_fields, factor_fields=spec.factor_fields,
            include_metadata=False,
        )
        if frame.empty:
            continue
        frame = frame.merge(meta_flags, on="ts_code", how="left")
        frame = frame.loc[frame["ts_code"].astype(str) == symbol]
        days = roll_symbol(roll_state, frame, roll_params, profile)
        days = [d for d in days if pd.Timestamp(d.trade_date).date() > after_date]
        if not days:
            continue
        new_days[symbol] = days
        last_day = days[-1]
        new_states[symbol] = SymbolState(
            symbol=symbol, state_date=pd.Timestamp(last_day.trade_date),
            cash=float(last_day.cash), quantity=int(last_day.quantity),
            total_equity=float(last_day.total_equity),
            entry_date=(pd.Timestamp(last_day.entry_date) if last_day.entry_date is not None else None),
            entry_price=(float(last_day.entry_price) if last_day.entry_price is not None else None),
            bars_held=int(last_day.bars_held), pending_sell=bool(last_day.pending_sell), fresh=False,
        )
        log(f"  tracking {job.get('job_id')}: {symbol} 推进至 {pd.Timestamp(last_day.trade_date).date()}")

    rows = aggregate_portfolio(new_days, state, roll_params.initial_cash)
    new_date = pd.Timestamp(rows[-1]["trade_date"]) if rows else state.freeze_date
    new_equity = float(rows[-1]["equity"]) if rows else float(state.portfolio_total_equity)
    next_state = FreezeState(
        freeze_date=new_date, states=new_states,
        equity_at_freeze=state.equity_at_freeze, symbols=set(state.symbols),
        portfolio_total_equity=new_equity,
    )
    return rows, next_state, {
        "job_id": job.get("job_id"), "from_date": after_date.isoformat(),
        "target_date": target_date.isoformat(), "rows_to_push": len(rows),
        "last_date": new_date.date().isoformat(),
    }


def _build_profile(overrides: dict[str, Any] | None) -> AShareMarketProfile:
    from dataclasses import replace

    profile = AShareMarketProfile()
    if overrides:
        valid = {
            k: float(v) for k, v in overrides.items()
            if v is not None and hasattr(profile, k)
        }
        if valid:
            profile = replace(profile, **valid)
    return profile


def _resolve_price_columns(entry_price: Any, exit_price: Any) -> tuple[str, str]:
    entry_col = str(entry_price).strip() if entry_price not in (None, "") else "open"
    exit_col = str(exit_price).strip() if exit_price not in (None, "") else entry_col
    for col in (entry_col, exit_col):
        if col not in PRICE_COLUMN_CHOICES:
            raise ValueError(f"无效成交价列: {col!r}（可选 {'/'.join(PRICE_COLUMN_CHOICES)}）")
    return entry_col, exit_col


def build_roll_params(job: dict[str, Any]) -> tuple[RollParams, list[str], Any, AShareMarketProfile]:
    """从 ECS job（yaml + params）还原引擎请求参数。返回 (roll_params,
    market_fields, spec, profile)。"""
    from quant_research_engine.strategies.spec import StrategySpec

    import yaml as _yaml

    spec = StrategySpec.from_mapping(_yaml.safe_load(str(job["yaml"])))
    params = job.get("params") or {}
    if str(params.get("mode") or "batch") != "batch":
        raise RuntimeError(f"job {job.get('job_id')} 非 batch 模式，滚动器不支持")
    # max_holding_days 显式给时覆盖 YAML（与 worker runner 同口径）
    holding_days = (
        int(params["max_holding_days"])
        if params.get("max_holding_days") is not None
        else spec.holding_days
    )
    entry_col, exit_col = _resolve_price_columns(params.get("entry_price"), params.get("exit_price"))
    market_fields = list(spec.market_fields)
    for col in (entry_col, exit_col):
        if col not in market_fields:
            market_fields.append(col)
    roll = RollParams(
        initial_cash=float(params.get("initial_cash") or 100_000.0),
        entry_signal=spec.signal_expression,
        exit_signal=spec.exit_signal_expression,
        holding_days=holding_days,
        entry_price_column=entry_col,
        exit_price_column=exit_col,
        stop_loss_pct=params.get("stop_loss_pct") or spec.stop_loss_pct,
        take_profit_pct=params.get("take_profit_pct") or spec.take_profit_pct,
        trailing_stop_pct=params.get("trailing_stop_pct") or spec.trailing_stop_pct,
    )
    return roll, market_fields, spec, _build_profile(params.get("profile_overrides"))


def _symbols_with_new_bars(store: Any, start: date, end: date) -> set[str]:
    from sqlalchemy import text

    table = store.qualified_table(store.settings.tables.market_daily_table)
    frame = pd.read_sql_query(
        text(
            f"SELECT DISTINCT ts_code FROM {table} "
            "WHERE trade_date > :start AND trade_date <= :end"
        ),
        con=store.market_engine,
        params={"start": start, "end": end},
    )
    return set(frame["ts_code"].astype(str))


def latest_trade_date(store: Any) -> date:
    from sqlalchemy import text

    table = store.qualified_table(store.settings.tables.market_daily_table)
    frame = pd.read_sql_query(
        text(f"SELECT max(trade_date) AS d FROM {table}"),
        con=store.market_engine,
    )
    return pd.Timestamp(frame.iloc[0]["d"]).date()


def roll_job(
    job: dict[str, Any],
    store: Any,
    target_date: date,
    *,
    runs_root: Path = RUNS_ROOT,
    artifacts_dir: Path | None = None,
    symbols: list[str] | None = None,
    log: Any = print,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """滚动单个 showcase job 至 target_date，返回 (待推送行, 诊断信息)。

    ``artifacts_dir``/``symbols`` 为测试注入口：缺省按 ECS 下发的 ``run_id`` 解析基线
    产物、股票集取「冻结日后有新 bar」的全市场股票。
    """
    from quant_research_engine.data.assembler import ResearchFrameAssembler

    job_id = int(job["job_id"])
    last_daily = job.get("last_daily")
    last_daily_date = pd.Timestamp(str(last_daily)).date() if last_daily else None
    if last_daily_date and target_date <= last_daily_date:
        return [], {"job_id": job_id, "note": "目标日期已滚动，无需重复计算"}
    if artifacts_dir is None:
        artifacts_dir = resolve_run_dir(job, runs_root)
    freeze = reconstruct_states(artifacts_dir)
    roll_params, market_fields, spec, profile = build_roll_params(job)

    if target_date <= freeze.freeze_date.date():
        return [], {"job_id": job_id, "note": "目标日期不晚于冻结日，无需滚动"}

    assembler = ResearchFrameAssembler(store)
    metadata = store.load_security_metadata(ts_codes=None)
    meta_flags = metadata[["ts_code", "is_st", "is_suspended"]].copy()

    if symbols is None:
        active = _symbols_with_new_bars(store, freeze.freeze_date.date(), target_date)
        # 固定基线宇宙：冻结后新上市股票不能带着新增初始资金中途计入，
        # 否则组合权益跳变且与冻结总收益口径断裂。
        symbols = sorted(active & freeze.symbols)
    new_rows: dict[str, list[RolledDay]] = {}
    n_fresh = 0
    for pos, symbol in enumerate(symbols, 1):
        state = freeze.states.get(symbol)
        if state is None:
            state = SymbolState(
                symbol=symbol, state_date=freeze.freeze_date,
                cash=roll_params.initial_cash, quantity=0, total_equity=0.0,
                entry_date=None, entry_price=None, bars_held=0,
                pending_sell=False, fresh=True,
            )
            win_start = freeze.freeze_date.date() + timedelta(days=1)
            n_fresh += 1
        else:
            win_start = state.state_date.date() - timedelta(days=SIGNAL_WARMUP_DAYS)
        frame = assembler.build(
            ts_codes=[symbol],
            start=win_start,
            end=target_date,
            market_fields=market_fields,
            factor_fields=spec.factor_fields,
            include_metadata=False,
        )
        if frame.empty:
            continue
        frame = frame.merge(meta_flags, on="ts_code", how="left")
        frame = frame.loc[frame["ts_code"].astype(str) == symbol]
        days = roll_symbol(None if state.fresh else state, frame, roll_params, profile)
        days = [d for d in days if d.trade_date.date() > freeze.freeze_date.date()]
        if days:
            new_rows[symbol] = days
        if pos % 500 == 0:
            log(f"  job {job_id}: {pos}/{len(symbols)} 股已处理")

    rows = aggregate_portfolio(new_rows, freeze, roll_params.initial_cash)
    pending_rows = [r for r in rows if last_daily_date is None or r["trade_date"] > last_daily_date.isoformat()]
    diag = {
        "job_id": job_id,
        "freeze_date": freeze.freeze_date.date().isoformat(),
        "last_daily": last_daily_date.isoformat() if last_daily_date else None,
        "target_date": target_date.isoformat(),
        "symbols_with_new_bars": len(symbols),
        "fresh_symbols": n_fresh,
        "rolled_symbols": len(new_rows),
        "rows_total": len(rows),
        "rows_to_push": len(pending_rows),
    }
    return pending_rows, diag


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="经典策略展示页增量日更滚动器")
    parser.add_argument("--date", type=date.fromisoformat, default=None,
                        help="滚动到的交易日（默认：数据库最新交易日）")
    parser.add_argument("--job", type=int, action="append", default=None,
                        help="只滚动指定 job_id（默认全部激活 showcase job）")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", default=True,
                      help="只打印不上送（默认）")
    mode.add_argument("--push", action="store_true",
                      help="推送 ECS showcase_daily（幂等 upsert）")
    args = parser.parse_args(argv)

    env = load_worker_env()
    base_url = os.environ.get("QRE_SAAS_BASE_URL")
    token = os.environ.get("QRE_WORKER_TOKEN")
    if not base_url or not token:
        print("缺少 QRE_SAAS_BASE_URL / QRE_WORKER_TOKEN（/etc/qre-saas-worker.env）", file=sys.stderr)
        return 2

    from quant_research_engine.data.postgres import PostgresDataStore
    from quant_research_engine.data.settings import DatabaseSettings

    # 与 worker/CLI 基线执行同一构造路径：显式 market_db_url，price_basis 取
    # 默认 "qfq"（表内现存的原始价按原样读取，不做 ×adj_factor 复权）。
    # 冻结基线产物即此口径（成交价为原始价），必须保持一致。
    db_url = os.environ.get("QRE_MARKET_DB_URL")
    if not db_url:
        print("缺少 QRE_MARKET_DB_URL（/etc/qre-saas-worker.env）", file=sys.stderr)
        return 2
    store = PostgresDataStore(DatabaseSettings(market_db_url=db_url))
    store.ping()

    target = args.date or latest_trade_date(store)
    print(f"滚动目标交易日: {target}")

    jobs = fetch_showcase_jobs(base_url, token)
    if args.job:
        wanted = set(args.job)
        jobs = [j for j in jobs if int(j["job_id"]) in wanted]
    if not jobs:
        print("无匹配的激活 showcase job")
        return 0

    exit_code = 0
    for job in jobs:
        job_id = int(job["job_id"])
        try:
            rows, diag = roll_job(job, store, target)
        except Exception as exc:
            print(f"job {job_id} 滚动失败: {exc}", file=sys.stderr)
            exit_code = 1
            continue
        print(
            f"job {job_id} [{job.get('strategy_name')}] 冻结日={diag.get('freeze_date')} "
            f"last_daily={diag.get('last_daily')} 新bar股数={diag.get('symbols_with_new_bars')} "
            f"(新股 {diag.get('fresh_symbols')}) 滚动股数={diag.get('rolled_symbols')} "
            f"待推送 {diag.get('rows_to_push')} 行"
        )
        for r in rows:
            print(
                f"  {r['trade_date']} daily_return={r['daily_return']:.10f} "
                f"equity={r['equity']:.2f} n_pos={r['n_positions']} "
                f"entries={r['n_entries']} exits={r['n_exits']}"
            )
        if args.push and rows:
            pushed = push_daily_rows(base_url, token, job_id, rows)
            print(f"job {job_id} 已推送 {pushed} 行（幂等 upsert）")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
