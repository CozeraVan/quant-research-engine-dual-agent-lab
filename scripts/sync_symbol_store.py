from __future__ import annotations

import argparse
import json
import os
from datetime import date

from quant_research_engine.data.symbol_store import FACTOR_TABLES, SymbolStoreSynchronizer


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync daily market/factors into an isolated symbol-ordered store.")
    parser.add_argument("--schema", required=True)
    parser.add_argument("--date", required=True, help="YYYY-MM-DD; one committed trading day only")
    parser.add_argument("--dataset", action="append", choices=["market_daily", *FACTOR_TABLES])
    parser.add_argument("--codes", help="Optional comma-separated smoke-test symbols; does not advance watermarks")
    parser.add_argument("--check-current", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    datasets = args.dataset or ["market_daily", *FACTOR_TABLES]
    day = date.fromisoformat(args.date)
    codes = [code.strip() for code in args.codes.split(",") if code.strip()] if args.codes else None
    if args.dry_run:
        print(json.dumps({"dry_run": True, "schema": args.schema, "date": str(day), "datasets": datasets, "codes": codes}, ensure_ascii=False))
        return
    db_url = os.environ.get("QRE_MARKET_DB_URL")
    if not db_url:
        raise SystemExit("QRE_MARKET_DB_URL is required")
    sync = SymbolStoreSynchronizer(db_url, args.schema)
    try:
        if args.check_current:
            print(json.dumps(sync.assert_current(datasets), ensure_ascii=False))
        else:
            results = [sync.sync_day(dataset, day, codes).__dict__ for dataset in datasets]
            print(json.dumps({"status": "success", "results": results}, default=str, ensure_ascii=False))
    finally:
        sync.close()


if __name__ == "__main__":
    main()
