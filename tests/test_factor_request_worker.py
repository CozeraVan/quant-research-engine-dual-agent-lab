from __future__ import annotations

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "factor_request_worker.py"
SPEC = importlib.util.spec_from_file_location("factor_request_worker", SCRIPT)
assert SPEC and SPEC.loader
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


def entry(**overrides):
    base = {
        "strategy_id": "demo", "alias": "ema_250", "indicator": "ema",
        "source": "close", "period": 250, "expected_table": "factors.stock_daily_overlap_close",
        "expected_column": "ema_250", "status": "pending", "first_seen": "2026-01-01",
    }
    base.update(overrides)
    return base


def test_pending_starts_official_sample_chain():
    entries = [entry()]
    calls = []
    result = worker.process_once(
        entries,
        get_job=lambda _: None,
        start_job=lambda **kwargs: calls.append(kwargs) or {"job_id": "job-1"},
        confirm_job=lambda _: None,
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "sample_started"
    assert entries[0]["status"] == "sample_running"
    assert entries[0]["job_id"] == "job-1"
    assert calls[0]["name"] == "ema" and calls[0]["column"] == "close"
    assert calls[0]["periods"] == [250]


def test_sample_confirmation_starts_full_backfill():
    entries = [entry(status="sample_running", job_id="job-1")]
    result = worker.process_once(
        entries,
        get_job=lambda _: {"status": "awaiting_execute_confirmation"},
        start_job=lambda **kwargs: (_ for _ in ()).throw(AssertionError("no new job")),
        confirm_job=lambda job_id: {"job_id": job_id, "status": "running"},
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "backfill_started"
    assert entries[0]["status"] == "backfill_running"


def test_completed_backfill_marks_request_fulfilled():
    entries = [entry(status="backfill_running", job_id="job-1")]
    result = worker.process_once(
        entries,
        get_job=lambda _: {"status": "completed"},
        start_job=lambda **kwargs: None,
        confirm_job=lambda _: None,
        column_lookup=lambda _: {"ema_250"},
    )
    assert result["action"] == "fulfilled"
    assert entries[0]["status"] == "fulfilled"
    assert entries[0]["fulfilled_at"]


def test_failed_job_marks_request_failed():
    entries = [entry(status="sample_running", job_id="job-1")]
    result = worker.process_once(
        entries,
        get_job=lambda _: {"status": "failed", "error": "bad factor"},
        start_job=lambda **kwargs: None,
        confirm_job=lambda _: None,
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "failed"
    assert entries[0]["status"] == "failed"
    assert entries[0]["error"] == "bad factor"


def test_only_one_request_is_active_at_a_time():
    entries = [entry(status="sample_running", job_id="job-1"), entry(alias="ema_200")]
    result = worker.process_once(
        entries,
        get_job=lambda _: {"status": "running"},
        start_job=lambda **kwargs: (_ for _ in ()).throw(AssertionError("no new job")),
        confirm_job=lambda _: None,
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "running"
    assert entries[1]["status"] == "pending"


def test_multi_parameter_request_requires_existing_admin_flow():
    entries = [entry(period=None)]
    result = worker.process_once(
        entries,
        get_job=lambda _: None,
        start_job=lambda **kwargs: (_ for _ in ()).throw(AssertionError("must not start")),
        confirm_job=lambda _: None,
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "manual_required"
    assert entries[0]["status"] == "pending"


def test_manual_only_entry_does_not_block_next_eligible_request():
    entries = [entry(period=None), entry(alias="ema_200", period=200)]
    result = worker.process_once(
        entries,
        get_job=lambda _: None,
        start_job=lambda **kwargs: {"job_id": "job-2"},
        confirm_job=lambda _: None,
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "sample_started"
    assert entries[0]["status"] == "pending"
    assert entries[1]["status"] == "sample_running"


def test_macd_params_are_normalized_and_alias_rechecked():
    entries = [entry(
        indicator="macd", period=None,
        params={"fast": 12, "slow": 26, "signal": 9},
        expected_column="macd_signal_12_26_9",
    )]
    calls = []
    result = worker.process_once(
        entries,
        get_job=lambda _: None,
        start_job=lambda **kwargs: calls.append(kwargs) or {"job_id": "job-macd"},
        confirm_job=lambda _: None,
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "sample_started"
    assert calls[0]["params"] == [[12, 26, 9]]
    assert entries[0]["expected_column"] == "macds_12_26_9"


def test_cli_waits_for_started_sample(monkeypatch):
    calls = []
    monkeypatch.setattr(worker, "run_once", lambda _: {"action": "sample_started", "job_id": "job-live"})
    monkeypatch.setattr(worker, "get_job", lambda job_id: calls.append(job_id) or {"status": "awaiting_execute_confirmation"})
    assert worker.main(["--once"]) == 0
    assert calls == ["job-live"]


def test_derived_stoch_j_existing_column_is_fulfilled():
    entries = [entry(indicator="stochastic", period=None, params={}, expected_column="stoch_j_9_3_3")]
    result = worker.process_once(
        entries,
        get_job=lambda _: None,
        start_job=lambda **kwargs: (_ for _ in ()).throw(AssertionError("must not start")),
        confirm_job=lambda _: None,
        column_lookup=lambda _: {"stoch_j_9_3_3"},
    )
    assert entries[0]["status"] == "fulfilled"


def test_derived_stoch_j_requires_manual():
    entries = [entry(indicator="stochastic", period=None, params={}, expected_column="stoch_j_9_3_3")]
    result = worker.process_once(
        entries,
        get_job=lambda _: None,
        start_job=lambda **kwargs: (_ for _ in ()).throw(AssertionError("must not start")),
        confirm_job=lambda _: None,
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "manual_required"
    assert entries[0]["status"] == "pending"


def test_default_params_start_official_sample_chain():
    entries = [entry(indicator="stochastic", period=None, params={}, expected_column="stochk_9_3_3")]
    calls = []
    result = worker.process_once(
        entries,
        get_job=lambda _: None,
        start_job=lambda **kwargs: calls.append(kwargs) or {"job_id": "job-default"},
        confirm_job=lambda _: None,
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "sample_started"
    assert calls[0]["name"] == "stoch"
    assert calls[0]["params"] == [[9, 3, 3]]
    assert calls[0]["periods"] == []


def test_default_macd_params_normalize_aliases():
    entries = [entry(indicator="macd", period=None, params={}, expected_column="macd_dea_12_26_9")]
    calls = []
    result = worker.process_once(
        entries,
        get_job=lambda _: None,
        start_job=lambda **kwargs: calls.append(kwargs) or {"job_id": "job-macd-default"},
        confirm_job=lambda _: None,
        column_lookup=lambda _: set(),
    )
    assert result["action"] == "sample_started"
    assert calls[0]["params"] == [None]
    assert entries[0]["expected_column"] == "macds_12_26_9"


def test_existing_column_is_fulfilled_without_backfill():
    entries = [entry()]
    result = worker.process_once(
        entries,
        get_job=lambda _: None,
        start_job=lambda **kwargs: (_ for _ in ()).throw(AssertionError("must not backfill")),
        confirm_job=lambda _: None,
        column_lookup=lambda _: {"ema_250"},
    )
    assert result["action"] == "fulfilled"
    assert entries[0]["status"] == "fulfilled"


def test_awaiting_confirmation_with_existing_column_does_not_backfill():
    entries = [entry(status="sample_running", job_id="job-1")]
    result = worker.process_once(
        entries,
        get_job=lambda _: {"status": "awaiting_execute_confirmation"},
        start_job=lambda **kwargs: None,
        confirm_job=lambda _: (_ for _ in ()).throw(AssertionError("must not confirm")),
        column_lookup=lambda _: {"ema_250"},
    )
    assert result["action"] == "fulfilled"
    assert entries[0]["status"] == "fulfilled"
