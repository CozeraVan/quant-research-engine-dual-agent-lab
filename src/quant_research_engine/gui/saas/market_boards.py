"""市场看板轻量快照（CR-2026-12-23）：本地日更推送 → ECS 存储 → 公网只读。"""

from __future__ import annotations

import json
import math
import re
import time
from typing import Any

from flask import jsonify, render_template, request
from sqlalchemy import text

BOARDS = ("market_risk", "momentum")
ITEM_TYPES = ("industry", "pool")
MAX_ITEM_KEY_LEN = 120
_ITEMS_ENSURED: set[str] = set()
MAX_SNAPSHOT_BYTES = 2 * 1024 * 1024
_CACHE_TTL_SECONDS = 60
_ENSURED: set[str] = set()

_POOL_KEYS = (
    "n_stocks", "fwd_ret_3", "fwd_ret_5", "fwd_ret_20", "fwd_ret_50",
    "vwap_ret_20", "vol_chg_20", "speed_rank", "short_rank", "acceleration", "post_5",
)
_SUMMARY_KEYS = ("post_key", "top_n", "n_top", "top_mean", "top_median", "top_win_rate", "all_mean", "n_all")
_SERIES_KEYS = ("dates", "total_score", "median_sigma", "dispersion", "avg_corr", "breach_ratio", "alert", "sse_close")


def _r6(v: Any) -> Any:
    if isinstance(v, bool) or v is None:
        return v if v is None or isinstance(v, bool) else None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and math.isfinite(v):
        return round(v, 6)
    return None


def _trim_pool(r: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"pool_key": str(r.get("pool_key") or "")}
    for k in _POOL_KEYS:
        out[k] = _r6(r.get(k))
    out["resonance"] = bool(r.get("resonance"))
    return out


def _trim_avoid(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "pool_key": str(r.get("pool_key") or ""),
        "n_stocks": _r6(r.get("n_stocks")),
        "fwd_ret_3": _r6(r.get("fwd_ret_3")),
        "fwd_ret_5": _r6(r.get("fwd_ret_5")),
    }


def compact_momentum_overview(d: dict[str, Any], top_n: int = 50) -> dict[str, Any]:
    """把 1780 池约 1.8MB 原始截面裁成 Top 精选榜（保留基于全量算出的 summary）。"""
    if not d or not d.get("ok"):
        raise ValueError(str((d or {}).get("error") or "聚类动量数据不可用"))
    from quant_research_engine.gui.pool_momentum import sort_by_acceleration, sort_rows

    types: dict[str, Any] = {}
    for pt in ("concept", "state"):
        rows = list(d.get(pt) or [])
        speed_top = [_trim_pool(r) for r in sort_rows(rows, "fwd_ret_50", True)[:top_n]]
        accel_top = [_trim_pool(r) for r in sort_by_acceleration(rows)[:top_n]]
        avoid_src = list(((d.get("avoid") or {}).get(pt)) or sort_rows(rows, "fwd_ret_3", False)[:10])[:10]
        raw_sum = ((d.get("summary") or {}).get(pt)) or {}
        summary = {k: _r6(raw_sum[k]) for k in _SUMMARY_KEYS if k in raw_sum}
        breadth: dict[str, Any] = {"pool_total": len(rows)}
        for w in (3, 20, 50):
            vals = [float(r["fwd_ret_" + str(w)]) for r in rows
                    if isinstance(r.get("fwd_ret_" + str(w)), (int, float)) and not isinstance(r.get("fwd_ret_" + str(w)), bool)]
            breadth[f"valid_{w}"] = len(vals)
            breadth[f"pos_ratio_{w}"] = round(sum(1 for v in vals if v > 0) / len(vals), 4) if vals else None
        types[pt] = {
            "count": len(rows),
            "breadth": breadth,
            "speed_top": speed_top,
            "accel_top": accel_top,
            "avoid": [_trim_avoid(r) for r in avoid_src],
            "summary": summary,
        }

    shown = str(d.get("latest_date") or "")
    overall = str(d.get("latest_date_overall") or shown)
    return {
        "latest_date": shown,
        "latest_date_overall": overall,
        "fwd_lag": bool(d.get("fwd_lag")) or (overall != shown),
        "types": types,
    }


