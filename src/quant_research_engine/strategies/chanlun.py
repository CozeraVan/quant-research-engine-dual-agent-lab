"""缠论日线结构分析器（首版，独立于普通 pandas 表达式策略）。

本模块是 ``CR-2026-11-03_chanlun_structure_backtest.md`` 的首版实现，只负责：

1. 确定性包含处理、分型、笔、线段与固定中枢；
2. 逐 bar 因果信号（B1/B2/B3 买入，S1/S2/S3 仅作退出诊断）；
3. 结构止损与 2R 止盈价格。

设计边界（首版明确取舍，后续接入方必须知悉）
------------------------------------------------

* **逐 bar 全前缀重算**：为了在首版严格保证「追加未来 bar 不改变过去输出」，
  :func:`generate_chanlun_signals` 对每个交易日 ``t`` 重新计算
  ``[max(0, t - scan_bars + 1), t]`` 窗口内的完整结构，只取 ``t`` 当日的
  信号与窗口末端状态。复杂度为 ``O(n * scan_bars)``，1500 行默认窗口下单只
  股票可能需要数十秒；这是首版接受的取舍，优化留给接入方。
* **无未来函数**：分型需要右侧合并 K 之后再出现一根独立合并 K 才确认
  （``confirm_pos = merged[i + 2].start_pos``）；笔需要后续反向分型确认，
  信号只在笔被反向分型确认的那根 bar 发出，绝不回填到历史极值日。
* **A 股只做多**：S1/S2/S3 只写入退出诊断列 ``exit_signal``，不建立空仓。

位置与价格口径
--------------

* 所有 ``*_pos`` 字段都是**排序后输入中的 0-based 位置**，不是日期，也不是
  ``DataFrame`` 索引标签。``confirmed_bi_end`` / ``confirmed_fractal_end``
  无值时为 ``-1``。
* ``b1_price_tolerance`` 使用绝对价格单位；``b2_atr_tolerance`` 使用 ATR 倍数。
* ``atr`` 列缺失或为 NaN 时按 0 处理，NaN 在整列上向前填充最近有效值。
* ``macd_hist`` 列缺失或 NaN 时按 0 处理。

结构规则
--------

* 包含处理：``(h >= lh and l <= ll) or (h <= lh and l >= ll)`` 视为包含；
  向上合并取 ``high=max, low=max``，向下合并取 ``high=min, low=min``；
  保留首根 open、末根 close，以及原始起止位置和极值位置。
* 分型：三根冻结合并 K，顶/底都要求严格 ``>`` / ``<``；右侧未冻结不成分型。
* 笔：分型严格交替，合并 K 下标差至少 ``min_bi_bars - 1``；同向更极端分型
  替换暂定端点，反向间距不足时保留已有结构。
* 中枢：初始 ``pivot_bi_count`` 笔的 ``ZG=min(high)``、``ZD=max(low)``，
  要求 ``ZG > ZD``；延伸笔只追加、ZG/ZD 永不收紧；完全脱离即封闭，
  封闭后从该脱离笔重新收集。
* 线段（同向推进版本，仅诊断）：至少三笔；起点 ``S`` 取
  ``bis[S].direction``，初始端点 ``E=S+2``，若第三笔端点未推进（升段要求
  ``bis[E].end_price > bis[S].end_price``，降段反之）则 ``S`` 后移一笔重新
  尝试；同向笔更极端则更新 ``E``，否则段结束于 ``E``；反向笔跌破
  ``bis[i-2].low``（升段）或升破 ``bis[i-2].high``（降段）时段结束于
  ``E``；下一段从 ``E+1`` 开始。线段不参与任何信号。
* 背驰：只累加同号 MACD 柱（向下取负柱绝对值，向上取正柱），区间包含笔
  两个端点；价格必须创新低/新高，且面积比 ``< divergence_area_ratio``。
  前一同向笔面积为 0 时不报背驰；当前面积为 0 允许面积比为 0。
* B1：当前向下笔背驰，且 ``abs(close[t] - current.end_price) <=
  b1_price_tolerance``。S1 对称：当前向上笔背驰且收盘接近该笔高点。
* B2：当前向下笔终点高于前一向下笔终点（不创新低），且
  ``abs(close[t] - current.end_price) <= b2_atr_tolerance * atr[t]``；
  不要求背驰。S2 对称：当前向上笔终点低于前一向上笔终点且收盘接近该笔高点。
* B3：倒序检查已封闭中枢（``active=False``）；中枢最后一笔必须严格早于
  当前笔，中枢之后出现向上笔 ``high > ZG``，突破笔之后（不含突破笔）所有
  笔 ``low > ZG``，且当前向下笔收盘站上 ZG。S3 对称：之后出现向下笔
  ``low < ZD``，之后所有笔 ``high < ZD``，当前向上笔收盘跌破 ZD。不使用
  未封闭中枢，也不使用 ATR 突破缓冲。

风险等级与信号
--------------

* risk_level 0–9：只允许 B1；10–19：B1+B2；20–30：B1+B2+B3。
* 诊断列 ``b1_signal`` / ``b2_signal`` / ``b3_signal`` 始终按结构计算，
  ``entry_signal`` 再按风险等级门控。
* 信号 bar 上 ``stop_price = min(最近两笔端点, 最新中枢 ZD) - 0.3 * ATR``，
  ``take_profit_price = close + 2 * (close - stop_price)``；止损不低于
  收盘价时该 bar 不产生 entry（诊断标志仍保留）。
* ``exit_signal = s1 or s2 or s3``，不做空。
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import math

import numpy as np
import pandas as pd


__all__ = [
    "Bi",
    "ChanLunConfig",
    "ChanLunResult",
    "ChanLunStructure",
    "Fractal",
    "MergedBar",
    "Pivot",
    "Segment",
    "allowed_buy_types",
    "analyze_chanlun",
    "analyze_chanlun_structure",
    "generate_chanlun_signals",
]


_REQUIRED_COLUMNS = ("trade_date", "open", "high", "low", "close")

_OUTPUT_COLUMNS = (
    "entry_signal",
    "exit_signal",
    "signal_type",
    "stop_price",
    "take_profit_price",
    "confirmed_bi_end",
    "confirmed_fractal_end",
    "confirmed_bi_price",
    "confirmed_fractal_price",
    "bi_direction",
    "pivot_zg",
    "pivot_zd",
    "pivot_active",
    "risk_level",
    "b1_signal",
    "b2_signal",
    "b3_signal",
    "s1_signal",
    "s2_signal",
    "s3_signal",
    "divergence",
    "divergence_ratio",
)

_BOOL_COLUMNS = (
    "entry_signal",
    "exit_signal",
    "pivot_active",
    "b1_signal",
    "b2_signal",
    "b3_signal",
    "s1_signal",
    "s2_signal",
    "s3_signal",
    "divergence",
)

_INT_COLUMNS = ("confirmed_bi_end", "confirmed_fractal_end", "risk_level")


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_real(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


@dataclass(frozen=True, slots=True)
class ChanLunConfig:
    """缠论结构策略配置。

    所有字段在构造时严格校验，非法值抛 ``ValueError``。
    """

    scan_bars: int = 1500
    min_bi_bars: int = 5
    pivot_bi_count: int = 3
    divergence_area_ratio: float = 0.85
    b1_price_tolerance: float = 3.0
    b2_atr_tolerance: float = 0.6
    risk_level: int = 30

    def __post_init__(self) -> None:
        for name in ("scan_bars", "min_bi_bars", "pivot_bi_count", "risk_level"):
            value = getattr(self, name)
            if not _is_int(value):
                raise ValueError(f"{name} 必须是 int（不接受 bool），实际为 {value!r}")

        if self.scan_bars < 10:
            raise ValueError(f"scan_bars 必须 >= 10，实际为 {self.scan_bars}")
        if self.min_bi_bars < 3:
            raise ValueError(f"min_bi_bars 必须 >= 3，实际为 {self.min_bi_bars}")
        if self.min_bi_bars > self.scan_bars:
            raise ValueError(
                f"min_bi_bars 不能大于 scan_bars，实际为 {self.min_bi_bars} > {self.scan_bars}"
            )
        if self.pivot_bi_count < 3:
            raise ValueError(
                f"pivot_bi_count 必须 >= 3，实际为 {self.pivot_bi_count}"
            )
        if self.pivot_bi_count > self.scan_bars:
            raise ValueError(
                f"pivot_bi_count 不能大于 scan_bars，实际为 "
                f"{self.pivot_bi_count} > {self.scan_bars}"
            )
        if not 0 <= self.risk_level <= 30:
            raise ValueError(f"risk_level 必须在 0..30，实际为 {self.risk_level}")

        if not _is_real(self.divergence_area_ratio):
            raise ValueError(
                f"divergence_area_ratio 必须是有限数值，实际为 {self.divergence_area_ratio!r}"
            )
        if not 0.0 < float(self.divergence_area_ratio) < 1.0:
            raise ValueError(
                f"divergence_area_ratio 必须在 (0, 1) 内，实际为 {self.divergence_area_ratio}"
            )
        for name in ("b1_price_tolerance", "b2_atr_tolerance"):
            value = getattr(self, name)
            if not _is_real(value):
                raise ValueError(f"{name} 必须是有限数值，实际为 {value!r}")
            if float(value) < 0.0:
                raise ValueError(f"{name} 必须 >= 0，实际为 {value}")


def allowed_buy_types(risk_level: int) -> frozenset[str]:
    """按风险等级返回允许的买点类型。

    0–9：``{"B1"}``；10–19：``{"B1", "B2"}``；20–30：``{"B1", "B2", "B3"}``。
    """

    if not _is_int(risk_level):
        raise ValueError(f"risk_level 必须是 int（不接受 bool），实际为 {risk_level!r}")
    if not 0 <= risk_level <= 30:
        raise ValueError(f"risk_level 必须在 0..30，实际为 {risk_level}")
    if risk_level <= 9:
        return frozenset({"B1"})
    if risk_level <= 19:
        return frozenset({"B1", "B2"})
    return frozenset({"B1", "B2", "B3"})


# ---------------------------------------------------------------------------
# 结构数据类
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class MergedBar:
    start_pos: int
    end_pos: int
    count: int
    open: float
    high: float
    low: float
    close: float
    high_pos: int
    low_pos: int


@dataclass(frozen=True, slots=True)
class Fractal:
    kind: str  # "top" | "bottom"
    merged_index: int
    raw_pos: int
    confirm_pos: int
    price: float


@dataclass(frozen=True, slots=True)
class Bi:
    direction: str  # "up" | "down"
    start_merged: int
    end_merged: int
    start_pos: int
    end_pos: int
    start_price: float
    end_price: float
    confirm_pos: int
    finalized_pos: int | None
    high: float
    low: float


@dataclass(frozen=True, slots=True)
class Segment:
    direction: str
    start_bi_index: int
    end_bi_index: int
    start_pos: int
    end_pos: int
    start_price: float
    end_price: float
    start_confirm_pos: int
    end_confirm_pos: int


@dataclass(frozen=True, slots=True)
class Pivot:
    zg: float
    zd: float
    bis: tuple[Bi, ...]
    formed_pos: int
    active: bool
    closed_pos: int | None


@dataclass(frozen=True, slots=True)
class ChanLunStructure:
    """最后 ``scan_bars`` 根输入上的结构快照。"""

    merged_bars: tuple[MergedBar, ...]
    fractals: tuple[Fractal, ...]
    bis: tuple[Bi, ...]
    segments: tuple[Segment, ...]
    pivots: tuple[Pivot, ...]
    pending_bi: Bi | None


@dataclass(frozen=True, slots=True)
class ChanLunResult:
    signals: pd.DataFrame
    structure: ChanLunStructure


@dataclass(frozen=True, slots=True)
class _State:
    merged: tuple[MergedBar, ...]
    fractals: tuple[Fractal, ...]
    confirmed_bis: tuple[Bi, ...]
    pending_bi: Bi | None
    pivots: tuple[Pivot, ...]
    segments: tuple[Segment, ...]


# ---------------------------------------------------------------------------
# 输入归一化
# ---------------------------------------------------------------------------


def _prepare_work(df: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(df, pd.DataFrame):
        raise ValueError(f"df 必须是 pandas.DataFrame，实际为 {type(df).__name__}")
    missing = [column for column in _REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"输入缺少必需列: {missing}")
    work = df.copy()
    if len(work):
        work = work.sort_values(
            "trade_date", kind="mergesort", na_position="last"
        )
    return work


def _numeric_array(work: pd.DataFrame, column: str) -> np.ndarray:
    if column not in work.columns:
        return np.full(len(work), np.nan, dtype=float)
    series = pd.to_numeric(work[column], errors="coerce")
    return series.to_numpy(dtype="float64", na_value=np.nan)


def _valid_mask(work: pd.DataFrame, open_: np.ndarray, high: np.ndarray,
                low: np.ndarray, close: np.ndarray) -> np.ndarray:
    finite = (
        np.isfinite(open_)
        & np.isfinite(high)
        & np.isfinite(low)
        & np.isfinite(close)
    )
    positive = (open_ > 0) & (high > 0) & (low > 0) & (close > 0)
    ordered = high >= low
    dated = work["trade_date"].notna().to_numpy(dtype=bool)
    return dated & finite & positive & ordered


def _hist_array(work: pd.DataFrame) -> np.ndarray:
    values = _numeric_array(work, "macd_hist")
    return np.nan_to_num(values, nan=0.0, posinf=0.0, neginf=0.0)


def _atr_array(work: pd.DataFrame) -> np.ndarray:
    if "atr" not in work.columns:
        return np.zeros(len(work), dtype=float)
    series = pd.to_numeric(work["atr"], errors="coerce").ffill().fillna(0.0)
    return series.to_numpy(dtype="float64")


# ---------------------------------------------------------------------------
# 包含处理与分型
# ---------------------------------------------------------------------------


def _merge_bars(
    open_: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    valid: np.ndarray,
    base: int,
) -> list[MergedBar]:
    merged: list[MergedBar] = []
    direction: str | None = None

    for local in range(len(high)):
        if not valid[local]:
            continue
        pos = base + local
        o = float(open_[local])
        h = float(high[local])
        l = float(low[local])
        c = float(close[local])

        if not merged:
            merged.append(MergedBar(pos, pos, 1, o, h, l, c, pos, pos))
            continue

        last = merged[-1]
        contained = (h >= last.high and l <= last.low) or (
            h <= last.high and l >= last.low
        )

        if contained:
            if direction is None:
                direction = "up" if c >= last.close else "down"
            if direction == "up":
                new_high = max(last.high, h)
                high_pos = pos if h > last.high else last.high_pos
                new_low = max(last.low, l)
                low_pos = pos if l > last.low else last.low_pos
            else:
                new_high = min(last.high, h)
                high_pos = pos if h < last.high else last.high_pos
                new_low = min(last.low, l)
                low_pos = pos if l < last.low else last.low_pos
            merged[-1] = MergedBar(
                start_pos=last.start_pos,
                end_pos=pos,
                count=last.count + 1,
                open=last.open,
                high=new_high,
                low=new_low,
                close=c,
                high_pos=high_pos,
                low_pos=low_pos,
            )
            continue

        if h > last.high and l > last.low:
            direction = "up"
        elif h < last.high and l < last.low:
            direction = "down"
        elif direction is None:
            direction = "up" if c >= last.close else "down"

        merged.append(MergedBar(pos, pos, 1, o, h, l, c, pos, pos))

    return merged


def _detect_fractals(merged: list[MergedBar]) -> list[Fractal]:
    fractals: list[Fractal] = []
    # 下标 i 的分型需要右侧合并 K i+1 已冻结：再出现 merged[i+2] 才算冻结。
    for i in range(1, len(merged) - 2):
        left = merged[i - 1]
        middle = merged[i]
        right = merged[i + 1]
        confirm_pos = merged[i + 2].start_pos

        if (
            middle.high > left.high
            and middle.high > right.high
            and middle.low > left.low
            and middle.low > right.low
        ):
            fractals.append(
                Fractal("top", i, middle.high_pos, confirm_pos, middle.high)
            )
        elif (
            middle.low < left.low
            and middle.low < right.low
            and middle.high < left.high
            and middle.high < right.high
        ):
            fractals.append(
                Fractal("bottom", i, middle.low_pos, confirm_pos, middle.low)
            )
    return fractals


# ---------------------------------------------------------------------------
# 笔、中枢、线段
# ---------------------------------------------------------------------------


def _build_bis(
    fractals: list[Fractal], config: ChanLunConfig
) -> tuple[list[Bi], Bi | None]:
    confirmed: list[Bi] = []
    pending: Bi | None = None
    last: Fractal | None = None

    for fractal in fractals:
        if last is None:
            last = fractal
            continue

        if fractal.kind == last.kind:
            more_extreme = (
                fractal.price > last.price
                if fractal.kind == "top"
                else fractal.price < last.price
            )
            if not more_extreme:
                continue
            last = fractal
            if pending is not None:
                pending = replace(
                    pending,
                    end_merged=fractal.merged_index,
                    end_pos=fractal.raw_pos,
                    end_price=fractal.price,
                    confirm_pos=fractal.confirm_pos,
                    high=max(pending.start_price, fractal.price),
                    low=min(pending.start_price, fractal.price),
                )
            continue

        if fractal.merged_index - last.merged_index < config.min_bi_bars - 1:
            # 反向分型间距不足：保留最近有效结构，等待下一次反向分型。
            continue

        direction = "up" if fractal.kind == "top" else "down"
        new_bi = Bi(
            direction=direction,
            start_merged=last.merged_index,
            end_merged=fractal.merged_index,
            start_pos=last.raw_pos,
            end_pos=fractal.raw_pos,
            start_price=last.price,
            end_price=fractal.price,
            confirm_pos=fractal.confirm_pos,
            finalized_pos=None,
            high=max(last.price, fractal.price),
            low=min(last.price, fractal.price),
        )
        if pending is not None:
            confirmed.append(replace(pending, finalized_pos=fractal.confirm_pos))
        pending = new_bi
        last = fractal

    return confirmed, pending


def _build_pivots(bis: list[Bi], config: ChanLunConfig) -> list[Pivot]:
    pivots: list[Pivot] = []
    active: Pivot | None = None
    buffer: list[Bi] = []
    count = config.pivot_bi_count

    for bi in bis:
        if active is not None:
            overlaps = bi.low <= active.zg and bi.high >= active.zd
            if overlaps:
                active = replace(active, bis=active.bis + (bi,))
                pivots[-1] = active
                continue
            closed = replace(
                active,
                active=False,
                closed_pos=bi.finalized_pos if bi.finalized_pos is not None else bi.confirm_pos,
            )
            pivots[-1] = closed
            active = None
            buffer = [bi]
            continue

        buffer.append(bi)
        if len(buffer) < count:
            continue

        window = buffer[-count:]
        zg = min(item.high for item in window)
        zd = max(item.low for item in window)
        if zg > zd:
            formed_pos = window[-1].finalized_pos
            if formed_pos is None:
                formed_pos = window[-1].confirm_pos
            pivot = Pivot(
                zg=zg,
                zd=zd,
                bis=tuple(window),
                formed_pos=formed_pos,
                active=True,
                closed_pos=None,
            )
            pivots.append(pivot)
            active = pivot
            buffer = []
        else:
            buffer = buffer[1:]

    return pivots


def _build_segments(bis: list[Bi], config: ChanLunConfig) -> list[Segment]:
    """同向推进线段：仅作诊断，不参与任何信号。"""

    segments: list[Segment] = []

    def close(start: int, end: int, direction: str) -> None:
        segments.append(
            Segment(
                direction=direction,
                start_bi_index=start,
                end_bi_index=end,
                start_pos=bis[start].start_pos,
                end_pos=bis[end].end_pos,
                start_price=bis[start].start_price,
                end_price=bis[end].end_price,
                start_confirm_pos=bis[start].confirm_pos,
                end_confirm_pos=bis[end].confirm_pos,
            )
        )

    start = 0
    total = len(bis)
    while start + 2 < total:
        direction = bis[start].direction
        end_index = start + 2
        third = bis[end_index].end_price
        origin = bis[start].end_price
        progressed = third > origin if direction == "up" else third < origin
        if not progressed:
            start += 1
            continue

        finished = False
        cursor = end_index + 1
        while cursor < total:
            bi = bis[cursor]
            if bi.direction == direction:
                extends = (
                    bi.end_price > bis[end_index].end_price
                    if direction == "up"
                    else bi.end_price < bis[end_index].end_price
                )
                if extends:
                    end_index = cursor
                    cursor += 1
                    continue
                close(start, end_index, direction)
                start = end_index + 1
                finished = True
                break

            if direction == "up":
                broke = bi.low < bis[cursor - 2].low
            else:
                broke = bi.high > bis[cursor - 2].high
            if broke:
                close(start, end_index, direction)
                start = end_index + 1
                finished = True
                break
            cursor += 1

        if not finished:
            close(start, end_index, direction)
            start = end_index + 1

    return segments


# ---------------------------------------------------------------------------
# 单次结构构建
# ---------------------------------------------------------------------------


def _build_state(
    open_: np.ndarray,
    high: np.ndarray,
    low: np.ndarray,
    close: np.ndarray,
    valid: np.ndarray,
    base: int,
    config: ChanLunConfig,
    with_segments: bool = False,
) -> _State:
    merged = _merge_bars(open_, high, low, close, valid, base)
    fractals = _detect_fractals(merged)
    confirmed, pending = _build_bis(fractals, config)
    pivots = _build_pivots(confirmed, config)
    segments = _build_segments(confirmed, config) if with_segments else []
    return _State(
        merged=tuple(merged),
        fractals=tuple(fractals),
        confirmed_bis=tuple(confirmed),
        pending_bi=pending,
        pivots=tuple(pivots),
        segments=tuple(segments),
    )


# ---------------------------------------------------------------------------
# 背驰与信号
# ---------------------------------------------------------------------------


def _macd_area(hist: np.ndarray, bi: Bi) -> float:
    start = min(bi.start_pos, bi.end_pos)
    end = max(bi.start_pos, bi.end_pos)
    if end < start:
        return 0.0
    segment = hist[start : end + 1]
    if bi.direction == "down":
        return float(np.abs(segment[segment < 0]).sum())
    return float(segment[segment > 0].sum())


def _previous_same_direction(bis: tuple[Bi, ...], index: int) -> int | None:
    direction = bis[index].direction
    for cursor in range(index - 1, -1, -1):
        if bis[cursor].direction == direction:
            return cursor
    return None


def _divergence(
    bis: tuple[Bi, ...], index: int, hist: np.ndarray, config: ChanLunConfig
) -> tuple[bool, float | None]:
    current = bis[index]
    previous_index = _previous_same_direction(bis, index)
    if previous_index is None:
        return False, None
    previous = bis[previous_index]

    previous_area = _macd_area(hist, previous)
    current_area = _macd_area(hist, current)
    if previous_area <= 0:
        return False, None

    ratio = current_area / previous_area
    if current.direction == "down":
        new_extreme = current.end_price < previous.end_price
    else:
        new_extreme = current.end_price > previous.end_price
    return (new_extreme and ratio < config.divergence_area_ratio), ratio


def _closed_pivot_breakout(
    bis: tuple[Bi, ...],
    pivots: tuple[Pivot, ...],
    index: int,
    close_value: float,
    direction: str,
) -> bool:
    """已封闭中枢突破：B3 看 ZG 上破，S3 看 ZD 下破。"""

    for pivot in reversed(pivots):
        if pivot.active or not pivot.bis:
            continue

        matches = [i for i, item in enumerate(bis) if item == pivot.bis[-1]]
        if not matches:
            continue
        end_index = max(matches)
        if end_index >= index:
            continue

        if direction == "down":
            level = float(pivot.zg)
            breakout = next(
                (
                    j
                    for j in range(end_index + 1, index + 1)
                    if bis[j].direction == "up" and bis[j].high > level
                ),
                None,
            )
            if breakout is None:
                continue
            if not all(item.low > level for item in bis[breakout + 1 : index + 1]):
                continue
            if bis[index].direction == "down" and close_value > level:
                return True
        else:
            level = float(pivot.zd)
            breakout = next(
                (
                    j
                    for j in range(end_index + 1, index + 1)
                    if bis[j].direction == "down" and bis[j].low < level
                ),
                None,
            )
            if breakout is None:
                continue
            if not all(item.high < level for item in bis[breakout + 1 : index + 1]):
                continue
            if bis[index].direction == "up" and close_value < level:
                return True

    return False


def _buy_flags(
    bis: tuple[Bi, ...],
    pivots: tuple[Pivot, ...],
    hist: np.ndarray,
    atr: np.ndarray,
    close: np.ndarray,
    t: int,
    config: ChanLunConfig,
) -> tuple[bool, bool, bool, bool, bool, bool, bool, float | None]:
    """返回 (b1, b2, b3, s1, s2, s3, divergence, ratio)。"""

    index = len(bis) - 1
    current = bis[index]
    close_value = float(close[t])
    divergence, ratio = _divergence(bis, index, hist, config)

    b1 = (
        current.direction == "down"
        and divergence
        and abs(close_value - float(current.end_price))
        <= config.b1_price_tolerance
    )
    s1 = (
        current.direction == "up"
        and divergence
        and abs(close_value - float(current.end_price))
        <= config.b1_price_tolerance
    )

    b2 = False
    s2 = False
    previous_index = _previous_same_direction(bis, index)
    if previous_index is not None:
        previous = bis[previous_index]
        near = (
            abs(close_value - float(current.end_price))
            <= config.b2_atr_tolerance * float(atr[t])
        )
        if current.direction == "down":
            b2 = float(current.end_price) > float(previous.end_price) and near
        elif current.direction == "up":
            s2 = float(current.end_price) < float(previous.end_price) and near

    b3 = _closed_pivot_breakout(bis, pivots, index, close_value, "down")
    s3 = _closed_pivot_breakout(bis, pivots, index, close_value, "up")

    return b1, b2, b3, s1, s2, s3, divergence, ratio


def _default_row(risk_level: int) -> dict[str, object]:
    return {
        "entry_signal": False,
        "exit_signal": False,
        "signal_type": "",
        "stop_price": math.nan,
        "take_profit_price": math.nan,
        "confirmed_bi_end": -1,
        "confirmed_fractal_end": -1,
        "confirmed_bi_price": math.nan,
        "confirmed_fractal_price": math.nan,
        "bi_direction": "",
        "pivot_zg": math.nan,
        "pivot_zd": math.nan,
        "pivot_active": False,
        "risk_level": int(risk_level),
        "b1_signal": False,
        "b2_signal": False,
        "b3_signal": False,
        "s1_signal": False,
        "s2_signal": False,
        "s3_signal": False,
        "divergence": False,
        "divergence_ratio": math.nan,
    }


def _bar_row(
    state: _State,
    t: int,
    hist: np.ndarray,
    atr: np.ndarray,
    close: np.ndarray,
    config: ChanLunConfig,
) -> dict[str, object]:
    row = _default_row(config.risk_level)
    bis = state.confirmed_bis

    if bis:
        last_bi = bis[-1]
        row["confirmed_bi_end"] = int(last_bi.end_pos)
        row["confirmed_bi_price"] = float(last_bi.end_price)
        row["bi_direction"] = last_bi.direction
    if state.fractals:
        last_fractal = state.fractals[-1]
        row["confirmed_fractal_end"] = int(last_fractal.raw_pos)
        row["confirmed_fractal_price"] = float(last_fractal.price)
    if state.pivots:
        pivot = state.pivots[-1]
        row["pivot_zg"] = float(pivot.zg)
        row["pivot_zd"] = float(pivot.zd)
        row["pivot_active"] = bool(pivot.active)

    if not bis or bis[-1].finalized_pos != t:
        return row

    b1, b2, b3, s1, s2, s3, divergence, ratio = _buy_flags(
        bis, state.pivots, hist, atr, close, t, config
    )
    row["b1_signal"] = b1
    row["b2_signal"] = b2
    row["b3_signal"] = b3
    row["s1_signal"] = s1
    row["s2_signal"] = s2
    row["s3_signal"] = s3
    row["divergence"] = divergence
    row["divergence_ratio"] = math.nan if ratio is None else float(ratio)
    row["exit_signal"] = bool(s1 or s2 or s3)

    allowed = allowed_buy_types(config.risk_level)
    signal_type = ""
    for candidate, flag in (("B1", b1), ("B2", b2), ("B3", b3)):
        if flag and candidate in allowed:
            signal_type = candidate
            break
    if not signal_type:
        return row

    components = [float(item.end_price) for item in bis[-2:]]
    if state.pivots:
        components.append(float(state.pivots[-1].zd))
    stop = min(components) - 0.3 * float(atr[t])
    take_profit = float(close[t]) + 2.0 * (float(close[t]) - stop)
    if not (math.isfinite(stop) and math.isfinite(take_profit)):
        return row
    if not stop < float(close[t]) < take_profit:
        return row

    row["signal_type"] = signal_type
    row["stop_price"] = stop
    row["take_profit_price"] = take_profit
    row["entry_signal"] = True
    return row


# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------


def _empty_output(index: pd.Index, risk_level: int) -> pd.DataFrame:
    frame = pd.DataFrame(
        {column: pd.Series(index=index, dtype="object") for column in _OUTPUT_COLUMNS}
    )
    for column in _BOOL_COLUMNS:
        frame[column] = frame[column].astype(bool)
    for column in _INT_COLUMNS:
        frame[column] = frame[column].astype("int64")
    for column in ("stop_price", "take_profit_price", "confirmed_bi_price",
                   "confirmed_fractal_price", "pivot_zg", "pivot_zd",
                   "divergence_ratio"):
        frame[column] = frame[column].astype("float64")
    frame["risk_level"] = int(risk_level)
    return frame


def _finalize_output(rows: list[dict[str, object]], index: pd.Index,
                     risk_level: int) -> pd.DataFrame:
    if not rows:
        return _empty_output(index, risk_level)
    frame = pd.DataFrame(rows, index=index, columns=list(_OUTPUT_COLUMNS))
    for column in _BOOL_COLUMNS:
        frame[column] = frame[column].astype(bool)
    for column in _INT_COLUMNS:
        frame[column] = frame[column].astype("int64")
    for column in ("stop_price", "take_profit_price", "confirmed_bi_price",
                   "confirmed_fractal_price", "pivot_zg", "pivot_zd",
                   "divergence_ratio"):
        frame[column] = frame[column].astype("float64")
    return frame


# ---------------------------------------------------------------------------
# 公开接口
# ---------------------------------------------------------------------------


def generate_chanlun_signals(
    df: pd.DataFrame, config: ChanLunConfig | None = None
) -> pd.DataFrame:
    """逐 bar 生成因果缠论信号。

    参数
    ----
    df:
        必需列 ``trade_date, open, high, low, close``；可选列
        ``macd_hist, atr``。输入按 ``trade_date`` 稳定排序后计算，输出行顺序
        与排序后一致，输出索引为排序后的原始索引标签。
    config:
        未提供时使用 :class:`ChanLunConfig` 默认值。

    返回
    ----
    与输入等长的 ``DataFrame``，列见 ``_OUTPUT_COLUMNS``。所有信号只在
    结构确认的 bar 上为 ``True``，不会回填到历史极值日。

    注意
    ----
    首版对每个 ``t`` 重算整个前缀窗口，复杂度 ``O(n * scan_bars)``。
    """

    cfg = config if config is not None else ChanLunConfig()
    work = _prepare_work(df)
    if len(work) == 0:
        return _empty_output(work.index, cfg.risk_level)

    open_ = _numeric_array(work, "open")
    high = _numeric_array(work, "high")
    low = _numeric_array(work, "low")
    close = _numeric_array(work, "close")
    hist = _hist_array(work)
    atr = _atr_array(work)
    valid = _valid_mask(work, open_, high, low, close)

    rows: list[dict[str, object]] = []
    total = len(work)
    for t in range(total):
        if not valid[t]:
            rows.append(_default_row(cfg.risk_level))
            continue
        start = max(0, t - cfg.scan_bars + 1)
        state = _build_state(
            open_[start : t + 1],
            high[start : t + 1],
            low[start : t + 1],
            close[start : t + 1],
            valid[start : t + 1],
            base=start,
            config=cfg,
        )
        rows.append(_bar_row(state, t, hist, atr, close, cfg))

    return _finalize_output(rows, work.index, cfg.risk_level)


def analyze_chanlun_structure(
    df: pd.DataFrame, config: ChanLunConfig | None = None
) -> ChanLunStructure:
    """返回最后 ``scan_bars`` 行上的结构快照（包含暂定笔与线段）。"""

    cfg = config if config is not None else ChanLunConfig()
    work = _prepare_work(df)
    if len(work) == 0:
        return ChanLunStructure((), (), (), (), (), None)

    open_ = _numeric_array(work, "open")
    high = _numeric_array(work, "high")
    low = _numeric_array(work, "low")
    close = _numeric_array(work, "close")
    valid = _valid_mask(work, open_, high, low, close)

    start = max(0, len(work) - cfg.scan_bars)
    state = _build_state(
        open_[start:],
        high[start:],
        low[start:],
        close[start:],
        valid[start:],
        base=start,
        config=cfg,
        with_segments=True,
    )
    return ChanLunStructure(
        merged_bars=state.merged,
        fractals=state.fractals,
        bis=state.confirmed_bis,
        segments=state.segments,
        pivots=state.pivots,
        pending_bi=state.pending_bi,
    )


def analyze_chanlun(
    df: pd.DataFrame, config: ChanLunConfig | None = None
) -> ChanLunResult:
    """一次调用同时返回逐 bar 信号与最终结构。"""

    cfg = config if config is not None else ChanLunConfig()
    return ChanLunResult(
        signals=generate_chanlun_signals(df, cfg),
        structure=analyze_chanlun_structure(df, cfg),
    )