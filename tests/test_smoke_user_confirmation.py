from __future__ import annotations

import subprocess
import uuid

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app


@pytest.fixture(scope="module")
def db_name():
    name = f"qre_smoke_review_{uuid.uuid4().hex[:12]}"
    subprocess.run(["psql", "postgresql:///postgres", "-v", "ON_ERROR_STOP=1", "-c", f"CREATE DATABASE {name}"], check=True)
    subprocess.run(["psql", f"postgresql:///{name}", "-v", "ON_ERROR_STOP=1", "-f", "deploy/saas/cloud_schema.sql"], check=True)
    yield name
    subprocess.run(["psql", "postgresql:///postgres", "-v", "ON_ERROR_STOP=1", "-c", f"DROP DATABASE IF EXISTS {name} WITH (FORCE)"], check=True)


@pytest.fixture()
def app(db_name):
    app = create_saas_app()
    app.config.update(SAAS_DB_URL=f"postgresql+psycopg:///{db_name}", SAAS_DEV_AUTH="1", SAAS_AUTH_CHANNEL="stub")
    yield app
    engine = app.extensions.get("saas_engine")
    if engine is not None:
        engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture(autouse=True)
def clean(app):
    from quant_research_engine.gui.saas.app import _get_engine
    engine = _get_engine(app)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE results,jobs,strategies,users,sessions,sms_codes RESTART IDENTITY CASCADE"))


def make_user(app, uid=1):
    with app.extensions["saas_engine"].begin() as conn:
        conn.execute(text("INSERT INTO users (id,phone) VALUES (:id,:p)"), {"id": uid, "p": f"138000{uid:05d}"})


def submit(client, uid=1, *, kind="smoke", review=False):
    return client.post("/api/saas/jobs", json={
        "yaml": "signal:\n  entry: 'true'\n", "kind": kind, "name": "review-smoke",
        "review_required": review,
        "params": {"codes": ["000001.SZ"], "start": "2020-01-01", "end": "2025-12-31"},
    }, headers={"X-User-Id": str(uid)})


def test_review_smoke_creates_pending_record_with_original_full_params(client, app):
    make_user(app)
    response = submit(client, review=True)
    assert response.status_code == 200, response.get_json()
    with app.extensions["saas_engine"].connect() as conn:
        row = conn.execute(text(
            "SELECT job_id,status,full_params,strategy_sha256 FROM smoke_reviews"
        )).mappings().one()
    assert row["job_id"] == response.get_json()["job_id"] and row["status"] == "pending"
    assert row["full_params"]["codes"] == ["000001.SZ"]
    assert row["full_params"]["start"] == "2020-01-01"
    assert len(row["strategy_sha256"]) == 64


def test_ordinary_smoke_and_full_do_not_create_review(client, app):
    make_user(app)
    submit(client, review=False)
    submit(client, kind="full", review=False)
    with app.extensions["saas_engine"].connect() as conn:
        count = conn.execute(text("SELECT count(*) FROM smoke_reviews")).scalar_one()
    assert count == 0


def complete_smoke(app, job_id):
    with app.extensions["saas_engine"].begin() as conn:
        conn.execute(text("UPDATE jobs SET status='completed' WHERE id=:id"), {"id": job_id})


def test_approve_creates_locked_full_job_and_is_idempotent(client, app):
    make_user(app)
    smoke_id = submit(client, review=True).get_json()["job_id"]
    complete_smoke(app, smoke_id)
    approved = client.post(f"/api/saas/jobs/{smoke_id}/smoke-review", json={
        "action": "approve", "yaml": "signal:\n  entry: 'false'\n",
        "params": {"codes": ["600519.SH"]}}, headers={"X-User-Id": "1"})
    assert approved.status_code == 200, approved.get_json()
    full_id = approved.get_json()["full_job_id"]
    with app.extensions["saas_engine"].connect() as conn:
        full = conn.execute(text(
            "SELECT kind,params,input_snapshot FROM jobs WHERE id=:id"
        ), {"id": full_id}).mappings().one()
        review = conn.execute(text("SELECT status,full_job_id FROM smoke_reviews WHERE job_id=:id"), {"id": smoke_id}).mappings().one()
    assert full["kind"] == "full" and full["params"]["codes"] == ["000001.SZ"]
    assert "entry: 'true'" in full["input_snapshot"]["yaml"]
    assert review["status"] == "approved" and review["full_job_id"] == full_id
    again = client.post(f"/api/saas/jobs/{smoke_id}/smoke-review", json={"action": "approve"}, headers={"X-User-Id": "1"})
    assert again.status_code == 200 and again.get_json()["full_job_id"] == full_id
    with app.extensions["saas_engine"].connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM jobs")).scalar_one() == 2