def compact_market_risk_overview(m: dict[str, Any]) -> dict[str, Any]:
    if not m or not m.get("ok"):
        raise ValueError(str((m or {}).get("error") or "大盘风险数据不可用"))
    mk = m.get("market") or {}
    market = {
        "total_score": _r6(mk.get("total_score")),
        "median_sigma": _r6(mk.get("median_sigma")),
        "dispersion": _r6(mk.get("dispersion")),
        "avg_corr": _r6(mk.get("avg_corr")),
        "breach_ratio": _r6(mk.get("breach_ratio")),
        "n_stocks": _r6(mk.get("n_stocks")),
        "warmup": bool(mk.get("warmup")),
        "alert": mk.get("alert"),
    }
    industries = []
    for r in m.get("industries") or []:
        industries.append({
            "name": str(r.get("name") or ""),
            "n_stocks": _r6(r.get("n_stocks")),
            "total_score": _r6(r.get("total_score")),
            "median_sigma": _r6(r.get("median_sigma")),
            "dispersion": _r6(r.get("dispersion")),
            "avg_corr": _r6(r.get("avg_corr")),
            "breach_ratio": _r6(r.get("breach_ratio")),
            "alert": r.get("alert"),
        })
    raw_series = m.get("series") or {}
    return {
        "latest_date": str(m.get("latest_date") or ""),
        "latest_overall_date": str(m.get("latest_overall_date") or m.get("latest_date") or ""),
        "partial_latest_ignored": bool(m.get("partial_latest_ignored")),
        "market": market,
        "series": {k: list(raw_series.get(k) or []) for k in _SERIES_KEYS},
        "industries": industries,
    }


def ensure_snapshot_table(engine) -> None:
    key = f"{engine.url.host}:{engine.url.database}"
    if key in _ENSURED:
        return
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS market_board_snapshots ("
            " board TEXT PRIMARY KEY,"
            " source_date TEXT NOT NULL,"
            " payload JSONB NOT NULL,"
            " pushed_at TIMESTAMPTZ NOT NULL DEFAULT now())"
        ))
    _ENSURED.add(key)


def summarize_members(members: list[dict[str, Any]]) -> dict[str, Any]:
    vals3 = [float(m["ret_3"]) for m in members if isinstance(m.get("ret_3"), (int, float)) and not isinstance(m.get("ret_3"), bool)]
    vals20 = [float(m["ret_20"]) for m in members if isinstance(m.get("ret_20"), (int, float)) and not isinstance(m.get("ret_20"), bool)]
    vals50 = [float(m["ret_50"]) for m in members if isinstance(m.get("ret_50"), (int, float)) and not isinstance(m.get("ret_50"), bool)]
    return {
        "count": len(members),
        "pos_ret_3": sum(1 for v in vals3 if v > 0),
        "mean_ret_3": round(sum(vals3) / len(vals3), 6) if vals3 else None,
        "mean_ret_20": round(sum(vals20) / len(vals20), 6) if vals20 else None,
        "mean_ret_50": round(sum(vals50) / len(vals50), 6) if vals50 else None,
    }


def build_member_item_payload(kind: str, key: str, trade_date: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    if kind not in ITEM_TYPES:
        raise ValueError(f"非法板块类型 {kind}")
    members = []
    for r in rows or []:
        m: dict[str, Any] = {
            "ts_code": str(r.get("ts_code") or ""),
            "name": str(r.get("name") or "") if r.get("name") is not None else "",
        }
        for k in ("close", "ret_3", "ret_20", "ret_50", "vol_chg_20"):
            m[k] = _r6(r.get(k))
        members.append(m)
    members.sort(key=lambda m: (m["ret_3"] is None, -(m["ret_3"] if m["ret_3"] is not None else 0.0)))
    return {
        "kind": kind,
        "name": str(key),
        "trade_date": str(trade_date),
        "summary": summarize_members(members),
        "members": members,
    }


def ensure_items_table(engine) -> None:
    key = f"{engine.url.host}:{engine.url.database}"
    if key in _ITEMS_ENSURED:
        return
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS market_board_items ("
            " item_type TEXT NOT NULL,"
            " item_key TEXT NOT NULL,"
            " trade_date TEXT NOT NULL,"
            " payload JSONB NOT NULL,"
            " pushed_at TIMESTAMPTZ NOT NULL DEFAULT now(),"
            " PRIMARY KEY (item_type, item_key))"
        ))
    _ITEMS_ENSURED.add(key)


