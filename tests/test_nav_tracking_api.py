"""净值跟踪槽位、权限、绑定版本与回传隔离测试（真实临时PG）。"""

from __future__ import annotations

import json
import subprocess
import uuid

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app, membership

WORKER_HEADERS = {"X-Worker-Token": "test-worker-token"}


def _psql(db: str, *args: str):
    return subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", *args],
                          check=True, capture_output=True, text=True)


@pytest.fixture(scope="module")
def saas_db():
    db = f"qre_nav_test_{uuid.uuid4().hex[:10]}"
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
    engine = app.extensions.get("saas_engine")
    if engine is not None:
        engine.dispose()


@pytest.fixture()
def client(app):
    with app.test_client() as c:
        yield c


@pytest.fixture(autouse=True)
def _clean(app):
    from quant_research_engine.gui.saas.app import _get_engine
    engine = _get_engine(app)
    for table in ("strategy_nav_tracking_daily", "strategy_nav_trackings",
                  "results", "jobs", "strategies", "users"):
        try:
            with engine.begin() as conn:
                conn.execute(text(f"TRUNCATE {table} RESTART IDENTITY CASCADE"))
        except Exception:
            pass


def _user(app, uid: int, tier: str = "member", role: str = "user"):
    engine = app.extensions["saas_engine"]
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO users (id, phone, tier, role) VALUES (:id, :p, :t, :r)"),
                     {"id": uid, "p": f"138{uid:08d}"[-11:], "t": tier, "r": role})


def _strategy_job(app, uid: int, sid: int, *, mode: str = "batch", trailing: bool = False, run_id: str = "run1"):
    yaml_text = f"""
experiment:
  name: nav-s{sid}
data:
  market_fields: [open, high, low, close, pre_close, vol, amount]
signal:
  entry: "close > close.shift(1)"
  exit: "close < close.shift(1)"
evaluation:
  forward_return_horizons: [1, 3]
holding:
  max_holding_days: 5
"""
    if trailing:
        yaml_text += "risk:\n  trailing_stop_pct: 0.1\n"
    params = {"mode": mode, "start": "2009-01-05", "end": "2026-10-30", "initial_cash": 100000}
    engine = app.extensions["saas_engine"]
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO strategies (id, user_id, name, yaml, entry_mode, in_library) "
            "VALUES (:sid, :uid, :n, :y, 'yaml', true)"), {"sid": sid, "uid": uid, "n": f"s{sid}", "y": yaml_text})
        job_id = conn.execute(text(
            "INSERT INTO jobs (user_id, strategy_id, kind, status, params, input_snapshot, "
            "started_at, finished_at, progress) VALUES (:uid,:sid,'full','completed',CAST(:p AS jsonb),"
            "CAST(:snap AS jsonb),now()-interval '10 min',now(),100) RETURNING id"),
            {"uid": uid, "sid": sid, "p": json.dumps(params), "snap": json.dumps({"yaml": yaml_text})},
        ).scalar_one()
        conn.execute(text(
            "INSERT INTO results (job_id,user_id,summary,chart_data,artifacts) VALUES (:jid,:uid,CAST(:s AS jsonb),CAST(:c AS jsonb),'[]'::jsonb)"),
            {"jid": job_id, "uid": uid,
             "s": json.dumps({"run_id": run_id, "strategy_total_return": 0.25, "symbol_count": 5201,
                               "date_start": "2009-01-05", "date_end": "2026-10-30"}),
             "c": json.dumps({"metrics": {}})})
    return sid, job_id, yaml_text


def test_slot_policy_defaults_and_price_unchanged(app):
    expected = {"guest": 0, "member": 1, "starter": 2, "advanced": 6, "diamond": 20}
    for tier, value in expected.items():
        assert membership.default_policy(tier)["max_nav_trackings"] == value
    # 现有会员价格与回测次数结构不动
    from quant_research_engine.gui.saas import payments
    products = payments.PRODUCTS
    by_id = products
    assert by_id["starter"]["price_cents"] == 2990
    assert by_id["advanced"]["price_cents"] == 6990
    assert by_id["diamond"]["price_cents"] == 19900


