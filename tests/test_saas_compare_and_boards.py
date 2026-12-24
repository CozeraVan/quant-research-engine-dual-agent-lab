"""回测横向对比 Compare 与市场看板快照接口/裁剪测试（CR-2026-12-23）。"""

from __future__ import annotations

import json
import subprocess
import uuid

import pytest
from sqlalchemy import text

from quant_research_engine.gui.saas import create_saas_app, membership

WORKER_HEADERS = {"X-Worker-Token": "test-worker-token"}


# ── 纯函数与策略默认 ──


def test_membership_max_compare_jobs_defaults_and_normalize():
    assert "max_compare_jobs" in membership.POLICY_INT_KEYS
    for tier, expected in (("guest", 2), ("member", 2), ("paid", 4), ("starter", 4), ("advanced", 4), ("diamond", 4)):
        assert membership.default_policy(tier)["max_compare_jobs"] == expected
    # 0 = 回退角色默认（不是无限），显式值正常生效
    assert membership.normalize_policy({"max_compare_jobs": 0}, "advanced")["max_compare_jobs"] == 4
    assert membership.normalize_policy({"max_compare_jobs": 5}, "member")["max_compare_jobs"] == 5


def _dates(n: int, start_day: int = 1) -> list[str]:
    import datetime as dt

    d0 = dt.date(2026, 1, start_day)
    return [(d0 + dt.timedelta(days=i)).isoformat() for i in range(n)]


def _chart(dates, cumret, closes=None):
    closes = closes or [100.0 + i for i in range(len(dates))]
    total = float(cumret[-1]) if cumret else None
    bench_ret = (closes[-1] / closes[0] - 1.0) if len(closes) >= 2 else None
    return {
        "dates": list(dates),
        "cumret": list(cumret),
        "benchmarks": {"000001.SH": {"name": "上证指数", "closes": list(closes)}},
        "metrics": {
            "total_return": total,
            "excess_return": (total - bench_ret) if (total is not None and bench_ret is not None) else None,
            "benchmark_return": bench_ret,
            "annual_return": 0.2,
            "sharpe": 1.5,
            "max_drawdown": -0.08,
            "win_rate": 0.55,
        },
    }


def test_build_compare_payload_same_window_curve_matches_table():
    from quant_research_engine.gui.saas import compare

    dates = _dates(10)
    c1 = [i * 0.05 for i in range(10)]   # 末值 0.45
    c2 = [i * 0.01 for i in range(10)]   # 末值 0.09
    items = [
        {"job_id": 11, "strategy_name": "A", "summary": {"total_trade_count": 10, "symbol_count": 100},
         "chart_data": _chart(dates, c1)},
        {"job_id": 12, "strategy_name": "B", "summary": {"total_trade_count": 5, "symbol_count": 80},
         "chart_data": _chart(dates, c2)},
    ]
    out = compare.build_compare_payload(items)
    assert out["ok"] and out["overlap_start"] == dates[0] and out["overlap_end"] == dates[-1]
    assert out["sampled"] is False and out["dates"] == dates
    j0 = out["jobs"][0]
    assert j0["curve"][0] == 0.0
    assert j0["curve"][-1] == pytest.approx(0.45, abs=1e-6)
    assert j0["metrics"]["total_return"] == pytest.approx(0.45)
    assert j0["overlap_return"] == pytest.approx(j0["metrics"]["total_return"])
    assert j0["metrics"]["total_trade_count"] == 10 and j0["symbol_count"] == 100
    assert out["benchmark"]["name"] == "上证指数"
    assert out["benchmark"]["points"][0] == 0.0


