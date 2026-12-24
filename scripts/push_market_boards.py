#!/usr/bin/env python3
"""把本机大盘风险风向标与聚类动量截面压缩为轻量快照并推送到公网 SaaS（只读源库，不写本地业务表）。

凭据：复用 `showcase_roller.load_worker_env()` 读取 `/etc/qre-saas-worker.env` 的
`QRE_SAAS_BASE_URL` / `QRE_WORKER_TOKEN`（不打印 token），HTTP 走 `_http_json`（带 429/5xx 重试）。
源库：默认本机 Unix socket `postgresql+psycopg:///tushare_data`（可由 `QRE_BOARD_PUSH_DB_URL` 覆盖），
避免 worker 只读账号对 `market_risk` / `cluster` schema 授权不足。

用法：
  .venv/bin/python scripts/push_market_boards.py --board all
  .venv/bin/python scripts/push_market_boards.py --board market_risk --with-items
  .venv/bin/python scripts/push_market_boards.py --board market_risk --with-items --dry-run
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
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



def chunk_items(items: list[dict[str, Any]], size: int = 20) -> list[list[dict[str, Any]]]:
    if size < 1:
        raise ValueError("batch size 必须 >= 1")
    return [items[i:i + size] for i in range(0, len(items), size)]


def build_item_entries(db_url: str | None = None) -> tuple[str, list[dict[str, Any]]]:
    """构建「全部行业 + 看板可见概念池」的成员明细快照项（复用 M7 compute_member_metrics 同口径）。

    返回 (trade_date, [{"item_type","item_key","trade_date","payload"}, ...])；空成员板块跳过不写。
    """
    from sqlalchemy import create_engine, text

    from quant_research_engine.gui import pool_momentum as pm_mod
    from quant_research_engine.gui.saas import market_boards as mb_mod

    url = db_url or os.environ.get("QRE_BOARD_PUSH_DB_URL") or "postgresql+psycopg:///tushare_data"
    pm_raw = pm_mod.pool_momentum_overview(db_url=url)
    if not pm_raw.get("ok"):
        raise RuntimeError(f"读取聚类动量截面失败：{pm_raw.get('error')}")
    pm_comp = mb_mod.compact_momentum_overview(pm_raw, top_n=50)
    concept = pm_comp["types"]["concept"]
    _raw_pool_keys = (
        [r["pool_key"] for r in (concept.get("speed_top") or [])]
        + [r["pool_key"] for r in (concept.get("accel_top") or [])]
        + [r["pool_key"] for r in (concept.get("avoid") or [])]
    )
    pool_keys = list(dict.fromkeys(k for k in _raw_pool_keys if k))

    eng = create_engine(url, pool_pre_ping=True)
    try:
        with eng.connect() as conn:
            day = conn.execute(text("SELECT max(trade_date) FROM public.stock_daily")).scalar()
            if day is None:
                raise RuntimeError("stock_daily 无行情数据，拒绝生成成员快照")
            day_s = str(day)[:10]
            cal_raw = [str(r[0])[:10] for r in conn.execute(
                text("SELECT DISTINCT trade_date FROM public.stock_daily WHERE trade_date <= :d "
                     "ORDER BY trade_date DESC LIMIT 51"), {"d": day}
            ).fetchall()]
            calendar = sorted(cal_raw)
            d0 = calendar[0]
            print(json.dumps({"stage": "loading_panel", "d0": d0, "d1": day_s, "days": len(calendar)}, ensure_ascii=False), file=sys.stderr, flush=True)
            pr_rows = conn.execute(
                text("SELECT ts_code, trade_date, close, adj_factor, vwap, vol FROM public.stock_daily "
                     "WHERE trade_date >= :d0 AND trade_date <= :d"),
                {"d0": dt.date.fromisoformat(d0), "d": dt.date.fromisoformat(day_s)},
            ).fetchall()
            sb_rows = conn.execute(
                text("SELECT ts_code, name, industry FROM reference.stock_basic "
                     "WHERE industry IS NOT NULL AND industry <> ''")
            ).fetchall()
            tag_rows = conn.execute(
                text("SELECT DISTINCT tag, ts_code FROM cluster.company_tags WHERE tag = ANY(:keys)"),
                {"keys": pool_keys},
            ).fetchall() if pool_keys else []
    finally:
        eng.dispose()

    names_map: dict[str, str] = {}
    ind_map: dict[str, list[str]] = {}
    for code, name, ind in sb_rows:
        code = str(code)
        names_map[code] = name
        ind_map.setdefault(str(ind), []).append(code)

    pool_map: dict[str, list[str]] = {}
    for tag, code in tag_rows:
        pool_map.setdefault(str(tag), []).append(str(code))

    by_code: dict[str, list[tuple]] = {}
    for r in pr_rows:
        by_code.setdefault(str(r[0]), []).append(tuple(r))

    targets: list[tuple[str, str, list[str]]] = []
    for ind_name in list(ind_map.keys()):
        # 仅推市场看板风险行业表中出现的行业（barometer 全集 105 个，与 ind_map 基本重合；全部推也兼容）
        targets.append(("industry", ind_name, sorted(set(ind_map[ind_name]))))
    for pk in pool_keys:
        targets.append(("pool", pk, sorted(set(pool_map.get(pk) or []))))

    entries: list[dict[str, Any]] = []
    for kind, key, codes in targets:
        if not codes:
            continue
        flat_rows: list[tuple] = []
        for c in codes:
            flat_rows.extend(by_code.get(c) or [])
        metrics = pm_mod.compute_member_metrics(flat_rows, calendar) if flat_rows else {}
        member_input = []
        for c in codes:
            m = metrics.get(c)
            if not m:
                continue
            member_input.append({
                "ts_code": c, "name": names_map.get(c),
                "close": m.get("close"), "ret_3": m.get("ret_3"),
                "ret_20": m.get("ret_20"), "ret_50": m.get("ret_50"),
                "vol_chg_20": m.get("vol_chg_20"),
            })
        if not member_input:
            continue
        payload = mb_mod.build_member_item_payload(kind, key, day_s, member_input)
        entries.append({"item_type": kind, "item_key": key, "trade_date": day_s, "payload": payload})
    # 行业按名称去重稳定，只保留页面上 105 个行业以外的匹配也无害（industry 白名单类型内都合法）
    return day_s, entries


def push_items_batches(entries: list[dict[str, Any]], base_url: str, token: str, *, dry_run: bool = False) -> dict[str, Any]:
    batches = chunk_items(entries, 20)
    sizes = [len(json.dumps({"items": b}, ensure_ascii=False).encode("utf-8")) for b in batches]
    if dry_run:
        return {"ok": True, "dry_run": True, "items": len(entries), "batches": len(batches),
                "total_bytes": sum(sizes), "max_batch_bytes": max(sizes) if sizes else 0}
    received = updated = 0
    for b in batches:
        resp = _http_json("POST", f"{base_url.rstrip('/')}/api/saas/internal/market-boards/items", token, {"items": b})
        if not resp.get("ok"):
            raise RuntimeError(f"成员快照批次推送被拒：{resp}")
        received += int(resp.get("received") or 0)
        updated += int(resp.get("updated") or 0)
    return {"ok": True, "items": len(entries), "batches": len(batches), "received": received, "updated": updated}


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
    parser.add_argument("--with-items", action="store_true", help="顺带构建并分批推送行业与看板可见概念池成员详情")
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
    items_result = None
    if args.with_items:
        t0 = time.time()
        _day, entries = build_item_entries()
        items_result = push_items_batches(entries, base_url, token, dry_run=args.dry_run)
        items_result["elapsed_seconds"] = round(time.time() - t0, 2)
    print(json.dumps({"ok": True, "results": results, "items_result": items_result}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
