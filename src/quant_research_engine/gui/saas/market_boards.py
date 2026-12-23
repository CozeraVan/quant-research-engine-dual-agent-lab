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
MAX_SNAPSHOT_BYTES = 2 * 1024 * 1024
_CACHE_TTL_SECONDS = 60
_ENSURED: set[str] = set()

_POOL_KEYS = (
    "n_stocks", "fwd_ret_3", "fwd_ret_5", "fwd_ret_20", "fwd_ret_50",
    "vwap_ret_20", "vol_chg_20", "speed_rank", "short_rank", "acceleration", "post_5",
)
_SUMMARY_KEYS = ("post_key", "top_n", "n_top", "top_mean", "top_median", "top_win_rate", "all_mean", "n_all")
_SERIES_KEYS = ("dates", "total_score", "median_sigma", "dispersion", "avg_corr", "breach_ratio", "alert")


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
