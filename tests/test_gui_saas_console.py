"""QRE-SAAS-ADMIN-E1E3 后台管理测试（真实本地 PG 临时库）。

覆盖：路由权限（401/403/200）、E1 总览指标、E2 用户列表/tier 调整/禁用恢复、
因子申请审核流转、E3 worker 在线状态/失败任务查看/重试/取消、管理台页面与禁链纪律。
fixture 复制 test_gui_saas.py 的临时库模式（TRUNCATE 列表加 workers）。
"""

from __future__ import annotations

import subprocess
import uuid

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app

WORKER_TOKEN = "test-worker-token"
WORKER_HEADERS = {"X-Worker-Token": WORKER_TOKEN}


def _psql(db: str, *args: str) -> None:
    subprocess.run(
        ["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", *args],
        check=True, capture_output=True, text=True,
    )


@pytest.fixture(scope="module")
def saas_db():
    db_name = f"qre_saas_test_{uuid.uuid4().hex[:12]}"
    _psql("postgres", "-c", f"CREATE DATABASE {db_name}")
    subprocess.run(
        ["psql", f"postgresql:///{db_name}", "-v", "ON_ERROR_STOP=1",
         "-f", "deploy/saas/cloud_schema.sql"],
        check=True, capture_output=True, text=True,
    )
    yield db_name
    _psql("postgres", "-c", f"DROP DATABASE IF EXISTS {db_name} WITH (FORCE)")


@pytest.fixture()
def app(saas_db):
    app = create_saas_app()
    app.config["SAAS_DB_URL"] = f"postgresql+psycopg:///{saas_db}"
    app.config["SAAS_WORKER_TOKEN"] = WORKER_TOKEN
    app.config["SAAS_DEV_AUTH"] = "1"
    app.config["SAAS_AUTH_CHANNEL"] = "stub"
    # 既有订单用例显式开启全用户灰度；默认关闭与白名单由专项用例覆盖。
    app.config["QRE_PAYMENT_ENABLED"] = "1"
    app.config["QRE_PAYMENT_ALLOWED_USER_IDS"] = "*"
    app.config["QRE_PAYMENT_TERMS_VERSION"] = ""
    app.config["SAAS_PAYMENT_SIMULATOR"] = True  # 旧订单用例显式模拟；生产仍 fail-closed
    # 控制台/队列旧用例显式使用不限量策略；新会员额度由专项用例覆盖。
    from quant_research_engine.gui.saas.app import _get_engine
    from sqlalchemy import text
    engine = _get_engine(app)
    with engine.begin() as conn:
        conn.execute(text("UPDATE tier_policies SET daily_full_limit=0,max_codes=0,max_days=0,max_factor_fields=20 WHERE tier='member'"))
    app.extensions.setdefault('tier_policy_cache', {}).clear()
    yield app
    engine = app.extensions.get("saas_engine")
    if engine is not None:
        engine.dispose()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture(autouse=True)
def _clean(app):
    from quant_research_engine.gui.saas.app import _get_engine
    engine = _get_engine(app)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE results, jobs, strategies, users, sessions, sms_codes, "
                          "factor_requests, workers RESTART IDENTITY CASCADE"))


def _make_user(app, phone, role="user", status="active", tier="member"):
    engine = app.extensions["saas_engine"]
    with engine.begin() as conn:
        return conn.execute(
            text("INSERT INTO users (phone, role, status, tier) VALUES (:p, :r, :s, :t) RETURNING id"),
            {"p": phone, "r": role, "s": status, "t": tier},
        ).scalar_one()


def _admin_headers(app, phone="13800050000"):
    uid = _make_user(app, phone, role="admin")
    return {"X-User-Id": str(uid)}, uid


def _create_job(client, uid=1, kind="full", yaml_text="signal:\n  entry: 'true'\n"):
    return client.post(
        "/api/saas/jobs",
        json={"yaml": yaml_text, "kind": kind, "params": {"cash": 1000000}, "name": "t"},
        headers={"X-User-Id": str(uid)},
    )


def _fail_job(client, uid=1):
    job_id = _create_job(client, uid=uid).get_json()["job_id"]
    client.post("/api/worker/jobs/claim", json={"worker_id": "w1"}, headers=WORKER_HEADERS)
    client.post(f"/api/worker/jobs/{job_id}/fail",
                json={"worker_id": "w1", "error_class": "strategy_compile_error",
                      "error_message": "YAML 不合法"},
                headers=WORKER_HEADERS)
    return job_id


def _register(client, phone, password="abc12345"):
    """2026-11-04 注册强制手机验证码：stub 发码后取明文（含限流清理）。"""
    rl = client.application.extensions["rate_limit"]["target"]
    rl.pop(phone, None)
    client.post("/api/saas/auth/code", json={"target": phone})
    codes = [m["code"] for m in client.application.extensions["sent_codes"]
             if m["target"] == phone]
    return client.post("/api/saas/auth/register",
                       json={"phone": phone, "password": password, "code": codes[-1]})


class TestAdminAuth:
    def test_unauthenticated_401(self, client):
        assert client.get("/api/saas/console/overview").status_code == 401
        assert client.get("/api/saas/console/users").status_code == 401
        assert client.get("/api/saas/console/factor-requests").status_code == 401
        assert client.get("/api/saas/console/workers").status_code == 401
        assert client.get("/api/saas/console/jobs").status_code == 401

    def test_member_forbidden_403(self, client, app):
        _make_user(app, "13800050001")
        for url in ("/api/saas/console/overview", "/api/saas/console/users",
                    "/api/saas/console/factor-requests", "/api/saas/console/workers",
                    "/api/saas/console/jobs"):
            resp = client.get(url, headers={"X-User-Id": "1"})
            assert resp.status_code == 403, url
        assert client.post("/api/saas/console/users/1/tier", json={"tier": "paid"},
                           headers={"X-User-Id": "1"}).status_code == 403

    def test_admin_ok_and_me_is_admin(self, client, app):
        headers, _ = _admin_headers(app)
        assert client.get("/api/saas/console/overview", headers=headers).status_code == 200
        me = client.get("/api/saas/me", headers=headers).get_json()["user"]
        assert me["is_admin"] is True and me["role"] == "admin"
        _make_user(app, "13800050001")
        me2 = client.get("/api/saas/me", headers={"X-User-Id": "2"}).get_json()["user"]
        assert me2["is_admin"] is False

    def test_admin_via_bearer_token(self, client, app):
        resp = _register(client, "13800050007")
        token = resp.get_json()["token"]
        engine = app.extensions["saas_engine"]
        with engine.begin() as conn:
            conn.execute(text("UPDATE users SET role = 'admin' WHERE phone = '13800050007'"))
        assert client.get("/api/saas/console/overview",
                          headers={"Authorization": f"Bearer {token}"}).status_code == 200


class TestOverview:
    def test_metrics(self, client, app):
        headers, _ = _admin_headers(app)
        _create_job(client, uid=2)  # 排队中 ×1
        client.post("/api/worker/jobs/claim", json={"worker_id": "w1"}, headers=WORKER_HEADERS)
        d = client.get("/api/saas/console/overview", headers=headers).get_json()
        assert d["ok"]
        assert d["users"]["total"] == 2  # admin + 占位用户
        assert d["jobs"]["total"] == 1 and d["jobs"]["today"] == 1
        assert d["jobs"]["queued"] == 0 and d["jobs"]["running"] == 1
        assert d["workers"]["online"] == 1 and d["workers"]["total"] == 1
        assert d["pending_factor_requests"] == 0
        assert d["jobs_today_success_rate"] is None  # 今日无终态
        assert "loadavg" in d["server"] and "disk" in d["server"]

    def test_queued_split_by_weight(self, client, app):
        # R2：队列深度按轻/重分级展示
        headers, _ = _admin_headers(app)
        client.post("/api/saas/jobs", json={
            "yaml": "signal:\n  entry: 'true'\n", "kind": "full",
            "params": {"codes": ["000001"], "start": "2025-01-01", "end": "2026-01-01"}, "name": "l"},
            headers={"X-User-Id": "2"})
        client.post("/api/saas/jobs", json={
            "yaml": "signal:\n  entry: 'true'\n", "kind": "full",
            "params": {"universe": {"group": "market", "key": "all"}}, "name": "h"},
            headers={"X-User-Id": "2"})
        d = client.get("/api/saas/console/overview", headers=headers).get_json()
        assert d["jobs"]["queued"] == 2
        assert d["jobs"]["queued_light"] == 1 and d["jobs"]["queued_heavy"] == 1


