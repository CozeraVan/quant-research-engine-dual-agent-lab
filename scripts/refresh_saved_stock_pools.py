#!/usr/bin/env python3
"""Enqueue saved-stock-pool refreshes after the daily factor pipeline succeeds."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.showcase_roller import _http_json, load_worker_env


def refresh_saved_stock_pools(
    limit: int,
    base_url: str,
    token: str,
    *,
    dry_run: bool = False,
) -> dict:
    if not 1 <= limit <= 500:
        raise ValueError("limit 必须在 1～500 之间")
    if dry_run:
        return {"ok": True, "dry_run": True, "enqueued": 0}
    result = _http_json(
        "POST",
        f"{base_url.rstrip('/')}/api/saas/internal/saved-stock-pools/refresh-all",
        token,
        {"limit": limit},
    )
    if not result.get("ok"):
        raise RuntimeError(f"保存股票池日更刷新失败：{result}")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    load_worker_env()
    base_url = os.environ.get("QRE_SAAS_BASE_URL")
    token = os.environ.get("QRE_WORKER_TOKEN")
    if not base_url or not token:
        raise RuntimeError("缺少 QRE_SAAS_BASE_URL / QRE_WORKER_TOKEN")
    result = refresh_saved_stock_pools(args.limit, base_url, token, dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