def _valid_item_key(key: Any) -> bool:
    return isinstance(key, str) and 1 <= len(key) <= MAX_ITEM_KEY_LEN and not any(ord(ch) < 32 for ch in key)


def register_board_item_routes(app) -> None:
    def _get_item_cached(engine, item_type: str, item_key: str):
        cache = app.extensions.setdefault("market_board_item_cache", {})
        ck = (item_type, item_key)
        now = time.time()
        hit = cache.get(ck)
        if hit and now - hit[0] < _CACHE_TTL_SECONDS:
            return hit[1]
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT item_type, item_key, trade_date, payload, pushed_at FROM market_board_items "
                     "WHERE item_type = :t AND item_key = :k"),
                {"t": item_type, "k": item_key},
            ).mappings().first()
        cache[ck] = (now, row)
        return row

    @app.post("/api/saas/internal/market-boards/items")
    def api_push_market_board_items():
        from .app import _check_worker_auth, _get_engine

        denied = _check_worker_auth(app)
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        items = body.get("items")
        if not isinstance(items, list) or not (1 <= len(items) <= 30):
            return jsonify({"ok": False, "error": "items 须为 1~30 项的数组"}), 400
        if len(json.dumps(body, ensure_ascii=False).encode("utf-8")) > MAX_SNAPSHOT_BYTES:
            return jsonify({"ok": False, "error": "批次体积超过 2 MiB 上限"}), 413
        for it in items:
            if not isinstance(it, dict) or it.get("item_type") not in ITEM_TYPES:
                return jsonify({"ok": False, "error": "item_type 须为 industry 或 pool"}), 400
            if not _valid_item_key(it.get("item_key")):
                return jsonify({"ok": False, "error": "item_key 长度或字符非法"}), 400
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(it.get("trade_date") or "")):
                return jsonify({"ok": False, "error": "trade_date 格式非法"}), 400
            payload = it.get("payload")
            if not isinstance(payload, dict) or not isinstance(payload.get("members"), list):
                return jsonify({"ok": False, "error": "payload 须含 members 数组"}), 400

        engine = _get_engine(app)
        ensure_items_table(engine)
        updated = 0
        cache = app.extensions.setdefault("market_board_item_cache", {})
        with engine.begin() as conn:
            for it in items:
                res = conn.execute(
                    text(
                        "INSERT INTO market_board_items (item_type, item_key, trade_date, payload) "
                        "VALUES (:t, :k, :d, CAST(:p AS jsonb)) "
                        "ON CONFLICT (item_type, item_key) DO UPDATE SET "
                        " trade_date = EXCLUDED.trade_date, payload = EXCLUDED.payload, pushed_at = now() "
                        "WHERE market_board_items.trade_date <= EXCLUDED.trade_date"
                    ),
                    {"t": it["item_type"], "k": it["item_key"], "d": it["trade_date"],
                     "p": json.dumps(it["payload"], ensure_ascii=False)},
                )
                if (res.rowcount or 0) > 0:
                    updated += 1
                cache.pop((it["item_type"], it["item_key"]), None)
        return jsonify({"ok": True, "received": len(items), "updated": updated})

    @app.get("/api/saas/boards/item")
    def api_get_board_item():
        from .app import _get_engine, _jsonable

        itype = request.args.get("type", "")
        ikey = request.args.get("key", "")
        if itype not in ITEM_TYPES:
            return jsonify({"ok": False, "error": "type 须为 industry 或 pool"}), 400
        if not _valid_item_key(ikey):
            return jsonify({"ok": False, "error": "缺少或非法的板块 key"}), 400
        engine = _get_engine(app)
        ensure_items_table(engine)
        row = _get_item_cached(engine, itype, ikey)
        if row is None:
            return jsonify({"ok": False, "error": "该板块成员详情暂未同步或不在当前看板榜单中"}), 404
        pushed = row["pushed_at"]
        return jsonify(_jsonable({
            "ok": True, "item_type": row["item_type"], "item_key": row["item_key"],
            "trade_date": row["trade_date"],
            "pushed_at": pushed.isoformat() if hasattr(pushed, "isoformat") else str(pushed),
            "data": row["payload"],
        }))

    @app.get("/saas/board-detail")
    def board_detail_page():
        from .app import _get_engine

        itype = request.args.get("type", "")
        ikey = request.args.get("key", "")
        item = None
        error_msg = None
        if itype not in ITEM_TYPES or not _valid_item_key(ikey):
            error_msg = "链接参数不完整或板块类型不正确。"
        else:
            engine = _get_engine(app)
            ensure_items_table(engine)
            row = _get_item_cached(engine, itype, ikey)
            if row is not None:
                item = {
                    "item_type": row["item_type"], "item_key": row["item_key"],
                    "trade_date": row["trade_date"], "data": row["payload"],
                }
        if item is None:
            if error_msg is None:
                error_msg = "该板块成员详情暂未同步到公网，或当前已不在看板展示榜单内。请返回市场看板查看最新榜单，或稍后重试。"
            return render_template("board_detail.html", item=None, error_msg=error_msg), 404
        return render_template("board_detail.html", item=item, error_msg=None)