def test_build_compare_payload_overlap_rebase_and_min_dates():
    from quant_research_engine.gui.saas import compare

    da, db = _dates(12, 1), _dates(12, 5)  # 共同重叠 1/5~1/12 共 8 天；B 在起点已有 0.04 收益
    cb = [i * 0.01 for i in range(12)]
    out = compare.build_compare_payload([
        {"job_id": 1, "strategy_name": "A", "summary": {}, "chart_data": _chart(da, [i * 0.02 for i in range(12)])},
        {"job_id": 2, "strategy_name": "B", "summary": {}, "chart_data": _chart(db, cb)},
    ])
    assert out["overlap_start"] == db[0] and len(out["dates"]) == 8
    jb = out["jobs"][1]
    assert jb["curve"][0] == 0.0
    # 表格指标仍是 B 自身完整区间总收益 0.11，曲线末值是重叠段重算收益，二者字段分离不混同
    assert jb["metrics"]["total_return"] == pytest.approx(0.11)
    assert jb["overlap_return"] != pytest.approx(jb["metrics"]["total_return"])

    with pytest.raises(ValueError, match="重叠"):
        compare.build_compare_payload([
            {"job_id": 1, "strategy_name": "A", "summary": {}, "chart_data": _chart(_dates(5, 1), [0] * 5)},
            {"job_id": 2, "strategy_name": "B", "summary": {}, "chart_data": _chart(_dates(5, 20), [0] * 5)},
        ])


# ── 本地裁剪纯函数 ──


def test_compact_momentum_keeps_full_summary_and_top_lists_bounded():
    from quant_research_engine.gui.saas import market_boards

    rows = []
    for i in range(120):
        rows.append({
            "pool_key": f"概念{i}", "n_stocks": 30 + i, "fwd_ret_3": i * 0.001, "fwd_ret_5": i * 0.002,
            "fwd_ret_20": i * 0.003, "fwd_ret_50": i * 0.004, "vwap_ret_20": 0.01, "vol_chg_20": 0.02,
            "speed_rank": 120 - i, "short_rank": i + 1, "acceleration": (i * 37) % 131,
            "resonance": i % 2 == 0, "post_5": 0.01, "other_heavy": "x" * 500,
        })
    raw = {
        "ok": True, "latest_date": "2026-12-21", "latest_date_overall": "2026-12-22",
        "fwd_lag": True, "concept": rows, "state": [],
        "avoid": {"concept": rows[-10:], "state": []},
        "summary": {"concept": {"post_key": "post_5", "top_n": 10, "n_top": 10, "top_mean": 0.0123456, "all_mean": 0.002, "n_all": 100}},
    }
    out = market_boards.compact_momentum_overview(raw, top_n=50)
    c = out["types"]["concept"]
    assert c["count"] == 120 and len(c["speed_top"]) == 50 and len(c["accel_top"]) == 50 and len(c["avoid"]) == 10
    assert c["breadth"]["pool_total"] == 120 and c["breadth"]["valid_3"] == 120
    assert c["breadth"]["pos_ratio_50"] == round(119 / 120, 4)
    speeds = [r["fwd_ret_50"] for r in c["speed_top"]]
    assert speeds == sorted(speeds, reverse=True)
    accs = [r["acceleration"] for r in c["accel_top"]]
    assert accs == sorted(accs, reverse=True)
    assert c["summary"]["top_mean"] == 0.012346  # 全量 summary 保留且 6 位小数
    assert "other_heavy" not in c["speed_top"][0]
    assert out["types"]["state"]["count"] == 0
    assert out["fwd_lag"] is True and out["latest_date"] == "2026-12-21"
    assert len(json.dumps(out, ensure_ascii=False).encode("utf-8")) < 150_000


def test_compact_market_risk_trims_industries_and_keeps_series():
    from quant_research_engine.gui.saas import market_boards

    m = {
        "ok": True, "latest_date": "2026-12-23", "latest_overall_date": "2026-12-23", "partial_latest_ignored": False,
        "market": {"total_score": 70.1234567, "median_sigma": 0.031, "dispersion": 0.02, "avg_corr": 0.38,
                   "breach_ratio": 0.004, "n_stocks": 5575, "warmup": False, "alert": "green"},
        "series": {"dates": ["2026-12-22", "2026-12-23"], "total_score": [63.3, 70.1234567],
                   "median_sigma": [0.031, 0.03], "dispersion": [0.02, 0.02], "avg_corr": [0.38, 0.39],
                   "breach_ratio": [0.002, 0.004], "alert": ["green", "green"],
                   "sse_close": [3800.25, None]},
        "industries": [{"name": "半导体", "total_score": 80.0, "n_stocks": 120, "median_sigma": 0.04,
                        "dispersion": 0.03, "avg_corr": 0.5, "breach_ratio": 0.01, "alert": "amber", "extra": 1}],
    }
    out = market_boards.compact_market_risk_overview(m)
    assert out["latest_date"] == "2026-12-23"
    assert out["market"]["total_score"] == 70.123457
    assert out["series"]["total_score"] == [63.3, 70.1234567]  # series 原值保留
    assert out["series"]["sse_close"] == [3800.25, None]  # 指数收盘对齐且 None 保留
    assert "extra" not in out["industries"][0] and out["industries"][0]["name"] == "半导体"


