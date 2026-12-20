"""付费内测 Round 1 批次 C：冒烟与执行一致性。"""
from pathlib import Path

APP = Path("src/quant_research_engine/gui/saas/app.py").read_text(encoding="utf-8")
ENGINE = Path("src/quant_research_engine/gui/engine.py").read_text(encoding="utf-8")
NEW = Path("src/quant_research_engine/gui/saas/templates/new.html").read_text(encoding="utf-8")


def test_worker_reads_immutable_input_snapshot():
    assert "COALESCE(j.input_snapshot->>'yaml', s.yaml)" in APP
    assert "COALESCE(jobs.input_snapshot->>'yaml', strategies.yaml)" in APP


def test_smoke_cleanup_reuses_transaction_and_usage_only_full():
    assert "cleanup_terminal_smoke(engine, upload_root, job_id, connection=conn)" in APP
    assert 'job["kind"] == \'full\'' in APP
    assert "status='approving'" in APP


def test_upload_failure_does_not_recompute_existing_results():
    assert 'error_class == "result_upload_error"' in APP
    assert "SELECT 1 FROM results WHERE job_id=:id" in APP


def test_engine_risk_fallback_and_single_symbol_propagation():
    assert "stop_loss_pct = _positive_pct_or_none(stop_loss_pct) or spec.stop_loss_pct" in ENGINE
    assert "take_profit_pct = _positive_pct_or_none(take_profit_pct) or spec.take_profit_pct" in ENGINE
    assert "trailing_stop_pct = _positive_pct_or_none(trailing_stop_pct) or spec.trailing_stop_pct" in ENGINE
    single = ENGINE[ENGINE.index('if mode == "single":'):ENGINE.index('elif mode == "batch":')]
    for key in ("stop_loss_pct", "take_profit_pct", "trailing_stop_pct"):
        assert f"{key}={key}" in single


def test_nl_compile_binds_execution_form_and_zero_stop_is_disabled():
    assert "function syncCompiledExecution" in NEW
    assert "compiled.holding" in NEW
    assert "compiled.execution" in NEW
    assert "compiled.risk" in NEW
    assert "if (sl != null && sl > 0) params.stop_loss_pct = sl;" in NEW


def test_light_slot_and_safe_delete_contract():
    serial = Path("deploy/saas/qre-saas-worker.serial.conf").read_text(encoding="utf-8")
    assert "--light-slots 1" in serial
    delete = APP[APP.index("def api_result_delete"):APP.index("def api_result_summary")]
    assert "('queued','leased','running','uploading')" in delete
    assert "showcase" in delete
    assert delete.index("DELETE FROM results") < delete.index("shutil.rmtree")
    cleanup = Path("src/quant_research_engine/gui/saas/cleanup.py").read_text(encoding="utf-8")
    assert "status NOT IN ('queued','leased','running','uploading')" in cleanup
    assert cleanup.index("DELETE FROM results") < cleanup.index("shutil.rmtree")


def test_smoke_copy_does_not_claim_per_symbol_trade_details():
    job = Path("src/quant_research_engine/gui/saas/templates/job.html").read_text(encoding="utf-8")
    assert "收益曲线、交易统计、回测参数和策略原文" in job
    assert "确认买卖点符合预期" not in job
