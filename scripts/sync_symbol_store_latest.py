from __future__ import annotations

import json
import os

from sqlalchemy import text

from quant_research_engine.data.symbol_store import FACTOR_TABLES, SymbolStoreSynchronizer


def main() -> None:
    schema = os.environ.get("QRE_SYMBOL_STORE_SCHEMA", "backtest_store")
    db_url = os.environ.get("QRE_MARKET_DB_URL")
    if not db_url:
        raise SystemExit("QRE_MARKET_DB_URL is required")
    sync = SymbolStoreSynchronizer(db_url, schema)
    datasets = ["market_daily", *FACTOR_TABLES]
    try:
        with sync.engine.connect() as conn:
            latest = {}
            for dataset in datasets:
                source_schema, table = sync._source(dataset)
                latest[dataset] = conn.execute(text(f"SELECT max(trade_date) FROM {source_schema}.{table}")).scalar_one()
        if any(value is None for value in latest.values()):
            raise RuntimeError(f"source has no complete trading day: {latest}")
        day = min(latest.values())
        for dataset in datasets:
            result = sync.sync_day(dataset, day)
            print(json.dumps(result.__dict__, default=str, ensure_ascii=False), flush=True)
        print(json.dumps(sync.assert_current(datasets), ensure_ascii=False), flush=True)
    finally:
        sync.close()


if __name__ == "__main__":
    main()