# ── DB 路由集成 ──


def _psql(db: str, *args: str):
    return subprocess.run(["psql", f"postgresql:///{db}", "-v", "ON_ERROR_STOP=1", *args],
                          check=True, capture_output=True, text=True)


@pytest.fixture(scope="module")
def saas_db():
    db = f"qre_cmp_board_test_{uuid.uuid4().hex[:8]}"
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
        SAAS_AUTH_CHANNEL="stub", SAAS_PRICE_BASIS="qfq",
    )
    yield app
    from quant_research_engine.gui.saas.app import _get_engine
    _get_engine(app).dispose()


@pytest.fixture(autouse=True)
def _clean(app):
    from quant_research_engine.gui.saas.app import _get_engine
    engine = _get_engine(app)
    for table in ("market_board_snapshots", "showcase", "results", "jobs", "strategies", "users"):
        try:
            with engine.begin() as conn:
                conn.execute(text(f"TRUNCATE {table} RESTART IDENTITY CASCADE"))
        except Exception:
            pass


def _user(app, uid: int, tier: str = "member", role: str = "user"):
    from quant_research_engine.gui.saas.app import _get_engine
    with _get_engine(app).begin() as conn:
        conn.execute(text("INSERT INTO users (id, phone, tier, role, status) VALUES (:id, :p, :t, :r, 'active')"),
                     {"id": uid, "p": f"137{uid:08d}"[-11:], "t": tier, "r": role})


def _mk_job(app, uid: int, n_jobs_start: int, total: float = 0.2, dates=None, cumret=None) -> int:
    from quant_research_engine.gui.saas.app import _get_engine
    dates = dates or _dates(10)
    cumret = cumret if cumret is not None else [total * i / 9.0 for i in range(len(dates))]
    ch = _chart(dates, cumret)
    summary = {"strategy_total_return": total, "date_start": dates[0], "date_end": dates[-1],
               "symbol_count": 5000, "total_trade_count": 100, "sharpe": 1.2, "max_drawdown": -0.1}
    with _get_engine(app).begin() as conn:
        sid = conn.execute(text(
            "INSERT INTO strategies (user_id, name, yaml, entry_mode, in_library) "
            "VALUES (:uid, 's', 'experiment: {}', 'yaml', true) RETURNING id"
        ), {"uid": uid}).scalar_one()
        jid = conn.execute(text(
            "INSERT INTO jobs (user_id, strategy_id, kind, status, params, started_at, finished_at) "
            "VALUES (:uid, :sid, 'full', 'completed', '{}'::jsonb, now(), now()) RETURNING id"
        ), {"uid": uid, "sid": sid}).scalar_one()
        conn.execute(text(
            "INSERT INTO results (job_id, user_id, summary, chart_data, artifacts) "
            "VALUES (:j, :u, CAST(:s AS jsonb), CAST(:c AS jsonb), '[]'::jsonb)"
        ), {"j": jid, "u": uid, "s": json.dumps(summary), "c": json.dumps(ch)})
    return jid


def test_compare_routes_permissions_idor_and_limit(app):
    from quant_research_engine.gui.saas.app import _get_engine
    # 预置 policy 行，避免懒建表顺序受前序测试影响
    with app.test_client() as c:
        _user(app, 1, "member")
        _user(app, 2, "advanced")
        jids1 = [_mk_job(app, 1, i) for i in range(3)]
        jids2 = [_mk_job(app, 2, i) for i in range(5)]
        h1 = {"X-User-Id": "1"}
        h2 = {"X-User-Id": "2"}
        r = c.get(f"/api/saas/compare?jobs={jids1[0]},{jids1[1]}", headers=h1)
        assert r.status_code == 200, r.get_json()
        body = r.get_json()
        assert body["ok"] and len(body["jobs"]) == 2
        # member 默认最多 2 个 → 第 3 个 403
        r3 = c.get("/api/saas/compare?jobs=" + ",".join(map(str, jids1)), headers=h1)
        assert r3.status_code == 403 and r3.get_json().get("code") == "compare_limit_exceeded"
        # 他人任务不可见（404，不泄露存在性）
        ridor = c.get(f"/api/saas/compare?jobs={jids1[0]},{jids2[0]}", headers=h1)
        assert ridor.status_code == 404
        # 参数校验
        assert c.get(f"/api/saas/compare?jobs={jids1[0]}", headers=h1).status_code == 400
        assert c.get("/api/saas/compare?jobs=a,b", headers=h1).status_code == 400
        # advanced 默认 4 个
        assert c.get("/api/saas/compare?jobs=" + ",".join(map(str, jids2[:4])), headers=h2).status_code == 200
        assert c.get("/api/saas/compare?jobs=" + ",".join(map(str, jids2)), headers=h2).status_code == 403
        # 页面壳可访问
        pg = c.get("/saas/compare")
        assert pg.status_code == 200 and "回测对比" in pg.get_data(as_text=True)
    _ = _get_engine