class TestUsers:
    def test_list_and_tier(self, client, app):
        headers, _ = _admin_headers(app)
        _create_job(client, uid=2)
        d = client.get("/api/saas/console/users", headers=headers).get_json()
        assert d["quota_limit"] == "不限"  # 2026-10-05 内测调整：注册用户不限次数
        u2 = next(u for u in d["users"] if u["id"] == 2)
        assert u2["job_count"] == 1 and u2["used_today"] == 1 and u2["tier"] == "member"
        # 调 tier
        r = client.post("/api/saas/console/users/2/tier", json={"tier": "paid", "days": 30}, headers=headers)
        assert r.get_json()["tier"] == "paid"
        u2 = next(u for u in client.get("/api/saas/console/users", headers=headers).get_json()["users"] if u["id"] == 2)
        assert u2["tier"] == "paid"
        # 非法 tier / 不存在用户
        assert client.post("/api/saas/console/users/2/tier", json={"tier": "guest"}, headers=headers).status_code == 400
        assert client.post("/api/saas/console/users/999/tier", json={"tier": "paid", "days": 30}, headers=headers).status_code == 404

    def test_disable_and_enable(self, client, app):
        headers, admin_uid = _admin_headers(app)
        resp = _register(client, "13800050008")
        token = resp.get_json()["token"]
        uid = resp.get_json()["user"]["id"]
        bearer = {"Authorization": f"Bearer {token}"}
        assert client.get("/api/saas/me", headers=bearer).status_code == 200
        # 禁用：既有 session 立即失效 + 再登录 403
        r = client.post(f"/api/saas/console/users/{uid}/status", json={"status": "disabled"}, headers=headers)
        assert r.get_json()["status"] == "disabled"
        assert client.get("/api/saas/me", headers=bearer).status_code == 401
        login = client.post("/api/saas/auth/login", json={"phone": "13800050008", "password": "abc12345"})
        assert login.status_code == 403
        # 恢复：旧 session 复效
        r = client.post(f"/api/saas/console/users/{uid}/status", json={"status": "active"}, headers=headers)
        assert r.get_json()["ok"]
        assert client.get("/api/saas/me", headers=bearer).status_code == 200
        # 边界：不能禁用自己 / 非法状态 / 不存在用户
        assert client.post(f"/api/saas/console/users/{admin_uid}/status",
                           json={"status": "disabled"}, headers=headers).status_code == 400
        assert client.post(f"/api/saas/console/users/{uid}/status",
                           json={"status": "bogus"}, headers=headers).status_code == 400
        assert client.post("/api/saas/console/users/999/status",
                           json={"status": "disabled"}, headers=headers).status_code == 404


class TestFactorReview:
    def _submit(self, client, uid=3):
        return client.post("/api/saas/factor-requests",
                           json={"factors": ["rsi_99"], "strategy_name": "s"},
                           headers={"X-User-Id": str(uid)})

    def test_review_flow(self, client, app):
        headers, _ = _admin_headers(app)
        rid = self._submit(client).get_json()["id"]
        d = client.get("/api/saas/console/factor-requests", headers=headers).get_json()
        assert len(d["requests"]) == 1 and d["requests"][0]["status"] == "pending"
        assert d["requests"][0]["user_email"] is None  # 占位用户无邮箱
        # 批准
        r = client.post(f"/api/saas/console/factor-requests/{rid}/review",
                        json={"action": "approve", "note": "已排期入库"}, headers=headers)
        assert r.get_json()["status"] == "approved"
        d = client.get("/api/saas/console/factor-requests?status=approved", headers=headers).get_json()
        assert d["requests"][0]["note"] == "已排期入库" and d["requests"][0]["reviewed_at"]
        # 重复审核 409；非法 action 400
        assert client.post(f"/api/saas/console/factor-requests/{rid}/review",
                           json={"action": "reject"}, headers=headers).status_code == 409
        # 拒绝流转
        rid2 = self._submit(client, uid=4).get_json()["id"]
        r = client.post(f"/api/saas/console/factor-requests/{rid2}/review",
                        json={"action": "reject", "note": "数据源无此字段"}, headers=headers)
        assert r.get_json()["status"] == "rejected"
        assert client.post(f"/api/saas/console/factor-requests/{rid2}/review",
                           json={"action": "bogus"}, headers=headers).status_code == 400
        # 用户侧可见审核结果
        mine = client.get("/api/saas/factor-requests", headers={"X-User-Id": "4"}).get_json()
        assert mine["requests"][0]["status"] == "rejected"
        # 非法 status 过滤 400
        assert client.get("/api/saas/console/factor-requests?status=bogus", headers=headers).status_code == 400


class TestWorkers:
    def test_online_offline(self, client, app):
        headers, _ = _admin_headers(app)
        d = client.get("/api/saas/console/workers", headers=headers).get_json()
        assert d["workers"] == []
        _create_job(client, uid=2)
        client.post("/api/worker/jobs/claim", json={"worker_id": "w1"}, headers=WORKER_HEADERS)
        d = client.get("/api/saas/console/workers", headers=headers).get_json()
        w = d["workers"][0]
        assert w["name"] == "w1" and w["online"] is True and w["active_jobs"] == 1
        # 心跳停 4 分钟 → 离线
        engine = app.extensions["saas_engine"]
        with engine.begin() as conn:
            conn.execute(text("UPDATE workers SET last_heartbeat_at = now() - interval '4 minutes'"))
        d = client.get("/api/saas/console/workers", headers=headers).get_json()
        assert d["workers"][0]["online"] is False


class TestJobs:
    def test_failed_list_retry_cancel(self, client, app):
        headers, _ = _admin_headers(app)
        job_id = _fail_job(client, uid=2)
        # 失败任务默认列表（含错误摘要）
        d = client.get("/api/saas/console/jobs", headers=headers).get_json()
        j = d["jobs"][0]
        assert j["id"] == job_id and j["status"] == "failed"
        assert j["error_class"] == "strategy_compile_error" and j["error_message"] == "YAML 不合法"
        # 重试：回队 + attempts 清零 + 错误清空
        r = client.post(f"/api/saas/console/jobs/{job_id}/retry", headers=headers)
        assert r.get_json()["status"] == "queued"
        detail = client.get(f"/api/saas/jobs/{job_id}", headers={"X-User-Id": "2"}).get_json()["job"]
        assert detail["status"] == "queued" and detail["attempts"] == 0 and detail["error_message"] is None
        # 重试非终态 409；不存在 409
        assert client.post(f"/api/saas/console/jobs/{job_id}/retry", headers=headers).status_code == 409
        assert client.post("/api/saas/console/jobs/999/retry", headers=headers).status_code == 409
        # 取消排队任务 → canceled；终态再取消 409；重试已取消 → queued
        r = client.post(f"/api/saas/console/jobs/{job_id}/cancel", headers=headers)
        assert r.get_json()["status"] == "canceled"
        assert client.post(f"/api/saas/console/jobs/{job_id}/cancel", headers=headers).status_code == 409
        assert client.post("/api/saas/console/jobs/999/cancel", headers=headers).status_code == 404
        assert client.post(f"/api/saas/console/jobs/{job_id}/retry", headers=headers).get_json()["status"] == "queued"
        # 非法 status 过滤 400
        assert client.get("/api/saas/console/jobs?status=bogus", headers=headers).status_code == 400