def register_market_board_routes(app) -> None:
    @app.get("/saas/market-boards")
    def market_boards_page():
        return render_template("market_boards.html")

    @app.post("/api/saas/internal/market-boards/snapshot")
    def api_push_market_board():
        from .app import _check_worker_auth, _get_engine, _jsonable

        denied = _check_worker_auth(app)
        if denied is not None:
            return denied
        body = request.get_json(silent=True) or {}
        board = str(body.get("board") or "")
        source_date = str(body.get("source_date") or "")
        payload = body.get("payload")
        if board not in BOARDS:
            return jsonify({"ok": False, "error": "非法看板标识"}), 400
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", source_date):
            return jsonify({"ok": False, "error": "source_date 须为 YYYY-MM-DD"}), 400
        if not isinstance(payload, dict) or not payload:
            return jsonify({"ok": False, "error": "payload 须为非空 JSON 对象"}), 400
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        if len(raw) > MAX_SNAPSHOT_BYTES:
            return jsonify({"ok": False, "error": "快照体积超过 2 MiB 上限"}), 413

        engine = _get_engine(app)
        ensure_snapshot_table(engine)
        with engine.begin() as conn:
            res = conn.execute(
                text(
                    "INSERT INTO market_board_snapshots (board, source_date, payload) "
                    "VALUES (:board, :source_date, CAST(:payload AS jsonb)) "
                    "ON CONFLICT (board) DO UPDATE SET "
                    " source_date = EXCLUDED.source_date, payload = EXCLUDED.payload, pushed_at = now() "
                    "WHERE market_board_snapshots.source_date <= EXCLUDED.source_date"
                ),
                {"board": board, "source_date": source_date, "payload": raw.decode("utf-8")},
            )
        updated = (res.rowcount or 0) > 0
        app.extensions.setdefault("market_board_cache", {}).pop(board, None)
        return jsonify(_jsonable({"ok": True, "board": board, "source_date": source_date, "updated": updated}))

    @app.get("/api/saas/market-boards/<board>")
    def api_get_market_board(board: str):
        from .app import _get_engine, _jsonable

        if board not in BOARDS:
            return jsonify({"ok": False, "error": "未知看板"}), 404
        now = time.time()
        cache = app.extensions.setdefault("market_board_cache", {})
        hit = cache.get(board)
        if hit and now - hit[0] < _CACHE_TTL_SECONDS:
            return jsonify(_jsonable(hit[1]))

        engine = _get_engine(app)
        ensure_snapshot_table(engine)
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT board, source_date, payload, pushed_at FROM market_board_snapshots WHERE board = :b"),
                {"b": board},
            ).mappings().first()
        if row is None:
            out = {"ok": True, "empty": True, "board": board}
        else:
            pushed = row["pushed_at"]
            out = {
                "ok": True,
                "empty": False,
                "board": board,
                "source_date": row["source_date"],
                "pushed_at": pushed.isoformat() if hasattr(pushed, "isoformat") else str(pushed),
                "data": row["payload"],
            }
        cache[board] = (now, out)
        return jsonify(_jsonable(out))

    register_board_item_routes(app)