def test_reject_does_not_create_full_and_cleans_upload(client, app, tmp_path):
    from quant_research_engine.gui.saas.smoke_review import ensure_smoke_review_table
    make_user(app)
    smoke_id = submit(client, review=True).get_json()["job_id"]
    complete_smoke(app, smoke_id)
    app.config["SAAS_UPLOAD_DIR"] = str(tmp_path)
    upload = tmp_path / f"job_{smoke_id}"
    upload.mkdir()
    (upload / "chart.csv").write_text("x")
    rejected = client.post(f"/api/saas/jobs/{smoke_id}/smoke-review", json={"action": "reject"}, headers={"X-User-Id": "1"})
    assert rejected.status_code == 200 and rejected.get_json()["status"] == "rejected"
    assert not upload.exists()
    with app.extensions["saas_engine"].connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM jobs")).scalar_one() == 1


def test_review_requires_owner_completed_and_pending(client, app):
    make_user(app, 1)
    make_user(app, 2)
    smoke_id = submit(client, review=True).get_json()["job_id"]
    denied = client.post(f"/api/saas/jobs/{smoke_id}/smoke-review", json={"action": "approve"}, headers={"X-User-Id": "2"})
    assert denied.status_code == 404
    running = client.post(f"/api/saas/jobs/{smoke_id}/smoke-review", json={"action": "approve"}, headers={"X-User-Id": "1"})
    assert running.status_code == 409
    complete_smoke(app, smoke_id)
    client.post(f"/api/saas/jobs/{smoke_id}/smoke-review", json={"action": "reject"}, headers={"X-User-Id": "1"})
    rejected = client.post(f"/api/saas/jobs/{smoke_id}/smoke-review", json={"action": "approve"}, headers={"X-User-Id": "1"})
    assert rejected.status_code == 409


def test_quota_failure_keeps_review_pending_without_full_job(client, app):
    make_user(app)
    smoke_id = submit(client, review=True).get_json()["job_id"]
    complete_smoke(app, smoke_id)
    with app.extensions["saas_engine"].begin() as conn:
        conn.execute(text("UPDATE tier_policies SET daily_full_limit=1 WHERE tier='member'"))
        strategy_id = conn.execute(text("SELECT strategy_id FROM jobs WHERE id=:id"), {"id": smoke_id}).scalar_one()
        conn.execute(text("INSERT INTO jobs (user_id,strategy_id,kind,params) VALUES (1,:sid,'full','{}')"), {"sid": strategy_id})
    app.extensions.setdefault("tier_policy_cache", {}).clear()
    response = client.post(f"/api/saas/jobs/{smoke_id}/smoke-review", json={"action": "approve"}, headers={"X-User-Id": "1"})
    assert response.status_code == 403
    with app.extensions["saas_engine"].connect() as conn:
        assert conn.execute(text("SELECT status FROM smoke_reviews WHERE job_id=:id"), {"id": smoke_id}).scalar_one() == "pending"
        assert conn.execute(text("SELECT count(*) FROM jobs WHERE kind='full' AND id<>:id"), {"id": smoke_id}).scalar_one() == 1


