"""分钟级回测「仅做 UI/结构建设页，不真实上线」契约测试（用户 2026-12-24 最新决定）。"""

from __future__ import annotations

import subprocess
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app

SAMPLE_MIN_YAML = """experiment:
  name: minute_test_strategy
data:
  market_fields: [open, high, low, close, vol, amount]
signal:
  entry: "close.ewm(span=5).mean() > close.ewm(span=20).mean()"
  exit: "close.ewm(span=5).mean() < close.ewm(span=20).mean()"
"""


def _psql(db: str, *args: str):
    return subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", *args],
                          check=True, capture_output=True, text=True)


@pytest.fixture(scope="module")
def saas_db():
    db = f"qre_min_closed_{uuid.uuid4().hex[:8]}"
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
        QRE_MINUTE_BACKTEST_ENABLED="1",  # 即使误配开关为 1 也必须硬关闭真实分钟回测
    )
    yield app
    from quant_research_engine.gui.saas.app import _get_engine
    _get_engine(app).dispose()


@pytest.fixture(autouse=True)
def _clean(app):
    from quant_research_engine.gui.saas.app import _get_engine
    engine = _get_engine(app)
    for table in ("results", "jobs", "strategies", "users"):
        try:
            with engine.begin() as conn:
                conn.execute(text(f"TRUNCATE {table} RESTART IDENTITY CASCADE"))
        except Exception:
            pass
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO users (id, phone, tier, role, status) VALUES (1, '13800000001', 'diamond', 'user', 'active')"))


def test_minute_and_tick_hard_closed_for_all_users_even_with_switch_on(app):
    body = {"yaml": SAMPLE_MIN_YAML, "kind": "full", "name": "分钟尝试",
            "params": {"timeframe": "1m", "mode": "batch", "codes": ["600519.SH"],
                       "start": "2026-11-01", "end": "2026-11-05", "initial_cash": 200000}}
    with app.test_client() as c:
        # 未登录、普通用户、admin 角色（id=1 此处为 diamond user；admin 也一并测）一律 403 建设中、0 写库
        r1 = c.post("/api/saas/jobs", json=body)
        assert r1.status_code == 403 and r1.get_json().get("code") == "minute_under_construction"
        r2 = c.post("/api/saas/jobs", json=body, headers={"X-User-Id": "1"})
        assert r2.status_code == 403 and r2.get_json().get("code") == "minute_under_construction"
        # 冒烟入口同样拦截（不会进入 smoke-review 真实执行链）
        b_smoke = dict(body, kind="smoke")
        r3 = c.post("/api/saas/jobs", json=b_smoke, headers={"X-User-Id": "1"})
        assert r3.status_code == 403 and r3.get_json().get("code") == "minute_under_construction"
        # tick 与 5m 仍明确拒绝
        for tf in ("tick", "5m"):
            bb = {"yaml": SAMPLE_MIN_YAML, "kind": "full", "params": {"timeframe": tf, "codes": ["600519.SH"]}}
            assert c.post("/api/saas/jobs", json=bb, headers={"X-User-Id": "1"}).status_code == 400

        from quant_research_engine.gui.saas.app import _get_engine
        with _get_engine(app).connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM jobs")).scalar_one() == 0


def test_worker_dispatch_has_no_minute_branch():
    src = Path("src/quant_research_engine/worker/runner.py").read_text(encoding="utf-8")
    assert "minute_runner" not in src and "execute_minute_job" not in src


def test_minute_roadmap_page_and_pure_daily_new_structure():
    tpl_dir = Path("src/quant_research_engine/gui/saas/templates")
    new_html = (tpl_dir / "new.html").read_text(encoding="utf-8")
    # 新建策略页不再提供可切换的分钟提交按钮或 timeframe 参数组装
    assert 'id="tf-btn-1m"' not in new_html and "setTimeframeMode" not in new_html and "qreTfMode" not in new_html
    # 用户要求首页/新建页不加额外说明或资源预估 DIV，保持原有布局纯净（分钟入口只在「更多功能」导航与独立建设页）
    assert "当前回测级别" not in new_html and 'id="rc-quote-box"' not in new_html and "scheduleNewRcQuote" not in new_html

    base_html = (tpl_dir / "base.html").read_text(encoding="utf-8")
    assert 'href="/saas/minute"' in base_html  # 更多功能下拉独立专区入口

    app = create_saas_app()
    app.config.update(SAAS_DB_URL="")
    with app.test_client() as c:
        r = c.get("/saas/minute")
        assert r.status_code == 200
        h = r.get_data(as_text=True)
        assert "分钟回测专区" in h and "建设中" in h and "暂未开放真实分钟回测" in h
        assert "数据源" in h and "鲁棒性" in h and "/saas/new" in h
        # 建设页无任何向 /api/saas/jobs 提交的表单或 fetch 调用
        assert "/api/saas/jobs" not in h and 'action="/api' not in h
        sm = c.get("/sitemap.xml").get_data(as_text=True)
        assert "https://www.aguhuice.com/saas/minute" in sm
        hp = c.get("/saas/help").get_data(as_text=True)
        assert "分钟回测专区（建设中）" in hp and hp.count('class="card help-sec"') == 10
