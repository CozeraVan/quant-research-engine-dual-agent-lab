"""用户策略净值跟踪：表结构、槽位账本辅助、专用轻任务入队与结果落库。

跟踪日更是服务权益（槽位），不扣回测次数/SU，也不写 results 表。
"""

from __future__ import annotations

import hashlib
import json
import math
import secrets
from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from quant_research_engine.gui.saas import membership
from quant_research_engine.strategies.spec import StrategySpec

REBIND_MONTHLY_LIMIT = 4
_NAV_TABLES_READY: set[int] = set()


class NavError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def ensure_nav_tables(engine: Engine) -> None:
    key = id(engine)
    if key in _NAV_TABLES_READY:
        return
    with engine.connect() as conn:
        exists = conn.execute(text(
            "SELECT to_regclass('public.strategy_nav_trackings') IS NOT NULL "
            "AND to_regclass('public.strategy_nav_tracking_daily') IS NOT NULL"
        )).scalar()
    if exists:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE strategy_nav_trackings ADD COLUMN IF NOT EXISTS pause_reason TEXT"))
        _NAV_TABLES_READY.add(key)
        return
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS strategy_nav_trackings (
                    id BIGSERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL REFERENCES users(id),
                    strategy_id BIGINT NOT NULL REFERENCES strategies(id),
                    base_job_id BIGINT NOT NULL,
                    base_run_id TEXT NOT NULL,
                    base_params JSONB NOT NULL DEFAULT '{}'::jsonb,
                    base_yaml TEXT NOT NULL,
                    yaml_sha256 TEXT NOT NULL,
                    binding_version INT NOT NULL DEFAULT 1,
                    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','paused')),
                    freeze_date DATE,
                    freeze_equity DOUBLE PRECISION,
                    base_benchmark_close DOUBLE PRECISION,
                    baseline_total_return DOUBLE PRECISION,
                    last_trade_date DATE,
                    last_equity DOUBLE PRECISION,
                    last_job_id BIGINT,
                    pause_reason TEXT,
                    rebind_cycle_start DATE,
                    rebind_count INT NOT NULL DEFAULT 0,
                    rebind_limit INT NOT NULL DEFAULT 4,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )
            """))
            conn.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_nav_tracking_active_strategy "
                "ON strategy_nav_trackings (user_id, strategy_id) WHERE status = 'active'"
            ))
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS strategy_nav_tracking_daily (
                    tracking_id BIGINT NOT NULL REFERENCES strategy_nav_trackings(id) ON DELETE CASCADE,
                    binding_version INT NOT NULL,
                    trade_date DATE NOT NULL,
                    equity DOUBLE PRECISION NOT NULL,
                    daily_return DOUBLE PRECISION NOT NULL,
                    total_return DOUBLE PRECISION NOT NULL,
                    benchmark_close DOUBLE PRECISION,
                    excess_return DOUBLE PRECISION,
                    cash DOUBLE PRECISION,
                    market_value DOUBLE PRECISION,
                    n_positions INT NOT NULL DEFAULT 0,
                    n_entries INT NOT NULL DEFAULT 0,
                    n_exits INT NOT NULL DEFAULT 0,
                    detail_json JSONB NOT NULL DEFAULT '[]'::jsonb,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                    PRIMARY KEY (tracking_id, binding_version, trade_date)
                )
            """))
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS idx_nav_trackings_user ON strategy_nav_trackings (user_id, updated_at DESC)"
            ))
            conn.execute(text("""
                DO $$
                BEGIN
                    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='aguhuice') THEN
                        GRANT SELECT, INSERT, UPDATE, DELETE ON strategy_nav_trackings TO aguhuice;
                        GRANT SELECT, INSERT, UPDATE, DELETE ON strategy_nav_tracking_daily TO aguhuice;
                        GRANT USAGE, SELECT ON SEQUENCE strategy_nav_trackings_id_seq TO aguhuice;
                    END IF;
                END $$
            """))
        _NAV_TABLES_READY.add(key)
    except SQLAlchemyError:
        with engine.connect() as conn:
            exists = conn.execute(text(
                "SELECT to_regclass('public.strategy_nav_trackings') IS NOT NULL "
                "AND to_regclass('public.strategy_nav_tracking_daily') IS NOT NULL"
            )).scalar()
        if exists:
            _NAV_TABLES_READY.add(key)
        else:
            raise


