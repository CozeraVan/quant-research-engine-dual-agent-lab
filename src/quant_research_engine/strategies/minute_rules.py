"""分钟回测参数与信号表达式规则（纯 AST/常量，无 pandas/DB 依赖，服务端与 Worker 共用同源）。

内测一期（timeframe='1m'）硬边界：
- 显式指定股票代码 1~10 只（禁全市场/板块/universe/random_n）；
- 回测跨度 ≤60 个自然日；
- 仅批量模式（每股独立初始资金）；
- 信号只引用分钟 K 线量价基础字段（open/high/low/close/vol/amount），
  禁止直接引用日线预计算因子列（周期不一致会产生错位/前视）；
- 允许的方法链仅：.shift(n>=0)、.diff(n>=1)、.rolling(n).mean()/.std()、.ewm(span=n).mean()（固定 adjust=False）。
逐笔（tick）在公网显式保留枚举但未开放提交。
"""

from __future__ import annotations

import ast
from typing import Any

TIMEFRAME_DAILY = "1d"
TIMEFRAME_MINUTE = "1m"
TIMEFRAME_TICK = "tick"
SUPPORTED_TIMEFRAMES = (TIMEFRAME_DAILY, TIMEFRAME_MINUTE, TIMEFRAME_TICK)

MINUTE_ALLOWED_FIELDS = frozenset({"open", "high", "low", "close", "vol", "amount"})
MINUTE_MAX_CODES = 10
MINUTE_MAX_DAYS = 60
MINUTE_DAILY_LIMIT = 20
MINUTE_MAX_BARS_TOTAL = 250_000
MINUTE_MAX_WINDOW = 2000

_BIN_OPS = {ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.BitAnd, ast.BitOr}
_CMP_OPS = {ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq}
_UNARY_OPS = {ast.USub, ast.UAdd, ast.Not, ast.Invert}


def normalize_timeframe(raw: Any) -> str:
    s = str(raw if raw is not None else "1d").strip().lower() or "1d"
    aliases = {
        "daily": "1d", "day": "1d", "d": "1d",
        "minute": "1m", "1min": "1m", "min": "1m",
        "逐笔": "tick", "tick_by_tick": "tick",
    }
    return aliases.get(s, s)