class TestConsolePage:
    def test_page_structure_and_no_banned_strings(self, client):
        resp = client.get("/saas/console")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        for marker in ('data-tab="overview"', 'data-tab="users"', 'data-tab="factors"',
                       'data-tab="workers"', 'data-tab="jobs"', "/api/saas/console/overview"):
            assert marker in html
        # 禁链纪律（12 号文档 §7）：SaaS 页面（含管理台自身）不得出现内网端口/旧管理路径字样
        for page in ("/saas/console", "/saas/", "/saas/new", "/saas/login"):
            body = client.get(page).get_data(as_text=True)
            for banned in ("/admin", "factor-admin", "factor-create", "8080", "8081"):
                assert banned not in body, f"{page} 含禁链 {banned}"

    def test_nav_entry_not_injected(self, client):
        # QRE-SAAS-ADMIN-TUNNEL：管理台改 SSH 隧道访问，顶栏不再注入「管理台」入口
        html = client.get("/saas/").get_data(as_text=True)
        assert "管理台" not in html
        # is_admin 是 /api/saas/me|membership 返回给前端的正当字段（会员中心/
        # 配额文案展示需要，2026-11-04 自建会员 UI），JS 引用它不等于注入管理台
        # 入口；真正的约束是 console 链接不得出现在公开页。
        assert "/saas/console" not in html


class TestTierPolicies:
    """N1b/N1c：角色权限参数化（tier_policies 表 + 管理台读写 + 配额检查接入）。"""

    def test_auth_gate(self, client, app):
        assert client.get("/api/saas/console/policies").status_code == 401
        uid = _make_user(app, "13800050003")
        h = {"X-User-Id": str(uid)}
        assert client.get("/api/saas/console/policies", headers=h).status_code == 403

    def test_seed_and_update(self, client, app):
        headers, _ = _admin_headers(app)
        d = client.get("/api/saas/console/policies", headers=headers).get_json()
        assert d["ok"]
        by_tier = {p["tier"]: p for p in d["policies"]}
        # 游客 1 只/5 年/日 1 次；协议夹具中的登录策略显式不限量。
        assert by_tier["guest"]["daily_full_limit"] == 1
        assert by_tier["guest"]["max_codes"] == 1 and by_tier["guest"]["max_days"] == 1826
        assert by_tier["member"]["daily_full_limit"] == 0
        assert by_tier["member"]["max_codes"] == 0 and by_tier["member"]["max_days"] == 0
        assert by_tier["paid"]["daily_full_limit"] == 0
        # 更新 member 日限额 → 生效且入库
        r = client.post("/api/saas/console/policies/member", json={"daily_full_limit": 5}, headers=headers)
        assert r.get_json()["ok"] and r.get_json()["updated"] == ["daily_full_limit"]
        d2 = client.get("/api/saas/console/policies", headers=headers).get_json()
        assert {p["tier"]: p for p in d2["policies"]}["member"]["daily_full_limit"] == 5
        # 校验：非法角色名 / 非法数值 / 空更新
        assert client.post("/api/saas/console/policies/bad name!", json={"daily_full_limit": 1}, headers=headers).status_code == 400
        assert client.post("/api/saas/console/policies/member", json={"daily_full_limit": -1}, headers=headers).status_code == 400
        assert client.post("/api/saas/console/policies/member", json={}, headers=headers).status_code == 400

    def test_member_quota_follows_policy(self, client, app):
        # 改 member 周期限额为 1 → 会员第二次提交被拒；admin 不受限
        headers, admin_uid = _admin_headers(app)
        client.post("/api/saas/console/policies/member", json={"daily_full_limit": 1}, headers=headers)
        uid = _make_user(app, "13800050004")
        h = {"X-User-Id": str(uid)}
        assert _create_job(client, uid=uid).status_code == 200
        r = _create_job(client, uid=uid)
        assert r.status_code == 403 and "本周期" in r.get_json()["error"]
        assert _create_job(client, uid=admin_uid).status_code == 200  # admin 不限
        # 恢复当前登录用户默认 10
        client.post("/api/saas/console/policies/member", json={"daily_full_limit": 10}, headers=headers)

    def test_factor_limits_follow_policy(self, client, app):
        # N4b 接入 N1：管理台把 member 因子上限调低到 5 → 6 因子策略提交即 400；
        # 恢复 20 后同策略放行；0 = 不限
        headers, _ = _admin_headers(app)
        uid = _make_user(app, "13800050005")
        fields = "\n".join(
            f"    f{i}: factors.stock_daily_momentum_close.rsi_14" for i in range(6)
        )
        yaml_text = (
            "experiment:\n  name: t\ndata:\n  market_fields: [close]\n"
            f"  factor_fields:\n{fields}\nsignal:\n  entry: f0 > 0\n"
        )
        client.post("/api/saas/console/policies/member", json={"max_factor_fields": 5}, headers=headers)
        r = _create_job(client, uid=uid, yaml_text=yaml_text)
        assert r.status_code == 400 and "因子数量超限" in r.get_json()["error"]
        # params 透传给 worker 的上限也跟随 policy
        client.post("/api/saas/console/policies/member", json={"max_factor_fields": 20}, headers=headers)
        r2 = _create_job(client, uid=uid, yaml_text=yaml_text)
        assert r2.status_code == 200
        detail = client.get(f"/api/saas/jobs/{r2.get_json()['job_id']}",
                            headers={"X-User-Id": str(uid)}).get_json()["job"]
        assert detail["params"]["_factor_limits"] == {"max_fields": 20, "max_tables": 3}

    def test_overview_guest_stats(self, client, app):
        headers, _ = _admin_headers(app)
        # 造一条游客任务（无 X-User-Id，走 guest 通道：单股 + 2 年内区间）
        r = client.post("/api/saas/jobs", json={
            "yaml": "signal:\n  entry: 'true'\n", "kind": "full",
            "params": {"codes": ["000001"], "start": "2026-01-01", "end": "2026-09-01"},
            "name": "guest-t"})
        assert r.status_code == 200, r.get_json()
        d = client.get("/api/saas/console/overview", headers=headers).get_json()
        assert d["ok"] and d["guests"]["today"] == 1 and d["guests"]["unique_visitors"] == 1

    def test_console_page_has_policies_tab(self, client):
        html = client.get("/saas/console").get_data(as_text=True)
        assert 'data-tab="policies"' in html and "/api/saas/console/policies" in html
        assert 'id="ov-guests"' in html


# --- QRE-SAAS-NL-A2A3 + R-ADMIN-001：管理台同步 NL 限流/缓存（真实生效口径） ---

class TestNlCompileConsole:
    """overview 的 nl 对象必须直接反映执行常量与两表真实计数（R-ADMIN-001：
    管理台展示与执行使用同一权威来源，禁止第二套配置）。"""

    def test_nl_limits_match_execution_constants(self, client, app):
        from quant_research_engine.gui.saas import app as app_mod

        headers, _ = _admin_headers(app)
        d = client.get("/api/saas/console/overview", headers=headers).get_json()
        nl = d["nl"]
        assert nl["guest_daily"] == app_mod.GUEST_NL_DAILY_LIMIT
        assert nl["member_minute"] == app_mod.MEMBER_NL_MINUTE_LIMIT
        assert nl["admin"] == "不限"
        assert nl["cache_version"]

    def test_nl_limits_follow_constant_change(self, client, app, monkeypatch):
        # 单一来源证明：改动执行常量，overview 立即跟随（无第二套配置）
        from quant_research_engine.gui.saas import app as app_mod

        headers, _ = _admin_headers(app)
        monkeypatch.setattr(app_mod, "GUEST_NL_DAILY_LIMIT", 42)
        monkeypatch.setattr(app_mod, "MEMBER_NL_MINUTE_LIMIT", 9)
        d = client.get("/api/saas/console/overview", headers=headers).get_json()
        assert d["nl"]["guest_daily"] == 42
        assert d["nl"]["member_minute"] == 9

    def test_light_job_limit_matches_execution_and_real_count(self, client, app, monkeypatch):
        from quant_research_engine.gui.saas import app as app_mod
        headers, _ = _admin_headers(app)
        monkeypatch.setattr(app_mod, "LIGHT_JOB_MINUTE_LIMIT", 6)
        d = client.get("/api/saas/console/overview", headers=headers).get_json()
        assert d["light_jobs"]["minute_limit"] == 6
        assert d["light_jobs"]["recent_minute"] == 0

    def test_nl_counts_from_tables(self, client, app):
        headers, _ = _admin_headers(app)
        d = client.get("/api/saas/console/overview", headers=headers).get_json()
        assert d["nl"]["rate_limit_rows"] == 0
        assert d["nl"]["rate_limit_hits"] == 0
        assert d["nl"]["cache_entries"] == 0
        assert d["nl"]["cache_hits"] == 0
        engine = app.extensions["saas_engine"]
        with engine.begin() as conn:
            conn.execute(text(
                "INSERT INTO nl_rate_limits (scope, subject_hash, window_start, hits) "
                "VALUES ('guest_daily', 'g', now(), 3), ('member_minute', 'm', now(), 7)"))
            conn.execute(text(
                "INSERT INTO nl_compile_cache "
                "(cache_key, description, result, model, prompt_hash, cache_version, hit_count) "
                "VALUES ('k1', 'd', '{}'::jsonb, 'm', 'p', 'v', 5), "
                "('k2', 'd', '{}'::jsonb, 'm', 'p', 'v', 2)"))
        d = client.get("/api/saas/console/overview", headers=headers).get_json()
        assert d["nl"]["rate_limit_rows"] == 2
        assert d["nl"]["rate_limit_hits"] == 10
        assert d["nl"]["cache_entries"] == 2
        assert d["nl"]["cache_hits"] == 7

    def test_nl_auth_gate_unchanged(self, client, app):
        assert client.get("/api/saas/console/overview").status_code == 401
        _make_user(app, "13800050001")
        assert client.get("/api/saas/console/overview",
                          headers={"X-User-Id": "1"}).status_code == 403


