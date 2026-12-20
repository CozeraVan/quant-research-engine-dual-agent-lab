from __future__ import annotations

import argparse
import json
import os

from quant_research_engine.data.symbol_store import FACTOR_TABLES, SymbolStoreSynchronizer


def main() -> None:
    parser = argparse.ArgumentParser(description="Build full-history LOGGED symbol-ordered tables without changing sources.")
    parser.add_argument("--schema", required=True)
    parser.add_argument("--dataset", action="append", choices=["market_daily", *FACTOR_TABLES], required=True)
    parser.add_argument("--yes-rebuild-isolated-copy", action="store_true")
    args = parser.parse_args()
    if not args.yes_rebuild_isolated_copy:
        raise SystemExit("full-history build requires --yes-rebuild-isolated-copy")
    db_url = os.environ.get("QRE_MARKET_DB_URL")
    if not db_url:
        raise SystemExit("QRE_MARKET_DB_URL is required")
    sync = SymbolStoreSynchronizer(db_url, args.schema)
    try:
        for dataset in args.dataset:
            print(json.dumps({"phase": "start", "dataset": dataset}, ensure_ascii=False), flush=True)
            result = sync.rebuild_dataset(dataset)
            print(json.dumps({"phase": "complete", **result}, ensure_ascii=False), flush=True)
    finally:
        sync.close()


if __name__ == "__main__":
    main()
