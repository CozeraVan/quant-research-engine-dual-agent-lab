"""M0 只读 RC：公式校准、父进程遥测与服务端重算/单调防旧/权限测试。"""

from __future__ import annotations

import json
import multiprocessing
import subprocess
import time
import uuid

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app
from quant_research_engine.gui.saas import rc_pricing
from quant_research_engine.worker.resource_usage import ResourceTracker

WORKER_HEADERS = {"X-Worker-Token": "test-worker-token"}


def test_rc_formula_matches_doc_calibration_table():
    # S_ref 本身 = 1 SFU = 1,000,000 RC
    r0 = rc_pricing.compute_rc(rc_pricing.S_REF, 6.0, 0.0, 0)
    assert r0["s"] == pytest.approx(rc_pricing.S_REF) and r0["rc"] == 1_000_000
    # 57号文档5个可复算示例（50万换算与100取整规则）
    cases = [
        ((825.92, 6.38, 40.0, 934098), 245200),
        ((45.0, 1.0, 2.0, 2000), 6900),
        ((15.0, 0.8, 0.5, 20), 5000),
        ((900.0, 14.0, 40.0, 50000), 286400),
    ]
    for args, expected in cases:
        got = rc_pricing.compute_rc(*args)
        assert got["rc"] == expected, (args, got)


def _child_sleep_and_read():
    data = b"".join(b"x" * 1024 * 1024 for _ in range(16))
    time.sleep(0.6)
    _ = sum(data)


def test_resource_tracker_samples_child_tree():
    ctx = multiprocessing.get_context("fork")
    p = ctx.Process(target=_child_sleep_and_read)
    p.start()
    try:
        tracker = ResourceTracker(root_pid=p.pid)
        s1 = tracker.sample()
        time.sleep(0.3)
        s2 = tracker.sample()
        assert s2["seq"] > s1["seq"]
        assert s2["exec_seconds"] >= s1["exec_seconds"] > 0
        assert s2["rss_current_mb"] > 0 or s2["rss_peak_mb"] > 0
        assert s2["io_read_gb"] >= 0
    finally:
        p.join(timeout=5)


def _psql(db: str, *args: str):
    return subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", *args],
                          check=True, capture_output=True, text=True)


@pytest.fixture(scope="module")
def saas_db():
    db = f"qre_rc_test_{uuid.uuid4().hex[:10]}"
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
    engine = _get_engine(app)
    if engine is not None:
        engine.dispose()


@pytest.fixture()
def client(app):
    with app.test_client() as c:
        yield c


def _seed_job(app) -> int:
    from quant_research_engine.gui.saas.app import _get_engine
    engine = _get_engine(app)
    with engine.begin() as conn:
        for uid in (1, 2):
            conn.execute(text("INSERT INTO users (id, phone, tier, role) VALUES (:id, :p, 'member', 'user') ON CONFLICT (id) DO NOTHING"),
                         {"id": uid, "p": f"1390000000{uid}"})
        sid = conn.execute(text(
            "INSERT INTO strategies (user_id, name, yaml, entry_mode) VALUES (1, 's', 'experiment: {name: s}', 'yaml') RETURNING id"
        )).scalar_one()
        jid = conn.execute(text(
            "INSERT INTO jobs (user_id, strategy_id, kind, status, leased_by, params, input_snapshot) "
            "VALUES (1, :sid, 'full', 'running', 'w1', '{}'::jsonb, '{}'::jsonb) RETURNING id"
        ), {"sid": sid}).scalar_one()
    return int(jid)


def test_server_recomputes_rc_ignores_client_number_and_stale_seq(app, client):
    jid = _seed_job(app)
    h1 = {"worker_id": "w1", "resource_usage": {
        "seq": 2, "attempt": 1, "exec_seconds": 45, "rss_peak_mb": 1024, "io_read_gb": 2, "trade_estimated": 2000,
        "rc": 999999999}}
    r1 = client.post(f"/api/worker/jobs/{jid}/heartbeat", json=h1, headers=WORKER_HEADERS)
    assert r1.status_code == 200
    # 乱序 seq=1 不覆盖 seq=2
    h_old = {"worker_id": "w1", "resource_usage": {
        "seq": 1, "attempt": 1, "exec_seconds": 5, "rss_peak_mb": 100, "io_read_gb": 0, "trade_estimated": 0}}
    assert client.post(f"/api/worker/jobs/{jid}/heartbeat", json=h_old, headers=WORKER_HEADERS).status_code == 200
    # 非租约持有者心跳被拒
    bad = {"worker_id": "w_evil", "resource_usage": h1["resource_usage"]}
    assert client.post(f"/api/worker/jobs/{jid}/heartbeat", json=bad, headers=WORKER_HEADERS).status_code == 409

    # 非本人读不到资源指标
    assert client.get(f"/api/saas/jobs/{jid}", headers={"X-User-Id": "2"}).status_code == 404
    own = client.get(f"/api/saas/jobs/{jid}", headers={"X-User-Id": "1"}).get_json()["job"]["resource_usage"]
    assert own["state"] == "live_estimated"
    assert own["raw"]["seq"] == 2
    assert own["rc_value"] != 999999999
    assert own["billing"] == "simulation_not_charged"

    # 终态 meta：用 summary.total_trade_count 替换预估 TR，服务端重算并锁定 final
    from quant_research_engine.gui.saas.app import _get_engine
    with _get_engine(app).begin() as conn:
        conn.execute(text("UPDATE jobs SET status='running', leased_by='w1' WHERE id=:id"), {"id": jid})
    done = client.post(f"/api/worker/jobs/{jid}/result/meta", headers=WORKER_HEADERS, json={
        "worker_id": "w1", "summary": {"total_trade_count": 10000, "run_id": "r1"}, "chart_data": {}, "files": [],
        "resource_usage": {"seq": 9, "attempt": 1, "exec_seconds": 45, "rss_peak_mb": 1024,
                           "io_read_gb": 2, "trades": 1, "rc": 1},
    })
    assert done.status_code == 200
    fin = client.get(f"/api/saas/jobs/{jid}", headers={"X-User-Id": "1"}).get_json()["job"]["resource_usage"]
    assert fin["state"] == "final"
    assert fin["raw"]["trades"] == 10000
    # 迟到的心跳不得把 final 降级为 live
    client.post(f"/api/worker/jobs/{jid}/heartbeat", json=h1, headers=WORKER_HEADERS)
    still = client.get(f"/api/saas/jobs/{jid}", headers={"X-User-Id": "1"}).get_json()["job"]["resource_usage"]
    assert still["state"] == "final" and still["rc_value"] == fin["rc_value"]