class TestConsolePageNlCard:
    def test_nl_card_markers(self, client):
        html = client.get("/saas/console").get_data(as_text=True)
        assert 'id="ov-nl"' in html
        assert "自然语言编译" in html
        # 解释走 tip-trigger（R-UI-001：不新增灰色小字备注）
        card = html.split('id="ov-nl"')[0].split('<div class="card">')[-1]
        assert 'class="tip-trigger"' in card and "data-tip=" in card
        assert 'class="opt"' not in card
        # JS 渲染读取 overview 的 nl 字段
        assert "d.nl" in html and "nl.cache_entries" in html
        assert "nl.guest_daily" in html and "nl.member_minute" in html
        # 卡片位于 Worker 资源卡之前
        assert html.index('id="ov-nl"') < html.index('id="ov-worker-res"')


def test_paid_tier_counts_only_large_tasks_in_payment_cycle(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050009')
    engine = app.extensions['saas_engine']
    with engine.begin() as conn:
        conn.execute(text("UPDATE users SET tier='starter',member_since=now() WHERE id=:uid"), {'uid': uid})
    for _ in range(10):
        response = client.post('/api/saas/jobs', json={
            'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full', 'name': 'small',
            'params': {'codes': ['000001.SZ'], 'start': '2025-01-01', 'end': '2025-12-31'}},
            headers={'X-User-Id': str(uid)})
        assert response.status_code == 200
        assert response.get_json()['job_id']
    for expected in (200, 200, 200):
        response = client.post('/api/saas/jobs', json={
            'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full', 'name': 'large',
            'params': {'universe': {'group': 'market', 'key': 'all'},
                       'start': '2020-01-01', 'end': '2025-12-31'}},
            headers={'X-User-Id': str(uid)})
        assert response.status_code == expected, response.get_json()
    response = client.post('/api/saas/jobs', json={
        'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full', 'name': 'large-4',
        'params': {'universe': {'group': 'market', 'key': 'all'},
                   'start': '2020-01-01', 'end': '2025-12-31'}},
        headers={'X-User-Id': str(uid)})
    assert response.status_code == 403
    membership = client.get('/api/saas/membership', headers={'X-User-Id': str(uid)}).get_json()
    assert membership['membership']['tier_label'] == '初级会员'
    assert membership['membership']['daily_full']['used'] == 3
    assert membership['membership']['daily_full']['remaining'] == 0


def test_simulated_membership_payment_is_idempotent_and_scoped(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050010')
    other = _make_user(app, '13800050011')
    headers = {'X-User-Id': str(uid)}
    products = client.get('/api/saas/membership/products').get_json()
    assert products['ok'] and len(products['products']) == 4
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    assert created.status_code == 201
    order_id = created.get_json()['order']['id']
    assert created.get_json()['order']['price_cents'] == 2990
    assert client.get(f'/api/saas/membership/orders/{order_id}', headers={'X-User-Id': str(other)}).status_code == 404
    app.config['SAAS_PAYMENT_SIMULATOR'] = False
    assert client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers).status_code == 404
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    paid = client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers)
    assert paid.status_code == 200 and paid.get_json()['order']['status'] == 'fulfilled'
    engine = app.extensions['saas_engine']
    with engine.connect() as conn:
        user = conn.execute(text('SELECT tier,member_expire_at FROM users WHERE id=:uid'), {'uid': uid}).mappings().one()
        first_expiry = user['member_expire_at']
        assert user['tier'] == 'starter'
    again = client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers)
    assert again.status_code == 200 and again.get_json()['deduped'] is True
    with engine.connect() as conn:
        assert conn.execute(text('SELECT member_expire_at FROM users WHERE id=:uid'), {'uid': uid}).scalar_one() == first_expiry
        assert conn.execute(text('SELECT count(*) FROM payment_events WHERE order_id=:id'), {'id': order_id}).scalar_one() == 2


def test_native_callback_and_query_use_same_idempotent_fulfillment(client, app, monkeypatch):
    uid = _make_user(app, '13800050012')
    headers = {'X-User-Id': str(uid)}
    # NativeClient 在函数内导入，patch 类本身的方法。
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    config = NativeConfig('mch-1','app-1','serial','private','platform','https://example.test/notify')
    monkeypatch.setattr(NativeConfig, 'from_env', classmethod(lambda cls: config))
    monkeypatch.setattr(NativeClient, 'create_order', lambda self, **kwargs: 'weixin://test')
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    assert created.get_json()['code_url'] == 'weixin://test'
    paid = {'out_trade_no': order_id, 'trade_state': 'SUCCESS', 'mchid': 'mch-1',
            'amount': {'total': 2990}, '_event_id': 'event-native-1'}
    monkeypatch.setattr(NativeClient, 'verify_callback', lambda self, body, headers: paid)
    notified = client.post('/api/saas/membership/payments/wechat/notify', data=b'{}')
    assert notified.status_code == 200 and notified.get_json()['status'] == 'fulfilled'
    with app.extensions['saas_engine'].connect() as conn:
        notifications = conn.execute(text(
            "SELECT count(*) FROM payment_events WHERE event_type='notification'"
        )).scalar_one()
    assert notifications == 1
    monkeypatch.setattr(NativeClient, 'query_order', lambda self, order_id: paid)
    queried = client.post(f'/api/saas/membership/orders/{order_id}/query-payment', headers=headers)
    assert queried.status_code == 200 and queried.get_json()['order']['status'] == 'fulfilled'


def test_membership_order_list_is_scoped_to_current_user(client, app):
    uid = _make_user(app, '13800050013')
    other = _make_user(app, '13800050014')
    headers = {'X-User-Id': str(uid)}
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    listed = client.get('/api/saas/membership/orders', headers=headers)
    assert listed.status_code == 200
    assert [o['id'] for o in listed.get_json()['orders']] == [order_id]
    hidden = client.get('/api/saas/membership/orders', headers={'X-User-Id': str(other)})
    assert hidden.get_json()['orders'] == []


def test_simulated_refund_revokes_entitlement_and_downgrades(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050015')
    headers = {'X-User-Id': str(uid)}
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    assert client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers).status_code == 200
    refunded = client.post(f'/api/saas/membership/orders/{order_id}/simulate-refund', headers=headers)
    assert refunded.status_code == 200 and refunded.get_json()['order']['status'] == 'refunded'
    engine = app.extensions['saas_engine']
    with engine.connect() as conn:
        user = conn.execute(text('SELECT tier FROM users WHERE id=:uid'), {'uid': uid}).scalar_one()
        entitlement = conn.execute(text('SELECT status FROM membership_entitlements WHERE order_id=:id'), {'id': order_id}).scalar_one()
        events = conn.execute(text("SELECT count(*) FROM payment_events WHERE order_id=:id AND event_type='refunded'"), {'id': order_id}).scalar_one()
    assert user == 'member' and entitlement == 'revoked' and events == 1
    again = client.post(f'/api/saas/membership/orders/{order_id}/simulate-refund', headers=headers)
    assert again.status_code == 200 and again.get_json()['deduped'] is True


