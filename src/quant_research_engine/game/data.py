"""游戏只读行情与因子适配层；原始价 + adj_factor 固定锚点前复权。"""

from __future__ import annotations

import json
import os
import random
import threading
import time
from datetime import date
from pathlib import Path
from threading import Lock
from typing import Any

import pandas as pd
from sqlalchemy import text

from quant_research_engine.core.models import Bar
from quant_research_engine.data.catalog import FactorFieldRequest
from quant_research_engine.data.universe_rules import filter_untrusted_symbols
from quant_research_engine.game.engine import GameRuleError
from quant_research_engine.game.factors import (
    default_canonicals, price_scaled_canonicals, resolve_selection,
)
from quant_research_engine.game.session import GameSession, GameSessionFactory
from quant_research_engine.game.validation import audit_price_factors


def qfq_anchor(rows: list[dict[str, Any]]) -> float | None:
    """会话前复权锚点：可用行的最后一个 adj_factor（与 K 线同一口径）。"""
    usable = [row for row in rows if row.get("adj_factor") is not None and row["adj_factor"] > 0]
    if not usable:
        return None
    return float(usable[-1]["adj_factor"])


def bars_from_rows(rows: list[dict[str, Any]]) -> list[Bar]:
    usable = [row for row in rows if row.get("adj_factor") is not None and row["adj_factor"] > 0]
    anchor = qfq_anchor(rows)
    if anchor is None:
        return []
    result = []
    for row in usable:
        ratio = row["adj_factor"] / anchor
        result.append(Bar(
            symbol=str(row.get("ts_code") or ""), trade_date=row["trade_date"],
            open=float(row["open"]) * ratio, high=float(row["high"]) * ratio,
            low=float(row["low"]) * ratio, close=float(row["close"]) * ratio,
            pre_close=float(row["pre_close"]) * ratio,
            volume=float(row["vol"]) if row.get("vol") is not None else None,
            amount=float(row["amount"]) if row.get("amount") is not None else None,
            adjustment_ratio=ratio,
        ))
    return result


