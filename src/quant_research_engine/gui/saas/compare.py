"""回测结果横向对比 Compare（CR-2026-12-23）：表格用各任务完整区间指标，曲线按共同重叠区间起点归零。"""

from __future__ import annotations

import math
import re
from typing import Any

from flask import jsonify, render_template, request
from sqlalchemy import text

from . import membership

MIN_OVERLAP_DAYS = 5
MAX_CURVE_POINTS = 800


def _num(v: Any) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    f = float(v)
    return f if math.isfinite(f) else None


def _int_or_num(v: Any) -> Any:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return int(v) if isinstance(v, int) else round(float(v), 6)


def _extract_metrics(summary: dict[str, Any], chart: dict[str, Any]) -> dict[str, Any]:
    m = chart.get("metrics") or {}

    total = _num(m.get("total_return"))
    if total is None:
        total = _num(summary.get("strategy_total_return"))
    excess = _num(m.get("excess_return"))
    if excess is None:
        excess = _num(m.get("excess_return_vs_benchmark"))
    if excess is None:
        excess = _num(summary.get("excess_return_vs_benchmark"))
    return {
        "total_return": total,
        "excess_return": excess,
        "benchmark_return": _num(m.get("benchmark_return")) if _num(m.get("benchmark_return")) is not None else _num(summary.get("benchmark_return")),
        "annual_return": _num(m.get("annual_return")),
        "max_drawdown": _num(m.get("max_drawdown")) if _num(m.get("max_drawdown")) is not None else _num(summary.get("max_drawdown")),
        "sharpe": _num(m.get("sharpe")) if _num(m.get("sharpe")) is not None else _num(summary.get("sharpe")),
        "sortino": _num(summary.get("sortino")),
        "win_rate": _num(m.get("win_rate")) if _num(m.get("win_rate")) is not None else _num(summary.get("win_rate")),
        "profit_factor": _num(summary.get("profit_factor")),
        "total_trade_count": _int_or_num(summary.get("total_trade_count")),
        "avg_holding_days": _num(m.get("avg_holding_days")) if _num(m.get("avg_holding_days")) is not None else _num(summary.get("average_bars_in_trade")),
        "total_cost": _num(summary.get("total_cost")),
    }


def _series_map(chart: dict[str, Any]) -> dict[str, float]:
    dates = chart.get("dates") or []
    cumret = chart.get("cumret")
    if not isinstance(cumret, list) or not dates:
        raise ValueError("所选任务缺少净值曲线数据（cumret），无法对比")
    out: dict[str, float] = {}
    for d, v in zip(dates, cumret):
        fv = _num(v)
        if fv is not None:
            out[str(d)[:10]] = fv
    if len(out) < MIN_OVERLAP_DAYS:
        raise ValueError("所选任务有效净值点不足，无法对比")
    return out


def _rebase(vals: list[float]) -> list[float]:
    v0 = vals[0]
    denom = 1.0 + v0
    pts = [0.0]
    for v in vals[1:]:
        pts.append(round((v - v0) / denom, 6) if abs(denom) > 1e-9 else round(v - v0, 6))
    return pts