def test_native_order_failure_closes_local_order_without_payment(client, app, monkeypatch):
    from sqlalchemy import text
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    uid = _make_user(app, '13800050024')
    headers = {'X-User-Id': str(uid)}
    config = NativeConfig('mch-1', 'app-1', 'serial', 'private', 'platform', 'https://example.test/notify')
    monkeypatch.setattr(NativeConfig, 'from_env', classmethod(lambda cls: config))
    def fail_order(self, **kwargs):
        raise RuntimeError('synthetic channel failure')
    monkeypatch.setattr(NativeClient, 'create_order', fail_order)
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    assert created.status_code == 502
    with app.extensions['saas_engine'].connect() as conn:
        order = conn.execute(text('SELECT status FROM membership_orders ORDER BY created_at DESC LIMIT 1')).scalar_one()
        events = conn.execute(text("SELECT count(*) FROM payment_events WHERE event_type='channel_order_failed'")).scalar_one()
    assert order == 'closed' and events == 1


def test_expired_pending_order_cannot_be_paid(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050018')
    headers = {'X-User-Id': str(uid)}
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE membership_orders SET created_at=now()-interval '31 minutes',expires_at=now()-interval '1 second' WHERE id=:id"), {'id': order_id})
    detail = client.get(f'/api/saas/membership/orders/{order_id}', headers=headers)
    assert detail.get_json()['order']['status'] == 'expired'
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    assert client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers).status_code == 409


def test_close_pending_order_is_idempotent(client, app):
    uid = _make_user(app, '13800050019')
    headers = {'X-User-Id': str(uid)}
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    closed = client.post(f'/api/saas/membership/orders/{order_id}/close', headers=headers)
    assert closed.status_code == 200 and closed.get_json()['order']['status'] == 'closed'
    again = client.post(f'/api/saas/membership/orders/{order_id}/close', headers=headers)
    assert again.status_code == 200 and again.get_json()['deduped'] is True
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    assert client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers).status_code == 409


def test_retry_fulfillment_recovers_paid_order_without_extending_twice(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050020')
    headers = {'X-User-Id': str(uid)}
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE membership_orders SET status='paid',paid_at=now() WHERE id=:id"), {'id': order_id})
    recovered = client.post(f'/api/saas/membership/orders/{order_id}/retry-fulfillment', headers=headers)
    assert recovered.status_code == 200 and recovered.get_json()['order']['status'] == 'fulfilled'
    with app.extensions['saas_engine'].connect() as conn:
        expiry = conn.execute(text('SELECT member_expire_at FROM users WHERE id=:uid'), {'uid': uid}).scalar_one()
    again = client.post(f'/api/saas/membership/orders/{order_id}/retry-fulfillment', headers=headers)
    assert again.get_json()['deduped'] is True
    with app.extensions['saas_engine'].connect() as conn:
        assert conn.execute(text('SELECT member_expire_at FROM users WHERE id=:uid'), {'uid': uid}).scalar_one() == expiry


def test_second_membership_order_extends_current_expiry(client, app):
    from datetime import timedelta
    from sqlalchemy import text
    uid = _make_user(app, '13800050021')
    headers = {'X-User-Id': str(uid)}
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    for _ in range(2):
        created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
        order_id = created.get_json()['order']['id']
        assert client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers).status_code == 200
    with app.extensions['saas_engine'].connect() as conn:
        expiry = conn.execute(text('SELECT member_expire_at FROM users WHERE id=:uid'), {'uid': uid}).scalar_one()
        orders = conn.execute(text('SELECT count(*) FROM membership_orders WHERE user_id=:uid'), {'uid': uid}).scalar_one()
    assert orders == 2
    assert expiry > __import__('datetime').datetime.now(expiry.tzinfo) + timedelta(days=55)


