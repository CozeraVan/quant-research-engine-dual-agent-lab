from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

FACTOR_TABLES = (
    "stock_daily_overlap_close",
    "stock_daily_overlap_typical_price",
    "stock_daily_momentum_close",
    "stock_daily_momentum_average_price",
    "stock_daily_trend_close",
    "stock_daily_volatility_close",
    "stock_daily_volume_close",
    "stock_daily_statistics_close",
    "stock_daily_candle_close",
    "stock_daily_performance_close",
    "stock_daily_alpha101",
    "stock_daily_alpha191",
    "stock_daily_growth",
    "stock_daily_liquidity",
    "stock_daily_quality",
    "stock_daily_risk",
    "stock_daily_size",
    "stock_daily_value",
    "_pit_financial_panel",
)
MARKET_TABLE = "public.stock_daily"


def validate_identifier(value: str) -> str:
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value) is None:
        raise ValueError(f"unsafe SQL identifier: {value!r}")
    return value


def qualified(schema: str, table: str) -> str:
    return f"{validate_identifier(schema)}.{validate_identifier(table)}"


@dataclass(frozen=True)
class SyncResult:
    dataset: str
    trade_date: date
    source_rows: int
    target_rows: int


class SymbolStoreSynchronizer:
    """将已提交行情/因子同步到 LOGGED 普通表；不修改任何源表。"""

    def __init__(self, db_url: str, schema: str) -> None:
        self.schema = validate_identifier(schema)
        if self.schema in {"public", "factors"}:
            raise ValueError("target schema must be isolated from production source tables")
        self.engine = create_engine(db_url)

    def close(self) -> None:
        self.engine.dispose()

    def rebuild_dataset(self, dataset: str) -> dict[str, Any]:
        """独立重建一张 LOGGED 全历史普通表；调用方必须显式选择该操作。"""
        source_schema, source_table = self._source(dataset)
        source = qualified(source_schema, source_table)
        target = qualified(self.schema, source_table)
        with self.engine.begin() as conn:
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {self.schema}"))
            existing = conn.execute(text(
                "SELECT 1 FROM information_schema.tables WHERE table_schema=:schema AND table_name=:table"
            ), {"schema": self.schema, "table": source_table}).scalar_one_or_none()
            if existing:
                raise RuntimeError(f"refusing to overwrite existing target table: {target}")
            conn.execute(text(f"CREATE TABLE {target} AS SELECT * FROM {source}"))
            conn.execute(text(f"ALTER TABLE {target} ADD PRIMARY KEY(ts_code,trade_date)"))
            conn.execute(text(f"ANALYZE {target}"))
            source_rows = conn.execute(text(f"SELECT count(*) FROM {source}")).scalar_one()
            target_rows = conn.execute(text(f"SELECT count(*) FROM {target}")).scalar_one()
            if source_rows != target_rows:
                raise RuntimeError(f"full-history row count mismatch for {dataset}: {target_rows} != {source_rows}")
            latest = conn.execute(text(f"SELECT max(trade_date) FROM {target}")).scalar_one()
            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {self.schema}.sync_watermarks (
                    dataset TEXT PRIMARY KEY, trade_date DATE NOT NULL,
                    source_rows BIGINT NOT NULL, target_rows BIGINT NOT NULL,
                    synced_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """))
            conn.execute(text(f"""
                INSERT INTO {self.schema}.sync_watermarks(dataset,trade_date,source_rows,target_rows)
                VALUES (:dataset,:day,:rows,:rows)
                ON CONFLICT(dataset) DO UPDATE SET trade_date=GREATEST(sync_watermarks.trade_date,EXCLUDED.trade_date),
                  source_rows=EXCLUDED.source_rows,target_rows=EXCLUDED.target_rows,synced_at=NOW()
            """), {"dataset": dataset, "day": latest, "rows": target_rows})
        return {"dataset": dataset, "rows": target_rows, "trade_date": str(latest), "logged": True}

    def sync_day(self, dataset: str, trade_date: date, ts_codes: list[str] | None = None) -> SyncResult:
        source_schema, source_table = self._source(dataset)
        source = qualified(source_schema, source_table)
        target = qualified(self.schema, source_table)
        codes = sorted(set(ts_codes or []))
        params: dict[str, Any] = {"day": trade_date, "codes": codes or None}
        code_filter = "AND ts_code = ANY(:codes)" if codes else ""
        with self.engine.begin() as conn:
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {self.schema}"))
            conn.execute(text(f"CREATE TABLE IF NOT EXISTS {target} (LIKE {source} INCLUDING DEFAULTS)"))
            conn.execute(text(f"CREATE UNIQUE INDEX IF NOT EXISTS {source_table}_code_date ON {target}(ts_code,trade_date)"))
            if codes:
                conn.execute(text(f"DELETE FROM {target} WHERE trade_date=:day AND ts_code=ANY(:codes)"), params)
            else:
                conn.execute(text(f"DELETE FROM {target} WHERE trade_date=:day"), params)
            source_rows = conn.execute(text(f"SELECT count(*) FROM {source} WHERE trade_date=:day {code_filter}"), params).scalar_one()
            conn.execute(text(f"INSERT INTO {target} SELECT * FROM {source} WHERE trade_date=:day {code_filter}"), params)
            target_rows = conn.execute(text(f"SELECT count(*) FROM {target} WHERE trade_date=:day {code_filter}"), params).scalar_one()
            if target_rows != source_rows:
                raise RuntimeError(f"row count mismatch for {dataset}: {target_rows} != {source_rows}")
            conn.execute(text(f"""
                CREATE TABLE IF NOT EXISTS {self.schema}.sync_watermarks (
                    dataset TEXT PRIMARY KEY, trade_date DATE NOT NULL,
                    source_rows BIGINT NOT NULL, target_rows BIGINT NOT NULL,
                    synced_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """))
            # 全量同步才推进全局水位；样本同步不得让副本被误认为完整。
            if not codes:
                conn.execute(text(f"""
                    INSERT INTO {self.schema}.sync_watermarks(dataset,trade_date,source_rows,target_rows)
                    VALUES (:dataset,:day,:source_rows,:target_rows)
                    ON CONFLICT(dataset) DO UPDATE SET trade_date=GREATEST(sync_watermarks.trade_date,EXCLUDED.trade_date),
                      source_rows=EXCLUDED.source_rows,target_rows=EXCLUDED.target_rows,synced_at=NOW()
                """), {"dataset": dataset, "day": trade_date, "source_rows": source_rows, "target_rows": target_rows})
        return SyncResult(dataset, trade_date, source_rows, target_rows)

    def assert_current(self, datasets: list[str] | None = None) -> dict[str, str]:
        expected = datasets or ["market_daily", *FACTOR_TABLES]
        with self.engine.connect() as conn:
            for dataset in expected:
                source_schema, source_table = self._source(dataset)
                source_latest = conn.execute(text(f"SELECT max(trade_date) FROM {qualified(source_schema, source_table)}")).scalar_one()
                target_latest = conn.execute(text(f"SELECT trade_date FROM {self.schema}.sync_watermarks WHERE dataset=:dataset"), {"dataset": dataset}).scalar_one_or_none()
                if source_latest is None or target_latest != source_latest:
                    raise RuntimeError(f"stale symbol store for {dataset}: source={source_latest}, target={target_latest}")
        return {"status": "current", "trade_date": str(source_latest), "datasets": str(len(expected))}

    @staticmethod
    def _source(dataset: str) -> tuple[str, str]:
        if dataset == "market_daily":
            return "public", "stock_daily"
        if dataset not in FACTOR_TABLES:
            raise ValueError(f"unsupported dataset: {dataset}")
        return "factors", dataset
