"""A1 提交前RC预估与A2超槽自动暂停/策略库跟踪标识测试。"""

from __future__ import annotations

import json
import subprocess
import uuid

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app, rc_pricing

WORKER_HEADERS = {"X-Worker-Token": "test-worker-token"}


def test_estimate_rc_quote_pure_and_endpoint():
    q_full = rc_pricing.estimate_rc_quote({"start": "2009-01-05", "end": "2026-12-01", "mode": "batch"})
    assert q_full["state"] == "quoted" and q_full["billing"] == "simulation_not_charged"
    assert q_full["rc_low"] <= q_full["rc"] <= q_full["rc_high"]
    assert q_full["rc"] >= 5000 and q_full["sfu_ratio"] > 0
    assert q_full["inputs"]["stocks"] == 5201 and q_full["inputs"]["stocks_estimated"] is True

    q_small = rc_pricing.estimate_rc_quote({"codes": ["000001.SZ", "600519.SH"], "start": "2025-01-01", "end": "2026-01-01"})
    assert q_small["inputs"]["stocks"] == 2 and q_small["inputs"]["stocks_estimated"] is False
    assert q_small["sfu_ratio"] < q_full["sfu_ratio"]
    # 非法/极端输入不抛异常且有上界保护
    q_weird = rc_pricing.estimate_rc_quote({"codes": "bad-type", "start": "not-a-date", "end": "2020-01-01"})
    assert q_weird["rc"] >= 5000

    app = create_saas_app()
    with app.test_client() as c:
        # 纯无状态估算：未登录也可读，且不写 jobs / resource 表
        r = c.post("/api/saas/estimate-rc", json={"params": {"codes": ["000001.SZ"]}})
        assert r.status_code == 200, r.get_json()
        body = r.get_json()
        assert body["ok"] and body["quote"]["inputs"]["stocks"] == 1


def _psql(db: str, *args: str):
    return subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", *args],
                          check=True, capture_output=True, text=True)


@pytest.fixture(scope="module")
def saas_db():
    db = f"qre_a2_test_{uuid.uuid4().hex[:10]}"
    _psql("postgres", "-c", f"CREATE DATABASE {db}")
    _psql(db, "-f", "deploy/saas/cloud_schema.sql")
    yield db
    _psql("postgres", "-c", f"DROP DATABASE IF EXISTS {db} WITH (FORCE)")


@pytest.fixture()
def app(saas_db):
    app = create_saas_app()
    app.config.update(
        SAAS_DB_URL=f"postgresql+psycopg:///{saas_db}",
        SAAS_WORKER_TOKEN="test-worker-token", SAAS_DEV_AUTH="1",
        SAAS_AUTH_CHANNEL="stub",
    )
    yield app
    from quant_research_engine.gui.saas.app import _get_engine
    _get_engine(app).dispose()


@pytest.fixture()
def client(app):
    with app.test_client() as c:
        yield c


@pytest.fixture(autouse=True)
def _clean(app):
    from quant_research_engine.gui.saas.app import _get_engine
    engine = _get_engine(app)
    for table in ("strategy_nav_tracking_daily", "strategy_nav_trackings", "results", "jobs", "strategies", "users"):
        try:
            with engine.begin() as conn:
                conn.execute(text(f"TRUNCATE {table} RESTART IDENTITY CASCADE"))
        except Exception:
            pass


def _user(app, uid: int, tier: str = "advanced", role: str = "user"):
    from quant_research_engine.gui.saas.app import _get_engine
    with _get_engine(app).begin() as conn:
        conn.execute(text("INSERT INTO users (id, phone, tier, role) VALUES (:id, :p, :t, :r)"),
                     {"id": uid, "p": f"137{uid:08d}"[-11:], "t": tier, "r": role})


def _strategy_job(app, uid: int, sid: int):
    yaml_text = """
experiment:
  name: nav-a2
data:
  market_fields: [open, high, low, close, pre_close, vol, amount]
signal:
  entry: "close > close.shift(1)"
  exit: "close < close.shift(1)"
holding:
  max_holding_days: 5
evaluation:
  forward_return_horizons: [1]
"""
    from quant_research_engine.gui.saas.app import _get_engine
    with _get_engine(app).begin() as conn:
        conn.execute(text("INSERT INTO strategies (id, user_id, name, yaml, entry_mode, in_library) VALUES (:sid,:uid,:n,:y,'yaml',true)"),
                     {"sid": sid, "uid": uid, "n": f"s{sid}", "y": yaml_text})
        jid = conn.execute(text(
            "INSERT INTO jobs (user_id, strategy_id, kind, status, params, input_snapshot, started_at, finished_at) "
            "VALUES (:uid,:sid,'full','completed','{\"mode\":\"batch\"}'::jsonb,CAST(:s AS jsonb),now(),now()) RETURNING id"
        ), {"uid": uid, "sid": sid, "s": json.dumps({"yaml": yaml_text})}).scalar_one()
        conn.execute(text("INSERT INTO results (job_id,user_id,summary,chart_data,artifacts) VALUES (:j,:u,CAST(:s AS jsonb),'{}'::jsonb,'[]'::jsonb)"),
                     {"j": jid, "u": uid, "s": json.dumps({"run_id": f"run{sid}", "strategy_total_return": 0.1})})
    return jid


