"""RC 资源当量公式与 M0 只读遥测落库（服务端重算，绝不信任客户端 RC 数值）。"""

from __future__ import annotations

import math
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Engine

PRICING_VERSION = "rc-v1"
S_REF = 8205.775
RC_MIN = 5000
_TABLE_READY: set[int] = set()


def compute_rc(exec_seconds: float, peak_mem_gb: float, io_read_gb: float,
               trades: float, discount: float = 1.0) -> dict[str, Any]:
    t = max(0.0, float(exec_seconds or 0.0))
    m = max(0.0, float(peak_mem_gb or 0.0))
    io = max(0.0, float(io_read_gb or 0.0))
    tr = max(0.0, float(trades or 0.0))
    s_time = t * max(1.0, m / 6.0)
    s_io = 5.0 * io
    s_tr = 0.001 * tr
    s = s_time + s_io + s_tr
    raw_rc = 1_000_000.0 * s / S_REF
    rc_base = max(RC_MIN, int(math.floor((raw_rc + 50.0) / 100.0)) * 100)
    if discount and float(discount) != 1.0:
        rc = max(RC_MIN, int(math.floor((rc_base * float(discount) + 50.0) / 100.0)) * 100)
    else:
        rc = rc_base
    return {
        "rc": int(rc), "rc_base": int(rc_base), "s": round(s, 6),
        "s_ref": S_REF, "pricing_version": PRICING_VERSION,
        "parts": {"time_mem": round(1_000_000.0 * s_time / S_REF, 1),
                  "io": round(1_000_000.0 * s_io / S_REF, 1),
                  "trades": round(1_000_000.0 * s_tr / S_REF, 1)},
    }


def ensure_resource_table(engine: Engine) -> None:
    key = id(engine)
    if key in _TABLE_READY:
        return
    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS job_resource_metrics (
                job_id BIGINT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
                user_id BIGINT,
                state TEXT NOT NULL DEFAULT 'live_estimated',
                seq BIGINT NOT NULL DEFAULT 0,
                attempt INT,
                rc_value BIGINT NOT NULL DEFAULT 0,
                raw_json JSONB NOT NULL DEFAULT '{}'::jsonb,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
        """))
        conn.execute(text("""
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='aguhuice') THEN
                    GRANT SELECT, INSERT, UPDATE, DELETE ON job_resource_metrics TO aguhuice;
                END IF;
            END $$
        """))
    _TABLE_READY.add(key)


def _clean_num(value: Any) -> float | None:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v >= 0 else None


def record_resource_snapshot(
    conn: Any,
    *,
    job_id: int,
    user_id: int | None,
    usage: Any,
    state: str,
    trades_override: int | None = None,
) -> bool:
    """在服务端按 rc-v1 重算 RC 并幂等/单调落库；非法数值忽略并返回 False。"""
    if not isinstance(usage, dict):
        return False
    exec_s = _clean_num(usage.get("exec_seconds"))
    rss_peak_mb = _clean_num(usage.get("rss_peak_mb") or usage.get("rss_mb"))
    io_gb = _clean_num(usage.get("io_read_gb"))
    if exec_s is None or rss_peak_mb is None or io_gb is None:
        return False
    seq = int(usage.get("seq") or 0)
    if seq < 0:
        return False
    raw_tr = trades_override if trades_override is not None else (
        usage.get("trades") if usage.get("trades") is not None else usage.get("trade_estimated"))
    trades = _clean_num(raw_tr) or 0.0
    peak_gb = rss_peak_mb / 1024.0
    rc_info = compute_rc(exec_s, peak_gb, io_gb, trades, discount=1.0)
    stored_raw = {
        "exec_seconds": round(exec_s, 3), "rss_current_mb": _clean_num(usage.get("rss_current_mb")) or 0.0,
        "rss_peak_mb": round(rss_peak_mb, 3), "io_read_gb": round(io_gb, 4),
        "rchar_gb": _clean_num(usage.get("rchar_gb")) or 0.0,
        "trades": int(trades), "seq": seq,
        "sampled_at": str(usage.get("sampled_at") or "")[:40],
    }
    if state == "live_estimated":
        stored_raw["trade_estimated"] = int(trades)
    attempt_raw = usage.get("attempt")
    attempt = int(attempt_raw) if str(attempt_raw or "").lstrip("-").isdigit() else None
    res = conn.execute(text("""
        INSERT INTO job_resource_metrics (job_id, user_id, state, seq, attempt, rc_value, raw_json)
        VALUES (:jid, :uid, :st, :seq, :attempt, :rc, CAST(:raw AS jsonb))
        ON CONFLICT (job_id) DO UPDATE SET
            user_id=EXCLUDED.user_id, state=EXCLUDED.state, seq=EXCLUDED.seq,
            attempt=EXCLUDED.attempt, rc_value=EXCLUDED.rc_value,
            raw_json=EXCLUDED.raw_json, updated_at=now()
        WHERE :st = 'final'
           OR (job_resource_metrics.state <> 'final' AND :seq >= job_resource_metrics.seq)
    """), {
        "jid": int(job_id), "uid": user_id, "st": state, "seq": seq, "attempt": attempt,
        "rc": int(rc_info["rc"]), "raw": __import__("json").dumps(stored_raw, ensure_ascii=False),
    })
    return bool(res.rowcount)


def load_resource_for_api(conn: Any, job_id: int) -> dict[str, Any] | None:
    row = conn.execute(text(
        "SELECT state, seq, rc_value, raw_json, updated_at FROM job_resource_metrics WHERE job_id=:jid"
    ), {"jid": int(job_id)}).mappings().first()
    if row is None:
        return None
    return {
        "state": row["state"], "seq": int(row["seq"] or 0),
        "rc_value": int(row["rc_value"] or 0), "raw": row["raw_json"] or {},
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        "pricing_version": PRICING_VERSION, "billing": "simulation_not_charged",
    }
