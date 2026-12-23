#!/usr/bin/env python3
"""把本机大盘风险风向标与聚类动量截面压缩为轻量快照并推送到公网 SaaS（只读源库，不写本地业务表）。

凭据：复用 `showcase_roller.load_worker_env()` 读取 `/etc/qre-saas-worker.env` 的
`QRE_SAAS_BASE_URL` / `QRE_WORKER_TOKEN`（不打印 token），HTTP 走 `_http_json`（带 429/5xx 重试）。
源库：默认本机 Unix socket `postgresql+psycopg:///tushare_data`（可由 `QRE_BOARD_PUSH_DB_URL` 覆盖），
避免 worker 只读账号对 `market_risk` / `cluster` schema 授权不足。

用法：
  .venv/bin/python scripts/push_market_boards.py --board all
  .venv/bin/python scripts/push_market_boards.py --board market_risk --dry-run
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.showcase_roller import _http_json, load_worker_env  # noqa: E402


def build_snapshot(board: str, db_url: str | None = None) -> tuple[str, dict[str, Any]]:
    from quant_research_engine.gui import market_risk as mr_mod
    from quant_research_engine.gui import pool_momentum as pm_mod
    from quant_research_engine.gui.saas import market_boards

    url = db_url or os.environ.get("QRE_BOARD_PUSH_DB_URL") or "postgresql+psycopg:///tushare_data"
    if board == "market_risk":
        raw = mr_mod.market_risk_overview(db_url=url)
        payload = market_boards.compact_market_risk_overview(raw)
        source_date = payload.get("latest_overall_date") or payload.get("latest_date")
    elif board == "momentum":
        raw = pm_mod.pool_momentum_overview(db_url=url)
        payload = market_boards.compact_momentum_overview(raw, top_n=50)
        source_date = payload.get("latest_date_overall") or payload.get("latest_date")
    else:
        raise ValueError(f"未知看板 {board}")
    if not source_date:
        raise RuntimeError(f"{board} 无有效交易日期，拒绝推送空快照")
    return str(source_date), payload


def push_one(board: str, base_url: str, token: str, *, dry_run: bool = False) -> dict[str, Any]:
    source_date, payload = build_snapshot(board)
    body = {"board": board, "source_date": source_date, "payload": payload}
    size = len(json.dumps(body, ensure_ascii=False).encode("utf-8"))
    if dry_run:
        return {"ok": True, "dry_run": True, "board": board, "source_date": source_date,
                "payload_bytes": size}
    resp = _http_json("POST", f"{base_url.rstrip('/')}/api/saas/internal/market-boards/snapshot", token, body)
    if not resp.get("ok"):
        raise RuntimeError(f"{board} 快照推送被拒：{resp}")
    return {"board": board, "source_date": source_date, "payload_bytes": size, "updated": bool(resp.get("updated"))}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", choices=["all", "market_risk", "momentum"], default="all")
    parser.add_argument("--dry-run", action="store_true", help="只在本地生成并测体积，不发 HTTP")
    args = parser.parse_args(argv)

    boards = ("market_risk", "momentum") if args.board == "all" else (args.board,)
    if not args.dry_run:
        load_worker_env()
    base_url = os.environ.get("QRE_SAAS_BASE_URL") or "https://aguhuice.com"
    token = os.environ.get("QRE_WORKER_TOKEN", "")
    results = []
    for b in boards:
        if args.dry_run:
            results.append(push_one(b, base_url, token, dry_run=True))
        else:
            if not token:
                raise RuntimeError("缺少 QRE_WORKER_TOKEN（应在 /etc/qre-saas-worker.env）")
            results.append(push_one(b, base_url, token, dry_run=False))
    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