class PostgresGameDataProvider:
    def __init__(self, store: Any, *, warmup_bars: int = 250, game_bars: int = 1250,
                 candidate_limit: int = 20, with_factors: bool = True,
                 latest_ttl_s: float = 600.0, pool_ttl_s: float = 86400.0,
                 pool_cache_path: str | Path | None = None) -> None:
        self.store = store
        self.factory = GameSessionFactory(warmup_bars=warmup_bars, game_bars=game_bars)
        self.candidate_limit = candidate_limit
        self.with_factors = with_factors
        # 冷开局优化（任务 8ab90dfccb60）：候选池全表 DISTINCT 在 TimescaleDB 上热查询 ~22s。
        # provider 级日级缓存：缓存「候选代码列表」与「最新交易日」，每请求仍 shuffle＋随机窗口，
        # 随机标的/随机历史区间语义不变。latest_ttl_s 控制最新交易日重查频率（探测新交易日），
        # pool_ttl_s 为候选池最长缓存时长；候选池另按 latest  keyed，latest 推进即刷新。
        self.latest_ttl_s = latest_ttl_s
        self.pool_ttl_s = pool_ttl_s
        self._cache_lock = Lock()
        self._latest_cache: tuple[date, float] | None = None
        self._pool_cache: tuple[date, list[str], float] | None = None
        # 候选池持久化（下一轮）：pool_cache_path 非 None 时把候选代码列表落 JSON 文件，
        # 重启同日磁盘命中（免 22–56s 冷查询）；跨日 stale-while-revalidate（先回最近旧池、
        # 后台一次性刷新）。默认 None＝关闭，纯内存缓存，向后兼容。生产路径由部署侧接线。
        self.pool_cache_path = Path(pool_cache_path) if pool_cache_path is not None else None
        self._refreshing = False

    def latest_trade_date(self) -> date:
        if hasattr(self.store, "latest_trade_date"):
            return self.store.latest_trade_date()
        table = self.store.qualified_table(self.store.settings.tables.market_daily_table)
        with self.store.market_engine.begin() as conn:
            return conn.execute(text(f"SELECT max(trade_date) FROM {table}")).scalar_one()

    def _latest_cached(self) -> date:
        now = time.monotonic()
        with self._cache_lock:
            cached = self._latest_cache
            if cached is not None and now < cached[1]:
                return cached[0]
        value = self.latest_trade_date()
        with self._cache_lock:
            self._latest_cache = (value, now + self.latest_ttl_s)
        return value

    def _pool_cached(self, latest: date) -> list[str]:
        now = time.monotonic()
        with self._cache_lock:
            cached = self._pool_cache
            if cached is not None and cached[0] == latest and now < cached[2]:
                return cached[1]
        disk = self._disk_load()
        if disk is not None:
            d_latest, d_symbols, d_saved = disk
            age = time.time() - d_saved
            if age < self.pool_ttl_s:
                if d_latest == latest:
                    with self._cache_lock:
                        self._pool_cache = (latest, d_symbols, now + self.pool_ttl_s)
                    return d_symbols
                # 跨日：先回最近旧池（随机标的/窗口语义不变），后台一次性刷新到新 latest。
                self._refresh_pool_async(latest)
                return d_symbols
        raw = filter_untrusted_symbols(self.store.list_symbols_with_bars(date(2000, 1, 1), latest), load_start=date(2000, 1, 1))
        with self._cache_lock:
            self._pool_cache = (latest, raw, now + self.pool_ttl_s)
        self._disk_save(latest, raw)
        return raw

    def _disk_load(self) -> tuple[date, list[str], float] | None:
        """读磁盘候选池缓存；缺失/损坏/schema 不符一律视为无缓存（退化为冷查询，不抛异常）。"""
        if self.pool_cache_path is None:
            return None
        try:
            payload = json.loads(self.pool_cache_path.read_text(encoding="utf-8"))
            if payload.get("schema") != 1:
                return None
            latest = date.fromisoformat(payload["latest"])
            symbols = payload["symbols"]
            saved_at = float(payload["saved_at"])
            if not isinstance(symbols, list) or not all(isinstance(s, str) for s in symbols):
                return None
            symbols = filter_untrusted_symbols(symbols, load_start=date(2000, 1, 1))
            return latest, symbols, saved_at
        except Exception:
            return None  # 缓存文件损坏/缺失：退化为冷查询，不影响开局

    def _disk_save(self, latest: date, symbols: list[str]) -> None:
        """原子写候选池缓存（唯一临时名＋os.replace）：并发写 last-wins，读不见半文件。"""
        if self.pool_cache_path is None:
            return
        try:
            payload = {"schema": 1, "latest": latest.isoformat(),
                       "symbols": list(symbols), "saved_at": time.time()}
            self.pool_cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.pool_cache_path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            os.replace(tmp, self.pool_cache_path)
        except Exception:
            pass  # 缓存写失败仅退化为内存缓存，不影响开局

    def _refresh_pool_async(self, latest: date) -> None:
        """跨日后台一次性刷新候选池（_refreshing 闸保证只起一个线程）；失败仅退化下次冷查询。"""
        with self._cache_lock:
            if self._refreshing:
                return
            self._refreshing = True

        def _work() -> None:
            try:
                raw = filter_untrusted_symbols(self.store.list_symbols_with_bars(date(2000, 1, 1), latest), load_start=date(2000, 1, 1))
                now = time.monotonic()
                with self._cache_lock:
                    self._pool_cache = (latest, raw, now + self.pool_ttl_s)
                self._disk_save(latest, raw)
            except Exception:
                pass  # 刷新失败：旧池继续可用，下次请求退化为冷查询
            finally:
                with self._cache_lock:
                    self._refreshing = False

        threading.Thread(target=_work, name="game-pool-refresh", daemon=True).start()

    def invalidate_cache(self) -> None:
        """清空缓存（跨日/手动刷新/测试用）。"""
        with self._cache_lock:
            self._latest_cache = None
            self._pool_cache = None

    def warmup(self) -> dict:
        """启动后台预热：预填最新交易日＋候选池缓存，避免服务重启后首用户吃 22–56s 冷查询。
        只读；异常吞掉（预热失败不影响服务，首请求退化为冷查询）。"""
        try:
            latest = self._latest_cached()
            self._pool_cached(latest)
            return {"ok": True, "latest": latest.isoformat()}
        except Exception as exc:
            return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

    def load_raw_bars(self, symbol: str, start: date, end: date) -> list[dict[str, Any]]:
        table = self.store.qualified_table(self.store.settings.tables.market_daily_table)
        query = text(
            "SELECT ts_code, trade_date, open, high, low, close, pre_close, vol, amount, adj_factor "
            f"FROM {table} WHERE ts_code = :symbol AND trade_date BETWEEN :start AND :end ORDER BY trade_date"
        )
        with self.store.market_engine.begin() as conn:
            return [dict(row) for row in conn.execute(
                query, {"symbol": symbol, "start": start, "end": end}).mappings()]

    def reveal_identity(self, symbol: str) -> dict[str, str | None]:
        """真实身份只留在服务端，并由 web 层在终局随单次结果下发。"""
        name = None
        if hasattr(self.store, "load_security_metadata"):
            frame = self.store.load_security_metadata([symbol])
            if not frame.empty:
                value = frame.iloc[0].get("name")
                name = None if value is None or pd.isna(value) else str(value)
        return {"name": name, "code": symbol}

    def create_session(self, *, seed: int | None = None, game_bars: int | None = None,
                       initial_cash: float | None = None) -> GameSession:
        # S1：时长/资金为 per-session 覆盖；warmup 固定（保护 ema_250 预热下限）。
        factory = self.factory
        if game_bars is not None and game_bars != self.factory.game_bars:
            factory = GameSessionFactory(warmup_bars=self.factory.warmup_bars, game_bars=game_bars)
        latest = self._latest_cached()
        # QRE-UNIVERSE-NEEQ-LEGACY：候选池剔除北交所三板残留代码。游戏要「上市足够久」
        # 的股票，而 920%.BJ 的 2021-11-15 之前历史正是脏数据（close 恒 1、30 股成交），
        # 不排除就会随机抽到它们并展示错尺度 K 线（源数据只读，故在池侧设闸）。
        from quant_research_engine.data.universe_rules import filter_untrusted_symbols

        # 候选池走 provider 级缓存（_pool_cached）；filter 返回新列表，下方 shuffle 不改缓存。
        symbols = filter_untrusted_symbols(self._pool_cached(latest), load_start=date(2000, 1, 1))
        rng = random.Random(seed)
        rng.shuffle(symbols)
        required = factory.warmup_bars + factory.game_bars
        for symbol in symbols[:self.candidate_limit]:
            if hasattr(self.store, "load_raw_bars"):
                rows = self.store.load_raw_bars(symbol, date(2000, 1, 1), latest)
            else:
                rows = self.load_raw_bars(symbol, date(2000, 1, 1), latest)
            bars = bars_from_rows(rows)
            if len(bars) >= required:
                create_kwargs = {"seed": seed}
                if initial_cash is not None:
                    create_kwargs["initial_cash"] = initial_cash
                session = factory.create({symbol: bars}, **create_kwargs)
                # 离线快照已有匿名代码，应与抽中的快照一致；真实 DB 代码绝不用于展示。
                if symbol.startswith("X"):
                    session.display_code = symbol
                session.price_anchor = qfq_anchor(rows)
                session.factor_errors = {}
                session.factor_audit = None
                if self.with_factors:
                    self.load_selected(session, default_canonicals())
                return session
        raise GameRuleError(f"历史数据不足：前 {self.candidate_limit} 个候选均无至少 {required} 根 K 线")

    def load_selected(self, session: GameSession, canonicals) -> tuple[str, ...]:
        """只加载尚未读取的 canonical；同列不同口径互不覆盖。"""
        selected = resolve_selection(canonicals)
        session.selected_canonicals = selected
        targets = [canonical for canonical in selected if canonical not in session.loaded_canonicals]
        if not targets:
            return selected
        scaled = price_scaled_canonicals(targets)
        anchor = float(getattr(session, "price_anchor", None) or 1.0)
        errors = getattr(session, "factor_errors", None)
        if errors is None:
            errors = session.factor_errors = {}
        frames = []
        failed = False
        try:
            batch = self._load_factor_frame(session, targets)
        except Exception as exc:  # 因子表异常不得让开局 500
            failed = True
            batch = None
        if batch is not None and not batch.empty:
            frames.append(batch)
        if failed:
            for canonical in targets:
                try:
                    single = self._load_factor_frame(session, [canonical])
                except Exception as exc:
                    errors[canonical] = type(exc).__name__
                    continue
                if not single.empty and canonical in single.columns:
                    frames.append(single)
        session.loaded_canonicals.update(targets)
        if not frames:
            session.factor_audit = audit_price_factors(
                session.bars, session.factors, session.selected_canonicals)
            return selected

        def normalize_day(value):
            return value.date() if isinstance(value, pd.Timestamp) else value

        by_date: dict[Any, dict[str, Any]] = {}
        for frame in frames:
            for row in frame.to_dict("records"):
                day = normalize_day(row["trade_date"])
                current = by_date.setdefault(day, {})
                for canonical in targets:
                    if canonical not in row:
                        continue
                    value = row.get(canonical)
                    if value is not None and not pd.isna(value):
                        current[canonical] = float(value)
        for index, bar in enumerate(session.bars):
            row = by_date.get(bar.trade_date)
            if not row:
                continue
            values = {}
            for canonical, value in row.items():
                if scaled.get(canonical, False):
                    value = value / anchor if anchor else value
                values[canonical] = value
            if values:
                session.factors.setdefault(index, {}).update(values)
        session.factor_audit = audit_price_factors(
            session.bars, session.factors, session.selected_canonicals)
        return selected

    def _load_factor_frame(self, session: GameSession, targets) -> pd.DataFrame:
        requests = [FactorFieldRequest.from_target(canonical, canonical) for canonical in targets]
        return self.store.load_factor_history(
            [session.symbol], requests, session.bars[0].trade_date, session.bars[-1].trade_date)