def _finite(value: Any, field_name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise NavError(f"{field_name} 须为数值") from None
    if not math.isfinite(number):
        raise NavError(f"{field_name} 不能为 NaN/Infinity")
    return number


def policy_slot_view(pol: dict[str, Any], active_used: int, *, is_admin: bool = False) -> dict[str, Any]:
    limit = max(0, int(pol.get("max_nav_trackings", 0) or 0))
    if is_admin:
        return {"limit": None, "used": int(active_used), "remaining": None, "unlimited": True}
    return {"limit": limit, "used": int(active_used),
            "remaining": max(0, limit - int(active_used)), "unlimited": False}


def validate_base_selection(
    conn: Any,
    *,
    uid: int,
    strategy_id: int,
    base_job_id: int | None,
    pol: dict[str, Any],
) -> dict[str, Any]:
    st = conn.execute(text(
        "SELECT id, user_id, name, yaml FROM strategies WHERE id=:sid AND user_id=:uid"
    ), {"sid": int(strategy_id), "uid": uid}).mappings().first()
    if st is None:
        raise NavError("策略不存在或不属于当前账号", 404)

    if base_job_id is not None:
        job = conn.execute(text(
            "SELECT j.id, j.params, j.input_snapshot->>'yaml' AS snap_yaml, r.summary "
            "FROM jobs j JOIN results r ON r.job_id=j.id "
            "WHERE j.id=:bid AND j.user_id=:uid AND j.strategy_id=:sid "
            "AND j.kind='full' AND j.status='completed'"
        ), {"bid": int(base_job_id), "uid": uid, "sid": int(strategy_id)}).mappings().first()
    else:
        job = conn.execute(text(
            "SELECT j.id, j.params, j.input_snapshot->>'yaml' AS snap_yaml, r.summary "
            "FROM jobs j JOIN results r ON r.job_id=j.id "
            "WHERE j.user_id=:uid AND j.strategy_id=:sid AND j.kind='full' AND j.status='completed' "
            "ORDER BY j.created_at DESC, j.id DESC LIMIT 1"
        ), {"uid": uid, "sid": int(strategy_id)}).mappings().first()
    if job is None:
        raise NavError("未找到该策略本人已完成的正式回测作为基线", 400)

    params = dict(job["params"] or {})
    if str(params.get("mode") or "batch") != "batch":
        raise NavError("净值跟踪目前仅支持 batch 模式的基线回测", 400)
    base_yaml = str(job["snap_yaml"] or st["yaml"] or "")
    if not base_yaml.strip():
        raise NavError("基线策略 YAML 为空，无法锁定跟踪版本", 400)

    from quant_research_engine.security.yaml_guard import validate_strategy_yaml
    verdict = validate_strategy_yaml(
        base_yaml, max_factor_fields=int(pol.get("max_factor_fields", 20) or 0),
        max_factor_tables=int(pol.get("max_factor_tables", 3) or 0),
    )
    if not verdict.get("ok"):
        raise NavError("策略超出当前会员因子权限或未通过安全校验：" + "；".join(verdict.get("issues") or []), 403)
    try:
        import yaml
        spec = StrategySpec.from_mapping(yaml.safe_load(base_yaml))
    except Exception as exc:
        raise NavError(f"策略结构无法用于净值跟踪：{exc}", 400) from exc
    if (params.get("trailing_stop_pct") or spec.trailing_stop_pct):
        raise NavError("首版净值跟踪暂不支持追踪止损（trailing_stop）策略", 400)
    summary = job["summary"] or {}
    run_id = str(summary.get("run_id") or "").strip()
    if not run_id:
        raise NavError("基线结果缺少 run_id，无法定位冻结状态产物", 400)
    try:
        baseline_total_return = _finite(summary.get("strategy_total_return"), "基线收益率")
    except NavError:
        raise NavError("基线结果缺少有效的总收益率", 400) from None

    return {
        "strategy_id": int(st["id"]), "base_job_id": int(job["id"]),
        "base_run_id": run_id, "base_params": params, "base_yaml": base_yaml,
        "yaml_sha256": hashlib.sha256(base_yaml.encode("utf-8")).hexdigest(),
        "baseline_total_return": baseline_total_return,
    }


def _rebind_usage(row: dict[str, Any], today: date | None = None) -> tuple[date, int]:
    current_month = (today or date.today()).replace(day=1)
    cycle_start = row.get("rebind_cycle_start")
    if isinstance(cycle_start, str):
        cycle_start = date.fromisoformat(cycle_start[:10])
    if cycle_start != current_month:
        return current_month, 0
    return current_month, int(row.get("rebind_count") or 0)


def rebind_usage_for_api(row: dict[str, Any]) -> tuple[date, int, int]:
    cycle, used = _rebind_usage(row)
    limit = int(row.get("rebind_limit") or REBIND_MONTHLY_LIMIT)
    return cycle, used, limit


def enqueue_nav_job(conn: Any, tracking: dict[str, Any], target_date: str | None = None) -> tuple[int, bool]:
    """创建一次binding版本对应的轻量跟踪任务；同版本在途任务去重。"""
    tid = int(tracking["id"])
    version = int(tracking["binding_version"])
    active = conn.execute(text(
        "SELECT id FROM jobs WHERE kind='nav_tracking' "
        "AND status IN ('queued','leased','running','uploading') "
        "AND params->>'nav_tracking_id' = :tid "
        "AND COALESCE((input_snapshot->>'binding_version')::int, 0) = :ver "
        "ORDER BY id LIMIT 1"
    ), {"tid": str(tid), "ver": version}).mappings().first()
    if active is not None:
        return int(active["id"]), True

    job_params: dict[str, Any] = {
        "nav_tracking_id": tid, "binding_version": version,
        "base_job_id": int(tracking["base_job_id"]),
        "base_run_id": str(tracking["base_run_id"]),
        "base_params": tracking["base_params"] or {},
        "last_daily": (str(tracking["last_trade_date"])[:10] if tracking.get("last_trade_date") else None),
    }
    if target_date:
        job_params["target_date"] = target_date
    snapshot = {
        "yaml": tracking["base_yaml"], "binding_version": version,
        "nav_tracking_id": tid, "yaml_sha256": tracking["yaml_sha256"],
    }
    job_id = conn.execute(text(
        "INSERT INTO jobs (user_id, strategy_id, kind, params, input_snapshot, idempotency_key, "
        "weight_class, priority, max_attempts, quota_pool) VALUES "
        "(:uid, :sid, 'nav_tracking', CAST(:p AS jsonb), CAST(:snap AS jsonb), :idem, "
        "'light', -5, 2, 'nav_track') RETURNING id"
    ), {
        "uid": int(tracking["user_id"]), "sid": int(tracking["strategy_id"]),
        "p": json.dumps(job_params, ensure_ascii=False), "snap": json.dumps(snapshot, ensure_ascii=False),
        "idem": f"nav-{tid}-{version}-{secrets.token_hex(6)}",
    }).scalar_one()
    conn.execute(text(
        "UPDATE strategy_nav_trackings SET last_job_id=:jid, updated_at=now() WHERE id=:id"
    ), {"jid": job_id, "id": tid})
    return int(job_id), False


def _sanitize_events(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    events = []
    for item in raw[:100]:
        if not isinstance(item, dict):
            continue
        code = str(item.get("ts_code") or "")[:16]
        side = str(item.get("side") or "")[:8]
        if not code or side not in ("buy", "sell"):
            continue
        events.append({
            "ts_code": code, "side": side,
            "price": _finite(item.get("price"), "成交价格"),
            "quantity": int(item.get("quantity") or 0),
        })
    return events


def apply_nav_job_result(conn: Any, job: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    """在调用方事务内消费nav_tracking结果；不写results或回测用量账本。"""
    job_params = job.get("params") or {}
    payload = data.get("nav_tracking")
    if not isinstance(payload, dict):
        raise NavError("净值跟踪任务缺少 nav_tracking 结果对象", 400)
    tid = int(job_params.get("nav_tracking_id") or 0)
    if int(payload.get("tracking_id") or 0) != tid or not tid:
        raise NavError("回传 tracking_id 与任务不匹配", 409)
    version = int(payload.get("binding_version") or 0)
    if int(job_params.get("binding_version") or 0) != version:
        raise NavError("回传 binding_version 与任务不匹配", 409)

    tracking = conn.execute(text(
        "SELECT * FROM strategy_nav_trackings WHERE id=:id FOR UPDATE"
    ), {"id": tid}).mappings().first()
    current_version = int(tracking["binding_version"]) if tracking else -1
    if (tracking is None or current_version != version or tracking["status"] != "active"
            or int(tracking["user_id"]) != int(job["user_id"])):
        conn.execute(text(
            "UPDATE jobs SET status='completed', finished_at=now(), lease_expires_at=NULL, "
            "progress=100, progress_message='跟踪配置已变更或暂停，旧结果未采用' WHERE id=:id"
        ), {"id": job["id"]})
        return {"ok": True, "status": "completed", "ignored": True}

    raw_rows = payload.get("rows") or []
    if not isinstance(raw_rows, list) or len(raw_rows) > 5000:
        raise NavError("跟踪日线行数非法（上限5000/次）", 400)

    old_freeze_equity = tracking["freeze_equity"]
    freeze_equity = float(old_freeze_equity) if old_freeze_equity is not None else _finite(payload.get("freeze_equity"), "冻结权益")
    if freeze_equity <= 0:
        raise NavError("冻结组合权益必须大于0", 400)
    freeze_date = str(tracking["freeze_date"] or payload.get("freeze_date") or "")[:10]
    if freeze_date:
        date.fromisoformat(freeze_date)
    base_bench = tracking["base_benchmark_close"]
    if base_bench is None and payload.get("benchmark_base_close") is not None:
        base_bench = _finite(payload.get("benchmark_base_close"), "基准收盘价")
    base_ret = float(tracking["baseline_total_return"] or 0.0)

    for row in raw_rows:
        if not isinstance(row, dict):
            raise NavError("跟踪日线格式非法", 400)
        td = date.fromisoformat(str(row.get("trade_date") or ""))
        if freeze_date and td <= date.fromisoformat(freeze_date):
            continue
        equity = _finite(row.get("equity"), "equity")
        daily_ret = _finite(row.get("daily_return"), "daily_return")
        total_ret = (1.0 + base_ret) * (equity / freeze_equity) - 1.0
        bench_close = _finite(row.get("benchmark_close"), "benchmark_close") if row.get("benchmark_close") is not None else None
        bench_ret = (bench_close / float(base_bench) - 1.0) if (bench_close and base_bench and float(base_bench) > 0) else None
        excess = (total_ret - bench_ret) if bench_ret is not None else None
        conn.execute(text("""
            INSERT INTO strategy_nav_tracking_daily (
                tracking_id, binding_version, trade_date, equity, daily_return, total_return,
                benchmark_close, excess_return, cash, market_value, n_positions, n_entries, n_exits, detail_json
            ) VALUES (
                :tid, :ver, :td, :eq, :dr, :tr, :bc, :ex, :cash, :mv, :npos, :ne, :nx, CAST(:events AS jsonb)
            ) ON CONFLICT (tracking_id, binding_version, trade_date) DO UPDATE SET
                equity=EXCLUDED.equity, daily_return=EXCLUDED.daily_return, total_return=EXCLUDED.total_return,
                benchmark_close=EXCLUDED.benchmark_close, excess_return=EXCLUDED.excess_return,
                cash=EXCLUDED.cash, market_value=EXCLUDED.market_value, n_positions=EXCLUDED.n_positions,
                n_entries=EXCLUDED.n_entries, n_exits=EXCLUDED.n_exits, detail_json=EXCLUDED.detail_json
        """), {
            "tid": tid, "ver": version, "td": td, "eq": equity, "dr": daily_ret, "tr": total_ret,
            "bc": bench_close, "ex": excess,
            "cash": _finite(row.get("cash") or 0, "cash"),
            "mv": _finite(row.get("market_value") or 0, "market_value"),
            "npos": int(row.get("n_positions") or 0), "ne": int(row.get("n_entries") or 0),
            "nx": int(row.get("n_exits") or 0),
            "events": json.dumps(_sanitize_events(row.get("events")), ensure_ascii=False),
        })

    latest = conn.execute(text(
        "SELECT trade_date, equity FROM strategy_nav_tracking_daily "
        "WHERE tracking_id=:tid AND binding_version=:ver ORDER BY trade_date DESC LIMIT 1"
    ), {"tid": tid, "ver": version}).mappings().first()
    freeze_date_val = date.fromisoformat(freeze_date) if freeze_date else None
    last_date = latest["trade_date"] if latest else tracking["last_trade_date"]
    last_equity = float(latest["equity"]) if latest else tracking["last_equity"]
    conn.execute(text("""
        UPDATE strategy_nav_trackings SET
            freeze_date=COALESCE(freeze_date, :fdate), freeze_equity=COALESCE(freeze_equity, :feq),
            base_benchmark_close=COALESCE(base_benchmark_close, :bbc),
            last_trade_date=:ltd, last_equity=:leq, last_job_id=:jid, updated_at=now()
        WHERE id=:id
    """), {"fdate": freeze_date_val, "feq": freeze_equity, "bbc": base_bench,
           "ltd": last_date, "leq": last_equity, "jid": job["id"], "id": tid})
    conn.execute(text(
        "UPDATE jobs SET status='completed', finished_at=now(), lease_expires_at=NULL, "
        "progress=100, progress_message=:msg WHERE id=:id"
    ), {"msg": f"净值跟踪已更新 {len(raw_rows)} 天", "id": job["id"]})
    return {"ok": True, "status": "completed", "rows_upserted": len(raw_rows)}


def enforce_slot_limit(conn: Any, user_id: int, limit: int, is_admin: bool = False) -> int:
    """按当前有效槽位收敛active跟踪：保留最新开启的前limit条，多余自动暂停并留历史。

    返回本次自动暂停条数；admin（is_admin=True）不受槽位限制。
    """
    if is_admin:
        return 0
    cap = max(0, int(limit))
    rows = conn.execute(text(
        "SELECT id FROM strategy_nav_trackings WHERE user_id=:uid AND status='active' "
        "ORDER BY created_at DESC, id DESC FOR UPDATE"
    ), {"uid": int(user_id)}).scalars().all()
    excess = [int(x) for x in rows[cap:]]
    if not excess:
        return 0
    conn.execute(text(
        "UPDATE strategy_nav_trackings SET status='paused', pause_reason='tier_slot_limit', updated_at=now() "
        "WHERE id = ANY(CAST(:ids AS bigint[]))"
    ), {"ids": excess})
    # 尚未被 worker 认领的跟踪任务直接取消，避免对已暂停跟踪白算；运行中任务结果由回传侧忽略。
    conn.execute(text(
        "UPDATE jobs SET status='canceled', finished_at=now(), lease_expires_at=NULL, "
        "progress_message='会员槽位调整，跟踪自动暂停' WHERE kind='nav_tracking' AND status='queued' "
        "AND params->>'nav_tracking_id' = ANY(CAST(:tids AS text[]))"
    ), {"tids": [str(x) for x in excess]})
    return len(excess)
