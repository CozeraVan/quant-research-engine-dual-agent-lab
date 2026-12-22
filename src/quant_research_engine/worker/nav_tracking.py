"""净值跟踪轻任务执行器：增量滚动冻结状态，候选文件在云端确认后才原子替换。"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import date
from pathlib import Path
from typing import Any

DEFAULT_STATE_DIR = Path("/home/van/qre-outputs/nav_tracking_states")


def _load_roller():
    root = Path(__file__).resolve().parents[3]
    script = root / "scripts" / "showcase_roller.py"
    spec = importlib.util.spec_from_file_location("qre_showcase_roller_for_nav", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载滚动内核: {script}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclass 延迟注解解析要求模块先注册到 sys.modules
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(spec.name, None)
        raise
    return module


def _state_dir() -> Path:
    return Path(os.environ.get("QRE_NAV_STATE_DIR") or str(DEFAULT_STATE_DIR))


def _make_store():
    from quant_research_engine.data.postgres import PostgresDataStore
    from quant_research_engine.data.settings import DatabaseSettings
    db_url = os.environ.get("QRE_MARKET_DB_URL")
    if not db_url:
        raise RuntimeError("缺少 QRE_MARKET_DB_URL")
    return PostgresDataStore(DatabaseSettings(market_db_url=db_url))


def _benchmark_close(store: Any, trade_day: Any) -> float | None:
    """取上证指数收盘价作为超额参考；查询失败返回 None（不伪造基准）。"""
    if trade_day is None:
        return None
    try:
        from sqlalchemy import text
        day = str(trade_day)[:10]
        with store.market_engine.connect() as conn:
            val = conn.execute(text(
                "SELECT close FROM reference.index_daily WHERE ts_code='000001.SH' "
                "AND trade_date<=:d ORDER BY trade_date DESC LIMIT 1"
            ), {"d": day}).scalar()
        return float(val) if val is not None else None
    except Exception:
        return None


def _atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def _iso_day(value: Any) -> str:
    return str(getattr(value, "isoformat", lambda: value)())[:10]


def execute_nav_tracking_job(job: dict[str, Any]) -> dict[str, Any]:
    params = job.get("params") or {}
    tid = int(params.get("nav_tracking_id") or 0)
    version = int(params.get("binding_version") or 0)
    if tid <= 0 or version <= 0:
        raise RuntimeError("nav_tracking 任务缺少有效 tracking_id/binding_version")
    sr = _load_roller()
    store = _make_store()
    state_dir = _state_dir()
    official = state_dir / f"tracking_{tid}_v{version}.json"
    candidate = state_dir / f"tracking_{tid}_v{version}.candidate-{job.get('id') or params.get('base_job_id')}.json"

    base_freeze_date: str | None = None
    base_freeze_equity: float | None = None
    base_bench: float | None = None
    state = None
    if official.is_file():
        try:
            wrapper = json.loads(official.read_text(encoding="utf-8"))
            if (int(wrapper.get("tracking_id")) == tid
                    and int(wrapper.get("binding_version")) == version
                    and isinstance(wrapper.get("state"), dict)):
                state = sr.freeze_state_from_dict(wrapper["state"])
                base_freeze_date = str(wrapper.get("base_freeze_date") or "")[:10] or None
                base_freeze_equity = (float(wrapper["base_freeze_equity"])
                                      if wrapper.get("base_freeze_equity") is not None else None)
                base_bench = (float(wrapper["base_benchmark_close"])
                              if wrapper.get("base_benchmark_close") is not None else None)
        except (ValueError, KeyError, TypeError):
            state = None

    if state is None:
        base_job_id = int(params.get("base_job_id") or job.get("id") or 0)
        run_lookup = {
            "run_id": params.get("base_run_id"), "job_id": base_job_id,
            "yaml": (job.get("strategy") or {}).get("yaml") or "",
            "_artifacts_dir": job.get("_artifacts_dir"),
        }
        artifacts_dir = sr.resolve_run_dir(run_lookup, runs_root=sr.RUNS_ROOT)
        state = sr.reconstruct_states(artifacts_dir)
        raw_fd = state.get("freeze_date") if isinstance(state, dict) else state.freeze_date
        raw_eq = (state.get("portfolio_total_equity") if isinstance(state, dict)
                  else state.portfolio_total_equity)
        base_freeze_date = _iso_day(raw_fd)
        base_freeze_equity = float(raw_eq)

    assert base_freeze_date is not None and base_freeze_equity is not None
    if base_bench is None:
        base_bench = _benchmark_close(store, base_freeze_date)

    target_date = (date.fromisoformat(str(params["target_date"])[:10])
                   if params.get("target_date") else sr.latest_trade_date(store))
    roll_job_spec = {
        "job_id": params.get("base_job_id") or job.get("id"),
        "yaml": (job.get("strategy") or {}).get("yaml") or "",
        "params": params.get("base_params") or {},
    }
    rows, next_state, diag = sr.advance_freeze_state(roll_job_spec, store, state, target_date)
    clean_rows = []
    for row in rows:
        item = {k: row.get(k) for k in (
            "trade_date", "equity", "daily_return", "cash", "market_value",
            "n_positions", "n_entries", "n_exits")}
        item["events"] = list(row.get("events") or [])[:100]
        clean_rows.append(item)

    wrapper_out = {
        "tracking_id": tid, "binding_version": version,
        "base_freeze_date": base_freeze_date, "base_freeze_equity": base_freeze_equity,
        "base_benchmark_close": base_bench,
        "state": sr.freeze_state_to_dict(next_state),
    }
    _atomic_write_json(candidate, wrapper_out)
    nav_payload = {
        "tracking_id": tid, "binding_version": version,
        "freeze_date": base_freeze_date, "freeze_equity": base_freeze_equity,
        "benchmark_base_close": base_bench, "rows": clean_rows,
    }
    return {
        "summary": {"rows": len(clean_rows), "rows_to_push": int(diag.get("rows_to_push", len(clean_rows))),
                    "target_date": target_date.isoformat(), "kind": "nav_tracking"},
        "chart_data": {}, "data_until": None, "files": [],
        "nav_tracking": nav_payload,
        "_nav_state_candidate": str(candidate), "_nav_state_target": str(official),
    }


def promote_state_candidate(payload: dict[str, Any], *, state_dir: Path | None = None) -> bool:
    """仅在目标路径位于受控状态目录且命名合法时原子替换正式状态。"""
    cand_raw = payload.get("_nav_state_candidate")
    target_raw = payload.get("_nav_state_target")
    if not cand_raw or not target_raw:
        return False
    root = (state_dir or _state_dir()).resolve()
    cand = Path(cand_raw).resolve()
    target = Path(target_raw).resolve()
    if cand.parent != root or target.parent != root:
        raise RuntimeError("净值跟踪状态文件路径越界，拒绝替换")
    if not target.name.startswith("tracking_") or not target.name.endswith(".json"):
        raise RuntimeError("净值跟踪正式状态文件名非法")
    if ".candidate-" not in cand.name or not cand.is_file():
        raise RuntimeError("净值跟踪候选状态文件不存在或命名非法")
    os.replace(cand, target)
    return True
