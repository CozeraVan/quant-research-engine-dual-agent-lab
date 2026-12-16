"""全量前的用户冒烟审核单；只保存输入与状态，不复制结果或改变交易语义。"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy import text


def ensure_smoke_review_table(engine) -> None:
    with engine.begin() as conn:
        exists = conn.execute(text("SELECT to_regclass('public.smoke_reviews')")).scalar_one()
        if exists is not None:
            return
        conn.execute(text("""
            CREATE TABLE smoke_reviews (
                job_id BIGINT PRIMARY KEY REFERENCES jobs(id) ON DELETE CASCADE,
                user_id BIGINT NOT NULL REFERENCES users(id),
                status TEXT NOT NULL DEFAULT 'pending',
                strategy_sha256 TEXT NOT NULL,
                full_params JSONB NOT NULL,
                full_job_id BIGINT REFERENCES jobs(id),
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                reviewed_at TIMESTAMPTZ
            )
        """))
        conn.execute(text("CREATE INDEX idx_smoke_reviews_user_status ON smoke_reviews(user_id,status)"))


def create_review(conn, *, job_id: int, user_id: int, yaml_text: str, full_params: dict[str, Any]) -> None:
    conn.execute(text("""
        INSERT INTO smoke_reviews (job_id,user_id,status,strategy_sha256,full_params)
        VALUES (:job,:uid,'pending',:sha,CAST(:params AS jsonb)) ON CONFLICT (job_id) DO NOTHING
    """), {"job": job_id, "uid": user_id,
           "sha": hashlib.sha256(yaml_text.encode("utf-8")).hexdigest(),
           "params": json.dumps(full_params, ensure_ascii=False)})


def get_review(conn, *, job_id: int, user_id: int, for_update: bool = False):
    suffix = " FOR UPDATE" if for_update else ""
    return conn.execute(text(
        "SELECT r.* FROM smoke_reviews r JOIN jobs j ON j.id=r.job_id "
        "WHERE r.job_id=:job AND r.user_id=:uid AND j.user_id=:uid" + suffix
    ), {"job": job_id, "uid": user_id}).mappings().first()


def mark_review(conn, *, job_id: int, status: str, full_job_id: int | None = None) -> None:
    if status not in {"approved", "rejected"}:
        raise ValueError("非法审核状态")
    conn.execute(text(
        "UPDATE smoke_reviews SET status=:status,reviewed_at=now(),"
        "full_job_id=COALESCE(:full,full_job_id) WHERE job_id=:job AND status='pending'"
    ), {"job": job_id, "status": status, "full": full_job_id})


def cleanup_terminal_smoke(engine, upload_root, job_id: int, *, connection=None) -> bool:
    """仅 completed 且仍 pending 的审核冒烟保留；其余维持原终态清理。"""
    from contextlib import nullcontext
    from quant_research_engine.smoke_cleanup import cleanup_smoke_upload
    with nullcontext(connection) if connection is not None else engine.connect() as conn:
        retained = conn.execute(text(
            "SELECT EXISTS (SELECT 1 FROM smoke_reviews r JOIN jobs j ON j.id=r.job_id "
            "WHERE r.job_id=:job AND r.status='pending' AND j.status='completed')"
        ), {"job": job_id}).scalar_one()
    if retained:
        return False
    return cleanup_smoke_upload(upload_root, job_id, kind="smoke")