def test_slot_limits_pause_resume_rebind_and_stale_version(app, client):
    _user(app, 1, "member")
    _, b1, _ = _strategy_job(app, 1, 101, run_id="run101")
    _, b2, _ = _strategy_job(app, 1, 102, run_id="run102")
    _, b3, _ = _strategy_job(app, 1, 103, run_id="run103")

    r1 = client.post("/api/saas/nav-trackings", json={"strategy_id": 101, "base_job_id": b1}, headers={"X-User-Id": "1"})
    assert r1.status_code in (200, 201), r1.get_json()
    tid = r1.get_json()["tracking_id"]
    job1 = r1.get_json()["job_id"]
    # 同策略重复开启幂等，不占第二槽
    again = client.post("/api/saas/nav-trackings", json={"strategy_id": 101, "base_job_id": b1}, headers={"X-User-Id": "1"})
    assert again.status_code == 200 and again.get_json()["tracking_id"] == tid
    # 登录用户仅1槽，第二个策略403
    full = client.post("/api/saas/nav-trackings", json={"strategy_id": 102, "base_job_id": b2}, headers={"X-User-Id": "1"})
    assert full.status_code == 403

    # 他人不能读
    _user(app, 2, "member")
    assert client.get(f"/api/saas/nav-trackings/{tid}", headers={"X-User-Id": "2"}).status_code == 404

    assert client.post(f"/api/saas/nav-trackings/{tid}/pause", json={}, headers={"X-User-Id": "1"}).status_code == 200
    r2 = client.post("/api/saas/nav-trackings", json={"strategy_id": 102, "base_job_id": b2}, headers={"X-User-Id": "1"})
    tid2 = r2.get_json()["tracking_id"]
    # 槽位被占时恢复旧跟踪失败，pause原策略再resume不耗换绑
    assert client.post(f"/api/saas/nav-trackings/{tid}/resume", json={}, headers={"X-User-Id": "1"}).status_code == 403
    assert client.post(f"/api/saas/nav-trackings/{tid2}/pause", json={}, headers={"X-User-Id": "1"}).status_code == 200
    assert client.post(f"/api/saas/nav-trackings/{tid}/resume", json={}, headers={"X-User-Id": "1"}).status_code == 200

    # 连续换绑4次允许、第5次拒绝（最后一次换到102）
    order = [102, 103, 102, 103]
    for sid in order:
        base = b2 if sid == 102 else b3
        res = client.post(f"/api/saas/nav-trackings/{tid}/rebind", json={"strategy_id": sid, "base_job_id": base}, headers={"X-User-Id": "1"})
        assert res.status_code == 200, res.get_json()
    rejected = client.post(f"/api/saas/nav-trackings/{tid}/rebind", json={"strategy_id": 101, "base_job_id": b1}, headers={"X-User-Id": "1"})
    assert rejected.status_code in (403, 409)

    # 旧binding_version的在途job回传被忽略，不写当前绑定日线
    engine = app.extensions["saas_engine"]
    with engine.begin() as conn:
        conn.execute(text("UPDATE jobs SET status='running',leased_by='w1' WHERE id=:id"), {"id": job1})
    stale = client.post(f"/api/worker/jobs/{job1}/result/meta", headers=WORKER_HEADERS, json={
        "worker_id": "w1", "summary": {}, "chart_data": {}, "files": [],
        "nav_tracking": {"tracking_id": tid, "binding_version": 1, "freeze_equity": 200000,
                         "rows": [{"trade_date": "2026-11-03", "equity": 201000, "daily_return": 0.005,
                                    "cash": 100000, "market_value": 101000, "n_positions": 1, "n_entries": 1, "n_exits": 0}]},
    })
    assert stale.status_code == 200, stale.get_json()
    with engine.connect() as conn:
        old_rows = conn.execute(text("SELECT count(*) FROM strategy_nav_tracking_daily WHERE tracking_id=:t AND binding_version=1"), {"t": tid}).scalar_one()
    assert old_rows == 0


def test_guards_and_9090_policy_and_no_result_history(app, client):
    _user(app, 1, "advanced")
    _, shared_job, _ = _strategy_job(app, 1, 201, mode="shared")
    _, trail_job, _ = _strategy_job(app, 1, 202, trailing=True)
    r = client.post("/api/saas/nav-trackings", json={"strategy_id": 201, "base_job_id": shared_job}, headers={"X-User-Id": "1"})
    assert r.status_code == 400
    r2 = client.post("/api/saas/nav-trackings", json={"strategy_id": 202, "base_job_id": trail_job}, headers={"X-User-Id": "1"})
    assert r2.status_code == 400

    # 9090同源查看/编辑max_nav_trackings，立即反映到用户槽位
    _user(app, 9, "member", role="admin")
    admin_h = {"X-User-Id": "9"}
    pols = client.get("/api/saas/console/policies", headers=admin_h).get_json()["policies"]
    adv = next(p for p in pols if p["tier"] == "advanced")
    assert adv["max_nav_trackings"] == 6
    upd = client.post("/api/saas/console/policies/advanced", json={"max_nav_trackings": 7}, headers=admin_h)
    assert upd.status_code == 200 and "max_nav_trackings" in upd.get_json()["updated"]

    _, b, _ = _strategy_job(app, 1, 203)
    created = client.post("/api/saas/nav-trackings", json={"strategy_id": 203, "base_job_id": b}, headers={"X-User-Id": "1"})
    tid, job_id = created.get_json()["tracking_id"], created.get_json()["job_id"]
    with app.extensions["saas_engine"].begin() as conn:
        conn.execute(text("UPDATE jobs SET status='running',leased_by='w1' WHERE id=:id"), {"id": job_id})
    done = client.post(f"/api/worker/jobs/{job_id}/result/meta", headers=WORKER_HEADERS, json={
        "worker_id": "w1", "summary": {}, "chart_data": {}, "files": [],
        "nav_tracking": {"tracking_id": tid, "binding_version": created.get_json()["binding_version"],
                         "freeze_date": "2026-10-30", "freeze_equity": 200000, "benchmark_base_close": 3000,
                         "rows": [{"trade_date": "2026-11-03", "equity": 210000, "daily_return": 0.05,
                                    "benchmark_close": 3030, "cash": 10000, "market_value": 200000,
                                    "n_positions": 2, "n_entries": 2, "n_exits": 1,
                                    "events": [{"ts_code": "000001.SZ", "side": "buy", "price": 10, "quantity": 100}]}]},
    })
    assert done.status_code == 200 and done.get_json()["status"] == "completed"
    detail = client.get(f"/api/saas/nav-trackings/{tid}", headers={"X-User-Id": "1"}).get_json()
    assert detail["tracking"]["last_trade_date"] == "2026-11-03"
    assert abs(detail["daily"][-1]["total_return"] - (1.25 * 1.05 - 1)) < 1e-9
    # 专用跟踪任务不进/api/results正式回测历史、不生成results行
    history = client.get("/api/results", headers={"X-User-Id": "1"}).get_json()
    assert all(item["job_id"] != job_id for item in history["items"])