def test_membership_ops_counts_orders_and_entitlements(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050016')
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    headers = {'X-User-Id': str(uid)}
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    client.post(f"/api/saas/membership/orders/{created.get_json()['order']['id']}/simulate-pay", headers=headers)
    ops = client.get('/api/saas/console/overview', headers={'X-User-Id': '1'}).get_json()
    # 管理员工具的账号权限由专项用例覆盖；这里直接验证同源聚合函数。
    from quant_research_engine.gui.saas.app import _membership_ops_view
    view = _membership_ops_view(app.extensions['saas_engine'])
    assert view == {'orders': 1, 'fulfilled': 1, 'refunded': 0, 'active_entitlements': 1,
                    'pending': 0, 'expired': 0, 'closed': 0, 'reconciliation_issues': 0,
                    'launch_subscriptions': 0, 'single_run_active': 0, 'single_run_consumed': 0}


def test_admin_reconciliation_recovers_paid_order_and_is_idempotent(client, app, monkeypatch):
    from sqlalchemy import text
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    uid = _make_user(app, '13800050022')
    headers = {'X-User-Id': str(uid)}
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE membership_orders SET channel='native',status='paid',paid_at=now() WHERE id=:id"), {'id': order_id})
        conn.execute(text("UPDATE users SET role='admin' WHERE id=:uid"), {'uid': uid})
    config = NativeConfig('mch-1', 'app-1', 'serial', 'private', 'platform', 'https://example.test/notify')
    monkeypatch.setattr(NativeConfig, 'from_env', classmethod(lambda cls: config))
    monkeypatch.setattr(NativeClient, 'query_order', lambda self, oid: {
        'out_trade_no': oid, 'trade_state': 'SUCCESS', 'mchid': 'mch-1', 'amount': {'total': 2990}})
    recovered = client.post('/api/saas/console/payments/reconcile', headers=headers)
    assert recovered.status_code == 200 and recovered.get_json()['recovered'] == 1
    again = client.post('/api/saas/console/payments/reconcile', headers=headers)
    assert again.status_code == 200 and again.get_json()['recovered'] == 0


def test_reconciliation_amount_mismatch_opens_issue_without_fulfillment(client, app, monkeypatch):
    from sqlalchemy import text
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    uid = _make_user(app, '13800050023')
    headers = {'X-User-Id': str(uid)}
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE membership_orders SET channel='native' WHERE id=:id"), {'id': order_id})
        conn.execute(text("UPDATE users SET role='admin' WHERE id=:uid"), {'uid': uid})
    config = NativeConfig('mch-1', 'app-1', 'serial', 'private', 'platform', 'https://example.test/notify')
    monkeypatch.setattr(NativeConfig, 'from_env', classmethod(lambda cls: config))
    monkeypatch.setattr(NativeClient, 'query_order', lambda self, oid: {
        'out_trade_no': oid, 'trade_state': 'SUCCESS', 'mchid': 'mch-1', 'amount': {'total': 1}})
    result = client.post('/api/saas/console/payments/reconcile', headers=headers)
    assert result.status_code == 200 and result.get_json()['issues'] == 1
    with app.extensions['saas_engine'].connect() as conn:
        assert conn.execute(text('SELECT status FROM membership_orders WHERE id=:id'), {'id': order_id}).scalar_one() == 'pending'
        assert conn.execute(text("SELECT count(*) FROM payment_reconciliation_issues WHERE order_id=:id AND resolved_at IS NULL"), {'id': order_id}).scalar_one() == 1


def test_expired_paid_tier_cannot_start_new_large_task(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050017')
    engine = app.extensions['saas_engine']
    with engine.begin() as conn:
        conn.execute(text("UPDATE users SET tier='starter',member_since=now()-interval '40 days',member_expire_at=now()-interval '1 second' WHERE id=:uid"), {'uid': uid})
        conn.execute(text("UPDATE tier_policies SET max_codes=10,max_days=3653,max_factor_fields=3 WHERE tier='member'"))
    app.extensions.setdefault('tier_policy_cache', {}).clear()
    response = client.post('/api/saas/jobs', json={
        'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full', 'name': 'expired',
        'params': {'universe': {'group': 'market', 'key': 'all'}, 'start': '2020-01-01', 'end': '2025-12-31'}},
        headers={'X-User-Id': str(uid)})
    assert response.status_code == 403
    assert '未开放' in response.get_json()['error']


def test_nl_quality_api_uses_real_compile_events(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050025')
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE users SET role='admin' WHERE id=:uid"), {'uid': uid})
        conn.execute(text("INSERT INTO nl_compile_events (ok,cache_hit,error_class,scope) VALUES (true,false,null,'member'),(false,false,'invalid_yaml','member')"))
    response = client.get('/api/saas/console/nl-quality', headers={'X-User-Id': str(uid)})
    assert response.status_code == 200
    data = response.get_json()
    assert data['total'] == 2 and data['success_rate'] == 0.5
    assert data['top_failures'][0]['error_class'] == 'invalid_yaml'
    assert len(data['daily']) == 1


def test_membership_launch_notification_is_idempotent_and_counted(client, app):
    uid = _make_user(app, '13800050026')
    headers = {'X-User-Id': str(uid)}
    first = client.post('/api/saas/membership/notify', headers=headers)
    again = client.post('/api/saas/membership/notify', headers=headers)
    assert first.status_code == 201 and first.get_json()['subscribed'] is True
    assert again.status_code == 200 and again.get_json()['deduped'] is True
    from quant_research_engine.gui.saas.app import _membership_ops_view
    assert _membership_ops_view(app.extensions['saas_engine'])['launch_subscriptions'] == 1


def _buy_single_run(client, app, uid):
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    headers = {'X-User-Id': str(uid)}
    created = client.post('/api/saas/membership/orders', json={'sku': 'single_full'}, headers=headers)
    assert created.status_code == 201, created.get_json()
    order_id = created.get_json()['order']['id']
    paid = client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers)
    assert paid.status_code == 200, paid.get_json()
    return order_id


def test_single_full_backtest_purchase_grants_independent_credit(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050027')
    products = client.get('/api/saas/membership/products').get_json()['products']
    single = next(p for p in products if p['sku'] == 'single_full')
    assert single['price_cents'] == 990 and single['days'] == 0
    assert single['available'] is True
    order_id = _buy_single_run(client, app, uid)
    with app.extensions['saas_engine'].connect() as conn:
        user = conn.execute(text('SELECT tier,member_expire_at FROM users WHERE id=:uid'), {'uid': uid}).mappings().one()
        entitlement = conn.execute(text(
            "SELECT status,ends_at FROM membership_entitlements WHERE order_id=:oid"
        ), {'oid': order_id}).mappings().one()
    assert user['tier'] == 'member' and user['member_expire_at'] is None
    assert entitlement['status'] == 'active' and entitlement['ends_at'] is None
    membership = client.get('/api/saas/membership', headers={'X-User-Id': str(uid)}).get_json()['membership']
    assert membership['single_run']['remaining'] == 1


def test_single_run_bypasses_scope_and_cycle_once_without_su(client, app):
    from sqlalchemy import text
    from quant_research_engine.gui.saas import metering
    uid = _make_user(app, '13800050028')
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text(
            "UPDATE tier_policies SET daily_full_limit=10,max_codes=10,max_days=3653 WHERE tier='member'"
        ))
    app.extensions.setdefault('tier_policy_cache', {}).clear()
    order_id = _buy_single_run(client, app, uid)
    headers = {'X-User-Id': str(uid)}
    payload = {
        'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full', 'name': 'single-full',
        'params': {'universe': {'group': 'market', 'key': 'all'},
                   'start': '2005-01-01', 'end': '2025-12-31'},
        'idempotency_key': 'single-run-only-once',
    }
    response = client.post('/api/saas/jobs', json=payload, headers=headers)
    assert response.status_code == 200, response.get_json()
    job_id = response.get_json()['job_id']
    assert response.get_json()['single_run']['order_id'] == order_id
    replay = client.post('/api/saas/jobs', json=payload, headers=headers)
    assert replay.status_code == 200 and replay.get_json()['deduped'] is True
    with app.extensions['saas_engine'].connect() as conn:
        job = conn.execute(text(
            'SELECT quota_pool,entitlement_order_id FROM jobs WHERE id=:jid'
        ), {'jid': job_id}).mappings().one()
        entitlement = conn.execute(text(
            'SELECT status,consumed_job_id FROM membership_entitlements WHERE order_id=:oid'
        ), {'oid': order_id}).mappings().one()
        assert job['quota_pool'] == 'single' and job['entitlement_order_id'] == order_id
        assert entitlement['status'] == 'consumed' and entitlement['consumed_job_id'] == job_id
        metering.record_shadow_usage(
            conn, {'id': job_id, 'user_id': uid, 'quota_pool': 'single',
                   'params': payload['params']},
            {'date_start': '2005-01-01', 'date_end': '2025-12-31', 'symbol_count': 5201},
            payload['yaml'],
        )
        assert conn.execute(text('SELECT count(*) FROM backtest_usage WHERE job_id=:jid'), {'jid': job_id}).scalar_one() == 0
    membership = client.get('/api/saas/membership', headers=headers).get_json()['membership']
    assert membership['daily_full']['used'] == 0
    assert membership['single_run']['remaining'] == 0
    second = client.post('/api/saas/jobs', json={**payload, 'idempotency_key': 'no-credit-left'}, headers=headers)
    assert second.status_code == 403
    from quant_research_engine.gui.saas.app import _membership_ops_view
    ops = _membership_ops_view(app.extensions['saas_engine'])
    assert ops['single_run_active'] == 0 and ops['single_run_consumed'] == 1


def test_single_run_is_used_when_normal_cycle_is_exhausted(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050031')
    _buy_single_run(client, app, uid)
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text(
            "UPDATE tier_policies SET daily_full_limit=1,max_codes=0,max_days=0 WHERE tier='member'"
        ))
    app.extensions.setdefault('tier_policy_cache', {}).clear()
    headers = {'X-User-Id': str(uid)}
    payload = {'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full',
               'params': {'codes': ['000001.SZ'], 'start': '2025-01-01', 'end': '2025-12-31'}}
    first = client.post('/api/saas/jobs', json={**payload, 'name': 'cycle-first'}, headers=headers)
    assert first.status_code == 200 and 'single_run' not in first.get_json()
    second = client.post('/api/saas/jobs', json={**payload, 'name': 'single-second'}, headers=headers)
    assert second.status_code == 200 and second.get_json()['single_run']['remaining'] == 0
    third = client.post('/api/saas/jobs', json={**payload, 'name': 'blocked-third'}, headers=headers)
    assert third.status_code == 403
    membership = client.get('/api/saas/membership', headers=headers).get_json()['membership']
    assert membership['daily_full']['used'] == 1
    assert membership['single_run'] == {'remaining': 0, 'consumed': 1}


def test_single_run_can_cover_any_scope_but_normal_quota_has_priority(client, app):
    uid = _make_user(app, '13800050029')
    _buy_single_run(client, app, uid)
    headers = {'X-User-Id': str(uid)}
    response = client.post('/api/saas/jobs', json={
        'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full', 'name': 'ordinary-small',
        'params': {'codes': ['000001.SZ'], 'start': '2025-01-01', 'end': '2025-12-31'}}, headers=headers)
    assert response.status_code == 200
    assert 'single_run' not in response.get_json()
    membership = client.get('/api/saas/membership', headers=headers).get_json()['membership']
    assert membership['single_run']['remaining'] == 1


def test_single_run_refund_preserves_membership_and_used_credit_is_not_refundable(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050030', tier='starter')
    headers = {'X-User-Id': str(uid)}
    unused_order = _buy_single_run(client, app, uid)
    refunded = client.post(f'/api/saas/membership/orders/{unused_order}/simulate-refund', headers=headers)
    assert refunded.status_code == 200
    with app.extensions['saas_engine'].connect() as conn:
        assert conn.execute(text('SELECT tier FROM users WHERE id=:uid'), {'uid': uid}).scalar_one() == 'starter'
    used_order = _buy_single_run(client, app, uid)
    # 将会员档临时设为一年范围，确保长区间只能由单次权益放行。
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE tier_policies SET max_days=3653 WHERE tier='starter'"))
    app.extensions.setdefault('tier_policy_cache', {}).clear()
    used = client.post('/api/saas/jobs', json={
        'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full', 'name': 'paid-tier-scope',
        'params': {'codes': ['000001.SZ'], 'start': '2005-01-01', 'end': '2025-12-31'}}, headers=headers)
    assert used.status_code == 200, used.get_json()
    assert used.get_json()['single_run']['order_id'] == used_order
    with app.extensions['saas_engine'].connect() as conn:
        assert conn.execute(text(
            "SELECT status FROM membership_entitlements WHERE order_id=:oid"
        ), {'oid': used_order}).scalar_one() == 'consumed'
    consumed_refund = client.post(f'/api/saas/membership/orders/{used_order}/simulate-refund', headers=headers)
    assert consumed_refund.status_code == 409
    with app.extensions['saas_engine'].connect() as conn:
        assert conn.execute(text('SELECT tier FROM users WHERE id=:uid'), {'uid': uid}).scalar_one() == 'starter'


def test_payment_order_creation_requires_explicit_enable_and_allowlist(client, app):
    uid = _make_user(app, '13800050040')
    headers = {'X-User-Id': str(uid)}
    app.config['QRE_PAYMENT_ENABLED'] = '0'
    app.config['QRE_PAYMENT_ALLOWED_USER_IDS'] = str(uid)
    disabled = client.post('/api/saas/membership/orders', json={'sku': 'single_full'}, headers=headers)
    assert disabled.status_code == 403
    assert disabled.get_json()['code'] == 'payment_disabled'

    app.config['QRE_PAYMENT_ENABLED'] = '1'
    app.config['QRE_PAYMENT_ALLOWED_USER_IDS'] = ''
    not_allowed = client.post('/api/saas/membership/orders', json={'sku': 'single_full'}, headers=headers)
    assert not_allowed.status_code == 403
    assert not_allowed.get_json()['code'] == 'payment_not_allowed'

    app.config['QRE_PAYMENT_ALLOWED_USER_IDS'] = str(uid)
    allowed = client.post('/api/saas/membership/orders', json={'sku': 'single_full'}, headers=headers)
    assert allowed.status_code == 201


def test_payment_products_expose_only_scoped_purchase_state(client, app):
    uid = _make_user(app, '13800050041')
    app.config['QRE_PAYMENT_ENABLED'] = '1'
    app.config['QRE_PAYMENT_ALLOWED_USER_IDS'] = str(uid)
    own = client.get('/api/saas/membership/products', headers={'X-User-Id': str(uid)}).get_json()
    assert own['payment']['enabled'] is True
    assert own['payment']['can_purchase'] is True
    assert 'allowed_user_ids' not in own['payment']
    assert all('can_purchase' in product for product in own['products'])
    other = _make_user(app, '13800050042')
    denied = client.get('/api/saas/membership/products', headers={'X-User-Id': str(other)}).get_json()
    assert denied['payment']['can_purchase'] is False


def test_payment_console_uses_same_gate_source(client, app):
    from quant_research_engine.gui.saas.payments import payment_console_view
    app.config['QRE_PAYMENT_ENABLED'] = '1'
    app.config['QRE_PAYMENT_ALLOWED_USER_IDS'] = '11, 12,11'
    assert payment_console_view(app) == {
        'enabled': True, 'allowed_users': 2, 'scope': 'allowlist', 'native_configured': False,
    }


def test_payment_console_template_displays_live_gate():
    from pathlib import Path
    template = Path('src/quant_research_engine/gui/saas/templates/console.html').read_text()
    assert 'renderPaymentAccess(d.payment_access' in template
    assert '支付灰度' in template
    assert '内测白名单' in template
    assert 'Native配置' in template


def test_native_order_contains_local_qr_data(client, app, monkeypatch):
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    uid = _make_user(app, '13800050043')
    config = NativeConfig('mch-1', 'app-1', 'serial', 'private', 'platform', 'https://example.test/notify')
    monkeypatch.setattr(NativeConfig, 'from_env', classmethod(lambda cls: config))
    monkeypatch.setattr(NativeClient, 'create_order', lambda self, **kwargs: 'weixin://paid-beta-order')
    created = client.post('/api/saas/membership/orders', json={'sku': 'single_full'},
                          headers={'X-User-Id': str(uid)})
    payload = created.get_json()
    assert created.status_code == 201
    assert payload['code_url'] == 'weixin://paid-beta-order'
    assert payload['qr_code_data_uri'].startswith('data:image/svg+xml;base64,')


def test_paid_order_records_current_terms_acceptance(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050044')
    app.config['QRE_PAYMENT_TERMS_VERSION'] = '2026-12-16'
    headers = {'X-User-Id': str(uid)}
    missing = client.post('/api/saas/membership/orders', json={'sku': 'single_full'}, headers=headers)
    assert missing.status_code == 400
    assert missing.get_json()['code'] == 'terms_required'
    accepted = client.post('/api/saas/membership/orders', json={
        'sku': 'single_full', 'accepted_terms': True}, headers=headers)
    assert accepted.status_code == 201
    with app.extensions['saas_engine'].connect() as conn:
        row = conn.execute(text(
            "SELECT terms_version,accepted_terms_at IS NOT NULL AS accepted FROM membership_orders"
        )).mappings().one()
    assert row['terms_version'] == '2026-12-16' and row['accepted'] is True


def test_native_refund_uses_server_side_order_amounts(monkeypatch):
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    calls = []
    class Response:
        status_code = 200
        def json(self):
            return {'refund_id': 'channel-refund-1', 'status': 'PROCESSING'}
    class Session:
        def request(self, method, url, **kwargs):
            calls.append((method, url, kwargs))
            return Response()
    config = NativeConfig('mch-1', 'app-1', 'serial', 'private', 'platform', 'https://example.test/notify')
    monkeypatch.setattr(NativeClient, '_authorization', lambda self, method, path, body: 'signed')
    client = NativeClient(config, session=Session())
    result = client.create_refund(order_id='order-1', refund_id='refund-1', amount=2990, total=2990)
    assert result['refund_id'] == 'channel-refund-1'
    method, url, kwargs = calls[0]
    assert method == 'POST' and url.endswith('/v3/refund/domestic/refunds')
    assert kwargs['data']
    import json
    body = json.loads(kwargs['data'])
    assert body['out_trade_no'] == 'order-1' and body['out_refund_no'] == 'refund-1'
    assert body['amount'] == {'refund': 2990, 'total': 2990, 'currency': 'CNY'}
    client.query_refund('refund-1')
    assert calls[1][1].endswith('/v3/refund/domestic/refunds/refund-1')


def test_native_refund_revokes_only_after_channel_success(client, app, monkeypatch):
    from sqlalchemy import text
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    uid = _make_user(app, '13800050045')
    headers = {'X-User-Id': str(uid)}
    config = NativeConfig('mch-1', 'app-1', 'serial', 'private', 'platform', 'https://example.test/notify')
    monkeypatch.setattr(NativeConfig, 'from_env', classmethod(lambda cls: config))
    monkeypatch.setattr(NativeClient, 'create_order', lambda self, **kwargs: 'weixin://refund-order')
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers)
    monkeypatch.setattr(NativeClient, 'create_refund', lambda self, **kwargs: {
        'refund_id': 'channel-refund-2', 'status': 'PROCESSING'})
    requested = client.post(f'/api/saas/membership/orders/{order_id}/refund', headers=headers)
    assert requested.status_code == 200
    assert requested.get_json()['refund']['status'] == 'PROCESSING'
    with app.extensions['saas_engine'].connect() as conn:
        assert conn.execute(text('SELECT status FROM membership_orders WHERE id=:id'), {'id': order_id}).scalar_one() == 'refund_pending'
        assert conn.execute(text('SELECT tier FROM users WHERE id=:uid'), {'uid': uid}).scalar_one() == 'starter'
    monkeypatch.setattr(NativeClient, 'query_refund', lambda self, refund_id: {
        'refund_id': 'channel-refund-2', 'out_trade_no': order_id,
        'status': 'SUCCESS', 'amount': {'refund': 2990, 'total': 2990}})
    completed = client.post(f'/api/saas/membership/orders/{order_id}/refund/query', headers=headers)
    assert completed.status_code == 200
    assert completed.get_json()['order']['status'] == 'refunded'
    with app.extensions['saas_engine'].connect() as conn:
        assert conn.execute(text('SELECT tier FROM users WHERE id=:uid'), {'uid': uid}).scalar_one() == 'member'
        assert conn.execute(text("SELECT status FROM membership_entitlements WHERE order_id=:id"), {'id': order_id}).scalar_one() == 'revoked'
    again = client.post(f'/api/saas/membership/orders/{order_id}/refund/query', headers=headers)
    assert again.status_code == 200 and again.get_json()['deduped'] is True


def test_failed_single_run_restores_same_entitlement_once(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050046')
    order_id = _buy_single_run(client, app, uid)
    headers = {'X-User-Id': str(uid)}
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE tier_policies SET max_days=3653 WHERE tier='member'"))
    app.extensions.setdefault('tier_policy_cache', {}).clear()
    created = client.post('/api/saas/jobs', json={
        'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full', 'name': 'single-restore',
        'params': {'universe': {'group': 'market', 'key': 'all'},
                   'start': '2005-01-01', 'end': '2025-12-31'}}, headers=headers)
    job_id = created.get_json()['job_id']
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE jobs SET status='failed' WHERE id=:id"), {'id': job_id})
    listed = client.get('/api/saas/membership/orders', headers=headers).get_json()['orders']
    assert listed[0]['can_restore_single'] is True
    restored = client.post(f'/api/saas/membership/orders/{order_id}/restore-single-run', headers=headers)
    assert restored.status_code == 200 and restored.get_json()['restored'] is True, restored.get_json()
    with app.extensions['saas_engine'].connect() as conn:
        row = conn.execute(text(
            "SELECT status,consumed_at,consumed_job_id FROM membership_entitlements WHERE order_id=:id"
        ), {'id': order_id}).mappings().one()
    assert row['status'] == 'active' and row['consumed_at'] is None and row['consumed_job_id'] is None
    again = client.post(f'/api/saas/membership/orders/{order_id}/restore-single-run', headers=headers)
    assert again.status_code == 200 and again.get_json()['deduped'] is True


def test_completed_single_run_cannot_be_restored(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050047')
    order_id = _buy_single_run(client, app, uid)
    headers = {'X-User-Id': str(uid)}
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE tier_policies SET max_days=3653 WHERE tier='member'"))
    app.extensions.setdefault('tier_policy_cache', {}).clear()
    created = client.post('/api/saas/jobs', json={
        'yaml': "signal:\n  entry: 'true'\n", 'kind': 'full', 'name': 'single-complete',
        'params': {'universe': {'group': 'market', 'key': 'all'},
                   'start': '2005-01-01', 'end': '2025-12-31'}}, headers=headers)
    job_id = created.get_json()['job_id']
    with app.extensions['saas_engine'].begin() as conn:
        conn.execute(text("UPDATE jobs SET status='completed' WHERE id=:id"), {'id': job_id})
    response = client.post(f'/api/saas/membership/orders/{order_id}/restore-single-run', headers=headers)
    assert response.status_code == 409


def test_refunding_one_renewal_preserves_other_active_membership(client, app):
    from sqlalchemy import text
    uid = _make_user(app, '13800050048')
    headers = {'X-User-Id': str(uid)}
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    orders = []
    for _ in range(2):
        created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
        order_id = created.get_json()['order']['id']
        client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers)
        orders.append(order_id)
    with app.extensions['saas_engine'].connect() as conn:
        before = conn.execute(text('SELECT member_expire_at FROM users WHERE id=:uid'), {'uid': uid}).scalar_one()
    refunded = client.post(f'/api/saas/membership/orders/{orders[0]}/simulate-refund', headers=headers)
    assert refunded.status_code == 200
    with app.extensions['saas_engine'].connect() as conn:
        row = conn.execute(text('SELECT tier,member_expire_at FROM users WHERE id=:uid'), {'uid': uid}).mappings().one()
    assert row['tier'] == 'starter' and row['member_expire_at'] == before


def test_late_payment_callback_cannot_reactivate_refunded_order(client, app, monkeypatch):
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    uid = _make_user(app, '13800050049')
    headers = {'X-User-Id': str(uid)}
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers)
    client.post(f'/api/saas/membership/orders/{order_id}/simulate-refund', headers=headers)
    config = NativeConfig('mch-1', 'app-1', 'serial', 'private', 'platform', 'https://example.test/notify')
    monkeypatch.setattr(NativeConfig, 'from_env', classmethod(lambda cls: config))
    monkeypatch.setattr(NativeClient, 'verify_callback', lambda self, body, headers: {
        'out_trade_no': order_id, 'trade_state': 'SUCCESS', 'mchid': 'mch-1', 'amount': {'total': 2990}})
    response = client.post('/api/saas/membership/payments/wechat/notify', data=b'{}')
    assert response.status_code == 200 and response.get_json()['status'] == 'refunded'
    with app.extensions['saas_engine'].connect() as conn:
        from sqlalchemy import text
        assert conn.execute(text('SELECT status FROM membership_orders WHERE id=:id'), {'id': order_id}).scalar_one() == 'refunded'
        assert conn.execute(text('SELECT tier FROM users WHERE id=:uid'), {'uid': uid}).scalar_one() == 'member'


def test_refund_request_failure_can_retry_same_refund(client, app, monkeypatch):
    from sqlalchemy import text
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    uid = _make_user(app, '13800050050')
    headers = {'X-User-Id': str(uid)}
    config = NativeConfig('mch-1', 'app-1', 'serial', 'private', 'platform', 'https://example.test/notify')
    monkeypatch.setattr(NativeConfig, 'from_env', classmethod(lambda cls: config))
    monkeypatch.setattr(NativeClient, 'create_order', lambda self, **kwargs: 'weixin://refund-retry')
    app.config['SAAS_PAYMENT_SIMULATOR'] = True
    created = client.post('/api/saas/membership/orders', json={'sku': 'starter'}, headers=headers)
    order_id = created.get_json()['order']['id']
    client.post(f'/api/saas/membership/orders/{order_id}/simulate-pay', headers=headers)
    attempts = []
    def flaky(self, **kwargs):
        attempts.append(kwargs['refund_id'])
        if len(attempts) == 1:
            raise RuntimeError('temporary failure')
        return {'refund_id': 'channel-refund-retry', 'status': 'PROCESSING'}
    monkeypatch.setattr(NativeClient, 'create_refund', flaky)
    failed = client.post(f'/api/saas/membership/orders/{order_id}/refund', headers=headers)
    assert failed.status_code == 502
    with app.extensions['saas_engine'].connect() as conn:
        assert conn.execute(text('SELECT status FROM membership_orders WHERE id=:id'), {'id': order_id}).scalar_one() == 'fulfilled'
        assert conn.execute(text('SELECT status FROM refunds WHERE order_id=:id'), {'id': order_id}).scalar_one() == 'ERROR'
    retry = client.post(f'/api/saas/membership/orders/{order_id}/refund', headers=headers)
    assert retry.status_code == 200 and retry.get_json()['refund']['status'] == 'PROCESSING'
    assert len(set(attempts)) == 1


def test_pending_native_order_can_restore_qr_after_reload(client, app, monkeypatch):
    from sqlalchemy import text
    from quant_research_engine.gui.saas.wechat_native import NativeClient, NativeConfig
    uid = _make_user(app, '13800050051')
    other = _make_user(app, '13800050052')
    config = NativeConfig('mch-1', 'app-1', 'serial', 'private', 'platform', 'https://example.test/notify')
    monkeypatch.setattr(NativeConfig, 'from_env', classmethod(lambda cls: config))
    monkeypatch.setattr(NativeClient, 'create_order', lambda self, **kwargs: 'weixin://reload-order')
    created = client.post('/api/saas/membership/orders', json={'sku': 'single_full'},
                          headers={'X-User-Id': str(uid)})
    order_id = created.get_json()['order']['id']
    with app.extensions['saas_engine'].connect() as conn:
        assert conn.execute(text(
            'SELECT payment_code_url FROM membership_orders WHERE id=:id'
        ), {'id': order_id}).scalar_one() == 'weixin://reload-order'
    detail = client.get(f'/api/saas/membership/orders/{order_id}', headers={'X-User-Id': str(uid)})
    assert detail.status_code == 200
    assert detail.get_json()['qr_code_data_uri'].startswith('data:image/svg+xml;base64,')
    denied = client.get(f'/api/saas/membership/orders/{order_id}', headers={'X-User-Id': str(other)})
    assert denied.status_code == 404 and 'qr_code_data_uri' not in denied.get_json()
