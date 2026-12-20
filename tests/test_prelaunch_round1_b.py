"""付费内测 Round 1 批次 B：人工履约与支付边界。"""
from __future__ import annotations

import inspect
import json

import pytest
from sqlalchemy import text

from test_gui_saas_console import (  # noqa: F401 复用真实临时 PG fixture
    _admin_headers, _clean, _make_user, app, client, saas_db,
)
from quant_research_engine.gui.saas import payments
from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig


def test_manual_single_full_confirm_is_atomic_and_idempotent(client, app):  # noqa: F811
    headers, admin = _admin_headers(app)
    uid = _make_user(app, "13800061001")
    body = {"user_id": uid, "sku": "single_full", "paid_amount_cents": 990,
            "external_ref": "manual-test-001", "note": "隔离库测试"}
    created = client.post("/api/saas/console/payments/manual", json=body, headers=headers)
    assert created.status_code == 201, created.get_json()
    order = created.get_json()["order"]
    assert order["channel"] == "manual" and order["status"] == "fulfilled"
    assert order["confirmed_by"] == admin and order["paid_amount_cents"] == 990
    again = client.post("/api/saas/console/payments/manual", json=body, headers=headers)
    assert again.status_code == 200 and again.get_json()["deduped"]
    with app.extensions["saas_engine"].connect() as conn:
        balance = payments.single_run_balance(conn, uid)
        assert balance["remaining"] == 1
        events = conn.execute(text("SELECT count(*) FROM payment_events WHERE order_id=:id"),
                              {"id": order["id"]}).scalar_one()
        assert events >= 2


def test_manual_confirm_requires_exact_amount_and_admin(client, app):  # noqa: F811
    headers, _ = _admin_headers(app)
    uid = _make_user(app, "13800061002")
    bad = client.post("/api/saas/console/payments/manual", json={
        "user_id": uid, "sku": "starter", "paid_amount_cents": 1,
        "external_ref": "manual-test-002"}, headers=headers)
    assert bad.status_code == 400
    user_headers = {"X-User-Id": str(uid)}
    denied = client.post("/api/saas/console/payments/manual", json={
        "user_id": uid, "sku": "single_full", "paid_amount_cents": 990,
        "external_ref": "manual-test-003"}, headers=user_headers)
    assert denied.status_code == 403


def test_manual_membership_refund_restores_previous_entitlement(client, app):  # noqa: F811
    headers, _ = _admin_headers(app)
    uid = _make_user(app, "13800061003")
    first = client.post("/api/saas/console/payments/manual", json={
        "user_id": uid, "sku": "starter", "paid_amount_cents": 2990,
        "external_ref": "manual-test-004"}, headers=headers).get_json()["order"]
    second = client.post("/api/saas/console/payments/manual", json={
        "user_id": uid, "sku": "starter", "paid_amount_cents": 2990,
        "external_ref": "manual-test-005"}, headers=headers).get_json()["order"]
    with app.extensions["saas_engine"].connect() as conn:
        before = conn.execute(text("SELECT member_since FROM users WHERE id=:uid"), {"uid": uid}).scalar_one()
    refunded = client.post(f"/api/saas/console/payments/orders/{first['id']}/refund",
                           json={"note": "人工退款"}, headers=headers)
    assert refunded.status_code == 200, refunded.get_json()
    with app.extensions["saas_engine"].connect() as conn:
        user = conn.execute(text("SELECT tier,member_since,member_expire_at FROM users WHERE id=:uid"),
                            {"uid": uid}).mappings().one()
        assert user["tier"] == "starter" and user["member_since"] == before
        active = conn.execute(text("SELECT count(*) FROM membership_entitlements "
                                   "WHERE order_id=:id AND status='active'"), {"id": second["id"]}).scalar_one()
        assert active == 1


def test_consumed_single_full_cannot_be_manually_refunded(client, app):  # noqa: F811
    headers, _ = _admin_headers(app)
    uid = _make_user(app, "13800061004")
    order = client.post("/api/saas/console/payments/manual", json={
        "user_id": uid, "sku": "single_full", "paid_amount_cents": 990,
        "external_ref": "manual-test-006"}, headers=headers).get_json()["order"]
    with app.extensions["saas_engine"].begin() as conn:
        conn.execute(text("UPDATE membership_entitlements SET status='consumed' WHERE order_id=:id"),
                     {"id": order["id"]})
    denied = client.post(f"/api/saas/console/payments/orders/{order['id']}/refund",
                         json={}, headers=headers)
    assert denied.status_code == 409