def test_auto_pause_on_downgrade_refresh_all_and_pause_reason(app, client):
    _user(app, 1, "advanced")
    h = {"X-User-Id": "1"}
    tids, jids = [], []
    for sid in (101, 102, 103):
        bid = _strategy_job(app, 1, sid)
        r = client.post("/api/saas/nav-trackings", json={"strategy_id": sid, "base_job_id": bid}, headers=h)
        assert r.status_code == 201, r.get_json()
        tids.append(r.get_json()["tracking_id"])
        jids.append(r.get_json()["job_id"])

    from quant_research_engine.gui.saas.app import _get_engine
    with _get_engine(app).begin() as conn:
        # 给 tids[0] 写一条历史净值，验证自动暂停不删除历史
        conn.execute(text(
            "INSERT INTO strategy_nav_tracking_daily (tracking_id,binding_version,trade_date,equity,daily_return,total_return) "
            "VALUES (:t,1,'2026-11-03',101000,0.01,0.11)"), {"t": tids[0]})

    # 降级为 member（1槽）：触发列表查询即收敛，保留最新创建的 tids[2]
    with _get_engine(app).begin() as conn:
        conn.execute(text("UPDATE users SET tier='member' WHERE id=1"))
    lst = client.get("/api/saas/nav-trackings", headers=h).get_json()
    by_id = {t["id"]: t for t in lst["trackings"]}
    assert by_id[tids[2]]["status"] == "active"
    for old_t in (tids[0], tids[1]):
        assert by_id[old_t]["status"] == "paused"
        assert by_id[old_t]["pause_reason"] == "tier_slot_limit"
    with _get_engine(app).connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM strategy_nav_tracking_daily WHERE tracking_id=:t"),
                            {"t": tids[0]}).scalar_one() == 1
        st_old_job = conn.execute(text("SELECT status FROM jobs WHERE id=:j"), {"j": jids[0]}).scalar_one()
        assert st_old_job == "canceled"

    # 手动模拟存量超槽 active 行（绕过API直接改库），refresh-all 入队前也会收敛且不给他入队
    with _get_engine(app).begin() as conn:
        conn.execute(text("UPDATE strategy_nav_trackings SET status='active' WHERE id IN (:a,:b)"),
                     {"a": tids[0], "b": tids[1]})
    ra = client.post("/api/saas/internal/nav-trackings/refresh-all", json={"limit": 100}, headers=WORKER_HEADERS)
    assert ra.status_code == 200
    lst2 = client.get("/api/saas/nav-trackings", headers=h).get_json()
    active_ids = [t["id"] for t in lst2["trackings"] if t["status"] == "active"]
    assert active_ids == [tids[2]]

    # 手动暂停写 user，恢复清空 pause_reason
    client.post(f"/api/saas/nav-trackings/{tids[2]}/pause", json={}, headers=h)
    paused = client.get(f"/api/saas/nav-trackings/{tids[2]}", headers=h).get_json()["tracking"]
    assert paused["pause_reason"] == "user"
    client.post(f"/api/saas/nav-trackings/{tids[2]}/resume", json={}, headers=h)
    resumed = client.get(f"/api/saas/nav-trackings/{tids[2]}", headers=h).get_json()["tracking"]
    assert resumed["status"] == "active" and resumed["pause_reason"] is None

    # 策略库列表带跟踪状态（仅本人策略）
    strats = client.get("/api/saas/strategies", headers=h).get_json()["strategies"]
    by_sid = {s["id"]: s for s in strats}
    assert by_sid[103]["nav_tracking"] is not None
    assert by_sid[103]["nav_tracking"]["status"] == "active"
    # 从未跟踪的策略
    _strategy_job(app, 1, 104)
    strats2 = client.get("/api/saas/strategies", headers=h).get_json()["strategies"]
    s104 = next(s for s in strats2 if s["id"] == 104)
    assert s104["nav_tracking"] is None


def test_admin_never_auto_paused(app, client):
    _user(app, 9, "member", role="admin")
    h = {"X-User-Id": "9"}
    for sid in (301, 302):
        bid = _strategy_job(app, 9, sid)
        assert client.post("/api/saas/nav-trackings", json={"strategy_id": sid, "base_job_id": bid}, headers=h).status_code == 201
    lst = client.get("/api/saas/nav-trackings", headers=h).get_json()
    assert lst["slot"]["unlimited"] is True
    assert sum(1 for t in lst["trackings"] if t["status"] == "active") == 2
