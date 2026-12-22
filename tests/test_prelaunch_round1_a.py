"""付费内测 Round 1 批次 A：安全边界回归。"""
from __future__ import annotations

import inspect
from pathlib import Path

import pytest
from flask import Flask
from sqlalchemy import text
from test_gui_saas_console import saas_db  # noqa: F401 真实临时 PG fixture

from quant_research_engine.gui.saas import membership, oidc_client
from quant_research_engine.gui.saas.app import (
    RESERVED_JOB_PARAM_KEYS,
    _client_ip,
    _consume_sms_code,
    sanitize_job_params,
)


def test_reserved_job_params_are_removed_before_server_defaults():
    params = {
        "db_url": "postgresql://attacker.invalid/db",
        "codes_auto_fill": 5000,
        "_factor_limits": {"max_fields": 999},
        "saved_pool_id": 7,
        "definition_hash": "forged",
        "parent_job_id": 1,
        "run_id": "forged",
        "codes": ["000001.SZ"],
    }
    assert sanitize_job_params(params) == {"codes": ["000001.SZ"]}
    assert RESERVED_JOB_PARAM_KEYS >= {
        "db_url", "codes_auto_fill", "_factor_limits", "saved_pool_id",
        "definition_hash", "parent_job_id", "run_id",
    }


@pytest.mark.parametrize("params", [
    {}, {"codes": []}, {"codes": ""}, {"random_n": None}, {"universe": {}},
    {"universe": {"key": ""}},
])
def test_missing_scope_is_all_market(params):
    assert membership.quota_pool(params) == "large"
    error = membership.validate_scope_policy(
        params, {"max_codes": 10, "max_days": 3653}, logged_in=True,
    )
    assert error == "当前账号未开放板块或全市场范围"


def test_single_full_cannot_bypass_hard_scope_validation():
    assert membership.validate_scope_params({"random_n": 2001}) is not None
    assert membership.validate_scope_params({"random_n": "bad"}) is not None
    assert membership.validate_scope_params({"start": "2026-02-02", "end": "2026-01-01"}) is not None
    assert membership.validate_scope_params({"random_n": 2000, "start": "2026-01-01", "end": "2026-02-02"}) is None


def test_secret_key_is_stable_and_production_requires_configuration(monkeypatch):
    from quant_research_engine.gui.saas import create_saas_app

    monkeypatch.setenv("SAAS_SECRET_KEY", "test-only-stable-secret")
    first = create_saas_app()
    second = create_saas_app()
    assert first.secret_key == second.secret_key == "test-only-stable-secret"
    monkeypatch.delenv("SAAS_SECRET_KEY")
    monkeypatch.setenv("SAAS_REQUIRE_SECRET_KEY", "1")
    with pytest.raises(RuntimeError, match="SAAS_SECRET_KEY"):
        create_saas_app()


def test_production_secret_mode_requires_auth_salt(monkeypatch):
    from quant_research_engine.gui.saas import create_saas_app

    monkeypatch.setenv("SAAS_SECRET_KEY", "test-only-stable-secret")
    monkeypatch.setenv("SAAS_REQUIRE_SECRET_KEY", "1")
    monkeypatch.delenv("SAAS_AUTH_SALT", raising=False)
    with pytest.raises(RuntimeError, match="SAAS_AUTH_SALT"):
        create_saas_app()


def test_oidc_state_is_shared_and_one_time_across_app_workers():
    class FakeConn:
        def __init__(self):
            self.rows = {}
        def execute(self, clause, params):
            sql = str(clause)
            if "DELETE FROM oidc_states" in sql and "RETURNING provider" in sql:
                row = self.rows.pop(params["state"], None)
                class Result:
                    def mappings(self):
                        return self
                    def first(self):
                        return row
                return Result()
            if "INSERT INTO oidc_states" in sql:
                self.rows[params["state"]] = {"provider": params["provider"]}
            return None
        def begin(self):
            return self
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return None
    class FakeEngine:
        def __init__(self):
            self.conn = FakeConn()
        def begin(self):
            return self.conn

    engine = FakeEngine()
    one = Flask("one")
    two = Flask("two")
    one.extensions["saas_engine"] = engine
    two.extensions["saas_engine"] = engine
    state = oidc_client.new_state(one, "casdoor")
    assert oidc_client.pop_state(two, "casdoor", state)
    assert not oidc_client.pop_state(one, "casdoor", state)