def test_wechat_chinese_description_is_utf8_bytes(monkeypatch):
    captured = {}
    class Response:
        status_code = 200
        def json(self):
            return {"code_url": "weixin://test"}
    class Session:
        def request(self, method, url, **kwargs):
            captured.update(kwargs)
            return Response()
    config = NativeConfig("m", "a", "s", "unused", "unused", "https://example.invalid/notify")
    client = NativeClient(config, session=Session())
    monkeypatch.setattr(client, "_authorization", lambda *args: "test")
    client.create_order(order_id="o1", description="单次全期全量回测", price_cents=990)
    assert isinstance(captured["data"], bytes)
    assert json.loads(captured["data"].decode("utf-8"))["description"] == "单次全期全量回测"


def test_missing_native_does_not_silently_create_simulator_order(client, app):  # noqa: F811
    uid = _make_user(app, "13800061005")
    app.config["SAAS_PAYMENT_SIMULATOR"] = False
    response = client.post("/api/saas/membership/orders", json={"sku": "single_full"},
                           headers={"X-User-Id": str(uid)})
    assert response.status_code == 503
    assert response.get_json()["code"] == "payment_channel_unavailable"


def test_payment_table_check_is_cached_and_nonowner_safe():
    source = inspect.getsource(payments.ensure_payment_tables)
    assert "_PAYMENT_TABLES_READY" in source
    assert "information_schema.tables" in source


def test_payment_table_check_runs_as_real_nonowner(saas_db):  # noqa: F811
    import subprocess
    import uuid
    import sqlalchemy as sa

    role = "qre_readonly_" + uuid.uuid4().hex[:10]
    created = subprocess.run(["sudo", "-n", "-u", "postgres", "psql", "postgres",
                              "-c", f"CREATE ROLE {role} NOLOGIN"], capture_output=True)
    if created.returncode:
        pytest.skip("无法创建隔离 PG 角色")
    admin = sa.create_engine(f"postgresql+psycopg:///{saas_db}")
    with admin.begin() as conn:
        current_user = conn.execute(text("SELECT current_user")).scalar_one()
        subprocess.run(["sudo", "-n", "-u", "postgres", "psql", "postgres",
                        "-c", f"GRANT {role} TO {current_user}"], check=True, capture_output=True)
        conn.execute(text(f"GRANT USAGE ON SCHEMA public TO {role}"))
        conn.execute(text("GRANT SELECT ON membership_orders,membership_entitlements,"
                          "payment_events,refunds TO " + role))
    payments._PAYMENT_TABLES_READY.clear()
    readonly = sa.create_engine(f"postgresql+psycopg:///{saas_db}", connect_args={"options": f"-c role={role}"})
    try:
        payments.ensure_payment_tables(readonly)
        with readonly.connect() as conn:
            assert conn.execute(text("SELECT current_user")).scalar_one() == role
    finally:
        readonly.dispose()
        admin.dispose()
        subprocess.run(["sudo", "-n", "-u", "postgres", "psql", saas_db,
                        "-c", f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {role}; "
                        f"REVOKE ALL ON SCHEMA public FROM {role};"], check=True, capture_output=True)
        subprocess.run(["sudo", "-n", "-u", "postgres", "psql", "postgres",
                        "-c", f"DROP ROLE {role}"], check=True, capture_output=True)


def test_console_tier_change_requires_expiry_days(client, app):  # noqa: F811
    headers, _ = _admin_headers(app)
    uid = _make_user(app, "13800061006")
    denied = client.post(f"/api/saas/console/users/{uid}/tier",
                         json={"tier": "starter"}, headers=headers)
    assert denied.status_code == 400
    ok = client.post(f"/api/saas/console/users/{uid}/tier",
                     json={"tier": "member", "days": 0}, headers=headers)
    assert ok.status_code == 200
