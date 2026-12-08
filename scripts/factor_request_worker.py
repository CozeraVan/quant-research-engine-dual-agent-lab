#!/usr/bin/env python3
"""Advance durable missing-factor requests through the official indicator pipeline.

Only normalized built-in factor requests are eligible. Each request must pass the
existing sample chain before the existing full-backfill entry is invoked. No
arbitrary Python code is generated or executed by this worker.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from quant_research_engine.gui.factor_admin import get_job, start_factor_job, confirm_execute
from quant_research_engine.gui.factor_wizard import load_factor_tables_columns
from quant_research_engine.strategies.factor_request_queue import (
    DEFAULT_QUEUE_PATH,
    load_queue,
    recheck_fulfillment,
)

LOCK_PATH = Path("/tmp/qre-factor-request-worker.lock")
ACTIVE_STATUSES = {"sample_running", "backfill_running"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def save_queue_atomic(path: Path, entries: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(entries, key=lambda item: (
        item.get("status") != "pending", item.get("strategy_id", ""), item.get("alias", ""),
    ))
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(ordered, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def normalize_request(entry: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(entry)
    if normalized.get("indicator") == "stochastic" and normalized.get("params") == {}:
        normalized["indicator"] = "stoch"
        normalized["params"] = [[9, 3, 3]]
        return normalized
    if normalized.get("indicator") != "macd":
        return normalized
    raw = normalized.get("params")
    if not isinstance(raw, dict):
        return normalized
    normalized["params"] = [None] if not raw else [[raw["fast"], raw["slow"], raw["signal"]]]
    expected = str(normalized.get("expected_column") or "")
    prefix, separator, suffix = expected.partition("_12_26_9")
    aliases = {"macd_dif": "macd", "macd_dea": "macds", "macd_signal": "macds", "macd_hist": "macdh"}
    canonical = aliases.get(prefix, prefix)
    if separator:
        normalized["expected_column"] = f"{canonical}_12_26_9"
    return normalized


def process_once(
    entries: list[dict[str, Any]],
    *,
    get_job: Callable[[str], dict[str, Any] | None],
    start_job: Callable[..., dict[str, Any]],
    confirm_job: Callable[[str], dict[str, Any]],
    column_lookup: Callable[[str], set[str]],
) -> dict[str, Any]:
    """Advance at most one queue state, preserving one active request globally."""
    active = next((item for item in entries if item.get("status") in ACTIVE_STATUSES), None)
    if active is not None:
        job_id = str(active.get("job_id") or "")
        job = get_job(job_id)
        if job is None:
            active["status"] = "failed"
            active["error"] = "关联因子任务不存在"
            return {"action": "failed", "job_id": job_id}
        status = job.get("status")
        if active.get("expected_column") in column_lookup(active.get("expected_table", "")):
            counts = recheck_fulfillment(entries, column_lookup, checked_at=_now_iso())
            return {"action": "fulfilled", **counts}
        if status == "awaiting_execute_confirmation":
            confirm_job(job_id)
            active["status"] = "backfill_running"
            return {"action": "backfill_started", "job_id": job_id}
        if status == "completed":
            counts = recheck_fulfillment(entries, column_lookup, checked_at=_now_iso())
            return {"action": "fulfilled" if active.get("status") == "fulfilled" else "completed", **counts}
        if status == "failed":
            active["status"] = "failed"
            active["error"] = job.get("error") or "因子任务失败"
            return {"action": "failed", "job_id": job_id, "error": active["error"]}
        return {"action": "running", "job_id": job_id, "status": status}

    counts = recheck_fulfillment(entries, column_lookup, checked_at=_now_iso())
    candidates = [item for item in entries if item.get("status") == "pending"]
    pending = next(
        (
            item for item in candidates
            if (item.get("period") is not None or item.get("params") is not None)
            and not str(item.get("expected_column") or "").startswith("stoch_j_")
        ),
        None,
    )
    if pending is None:
        if candidates:
            return {"action": "manual_required", "reason": "多参数/默认参数须走现有factor-admin链"}
        if counts.get("newly_fulfilled"):
            return {"action": "fulfilled", **counts}
        return {"action": "idle"}
    normalized = normalize_request(pending)
    if normalized.get("period") is None and normalized.get("params") == {}:
        normalized["params"] = [None]
    if normalized.get("expected_column") != pending.get("expected_column"):
        pending["expected_column"] = normalized["expected_column"]
    pending["params"] = normalized.get("params")
    if pending.get("expected_column") in column_lookup(pending.get("expected_table", "")):
        counts = recheck_fulfillment(entries, column_lookup, checked_at=_now_iso())
        return {"action": "fulfilled", **counts}
    job = start_job(
        name=normalized["indicator"],
        column=normalized.get("source") or "close",
        periods=[int(normalized["period"])] if normalized.get("period") is not None else [],
        params=normalized.get("params"),
    )
    if normalized.get("expected_column") != pending.get("expected_column"):
        pending["expected_column"] = normalized["expected_column"]
    pending["params"] = normalized.get("params")
    pending["status"] = "sample_running"
    pending["job_id"] = str(job["job_id"])
    pending["started_at"] = _now_iso()
    return {"action": "sample_started", "job_id": pending["job_id"]}


def run_once(queue_path: Path = DEFAULT_QUEUE_PATH) -> dict[str, Any]:
    entries = load_queue(queue_path)
    tables = load_factor_tables_columns()
    result = process_once(
        entries,
        get_job=get_job,
        start_job=start_factor_job,
        confirm_job=confirm_execute,
        column_lookup=lambda table: set(tables.get(table.removeprefix("factors."), [])),
    )
    save_queue_atomic(queue_path, entries)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=DEFAULT_QUEUE_PATH)
    parser.add_argument("--once", action="store_true", help="只推进一个状态后退出")
    args = parser.parse_args(argv)
    if not args.once:
        parser.error("当前仅支持 --once，防止形成未审计的常驻循环")
    with LOCK_PATH.open("w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(json.dumps({"action": "locked"}, ensure_ascii=False))
            return 0
        result = run_once(args.queue)
        if result.get("action") in {"sample_started", "backfill_started"}:
            # factor_admin 使用 daemon 线程；oneshot 必须存活到本阶段结束，否则退出会杀死任务。
            while (job := get_job(str(result["job_id"]))) is not None and job.get("status") == "running":
                time.sleep(5)
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