def test_proxy_ip_uses_real_ip_not_spoofable_forwarded_for():
    app = Flask(__name__)
    with app.test_request_context("/", headers={
        "X-Forwarded-For": "203.0.113.9", "X-Real-IP": "198.51.100.7",
    }):
        assert _client_ip() == "198.51.100.7"


def test_sms_wrong_code_locks_and_consume_is_conditional():
    class Result:
        def __init__(self, row=None, rowcount=0):
            self.row, self.rowcount = row, rowcount
        def mappings(self):
            return self
        def first(self):
            return self.row
    class Conn:
        def __init__(self):
            self.calls = []
            self.failures = 0
        def execute(self, clause, params):
            sql = str(clause)
            self.calls.append((sql, params))
            if sql.startswith("SELECT id, code_hash"):
                return Result({"id": 1, "code_hash": "expected", "failed_attempts": self.failures})
            if "failed_attempts = failed_attempts + 1" in sql:
                self.failures += 1
            return Result(rowcount=1)
    conn = Conn()
    for _ in range(5):
        assert not _consume_sms_code(conn, "13800000000", "bad", "salt")
    assert conn.failures == 5
    assert any("used_at IS NULL" in sql and "failed_attempts" in sql for sql, _ in conn.calls)


def test_agent_api_is_not_registered_by_default(monkeypatch):
    from quant_research_engine.gui.saas import create_saas_app

    monkeypatch.delenv("QRE_AGENT_API_ENABLED", raising=False)
    app = create_saas_app()
    assert not any(rule.rule.startswith("/api/agent/") for rule in app.url_map.iter_rules())


def test_upload_and_worker_security_contract():
    source = Path("src/quant_research_engine/gui/saas/app.py").read_text(encoding="utf-8")
    assert "X-Upload-Token" in source
    assert "hmac.compare_digest" in source
    assert "cancel_requested" in source
    assert "leased_by" in source and "lease_expires_at" in source
    assert "dest.resolve()" in source
    runner = Path("src/quant_research_engine/worker/runner.py").read_text(encoding="utf-8")
    assert "db_url=params.get(\"db_url\")" not in runner


def test_no_hardcoded_database_password_in_showcase_test():
    source = Path("tests/test_showcase_roller.py").read_text(encoding="utf-8")
    assert "211589" not in source
    assert "QRE_SHOWCASE_ROLLER_DB_URL" in source


def test_sms_rate_limit_resets_after_real_pg_window_rollover(saas_db):  # noqa: F811
    import uuid
    import sqlalchemy as sa
    from quant_research_engine.gui.saas.app import _sms_rate_limit

    target = "138" + uuid.uuid4().hex[:8]
    ip = "198.51.100." + str(uuid.uuid4().int % 250 + 1)
    engine = sa.create_engine(f"postgresql+psycopg:///{saas_db}")
    try:
        with engine.begin() as conn:
            assert _sms_rate_limit(conn, target, ip)
            assert not _sms_rate_limit(conn, target, ip)
            conn.execute(text(
                "UPDATE sms_rate_limits SET window_start=CASE "
                "WHEN key LIKE 'target:%' THEN window_start-interval '2 minutes' "
                "ELSE window_start-interval '2 hours' END "
                "WHERE key IN (:target,:ip)"
            ), {"target": f"target:{target}", "ip": f"ip:{ip}"})
            assert _sms_rate_limit(conn, target, ip)
            rows = conn.execute(text(
                "SELECT key,hits FROM sms_rate_limits WHERE key IN (:target,:ip)"
            ), {"target": f"target:{target}", "ip": f"ip:{ip}"}).all()
            assert {row.key: row.hits for row in rows} == {
                f"target:{target}": 1, f"ip:{ip}": 1,
            }
    finally:
        engine.dispose()