def build_compare_payload(items: list[dict[str, Any]]) -> dict[str, Any]:
    if len(items) < 2:
        raise ValueError("请至少选择 2 个任务进行对比")
    maps = [_series_map(it["chart_data"] or {}) for it in items]
    common = sorted(set.intersection(*(set(mp) for mp in maps)))
    if len(common) < MIN_OVERLAP_DAYS:
        raise ValueError(f"所选任务回测区间重叠交易日不足 {MIN_OVERLAP_DAYS} 天，请选择区间重叠更多的任务")

    sampled = len(common) > MAX_CURVE_POINTS
    if sampled:
        last = len(common) - 1
        idxs = sorted({round(i * last / (MAX_CURVE_POINTS - 1)) for i in range(MAX_CURVE_POINTS)})
        sel_dates = [common[i] for i in idxs]
    else:
        sel_dates = common

    jobs_out: list[dict[str, Any]] = []
    for it, mp in zip(items, maps):
        ch = it["chart_data"] or {}
        summary = it.get("summary") or {}
        m = ch.get("metrics") or {}
        curve = _rebase([mp[d] for d in sel_dates])
        date_start = summary.get("date_start") or m.get("date_start") or min(mp)
        date_end = summary.get("date_end") or m.get("date_end") or max(mp)
        jobs_out.append({
            "job_id": it["job_id"],
            "timeframe": summary.get("timeframe") or (ch.get("meta") or {}).get("timeframe") or "1d",
            "strategy_name": it.get("strategy_name") or f"任务 {it['job_id']}",
            "date_start": str(date_start)[:10],
            "date_end": str(date_end)[:10],
            "symbol_count": summary.get("symbol_count") or (ch.get("meta") or {}).get("n_codes"),
            "metrics": _extract_metrics(summary, ch),
            "curve": curve,
            "overlap_return": curve[-1],
        })

    benchmark = None
    for it in items:
        ch = it["chart_data"] or {}
        bobj = (ch.get("benchmarks") or {}).get("000001.SH") if isinstance(ch.get("benchmarks"), dict) else None
        closes = bobj.get("closes") if isinstance(bobj, dict) else None
        bdates = ch.get("dates") or []
        if isinstance(closes, list) and len(closes) == len(bdates):
            bmap = {str(d)[:10]: float(c) for d, c in zip(bdates, closes)
                    if isinstance(c, (int, float)) and not isinstance(c, bool) and c > 0}
            if all(d in bmap for d in sel_dates):
                bvals = [bmap[d] for d in sel_dates]
                b0 = bvals[0]
                benchmark = {
                    "name": bobj.get("name") or "上证指数",
                    "points": [0.0] + [round(c / b0 - 1.0, 6) for c in bvals[1:]],
                }
                break

    return {
        "ok": True,
        "overlap_start": common[0],
        "overlap_end": common[-1],
        "common_points": len(common),
        "returned_points": len(sel_dates),
        "sampled": sampled,
        "dates": sel_dates,
        "jobs": jobs_out,
        "benchmark": benchmark,
    }


def register_compare_routes(app) -> None:
    @app.get("/saas/compare")
    def compare_page():
        return render_template("job_compare.html")

    @app.get("/api/saas/compare")
    def api_compare():
        from .app import _current_user_id, _get_engine, _get_policy, _jsonable

        raw = request.args.get("jobs", "") or ""
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if any(not re.fullmatch(r"[1-9]\d{0,17}", p) for p in parts):
            return jsonify({"ok": False, "error": "jobs 须为逗号分隔的正整数任务号"}), 400
        ids = list(dict.fromkeys(int(p) for p in parts))
        if len(ids) < 2:
            return jsonify({"ok": False, "error": "请至少选择 2 个不同的任务进行对比"}), 400

        engine = _get_engine(app)
        uid = _current_user_id(app, engine)
        tier, is_admin = "guest", False
        if uid is not None:
            with engine.connect() as conn:
                urow = conn.execute(
                    text("SELECT tier, role, member_expire_at FROM users WHERE id = :uid"),
                    {"uid": uid},
                ).mappings().first()
            if urow:
                tier = membership.effective_tier(str(urow["tier"] or "member"), urow["member_expire_at"])
                is_admin = urow["role"] == "admin"
        pol = _get_policy(app, engine, tier)
        default_cap = int(membership.default_policy(tier).get("max_compare_jobs") or 2)
        limit = 8 if is_admin else max(2, min(8, int(pol.get("max_compare_jobs") or default_cap)))
        if len(ids) > limit:
            return jsonify({
                "ok": False,
                "error": f"当前角色最多同时对比 {limit} 个任务，请减少选择或升级会员",
                "code": "compare_limit_exceeded",
                "max_compare_jobs": limit,
            }), 403

        req_fn = app.extensions.get("require_completed_result")
        items: list[dict[str, Any]] = []
        for jid in ids:
            row, err = req_fn(jid)
            if err is not None:
                return err
            items.append({
                "job_id": jid,
                "strategy_name": row["strategy_name"],
                "summary": row["result_summary"] or {},
                "chart_data": row["result_chart_data"] or {},
            })
        try:
            payload = build_compare_payload(items)
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify(_jsonable(payload))