def _static_int(node: ast.AST) -> int | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
        return int(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = _static_int(node.operand)
        if v is None:
            return None
        return v if isinstance(node.op, ast.UAdd) else -v
    return None


def _series_ast_check(node: ast.AST) -> None:
    """校验数值序列子表达式（字段/常量/算术/白名单方法链）。"""
    if isinstance(node, ast.Name):
        if node.id not in MINUTE_ALLOWED_FIELDS:
            raise ValueError(
                f"分钟信号字段「{node.id}」不支持：仅允许分钟 K 线量价字段 "
                f"{sorted(MINUTE_ALLOWED_FIELDS)}，不能直接引用日线预计算因子（如 ema_5/rsi_14）"
            )
        return
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("分钟数值表达式仅允许数字常量")
        return
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        _series_ast_check(node.operand)
        return
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS and not isinstance(node.op, (ast.BitAnd, ast.BitOr)):
        _series_ast_check(node.left)
        _series_ast_check(node.right)
        return
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
        attr = node.func.attr
        if attr.startswith("_"):
            raise ValueError("禁止访问下划线属性或方法")
        if attr in ("shift", "diff"):
            if len(node.args) > 1 or any(k.arg not in (None, "periods") for k in node.keywords):
                raise ValueError(f"{attr} 参数格式不支持")
            raw_n = node.args[0] if node.args else (node.keywords[0].value if node.keywords else ast.Constant(value=1))
            n = _static_int(raw_n)
            if n is None or n < (0 if attr == "shift" else 1):
                raise ValueError(f"分钟信号禁止负周期或动态周期：{attr} 参数须为 >= {0 if attr == 'shift' else 1} 的整数（防未来函数）")
            _series_ast_check(node.func.value)
            return
        if attr in ("mean", "std") and not node.args and not node.keywords:
            base = node.func.value
            if isinstance(base, ast.Call) and isinstance(base.func, ast.Attribute):
                battr = base.func.attr
                if attr == "mean" and battr == "ewm":
                    raw = _kw_or_arg(base, "span", "span")
                    n = _static_int(raw)
                    if n is None or n < 1 or n > MINUTE_MAX_WINDOW:
                        raise ValueError(f"ewm span 须为 1~{MINUTE_MAX_WINDOW} 的静态整数")
                    _series_ast_check(base.func.value)
                    return
                if battr == "rolling" and attr in ("mean", "std"):
                    raw = _kw_or_arg(base, "window", "window")
                    n = _static_int(raw)
                    if n is None or n < 1 or n > MINUTE_MAX_WINDOW:
                        raise ValueError(f"rolling window 须为 1~{MINUTE_MAX_WINDOW} 的静态整数")
                    _series_ast_check(base.func.value)
                    return
        raise ValueError(f"分钟信号方法链不支持：.{attr}()（仅允许 .shift/.diff/.rolling(n).mean()/.std()/.ewm(span=n).mean()）")
    raise ValueError(f"分钟信号不支持的语法元素：{type(node).__name__}")


def _kw_or_arg(call: ast.Call, kw_name: str, pos_label: str) -> ast.AST:
    if len(call.args) > 1 or any(k.arg not in (None, kw_name) for k in call.keywords):
        raise ValueError(f"{pos_label} 只允许一个窗口参数")
    if call.args:
        return call.args[0]
    for k in call.keywords:
        if k.arg == kw_name:
            return k.value
    return None


def validate_minute_expr(expr: str) -> set[str]:
    """严格校验分钟信号布尔表达式，返回引用的字段名集合；非法抛 ValueError。"""
    if not isinstance(expr, str) or not expr.strip():
        raise ValueError("分钟信号表达式不能为空")
    if len(expr) > 4000:
        raise ValueError("分钟信号表达式过长")
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"分钟信号语法错误：{exc.msg}") from exc
    _bool_ast_check(tree.body)
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    bad = names - MINUTE_ALLOWED_FIELDS
    if bad:
        raise ValueError(f"分钟信号含非量价字段：{sorted(bad)}")
    return set(names)


def _bool_ast_check(node: ast.AST) -> None:
    if isinstance(node, ast.BoolOp):
        if not isinstance(node.op, (ast.And, ast.Or)):
            raise ValueError("分钟布尔逻辑只支持 and/or")
        for v in node.values:
            _bool_ast_check(v)
        return
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.Not, ast.Invert)):
        _bool_ast_check(node.operand)
        return
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.BitAnd, ast.BitOr)):
        _bool_ast_check(node.left)
        _bool_ast_check(node.right)
        return
    if isinstance(node, ast.Compare):
        if any(type(op) not in _CMP_OPS for op in node.ops):
            raise ValueError("分钟比较运算符不支持")
        _series_ast_check(node.left)
        for c in node.comparators:
            _series_ast_check(c)
        return
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return
    # 允许纯数值阈值表达式包在比较外被括号包裹等情况由 compare 分支处理；裸 Series 不算布尔信号
    raise ValueError(f"分钟信号必须是布尔比较或逻辑组合表达式，当前子节点 {type(node).__name__} 不合法")


def minute_yaml_signal_exprs(yaml_raw: dict[str, Any]) -> tuple[str, str]:
    sig = yaml_raw.get("signal") if isinstance(yaml_raw, dict) else {}
    if not isinstance(sig, dict):
        raise ValueError("分钟策略 YAML 的 signal 段必须是映射（含 entry / exit 字符串表达式）")
    entry = str(sig.get("entry") or "").strip()
    exit_ = str(sig.get("exit") or "").strip()
    return entry, exit_