def test_review_smoke_result_upload_is_retained_until_decision(client, app, tmp_path):
    make_user(app)
    app.config["SAAS_WORKER_TOKEN"] = "review-worker"
    app.config["SAAS_UPLOAD_DIR"] = str(tmp_path)
    smoke_id = submit(client, review=True).get_json()["job_id"]
    upload = tmp_path / f"job_{smoke_id}"
    upload.mkdir()
    (upload / "result.csv").write_text("x")
    claimed = client.post("/api/worker/jobs/claim", json={"worker_id": "review-worker"},
                          headers={"X-Worker-Token": "review-worker"})
    assert claimed.get_json()["job"]["id"] == smoke_id
    result = client.post(f"/api/worker/jobs/{smoke_id}/result/meta", json={
        "worker_id": "review-worker", "summary": {"run_id": "review-run"},
        "chart_data": {"dates": [], "equity": []}, "files": []},
        headers={"X-Worker-Token": "review-worker"})
    assert result.status_code == 200 and result.get_json()["status"] == "completed"
    assert upload.exists()


def test_ordinary_smoke_result_upload_still_cleans_immediately(client, app, tmp_path):
    make_user(app)
    app.config["SAAS_WORKER_TOKEN"] = "review-worker"
    app.config["SAAS_UPLOAD_DIR"] = str(tmp_path)
    smoke_id = submit(client, review=False).get_json()["job_id"]
    upload = tmp_path / f"job_{smoke_id}"
    upload.mkdir()
    client.post("/api/worker/jobs/claim", json={"worker_id": "review-worker"},
                headers={"X-Worker-Token": "review-worker"})
    result = client.post(f"/api/worker/jobs/{smoke_id}/result/meta", json={
        "worker_id": "review-worker", "summary": {}, "chart_data": {}, "files": []},
        headers={"X-Worker-Token": "review-worker"})
    assert result.status_code == 200
    assert not upload.exists()


def test_job_api_exposes_smoke_review_state(client, app):
    make_user(app)
    smoke_id = submit(client, review=True).get_json()["job_id"]
    job = client.get(f"/api/saas/jobs/{smoke_id}", headers={"X-User-Id": "1"}).get_json()["job"]
    assert job["smoke_review"]["status"] == "pending"
    assert job["smoke_review"]["full_job_id"] is None


def test_job_page_contains_review_actions():
    from pathlib import Path
    text = Path("src/quant_research_engine/gui/saas/templates/job.html").read_text()
    for marker in (
        'id="smoke-review-card"', 'id="btn-smoke-approve"', 'id="btn-smoke-reject"',
        '确认策略逻辑与参数符合预期', 'function reviewSmoke', '下方收益曲线',
        '/smoke-review', 'full_job_id',
    ):
        assert marker in text


def test_new_pipeline_stops_at_smoke_result_instead_of_auto_full():
    from pathlib import Path
    text = Path("src/quant_research_engine/gui/saas/templates/new.html").read_text()
    assert "review_required: kind === 'smoke'" in text
    assert "location.href = '/saas/jobs/' + smokeId" in text
    smoke_section = text.split("const smokeId = await createJob('smoke')", 1)[1]
    assert "const fullId = await createJob('full')" not in smoke_section


def test_pending_review_endpoint_is_completed_and_user_scoped(client, app):
    make_user(app, 1)
    make_user(app, 2)
    own = submit(client, 1, review=True).get_json()["job_id"]
    other = submit(client, 2, review=True).get_json()["job_id"]
    complete_smoke(app, own)
    complete_smoke(app, other)
    response = client.get("/api/saas/smoke-reviews/pending", headers={"X-User-Id": "1"})
    assert response.status_code == 200
    rows = response.get_json()["reviews"]
    assert [row["job_id"] for row in rows] == [own]
    assert rows[0]["strategy_name"] == "review-smoke"
    client.post(f"/api/saas/jobs/{own}/smoke-review", json={"action": "reject"}, headers={"X-User-Id": "1"})
    assert client.get("/api/saas/smoke-reviews/pending", headers={"X-User-Id": "1"}).get_json()["reviews"] == []


def test_new_page_can_rediscover_pending_review():
    from pathlib import Path
    text = Path("src/quant_research_engine/gui/saas/templates/new.html").read_text()
    for marker in ('id="pending-smoke-reviews"', 'function loadPendingSmokeReviews',
                   '/api/saas/smoke-reviews/pending', '待确认冒烟结果'):
        assert marker in text
