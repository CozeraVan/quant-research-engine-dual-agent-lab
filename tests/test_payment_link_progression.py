"""收款链路模拟器渠道隔离与配额403 code→购买引导闭环测试。"""

from __future__ import annotations

import json
import subprocess
import uuid

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app
from quant_research_engine.gui.saas.wechat_native import NativeConfig


def _psql(db: str, *args: str):
    return subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", *args],
                          check=True, capture_output=True, text=True)


@pytest.fixture(scope="module")
def saas_db():
    db = f"qre_paylink_test_{uuid.uuid4().hex[:10]}"
    _psql("postgres", "-c", f"CREATE DATABASE {db}")
    _psql(db, "-f", "deploy/saas/cloud_schema.sql")
    yield db
    _psql("postgres", "-c", f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")


@pytest.fixture()
def app(saas_db, monkeypatch):
    monkeypatch.setattr(NativeConfig, "from_env", classmethod(lambda cls: None))
    app = create_saas_app()
    app.config.update(
        SAAS_DB_URL=f"postgresql+psycopg:///{saas_db}",
        SAAS_WORKER_TOKEN="test-worker-token", SAAS_DEV_AUTH="1",
        SAAS_AUTH_CHANNEL="stub", SAAS_PAYMENT_SIMULATOR=True,
        QRE_PAYMENT_ENABLED="1", QRE_PAYMENT_ALLOWED_USER_IDS="*",
        QRE_PAYMENT_TERMS_VERSION="",
    )
    yield app
    from quant_research_engine.gui.saas.app import _get_engine
    _get_engine(app).dispose()


@pytest.fixture()
def client(app):
    with app.test_client() as c:
        yield c


def _user(app, uid: int, role: str = "user", tier: str = "member"):
    from quant_research_engine.gui.saas.app import _get_engine
    with _get_engine(app).begin() as conn:
        conn.execute(text("INSERT INTO users (id, phone, tier, role) VALUES (:id,:p,:t,:r) ON CONFLICT (id) DO NOTHING"),
                     {"id": uid, "p": f"135{uid:08d}"[-11:], "t": tier, "r": role})


def test_simulate_endpoints_reject_manual_channel(client, app):
    _user(app, 1)
    _user(app, 9, role="admin")
    app.config.update(QRE_MANUAL_PAYMENT_ENABLED="1", QRE_MANUAL_PAYMENT_QR_URL="/static/qr.png")
    h1 = {"X-User-Id": "1"}

    # manual 单：即使 SAAS_PAYMENT_SIMULATOR=True 也不能被 simulate-pay 履约
    m = client.post("/api/saas/membership/orders",
                    json={"sku": "single_full", "accepted_terms": True}, headers=h1).get_json()
    oid = m["order"]["id"]
    assert m["channel"] == "manual"
    r = client.post(f"/api/saas/membership/orders/{oid}/simulate-pay", headers=h1)
    assert r.status_code == 403
    assert client.get(f"/api/saas/membership/orders/{oid}", headers=h1).get_json()["order"]["status"] == "pending"

    # 经 admin 确认履约成 manual fulfilled 后，simulate-refund 不得撤销
    conf = client.post(f"/api/saas/console/payments/orders/{oid}/manual-confirm",
                       json={"paid_amount_cents": 990, "external_ref": "REAL-PAY-001"},
                       headers={"X-User-Id": "9"})
    assert conf.status_code == 200
    rf = client.post(f"/api/saas/membership/orders/{oid}/simulate-refund", headers=h1)
    assert rf.status_code == 403
    assert client.get(f"/api/saas/membership/orders/{oid}", headers=h1).get_json()["order"]["status"] == "fulfilled"

    # manual 单即便被伪造状态也不能走模拟接口；生产 simulator 默认关闭是第一道闸，manual 禁令为第二道闸

    # 正常 simulator 单（显式手动关闭manual且simulator=true）仍可模拟支付与模拟退款
    app.config["QRE_MANUAL_PAYMENT_ENABLED"] = "0"
    s = client.post("/api/saas/membership/orders",
                    json={"sku": "starter", "accepted_terms": True}, headers=h1).get_json()
    assert s["channel"] == "simulator"
    sid = s["order"]["id"]
    assert client.post(f"/api/saas/membership/orders/{sid}/simulate-pay", headers=h1).status_code == 200
    assert client.post(f"/api/saas/membership/orders/{sid}/simulate-refund", headers=h1).status_code == 200


def test_quota_403_carries_code_for_frontend_purchase_link(client, app):
    _user(app, 5, tier="member")
    from quant_research_engine.gui.saas.app import _get_engine
    with _get_engine(app).begin() as conn:
        conn.execute(text("UPDATE tier_policies SET daily_full_limit=1 WHERE tier='member'"))
        conn.execute(text(
            "INSERT INTO strategies (id,user_id,name,yaml,entry_mode) VALUES (51,5,'s','experiment: {name: s}','yaml')"))
        # 构造本周/当天已用1次正式回测（kind=full且非single池）
        conn.execute(text(
            "INSERT INTO jobs (user_id,strategy_id,kind,status,params,input_snapshot,quota_pool,created_at) "
            "VALUES (5,51,'full','completed','{}'::jsonb,'{}'::jsonb,'large',now())"))

    yaml_text = (
        "experiment:\n  name: q\n"
        "data:\n  market_fields: [open, high, low, close, pre_close, vol, amount]\n"
        "signal:\n  entry: 'close > close.shift(1)'\n  exit: 'close < close.shift(1)'\n"
    )
    resp = client.post("/api/saas/jobs", json={
        "yaml": yaml_text, "kind": "full", "name": "q",
        "params": {"mode": "batch", "codes": ["000001.SZ"], "start": "2025-01-01", "end": "2025-02-01"},
    }, headers={"X-User-Id": "5"})
    assert resp.status_code == 403, resp.get_json()
    body = resp.get_json()
    assert body["code"] == "quota_exceeded", body
    assert "error" in body


def test_frontend_templates_have_safe_return_and_purchase_link():
    from pathlib import Path
    tdir = Path("src/quant_research_engine/gui/saas/templates")
    mem = (tdir / "membership.html").read_text()
    assert "function safePurchaseNext(" in mem and "autoOpenPurchaseFromQuery" in mem
    assert "manual-refund-hint" in mem
    new = (tdir / "new.html").read_text()
    assert "purchaseHint" in new and "function pipeFailAt(i, msg)" in new and "sku=single_full" in new