def test_compare_console_policy_9090_synced(app):
    with app.test_client() as c:
        _user(app, 9, "diamond", role="admin")
        _user(app, 1, "member")
        jids = [_mk_job(app, 1, i) for i in range(4)]
        ha = {"X-User-Id": "9"}
        lst = c.get("/api/saas/console/policies", headers=ha).get_json()
        assert lst["ok"] and all("max_compare_jobs" in p for p in lst["policies"])
        assert c.post("/api/saas/console/policies/member", json={"max_compare_jobs": 99}, headers=ha).status_code == 400
        assert c.post("/api/saas/console/policies/member", json={"max_compare_jobs": 3}, headers=ha).status_code == 200
        # 改完立即生效（缓存已清）：member 可对比 3 个、仍不可 4 个
        assert c.get("/api/saas/compare?jobs=" + ",".join(map(str, jids[:3])), headers={"X-User-Id": "1"}).status_code == 200
        assert c.get("/api/saas/compare?jobs=" + ",".join(map(str, jids)), headers={"X-User-Id": "1"}).status_code == 403


def test_market_boards_push_auth_monotonic_and_public_read(app):
    with app.test_client() as c:
        empty = c.get("/api/saas/market-boards/momentum")
        assert empty.status_code == 200 and empty.get_json()["empty"] is True
        url = "/api/saas/internal/market-boards/snapshot"
        assert c.post(url, json={"board": "momentum", "source_date": "2026-12-22", "payload": {}}).status_code == 401
        assert c.post(url, json={"board": "bad", "source_date": "2026-12-22", "payload": {"a": 1}}, headers=WORKER_HEADERS).status_code == 400
        assert c.post(url, json={"board": "momentum", "source_date": "bad-date", "payload": {"a": 1}}, headers=WORKER_HEADERS).status_code == 400
        p1 = {"ok": True, "latest_date": "2026-12-21"}
        r1 = c.post(url, json={"board": "momentum", "source_date": "2026-12-22", "payload": p1}, headers=WORKER_HEADERS)
        assert r1.status_code == 200 and r1.get_json()["updated"] is True
        # 公开无需登录即可读，且 push 后读缓存立即失效
        g1 = c.get("/api/saas/market-boards/momentum")
        assert g1.status_code == 200 and g1.get_json()["empty"] is False and g1.get_json()["data"] == p1
        # 旧日期快照不回滚
        r_old = c.post(url, json={"board": "momentum", "source_date": "2026-12-21", "payload": {"latest_date": "2026-12-20"}}, headers=WORKER_HEADERS)
        assert r_old.status_code == 200 and r_old.get_json()["updated"] is False
        assert c.get("/api/saas/market-boards/momentum").get_json()["source_date"] == "2026-12-22"
        # 同日期允许重推修正
        r2 = c.post(url, json={"board": "momentum", "source_date": "2026-12-22", "payload": {"latest_date": "2026-12-22"}}, headers=WORKER_HEADERS)
        assert r2.get_json()["updated"] is True
        assert c.get("/api/saas/market-boards/momentum").get_json()["data"]["latest_date"] == "2026-12-22"
        assert c.get("/api/saas/market-boards/unknown").status_code == 404
        pg = c.get("/saas/market-boards")
        assert pg.status_code == 200 and "市场看板" in pg.get_data(as_text=True)
