"""个人收款 manual 自助下单→用户提交凭证→9090核对发权益闭环测试（隔离PG，无真实支付）。"""

from __future__ import annotations

import subprocess
import uuid

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app, payments


def _psql(db: str, *args: str):
    return subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", *args],
                          check=True, capture_output=True, text=True)


@pytest.fixture(scope="module")
def saas_db():
    db = f"qre_manual_test_{uuid.uuid4().hex[:10]}"
    _psql("postgres", "-c", f"CREATE DATABASE {db}")
    _psql(db, "-f", "deploy/saas/cloud_schema.sql")
    yield db
    _psql("postgres", "-c", f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")


@pytest.fixture()
def app(saas_db, monkeypatch):
    # NativeConfig.from_env 定义在类上，直接patch类方法更稳
    from quant_research_engine.gui.saas.wechat_native import NativeConfig
    monkeypatch.setattr(NativeConfig, "from_env", classmethod(lambda cls: None))
    app = create_saas_app()
    app.config.update(
        SAAS_DB_URL=f"postgresql+psycopg:///{saas_db}",
        SAAS_WORKER_TOKEN="test-worker-token", SAAS_DEV_AUTH="1",
        SAAS_AUTH_CHANNEL="stub", SAAS_PAYMENT_SIMULATOR=False,
    )
    yield app
    from quant_research_engine.gui.saas.app import _get_engine
    _get_engine(app).dispose()


@pytest.fixture()
def client(app):
    with app.test_client() as c:
        yield c


def _user(app, uid: int, role: str = "user"):
    from quant_research_engine.gui.saas.app import _get_engine
    with _get_engine(app).begin() as conn:
        conn.execute(text("INSERT INTO users (id, phone, tier, role) VALUES (:id,:p,'member',:r) ON CONFLICT (id) DO NOTHING"),
                     {"id": uid, "p": f"136{uid:08d}"[-11:], "r": role})


def _enable_manual(app, allowed: str = "*"):
    app.config.update(
        QRE_PAYMENT_ENABLED="1", QRE_PAYMENT_ALLOWED_USER_IDS=allowed,
        QRE_MANUAL_PAYMENT_ENABLED="1", QRE_MANUAL_PAYMENT_QR_URL="/static/manual-qr-test.png",
    )


def test_manual_default_off_preserves_503(client, app):
    _user(app, 1)
    app.config.update(QRE_PAYMENT_ENABLED="1", QRE_PAYMENT_ALLOWED_USER_IDS="1",
                      QRE_MANUAL_PAYMENT_ENABLED="0", SAAS_PAYMENT_SIMULATOR=False)
    r = client.post("/api/saas/membership/orders", json={"sku": "single_full", "accepted_terms": True},
                    headers={"X-User-Id": "1"})
    assert r.status_code == 503 and r.get_json()["code"] == "payment_channel_unavailable"


def test_manual_enabled_but_missing_qr_fail_closed(client, app):
    _user(app, 1)
    _enable_manual(app)
    app.config["QRE_MANUAL_PAYMENT_QR_URL"] = ""
    r = client.post("/api/saas/membership/orders", json={"sku": "single_full", "accepted_terms": True},
                    headers={"X-User-Id": "1"})
    assert r.status_code == 503 and r.get_json()["code"] == "manual_qr_unconfigured"


def test_full_manual_lifecycle_and_guards(client, app):
    _user(app, 1)
    _user(app, 2)
    _user(app, 99, role="admin")
    _enable_manual(app, allowed="1")
    h1 = {"X-User-Id": "1"}
    h2 = {"X-User-Id": "2"}
    ha = {"X-User-Id": "99"}

    # 白名单与开关同源：user2 不在白名单不可买；products 暴露 manual 配置布尔
    prods1 = client.get("/api/saas/membership/products", headers=h1).get_json()
    assert prods1["payment"]["can_purchase"] and prods1["payment"]["manual_enabled"] is True
    assert prods1["payment"]["manual_qr_configured"] is True
    r_forbid = client.post("/api/saas/membership/orders", json={"sku": "single_full", "accepted_terms": True}, headers=h2)
    assert r_forbid.status_code == 403

    # 创建 manual 待支付订单；重复创建幂等复用未过期同sku pending单
    r1 = client.post("/api/saas/membership/orders", json={"sku": "single_full", "accepted_terms": True}, headers=h1)
    assert r1.status_code == 201, r1.get_json()
    o1 = r1.get_json()["order"]["id"]
    assert r1.get_json()["channel"] == "manual" and r1.get_json()["manual_pay"]["qr_url"] == "/static/manual-qr-test.png"
    r_dup = client.post("/api/saas/membership/orders", json={"sku": "single_full", "accepted_terms": True}, headers=h1)
    assert r_dup.get_json()["order"]["id"] == o1 and r_dup.get_json().get("deduped") is True

    # 凭证校验：过短400、他人提交404
    assert client.post(f"/api/saas/membership/orders/{o1}/manual-proof",
                       json={"payer_ref": "ab"}, headers=h1).status_code == 400
    assert client.post(f"/api/saas/membership/orders/{o1}/manual-proof",
                       json={"payer_ref": "WX12345678"}, headers=h2).status_code == 404
    ok_proof = client.post(f"/api/saas/membership/orders/{o1}/manual-proof",
                           json={"payer_ref": "WX12345678", "payer_note": "转账尾号1234"}, headers=h1)
    assert ok_proof.status_code == 200 and ok_proof.get_json()["order"]["review_submitted_at"]

    # 已提交凭证的订单即便手动把expires_at改到过去，expire_due_orders也不将其过期
    from quant_research_engine.gui.saas.app import _get_engine
    with _get_engine(app).begin() as conn:
        conn.execute(text("UPDATE membership_orders SET expires_at=now()-interval '1 hour' WHERE id=:id"), {"id": o1})
    client.get("/api/saas/membership/orders", headers=h1)
    det_body = client.get(f"/api/saas/membership/orders/{o1}", headers=h1).get_json()
    assert det_body["order"]["status"] == "pending" and det_body["manual_pay"]["review_submitted"] is True

    # 非admin不能访问核对队列
    assert client.get("/api/saas/console/payments/manual-review", headers=h1).status_code in (403, 401)
    q = client.get("/api/saas/console/payments/manual-review", headers=ha).get_json()
    row = next(x for x in q["orders"] if x["id"] == o1)
    assert row["payer_ref"] == "WX12345678" and q["config"]["manual_enabled"] is True

    # 金额不符拒绝且订单仍pending
    bad_amt = client.post(f"/api/saas/console/payments/orders/{o1}/manual-confirm",
                          json={"paid_amount_cents": 980, "external_ref": "BANK-TX-001"}, headers=ha)
    assert bad_amt.status_code == 400
    assert client.get(f"/api/saas/membership/orders/{o1}", headers=h1).get_json()["order"]["status"] == "pending"

    # 正确确认：同事务发权益；重复确认幂等不重复发权益
    ok_conf = client.post(f"/api/saas/console/payments/orders/{o1}/manual-confirm",
                          json={"paid_amount_cents": 990, "external_ref": "BANK-TX-001"}, headers=ha)
    assert ok_conf.status_code == 200 and ok_conf.get_json()["order"]["status"] == "fulfilled"
    again = client.post(f"/api/saas/console/payments/orders/{o1}/manual-confirm",
                        json={"paid_amount_cents": 990, "external_ref": "BANK-TX-001"}, headers=ha)
    assert again.status_code == 200 and again.get_json().get("deduped") is True
    with _get_engine(app).connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM membership_entitlements WHERE order_id=:id"),
                            {"id": o1}).scalar_one() == 1

    # 第二个订单：同一收款参考号不能给另一单重复入账；手动驳回关闭
    r2 = client.post("/api/saas/membership/orders", json={"sku": "single_full", "accepted_terms": True}, headers=h1)
    o2 = r2.get_json()["order"]["id"]
    reuse = client.post(f"/api/saas/console/payments/orders/{o2}/manual-confirm",
                        json={"paid_amount_cents": 990, "external_ref": "BANK-TX-001"}, headers=ha)
    assert reuse.status_code == 409
    rej = client.post(f"/api/saas/console/payments/orders/{o2}/manual-reject",
                      json={"note": "未查到对应到账"}, headers=ha)
    assert rej.status_code == 200 and rej.get_json()["order"]["status"] == "closed"
    assert client.post(f"/api/saas/membership/orders/{o2}/manual-proof",
                       json={"payer_ref": "WX999999"}, headers=h1).status_code == 409

    # 人工收款关闭后不影响已履约订单；用户订单列表状态字段包含review_submitted_at
    orders = client.get("/api/saas/membership/orders", headers=h1).get_json()["orders"]
    o1_row = next(x for x in orders if x["id"] == o1)
    assert o1_row["status"] == "fulfilled"
